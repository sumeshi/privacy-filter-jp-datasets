"""Verify the source data used for Japanese checkpoint selection."""
from collections import Counter
import hashlib
import json
import os
from pathlib import Path
import subprocess
import tempfile

NV = "https://huggingface.co/datasets/nvidia/Nemotron-PII-Japan"
NV_REV = "a074898c902870f2830b521cfac8a1482515374f"
LAW_REV = "fce599797ce9b582045a32a5710d9197e7200959"
SOURCES = {
    "data.parquet": (
        f"{NV}/resolve/{NV_REV}/data.parquet",
        "127c49c2f12ed73f5bc89303dc538989550cf916190b436ce95afc202f4427ec",
    ),
    "selection.json": (
        f"https://raw.githubusercontent.com/digital-go-jp/lawqa_jp/{LAW_REV}/data/selection.json",
        "157a196ed236e745c8c133ab2eff83af8c839f4dbf1d02f21da453fa71f19d03",
    ),
}


def fetch(path):
    url, digest = SOURCES[path.name]
    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=path.parent) as tmp:
        source = path
        if not path.exists():
            source = Path(tmp) / path.name
            subprocess.run(["curl", "-fsSL", "--proto", "=https", "--retry", "3",
                            "-o", source, url], check=True)
        with source.open("rb") as stream:
            if hashlib.file_digest(stream, "sha256").hexdigest() != digest:
                raise ValueError(f"SHA-256 mismatch for {path}")
        if source != path:
            source.replace(path)
    return path


def documents(path):
    import pyarrow.parquet as pq

    columns = ["uid", "domain", "document_type", "text", "spans"]
    for batch in pq.ParquetFile(path).iter_batches(batch_size=1024, columns=columns):
        for row in batch.to_pylist():
            if isinstance(row["spans"], str):
                row["spans"] = json.loads(row["spans"])
            yield row


def report(message):
    print(("::notice::" if os.getenv("GITHUB_ACTIONS") else "") + message, flush=True)


def main():
    root = Path("raw/validation-v1")
    law = json.loads(fetch(root / "selection.json").read_text(encoding="utf-8"))
    report(f"Digital Agency lawqa_jp: {len(law['samples'])} questions")
    labels, domains, types, short = Counter(), Counter(), Counter(), Counter()
    for row in documents(fetch(root / "data.parquet")):
        domains[row["domain"]] += 1
        types[row["document_type"]] += 1
        if len(row["text"]) <= 300:
            short[row["document_type"]] += 1
        for span in row["spans"]:
            if row["text"][span["start"]:span["end"]] != span["text"]:
                raise ValueError("Nemotron span and text disagree")
            labels[span["label"]] += 1
    report(f"Nemotron-PII-Japan: {domains.total()} documents, {labels.total()} annotations")
    report(f"Domains: {dict(domains)}")
    report(f"Types: {dict(types)}")
    report(f"At most 300 characters: {dict(short)}")
    report(f"Labels: {dict(labels)}")
    if (domains.total(), labels.total()) != (100000, 810703):
        raise ValueError("Unexpected size of Nemotron-PII-Japan")


if __name__ == "__main__":
    main()
