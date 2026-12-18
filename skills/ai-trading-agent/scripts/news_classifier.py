"""Reusable, local-only three-way headline classifier. Optional dependencies load on demand."""
import hashlib
import importlib.metadata
from datetime import datetime, timezone
from pathlib import Path

from sentiment_toolkit import LABELS, digest, nonempty, probabilities, text_hash


class ClassifierUnavailable(RuntimeError):
    """The pinned local classifier cannot run. Leave the event unscored."""


def _profile(model):
    if not isinstance(model, dict):
        raise ValueError('MODEL_PROFILE_REQUIRED')
    nonempty(model.get('id'), 'MODEL_ID')
    revision = nonempty(model.get('revision'), 'MODEL_REVISION')
    if revision.strip().lower() in {'main', 'master', 'latest'}:
        raise ValueError('PINNED_MODEL_REVISION_REQUIRED')
    terms = model.get('license')
    if not isinstance(terms, dict) or terms.get('use_permitted_attestation') is not True:
        raise ValueError('MODEL_USE_PERMISSION_ATTESTATION_REQUIRED')
    for key in ('identifier', 'source_url', 'intended_use', 'weights_terms', 'training_data_terms_review'):
        nonempty(terms.get(key), 'MODEL_LICENSE_' + key.upper())
    labels = model.get('label_mapping')
    if (not isinstance(labels, dict) or set(labels) != {'0', '1', '2'}
            or any(type(label) is not str for label in labels.values())
            or set(labels.values()) != set(LABELS)):
        raise ValueError('EXPLICIT_THREE_CLASS_LABEL_MAPPING_REQUIRED')
    limit = model.get('max_tokens', 512)
    if type(limit) is not int or limit <= 0:
        raise ValueError('POSITIVE_TOKEN_LIMIT_REQUIRED')
    return tuple(labels[str(i)] for i in range(3)), limit


def _verify_files(directory, files):
    # Require a flat, single-safetensors snapshot. No link traversal or shard paths.
    required = {'config.json', 'model.safetensors', 'tokenizer.json', 'tokenizer_config.json'}
    allowed = required | {'special_tokens_map.json', 'README.md', 'LICENSE', 'vocab.txt',
                          'vocab.json', 'merges.txt', 'added_tokens.json'}
    if not isinstance(files, dict) or not required <= set(files) <= allowed:
        raise ValueError('EXPECTED_LOCAL_TOKENIZER_AND_SAFETENSORS_MANIFEST')
    if not directory.is_dir():
        raise ClassifierUnavailable('LOCAL_MODEL_DIRECTORY_MISSING')
    if not directory.is_absolute() or directory.resolve() != directory:
        raise ValueError('CANONICAL_LOCAL_MODEL_PATH_REQUIRED')
    if {p.name for p in directory.iterdir()} != set(files):
        raise ValueError('MODEL_MANIFEST_FILE_SET_MISMATCH')
    for name, expected in files.items():
        path = directory / name
        if path.is_symlink() or not path.is_file() or path.resolve() != path:
            raise ValueError('MODEL_FILE_MUST_BE_REGULAR')
        observed = hashlib.sha256()
        with path.open('rb') as stream:
            for chunk in iter(lambda: stream.read(1024 * 1024), b''):
                observed.update(chunk)
        if observed.hexdigest() != expected:
            raise ValueError('MODEL_FILE_HASH_MISMATCH')


def _check_labels(config, labels):
    mapping = config.id2label
    if getattr(config, 'problem_type', None) not in (None, 'single_label_classification'):
        raise ValueError('EXCLUSIVE_SENTIMENT_CLASSES_REQUIRED')
    if (type(config.num_labels) is not int or config.num_labels != 3
            or not isinstance(mapping, dict) or len(mapping) != 3
            or any(type(i) is not int or i not in range(3) for i in mapping)):
        raise ValueError('THREE_CONFIGURED_LABELS_REQUIRED')
    aliases = {'bearish': 'negative', 'bullish': 'positive'}
    for i, value in mapping.items():
        value = nonempty(value, 'MODEL_LABEL').strip().lower()
        if aliases.get(value, value) != labels[i]:
            raise ValueError('AMBIGUOUS_OR_CONTRADICTORY_LABEL_MAPPING')
    inverse = getattr(config, 'label2id', None)
    if inverse is not None and (not isinstance(inverse, dict)
                                or any(type(i) is not int for i in inverse.values())
                                or inverse != {v: i for i, v in mapping.items()}):
        raise ValueError('CONTRADICTORY_INVERSE_LABEL_MAPPING')


class HeadlineScorer:
    """Load one trusted infer-local model profile once, then score complete titles on CPU."""

    def __init__(self, model):
        self._labels, limit = _profile(model)
        directory = Path(nonempty(model.get('directory'), 'MODEL_DIRECTORY'))
        files = model.get('files_sha256')
        versions = model.get('package_versions')
        if not isinstance(versions, dict) or set(versions) != {'torch', 'transformers', 'tokenizers', 'safetensors'}:
            raise ValueError('PINNED_RUNTIME_VERSIONS_REQUIRED')
        try:
            _verify_files(directory, files)
            self._model_sha256 = digest(files)
            if any(importlib.metadata.version(k) != v for k, v in versions.items()):
                raise ClassifierUnavailable('PINNED_RUNTIME_VERSION_MISMATCH')
            import torch
            from transformers import AutoModelForSequenceClassification, AutoTokenizer
            options = dict(local_files_only=True, trust_remote_code=False)
            tokenizer = AutoTokenizer.from_pretrained(str(directory), **options)
            classifier, loading = AutoModelForSequenceClassification.from_pretrained(
                str(directory), use_safetensors=True, output_loading_info=True, **options)
            if any(loading.get(k) for k in ('missing_keys', 'unexpected_keys', 'mismatched_keys', 'error_msgs')):
                raise ValueError('INCOMPLETE_OR_MISMATCHED_CLASSIFIER_WEIGHTS')
            _check_labels(classifier.config, self._labels)
            bounds = (limit, classifier.config.max_position_embeddings, tokenizer.model_max_length)
            if any(type(n) is not int or n <= 0 for n in bounds):
                raise ValueError('INVALID_MODEL_CONTEXT')
            self._limit = min(bounds)
            classifier.to('cpu')
            classifier.eval()
            self._torch, self._classifier, self._tokenizer = torch, classifier, tokenizer
        except ClassifierUnavailable:
            raise
        except (ImportError, OSError, RuntimeError, AttributeError) as exc:
            raise ClassifierUnavailable('LOCAL_MODEL_RUNTIME_UNAVAILABLE') from exc

    @property
    def model_sha256(self):
        return self._model_sha256

    def score(self, title):
        """Return the exact text hash, model manifest hash, probabilities and completion time."""
        nonempty(title, 'HEADLINE')
        title_sha256 = text_hash(title)
        try:
            encoded = self._tokenizer(title, return_tensors='pt', truncation=False)
            shape = encoded['input_ids'].shape
            if len(shape) != 2 or shape[0] != 1 or not 0 < shape[1] <= self._limit:
                raise ValueError('HEADLINE_EXCEEDS_MODEL_CONTEXT_OR_INVALID_SHAPE')
            with self._torch.inference_mode():
                logits = self._classifier(**encoded).logits
                if tuple(logits.shape) != (1, 3):
                    raise ValueError('EXPECTED_THREE_CLASS_LOGITS')
                values = self._torch.softmax(logits.double(), dim=-1)[0].tolist()
            result = probabilities(dict(zip(self._labels, values, strict=True)))
            return dict(model_sha256=self.model_sha256, title_sha256=title_sha256,
                        scored_at=datetime.now(timezone.utc).isoformat(), **result)
        except (ImportError, OSError, RuntimeError) as exc:
            raise ClassifierUnavailable('LOCAL_INFERENCE_FAILURE') from exc
