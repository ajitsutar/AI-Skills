# Score each headline with a local model

Use `scripts/news_classifier.py` to load a trusted three-class financial text
classifier once and reuse it for a bounded paper session. A compatible
ModernFinBERT checkpoint can be used when available. Model weights and ML
packages are optional and supplied by the host. The helper performs no
downloads or orders.

## Prepare before listening

Start with the `model` object in the [local classifier template](../examples/sentiment-local-model.template.json).
Follow the [licensing and runtime checks](sentiment-toolkit.md#optional-local-classifier-and-licensing).
Use a trusted private profile with a fixed revision, reviewed rights for the
intended use, exact package versions and independently approved SHA-256
digests for **every file**. Keep the profile outside the model directory.
Do not construct a trust decision from hashes supplied by a news item.

Use a canonical absolute path to a flat, read-only snapshot containing
`config.json`, `tokenizer.json`, `tokenizer_config.json` and a single
`model.safetensors`. Optional files are `special_tokens_map.json`, `vocab.txt`,
`vocab.json`, `merges.txt`, `added_tokens.json`, `README.md` and `LICENSE`.
Links and extra files cause rejection. Protect the directory against changes
during loading. The loader checks its contents once, requests local files
only, disables remote custom code and runs the classifier in CPU evaluation
mode.

Set `label_mapping` for indices `"0"`, `"1"`, `"2"` to the actual class
order. Each of `negative`, `neutral`, `positive` must occur once. Model labels
`bearish` and `bullish` map to negative and positive respectively. Generic
labels such as `LABEL_0`, contradictory mappings and incomplete weights
prevent use. The token limit is the minimum of `model.max_tokens` (default
512), the tokenizer limit and the configured maximum position count, including
special tokens. Skip overlong titles without changing them.

## Example

With the installed skill's `scripts` directory on the Python import path, load
the private profile before the session. For the optional warm-up below, keep
the synthetic result out of the event journal.

```python
from pathlib import Path
from news_classifier import HeadlineScorer
from point_in_time_data import strict_load

profile = strict_load(Path("private-profile.json").read_text(encoding="utf-8"))
scorer = HeadlineScorer(profile["model"])
scorer.score("Fictional Industries announces a new product")

def score_event(article, policy):
    if policy["model_sha256"] != scorer.model_sha256:
        raise ValueError("Model differs from the approved paper policy")
    return scorer.score(article["title"])
```

Use the exact [intake](news-intake.md) title without stripping spaces,
adding a ticker or merging commentary. The returned object has six fields.

- `model_sha256` is the SHA-256 of the complete `files_sha256` map encoded
  as compact UTF-8 JSON with sorted keys, as in `sentiment_toolkit.digest`.
  Record this digest in the paper policy before admitting events. Retain the
  profile separately for the runtime, license, revision and mapping.
- `title_sha256` hashes the exact UTF-8 title before tokenization.
- `positive`, `neutral` and `negative` are the respective softmax probabilities.
  A fictional result of 0.68, 0.22 and 0.10 yields a signed sentiment of
  0.68 − 0.10 = 0.58. This measures the tone of the entire headline. It cannot
  assign news to an issuer, establish a catalyst or predict a return on its own.
- `scored_at` records UTC completion. Preserve publication and actual local
  receipt separately. Never backdate a fresh score to an earlier observation.

Treat `ClassifierUnavailable` as missing capability and `ValueError` as a
rejected input or model. Skip the affected decision on any inference error.
Report unavailable coverage, preserve the reason and avoid substituting a
zero, a lexical score or a vendor label. Validate the actual runtime and
measure cold-start, warm inference and total receipt-to-decision latency
before relying on a time limit.
