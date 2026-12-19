# Privacy Filter JP Datasets

[日本語](README-JP.md)

Japanese training data, evaluation sets and synthetic data generators for [Privacy Filter JP](https://github.com/sumeshi/privacy-filter-jp.cpp/tree/develop).

## Datasets

| File | Documents | Purpose |
| --- | ---: | --- |
| [train/](train/) | 9,818 | Training examples covering basic cases (18), names and addresses (3,000), dates and IDs (2,000), and structured fields (4,800) |
| [v1/development.jsonl](benchmark/v1/development.jsonl) | 52 | Development set with 96 annotated spans, including names next to honorifics and addresses with building names |
| [v1/formats.jsonl](benchmark/v1/formats.jsonl) | 64 | Formatting variations, including phone number formats and documents with nothing to mask |
| [v1/holdout.jsonl](benchmark/v1/holdout.jsonl) | 54 | Final evaluation with 98 annotated spans across 45 documents and 9 documents with no spans |

The three files in [benchmark/v1/](benchmark/v1/) form the first versioned evaluation set. They contain hand-written, fictional examples. Use the development and formatting sets for error analysis. Report aggregate results on the holdout set once the model and settings are fixed.

[`sample.txt`](samples/sample.txt) is the handover document included with the app. [`annotations.jsonl`](samples/annotations.jsonl) contains 16 labeled examples. The samples and [38 regression cases](tests/fixtures/regression.jsonl) are separate from the published splits.

## Python usage

The `splits` field in [manifest.json](manifest.json) lists paths relative to the repository root. `train` lists four files. `development`, `formats` and `holdout` each point to one file. This example reads a development document and extracts the labeled text using the Python standard library.

```python
import json
from pathlib import Path

splits = json.loads(Path("manifest.json").read_text(encoding="utf-8"))["splits"]
with Path(splits["development"]).open(encoding="utf-8") as source:
    document = json.loads(next(source))
    for span in document["spans"]:
        print(span["label"], document["text"][span["start"]:span["end"]])
```

## Data format

Each line of a UTF-8 JSONL file represents one document. Offsets count Unicode code points from zero in `text`. The span includes `start` and excludes `end`. Documents with nothing to mask have an empty `spans` array.

```json
{"text":"担当：山田太郎さん","spans":[{"start":3,"end":7,"label":"private_person"}]}
```

[labels.json](labels.json) defines eight labels and their replacement tokens for names, addresses, phone numbers, email addresses, dates, URLs, identifiers and credentials. Names exclude titles and honorifics. Government IDs and customer references share the `account_number` label.

## Validation and generation

Run these commands from the repository root with Python 3.11 or later and [uv](https://docs.astral.sh/uv/).

```sh
uv run python scripts/validate_jsonl.py
uv run python scripts/validate_jsonl.py samples/annotations.jsonl tests/fixtures/regression.jsonl
uv run python -m unittest discover -s tests
```

Generated files stay in `generated/`. The following commands rebuild the development and holdout sets in `generated/benchmark/v1/` and write 2,500 synthetic contact records to `generated/records.jsonl`.

```sh
uv run python scripts/make_benchmark.py
uv run python scripts/gen_synthetic_records_jp.py -n 2500 --seed 16 --out generated/records.jsonl
```

## Sources and license

The code and bundled synthetic data are available under the [MIT License](LICENSE).

- The address generator uses locality names from [Japan Post postal data](https://www.post.japanpost.jp/zipcode/download.html).
- The named entity converter uses Stockmark’s [ner-wikipedia-dataset](https://github.com/stockmarkteam/ner-wikipedia-dataset) (CC BY-SA 3.0).

External data and derived files are subject to their respective source terms.
