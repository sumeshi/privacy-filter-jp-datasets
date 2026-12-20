# Privacy Filter JP Datasets

[日本語](README-JP.md)

Japanese training data, evaluation sets and synthetic data generators for [Privacy Filter JP](https://github.com/sumeshi/privacy-filter-jp.cpp/tree/develop).

## Datasets

| File | Documents | Purpose |
| --- | ---: | --- |
| [train/](train/) | 9,818 | Training examples covering basic cases (18), names and addresses (3,000), dates and IDs (2,000), and structured fields (4,800) |
| [v1/development.jsonl](benchmark/v1/development.jsonl) | 52 | Development set with 96 annotated spans, including names next to honorifics and addresses with building names |
| [v1/formats.jsonl](benchmark/v1/formats.jsonl) | 64 | Formatting variations, including phone number formats and documents with nothing to mask |
| [v1/holdout.jsonl](benchmark/v1/holdout.jsonl) | 54 | Model comparison with 98 annotated spans across 45 documents and 9 documents with no spans |
| [validation/context-v1.jsonl](validation/context-v1.jsonl) | 64 | Context validation with 42 annotated spans across 32 documents and 32 documents with no spans |

[The v1 benchmark](benchmark/v1/) contains fictional examples. We have used the public `holdout` split to compare several model versions. None of its 54 documents matches the text of any of the 9,818 bundled training documents. One shares a template with the training set after replacing spans with labels and normalizing numbers, character width, whitespace and case.

[`sample.txt`](samples/sample.txt) is the handover document included with the app. [`annotations.jsonl`](samples/annotations.jsonl) contains 16 labeled examples. The samples and [38 regression cases](tests/fixtures/regression.jsonl) are separate from the published splits.

## Python usage

The `splits` field in [manifest.json](manifest.json) lists paths relative to the repository root. `train` lists four files. Each other split points to one file. This example reads a development document and extracts the labeled text using the Python standard library.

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

Run [uv](https://docs.astral.sh/uv/) from the repository root. The validator checks span boundaries, labels and duplicate text across splits.

```sh
uv run scripts/validate_jsonl.py
uv run scripts/validate_jsonl.py samples/annotations.jsonl tests/fixtures/regression.jsonl
uv run -m unittest discover -s tests
```

Generated files stay in `generated/`. The following commands rebuild the development and holdout sets in `generated/benchmark/v1/` and write 2,500 synthetic contact records to `generated/records.jsonl`.

```sh
uv run scripts/make_benchmark.py
uv run scripts/gen_synthetic_records_jp.py -n 2500 --seed 16 --out generated/records.jsonl
```

### Context pairs

Each pair uses the same date, surname or number in a personal and a public context. For example, an individual's appointment date is sensitive and a facility's closing date is public. This command writes 1,200 training pairs to `generated/context.jsonl`.

```sh
uv run scripts/gen_synthetic_records_jp.py --context -n 2400 --seed 17
```

The 64 documents in `context` were written separately for validation. Both the training pairs and validation examples are independent of Sumi's documents and annotations.

## Checkpoint selection

```sh
uv run --group parquet scripts/prepare_validation.py
```

This writes 270 documents to `generated/validation-v1.jsonl`. The script verifies both downloads and the output against pinned SHA-256 digests. It caches the originals in `raw/validation-v1/`. These documents are for selecting a checkpoint. Keep them out of training and final benchmark scores.

- [Nemotron-PII-Japan](https://huggingface.co/datasets/nvidia/Nemotron-PII-Japan/tree/a074898c902870f2830b521cfac8a1482515374f) by Ogushi et al., NVIDIA ([CC BY 4.0](https://creativecommons.org/licenses/by/4.0/)). Privacy Filter JP selected 246 synthetic business documents across 8 domains. We took six documents per eligible type, one from each sixth of the source file. We required a mapped span, limited length to 800 characters and filtered similar forms within each type using character 5-grams. 41 of 43 types qualified.
- [lawqa_jp](https://github.com/digital-go-jp/lawqa_jp/tree/fce599797ce9b582045a32a5710d9197e7200959) by the Digital Agency of Japan ([Public Data License 1.0](https://www.digital.go.jp/resources/open_data/public_data_license_v1.0)). Privacy Filter JP extracted eight paragraphs from each of three statutes and marked the 24 excerpts as containing no personal information. We used only the statute text in the context field.

[The converter](scripts/prepare_validation.py) keeps the source and license on each row. It joins adjacent name components, combines address components and maps the annotations to the eight project labels. Unmapped ranges in `ignore_spans` are excluded from validation loss. For example, dates of birth count as private dates, while general dates lack a reliable privacy distinction.

## External evaluation

The following command uses curl to fetch three splits from [NagaYu’s Sumi corpus](https://huggingface.co/datasets/NagaYu/sumi-ja-pii-corpus/tree/c7cc4536f00d78d00504c33ea14cc74931764014) (CC BY-SA 4.0). They cover business documents (`test`, 2,000), synthetic personal information inserted into existing prose (`ood`, 520) and documents with no annotated personal information (`negatives`, 2,000).

```sh
uv run --group parquet scripts/convert_sumi.py
```

The converter writes JSONL to `generated/sumi/`. It preserves the text, span boundaries and source attribution and [maps ten labels to six](scripts/convert_sumi.py). Postal codes and addresses are separate address spans. Account, card, membership and My Number identifiers share one label. Only dates of birth are labeled as dates. These files stay out of the training split.

## Sources and license

The code and bundled synthetic data are available under the [MIT License](LICENSE).

- The address generator uses locality names from [Japan Post postal data](https://www.post.japanpost.jp/zipcode/download.html).
- The named entity converter uses Stockmark’s [ner-wikipedia-dataset](https://github.com/stockmarkteam/ner-wikipedia-dataset) (CC BY-SA 3.0).

External data and derived files are subject to their respective source terms.
