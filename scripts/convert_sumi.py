"""Convert NagaYu's Sumi evaluation splits (CC BY-SA 4.0) for local benchmarking."""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import tempfile

from validate_jsonl import validate_row

SOURCE = "https://huggingface.co/datasets/NagaYu/sumi-ja-pii-corpus"
REVISION = "c7cc4536f00d78d00504c33ea14cc74931764014"
# Upstream SHA-256, documents and annotated spans. Keep every row and boundary.
SPLITS = {
    "test": ("a76608f89bbe437a5d419297414b6fbcd7da51827017a50d1a2ce78b88f977fa", 2000, 17899),
    "ood": ("9a0cf031e4d48f2207482077cc6b4fa2429875d1482c3370039bd62bd1222388", 520, 1964),
    "negatives": ("490803eb2e89544a6d720d6be82865b0cc1a6380a29755768a366ca78a562e9e", 2000, 0),
}
LABELS = {
    "NAME": "private_person",
    "ADDRESS": "private_address",
    "POSTAL_CODE": "private_address",
    "PHONE": "private_phone",
    "EMAIL": "private_email",
    "DOB": "private_date",
    "BANK_ACCOUNT": "account_number",
    "CREDIT_CARD": "account_number",
    "MEMBER_ID": "account_number",
    "MYNUMBER": "account_number",
}


def convert(row):
    spans = []
    for s in json.loads(row["spans"]):
        a, b = s["start"], s["end"]
        if row["text"][a:b] != s["text"]:
            raise ValueError("Sumi offset and surface form disagree")
        spans.append({"start": a, "end": b, "label": LABELS[s["label"]]})
    return {**row, "spans": spans}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--outdir", type=Path, default=Path("generated/sumi"))
    args = parser.parse_args()
    import pyarrow.parquet as pq

    args.outdir.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=args.outdir) as tmp:
        for split, (digest, documents, expected_spans) in SPLITS.items():
            parquet = Path(tmp) / f"{split}.parquet"
            url = f"{SOURCE}/resolve/{REVISION}/data/{split}-00000-of-00001.parquet"
            subprocess.run(["curl", "-fsSL", "--proto", "=https", "--retry", "3",
                            "-o", parquet, url], check=True)
            if hashlib.sha256(parquet.read_bytes()).hexdigest() != digest:
                raise ValueError(f"SHA-256 mismatch for Sumi {split}")

            records = pq.read_table(parquet, columns=["doc_id", "text", "spans", "source_ref", "source_license"])
            count = 0
            errors = []
            path = Path(tmp) / f"{split}.jsonl"
            with path.open("w", encoding="utf-8", newline="\n") as out:
                for i, record in enumerate(records.to_pylist(), 1):
                    row = convert(record)
                    count += validate_row(row, set(LABELS.values()), errors, i)
                    if errors:
                        raise ValueError(errors[0])
                    out.write(json.dumps(row, ensure_ascii=False) + "\n")
            if (len(records), count) != (documents, expected_spans):
                raise ValueError(f"Unexpected counts for Sumi {split}: {len(records)} rows, {count} spans")
            print(f"Sumi {split}: {documents} documents, {count} spans")
        for path in Path(tmp).glob("*.jsonl"):
            path.replace(args.outdir / path.name)


if __name__ == "__main__":
    main()
