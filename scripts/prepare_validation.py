"""Build validation-v1 for checkpoint selection. Do not add these rows to training."""
import argparse
from collections import Counter
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import tempfile
import unicodedata

from validate_jsonl import DEFAULT_LABELS, load_labels, validate_row

ROOT = Path(__file__).resolve().parents[1]
NV = "https://huggingface.co/datasets/nvidia/Nemotron-PII-Japan"
NV_REV = "a074898c902870f2830b521cfac8a1482515374f"
LAW_REV = "fce599797ce9b582045a32a5710d9197e7200959"
VALIDATION_SHA256 = "5d3825538d871c33f54fbf2583a2f4954d8c1217837915da4d009b186a42a7a2"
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


# Zero-based sample and line indices in the pinned selection.json. These 24
# paragraphs were checked for PII here. The agency supplies no PII annotations.
LAW_LINES = (
    (0, 3), (3, 3), (4, 3), (7, 9), (9, 3), (11, 3), (12, 3), (14, 3),
    (29, 3), (30, 2), (32, 3), (34, 3), (36, 2), (37, 7), (38, 3), (76, 3),
    (44, 3), (47, 3), (49, 3), (50, 3), (51, 5), (52, 3), (134, 3), (137, 5),
)


def law_rows(samples):
    for index, line in LAW_LINES:
        lines = samples[index]["コンテキスト"].splitlines()
        yield {
            "text": lines[line], "spans": [], "doc_id": f"lawqa_jp:{index}:{line}",
            "source": "Digital Agency, Japan. lawqa_jp",
            "source_ref": f"https://github.com/digital-go-jp/lawqa_jp/blob/{LAW_REV}/data/selection.json",
            "source_license": "https://www.digital.go.jp/resources/open_data/public_data_license_v1.0",
            "changes": "Privacy Filter JP extracted this paragraph and marked it as containing no PII.",
            "document_type": lines[0].removeprefix("## "),
        }


NAMES = {"first_name", "last_name"}
ADDRESSES = {"street_address", "postcode", "city", "prefecture"}
LABELS = {
    **dict.fromkeys(NAMES, "private_person"),
    **dict.fromkeys(ADDRESSES, "private_address"),
    **dict.fromkeys(["phone_number", "previous_phone_number", "fax_number"], "private_phone"),
    **dict.fromkeys(["account_number", "customer_id", "employee_id", "credit_debit_card",
                     "medical_record_number", "health_insurance_card_symbol_number", "my_number"],
                    "account_number"),
    **dict.fromkeys(["password", "api_key", "cvv", "pin", "http_cookie"], "secret"),
    "email": "private_email", "date_of_birth": "private_date", "url": "private_url",
}


def convert(row):
    """Merge components, preserving all other annotations as unscored ranges."""
    text = row["text"]
    groups = []
    for span in sorted(row["spans"], key=lambda s: (s["start"], s["end"])):
        start, end, key = span["start"], span["end"], span["label"]
        if not 0 <= start < end <= len(text) or text[start:end] != span["text"]:
            raise ValueError("Nemotron span and text disagree")
        if groups:
            prev = groups[-1]
            gap = text[prev["end"]:start]
            parts = prev["parts"] | {key}
            # Never join across fields, line breaks or two different people.
            name = parts == NAMES and len(prev["parts"]) == 1 and start >= prev["end"]
            address = parts <= ADDRESSES
            if (name or address) and not gap.strip(" \t　"):
                prev["end"] = max(prev["end"], end)
                prev["parts"] = parts
                continue
            if start < prev["end"]:
                return None  # Incompatible overlapping annotations.
        groups.append({"start": start, "end": end, "parts": {key}})

    spans, ignored = [], []
    for group in groups:
        parts = group.pop("parts")
        # All members of a merged group belong to the same target category.
        label = LABELS.get(min(parts))
        if label and not parts <= {"prefecture", "city"}:
            spans.append({**group, "label": label})
        else:
            ignored.append({**group, "labels": sorted(parts)})
    if not spans:
        return None
    return {
        "text": text, "spans": spans, "ignore_spans": ignored,
        "doc_id": row["uid"], "domain": row["domain"], "document_type": row["document_type"],
        "source": "Ogushi et al., NVIDIA. Nemotron-PII-Japan (2026, synthetic)",
        "source_ref": f"{NV}/tree/{NV_REV}",
        "source_license": "https://creativecommons.org/licenses/by/4.0/",
        "changes": "Privacy Filter JP selected documents, merged components and remapped annotations.",
    }


def shingles(row):
    """Compare prose after removing every variable field, including ignored ones."""
    text = row["text"]
    fields = row["spans"] + row["ignore_spans"]
    for span in sorted(fields, key=lambda s: -s["start"]):
        text = text[:span["start"]] + "@" + text[span["end"]:]
    text = "".join(unicodedata.normalize("NFKC", text).casefold().split())
    text = re.sub(r"\d+", "#", text)
    return {text[i:i + 5] for i in range(max(1, len(text) - 4))}


def select(records, size=100000, per_type=6):
    # Take one per document type from each sixth of the pinned file. Avoid
    # selecting a run of near-identical forms from the start of a category.
    chosen, seen, types = [], set(), {}
    for index, raw in enumerate(records):
        kind = raw["document_type"]
        block = (kind, index * per_type // size)
        if block in seen or len(raw["text"]) > 800:
            continue
        row = convert(raw)
        if row is None:
            continue
        grams = shingles(row)
        prior = types.setdefault(kind, [])
        # Jaccard similarity of 0.8 or higher counts as a near duplicate.
        if any(len(grams & other) >= 0.8 * len(grams | other) for other in prior):
            continue
        prior.append(grams)
        chosen.append(row)
        seen.add(block)
    return chosen


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, default=ROOT / "generated/validation-v1.jsonl")
    args = parser.parse_args()
    root = ROOT / "raw/validation-v1"
    law = json.loads(fetch(root / "selection.json").read_text(encoding="utf-8"))
    negatives = list(law_rows(law["samples"]))
    positives = select(documents(fetch(root / "data.parquet")))
    report(f"Nemotron-PII-Japan: {len(positives)} synthetic documents, "
           f"{len(set(r['document_type'] for r in positives))} types, "
           f"{len(set(r['domain'] for r in positives))} domains, "
           f"max length {max(len(r['text']) for r in positives)}")
    report(f"Digital Agency lawqa_jp: {len(negatives)} negative examples from "
           f"{len(set(r['document_type'] for r in negatives))} statutes")
    rows = positives + negatives
    allowed = load_labels(DEFAULT_LABELS)
    errors = []
    for i, row in enumerate(rows, 1):
        validate_row(row, allowed, errors, i)
    if errors:
        raise ValueError(errors[0])
    if len({r["doc_id"] for r in rows}) != len(rows) or len({r["text"] for r in rows}) != len(rows):
        raise ValueError("Duplicate source document or text")
    labels = Counter(s["label"] for r in rows for s in r["spans"])
    report(f"Targets: {dict(labels)}")
    report(f"Unscored ranges: {sum(len(r['ignore_spans']) for r in positives)}")
    if set(labels) != allowed:
        raise ValueError("Missing a target label")
    payload = "".join(json.dumps(r, ensure_ascii=False, sort_keys=True) + "\n" for r in rows).encode()
    if hashlib.sha256(payload).hexdigest() != VALIDATION_SHA256:
        raise ValueError("Unexpected validation-v1 content")
    report(f"validation-v1: {len(rows)} rows, SHA-256 {VALIDATION_SHA256}")
    args.out.parent.mkdir(exist_ok=True, parents=True)
    args.out.write_bytes(payload)


if __name__ == "__main__":
    main()
