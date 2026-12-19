# Privacy Filter JP Datasets

[日本語](README-JP.md)

Japanese training data, evaluation sets and document generators for [Privacy Filter JP](https://github.com/sumeshi/privacy-filter-jp.cpp/tree/develop). The annotations cover eight categories of personal information and credentials.

## Corpus

| Path | Documents | Purpose |
| --- | ---: | --- |
| [generated/](generated/) | 9,800 | Synthetic training data for name and address boundaries (3,000), dates and IDs (2,000), and structured fields (4,800) |
| [benchmark/train.jsonl](benchmark/train.jsonl) | 18 | Additional training examples |
| [benchmark/eval2.jsonl](benchmark/eval2.jsonl) | 52 | Development set with 96 spans, including names next to titles, postal addresses and multiline records |
| [benchmark/formats.jsonl](benchmark/formats.jsonl) | 64 | Development set with 73 spans, including alternate spellings, phone formats and text with no PII |
| [benchmark/challenge2.jsonl](benchmark/challenge2.jsonl) | 54 | Held-out evaluation with 98 spans in 45 documents and 9 negative documents |
| `benchmark/eval.jsonl`, `benchmark/challenge.jsonl` | 18, 20 | Legacy regression sets with known training template overlap |

The v2 benchmarks are hand-written, fictional Japanese records. Use `eval2` and `formats` for error analysis. Report only aggregate scores on `challenge2` after fixing the model and thresholds.

[`samples/sample.txt`](samples/sample.txt) is the support handover included in the desktop package. [`samples/jp_sample.jsonl`](samples/jp_sample.jsonl) illustrates the annotation format with 16 records drawn from the training and legacy sets. Neither sample is an independent benchmark.

## Annotation format

Each UTF-8 JSONL line contains one document. Offsets count Unicode code points in `text`. The start is inclusive and the end is exclusive. Spans do not overlap. A negative document has an empty `spans` array.

```json
{"text":"担当：山田太郎さん","spans":[{"start":3,"end":7,"label":"private_person"}]}
```

[labels.json](labels.json) defines `private_person`, `private_address`, `private_phone`, `private_email`, `private_date`, `private_url`, `account_number` and `secret`. Names exclude titles and honorifics. Japanese government IDs and customer references share the `account_number` label.

## Reproduction

The [generators](scripts/) use Python 3.11 or later. The commands below validate the committed data, rebuild the two v2 splits under `generated/benchmark/` and generate 2,500 additional contact records with a fixed seed.

```sh
uv run python scripts/validate_jsonl.py benchmark/*.jsonl samples/*.jsonl
uv run python scripts/validate_jsonl.py --strict-duplicates generated/synthetic_*.jsonl --against benchmark/*.jsonl
uv run python scripts/make_benchmark_v2.py
uv run python scripts/gen_synthetic_records_jp.py -n 2500 --seed 16 --out generated/records.jsonl
uv run python -m unittest discover -s tests
```

The [training pipeline](https://github.com/sumeshi/privacy-filter-jp.cpp/blob/develop/scripts/train_jp.py) generates additional documents, checks for duplicate text and excludes templates shared with the evaluation sets.

## Sources and license

The code and bundled synthetic data are available under the [MIT License](LICENSE). The optional address generator uses [Japan Post postal data](https://www.post.japanpost.jp/zipcode/download.html) for locality names. The Stockmark converter reads [ner-wikipedia-dataset](https://github.com/stockmarkteam/ner-wikipedia-dataset) (CC BY-SA 3.0). These external datasets and their derived files are generated locally and remain subject to their source terms.
