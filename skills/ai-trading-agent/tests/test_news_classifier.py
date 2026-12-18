"""Exercise the offline headline scorer without a model download or ML runtime."""
from contextlib import nullcontext
from datetime import datetime, timezone
import hashlib
import io
import importlib.metadata
import json
from pathlib import Path
import sys
from types import SimpleNamespace
import unittest
from unittest.mock import MagicMock, patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
from news_classifier import ClassifierUnavailable, HeadlineScorer


class NewsClassifierTests(unittest.TestCase):
    def setUp(self):
        # An in-memory snapshot keeps tests independent of installed models and host paths.
        self.directory = MagicMock()
        self.directory.resolve.return_value = self.directory
        self.directory.__str__.return_value = 'fixture'
        self.files = {name: name.encode() for name in (
            'config.json', 'tokenizer.json', 'tokenizer_config.json', 'model.safetensors')}
        self.directory.iterdir.side_effect = lambda: (SimpleNamespace(name=n) for n in self.files)
        self.directory.__truediv__.side_effect = self.file
        path = patch('news_classifier.Path', return_value=self.directory)
        path.start()
        self.addCleanup(path.stop)
        files = {k: hashlib.sha256(v).hexdigest() for k, v in self.files.items()}
        self.profile = dict(
            directory=str(self.directory), id='fictional', revision='frozen-1',
            files_sha256=files, label_mapping={'0': 'negative', '1': 'neutral', '2': 'positive'},
            package_versions={k: '1.0' for k in ('torch', 'transformers', 'tokenizers', 'safetensors')},
            license=dict(identifier='fictional', source_url='https://example.invalid/model',
                         intended_use='unit tests', weights_terms='fictional',
                         training_data_terms_review='fictional', use_permitted_attestation=True))
        self.model = MagicMock()
        self.model.config = SimpleNamespace(
            num_labels=3, max_position_embeddings=40,
            id2label={0: 'bearish', 1: 'neutral', 2: 'bullish'},
            label2id={'bearish': 0, 'neutral': 1, 'bullish': 2})
        self.model.return_value.logits.shape = (1, 3)
        self.tokenizer = MagicMock(model_max_length=30)
        self.tokens = SimpleNamespace(shape=(1, 4))
        self.tokenizer.return_value = {'input_ids': self.tokens}
        self.loader = MagicMock(return_value=(self.model, {}))
        self.token_loader = MagicMock(return_value=self.tokenizer)
        transformers = SimpleNamespace(
            AutoModelForSequenceClassification=SimpleNamespace(from_pretrained=self.loader),
            AutoTokenizer=SimpleNamespace(from_pretrained=self.token_loader))
        self.output = MagicMock()
        self.output.tolist.return_value = [.1, .2, .7]
        torch = SimpleNamespace(inference_mode=nullcontext, softmax=MagicMock(return_value=[self.output]))
        modules = patch.dict(sys.modules, {'torch': torch, 'transformers': transformers})
        modules.start()
        self.addCleanup(modules.stop)
        version = patch('importlib.metadata.version', return_value='1.0')
        self.version = version.start()
        self.addCleanup(version.stop)

    def file(self, name):
        item = MagicMock()
        item.is_symlink.return_value = False
        item.resolve.return_value = item
        item.open.side_effect = lambda mode: io.BytesIO(self.files[name])
        return item

    def test_warm_exact_text_cpu_receipt(self):
        scorer = HeadlineScorer(self.profile)
        title = '  Fictional Co raises outlook — Q2  '
        before = datetime.now(timezone.utc)
        result = scorer.score(title)
        after = datetime.now(timezone.utc)
        self.assertEqual(set(result), {'title_sha256', 'model_sha256', 'positive', 'negative',
                                       'neutral', 'scored_at'})
        stamp = datetime.fromisoformat(result['scored_at'])
        self.assertTrue(before <= stamp <= after)
        self.assertEqual(stamp.utcoffset().total_seconds(), 0)
        self.assertEqual(result['title_sha256'], hashlib.sha256(title.encode()).hexdigest())
        hashes = json.dumps(self.profile['files_sha256'], sort_keys=True, separators=(',', ':'))
        self.assertEqual(result['model_sha256'], hashlib.sha256(hashes.encode()).hexdigest())
        self.assertEqual(result['model_sha256'], scorer.model_sha256)
        self.assertAlmostEqual(result['positive'] - result['negative'], .6)
        self.assertEqual(result['neutral'], .2)
        self.tokenizer.assert_called_once_with(title, truncation=False, return_tensors='pt')
        self.assertNotEqual(scorer.score(title.strip())['title_sha256'], result['title_sha256'])
        self.assertEqual(self.model.call_count, 2)
        self.model.to.assert_called_once_with('cpu')
        self.model.eval.assert_called_once_with()
        self.loader.assert_called_once_with(str(self.directory), local_files_only=True,
            trust_remote_code=False, use_safetensors=True, output_loading_info=True)
        self.token_loader.assert_called_once_with(str(self.directory), local_files_only=True,
                                                   trust_remote_code=False)

    def test_fails_closed_on_inconsistent_or_anonymous_labels(self):
        for labels in ({0: 'bullish', 1: 'neutral', 2: 'bearish'},
                       {0: 'LABEL_0', 1: 'LABEL_1', 2: 'LABEL_2'}):
            self.model.config.id2label = labels
            with self.assertRaisesRegex(ValueError, 'LABEL_MAPPING'):
                HeadlineScorer(self.profile)
        self.model.config.id2label = {0: 'bearish', 1: 'neutral', 2: 'bullish'}
        self.model.config.label2id['bullish'] = 0
        with self.assertRaisesRegex(ValueError, 'INVERSE'):
            HeadlineScorer(self.profile)

    def test_exclusive_classification_and_index_checks(self):
        self.model.config.problem_type = 'multi_label_classification'
        with self.assertRaisesRegex(ValueError, 'EXCLUSIVE'):
            HeadlineScorer(self.profile)
        self.model.config.problem_type = 'single_label_classification'
        self.model.config.label2id['neutral'] = True
        with self.assertRaisesRegex(ValueError, 'INVERSE'):
            HeadlineScorer(self.profile)

    def test_explicit_profile_permission_and_classifier_weights(self):
        for field, value in (('license', {}), ('revision', 'latest'), ('label_mapping', {}),
                             ('max_tokens', True), ('files_sha256', {}), ('package_versions', {})):
            with self.subTest(field=field), self.assertRaises(ValueError):
                HeadlineScorer({**self.profile, field: value})
        self.loader.assert_not_called()
        self.loader.return_value = self.model, {'missing_keys': ['head']}
        with self.assertRaisesRegex(ValueError, 'INCOMPLETE'):
            HeadlineScorer(self.profile)

    def test_reject_changed_files_before_loading(self):
        self.files['extra'] = b''
        with self.assertRaisesRegex(ValueError, 'FILE_SET_MISMATCH'):
            HeadlineScorer(self.profile)
        del self.files['extra']
        self.files['tokenizer.json'] = b'changed'
        with self.assertRaisesRegex(ValueError, 'FILE_HASH_MISMATCH'):
            HeadlineScorer(self.profile)
        self.token_loader.assert_not_called()

    def test_unavailable_has_no_lexical_or_download_fallback(self):
        self.directory.is_dir.return_value = False
        with self.assertRaises(ClassifierUnavailable):
            HeadlineScorer(self.profile)
        self.directory.is_dir.return_value = True
        self.version.return_value = '2'
        with self.assertRaisesRegex(ClassifierUnavailable, 'VERSION_MISMATCH'):
            HeadlineScorer(self.profile)
        self.version.side_effect = importlib.metadata.PackageNotFoundError('torch')
        with self.assertRaises(ClassifierUnavailable):
            HeadlineScorer(self.profile)
        self.loader.assert_not_called()

    def test_context_limits_apply_before_inference(self):
        for app, tokenizer, model in ((3, 4, 4), (4, 3, 4), (4, 4, 3)):
            self.tokenizer.model_max_length = tokenizer
            self.model.config.max_position_embeddings = model
            scorer = HeadlineScorer({**self.profile, 'max_tokens': app})
            with self.assertRaisesRegex(ValueError, 'CONTEXT'):
                scorer.score('Four tokens including specials')
        with self.assertRaises(ValueError):
            scorer.score('  ')
        self.model.assert_not_called()

    def test_bad_prediction_and_runtime_error(self):
        scorer = HeadlineScorer(self.profile)
        for values in ([.5, .2, .6], [.3, float('nan'), .7], [.5, .5], [-.1, .5, .6]):
            self.output.tolist.return_value = values
            with self.assertRaises(ValueError):
                scorer.score('Fictional Co cuts outlook')
        self.model.side_effect = RuntimeError('device unavailable')
        with self.assertRaises(ClassifierUnavailable):
            scorer.score('Fictional Co cuts outlook')


if __name__ == '__main__':
    unittest.main()
