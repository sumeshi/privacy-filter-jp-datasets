import json
from pathlib import Path
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import prepare_validation as validation
from validate_jsonl import validate_row


def document(text, *fields, kind="申込書"):
    return {
        "text": text, "uid": "fixture", "document_type": kind, "domain": "金融",
        "spans": [dict(start=a, end=b, text=text[a:b], label=label) for a, b, label in fields],
    }


class ValidationTests(unittest.TestCase):
    def test_name_date_and_overlapping_address_components(self):
        row = validation.convert(document(
            "田中　花子\n東京都港区芝1\n4月1日",
            (0, 2, "last_name"), (3, 5, "first_name"),
            (6, 9, "prefecture"), (9, 11, "city"), (6, 13, "street_address"),
            (14, 18, "date"),
        ))
        self.assertEqual(row["spans"], [dict(start=0, end=5, label="private_person"),
                                       dict(start=6, end=13, label="private_address")])
        self.assertEqual(row["ignore_spans"], [dict(start=14, end=18, labels=["date"])])
        self.assertIn("synthetic", row["source"])
        self.assertIn(validation.NV_REV, row["source_ref"])
        errors = []
        validate_row(row, set(validation.LABELS.values()), errors, 1)
        self.assertEqual(errors, [])
        row["ignore_spans"][0]["start"] = 12
        validate_row(row, set(validation.LABELS.values()), errors, 1)
        self.assertIn("overlaps", errors[0])

    def test_keep_separate_people_and_exclude_unmapped_only_rows(self):
        row = validation.convert(document("甲 乙\n丙", (0, 1, "last_name"), (2, 3, "last_name"),
                                          (4, 5, "first_name")))
        self.assertEqual(len(row["spans"]), 3)
        for label in ("city", "time", "unknown"):
            self.assertIsNone(validation.convert(document("例", (0, 1, label))))
        dob = validation.convert(document("4月1日", (0, 4, "date_of_birth")))
        self.assertEqual(dob["spans"][0]["label"], "private_date")

    def test_reject_conflicting_spans_and_offset_errors(self):
        self.assertIsNone(validation.convert(document("甲乙", (0, 2, "last_name"), (0, 1, "email"))))
        raw = document("甲乙", (0, 2, "last_name"))
        raw["spans"][0]["text"] = "甲"
        with self.assertRaisesRegex(ValueError, "disagree"):
            validation.convert(raw)

    def test_selection_by_type_and_source_block_skips_repeated_forms(self):
        docs = [
            document("申請者 甲 ５", (4, 5, "last_name")),
            document("担当は乙", (3, 4, "last_name")),
            document("顧客 丙", (3, 4, "last_name"), kind="照会"),
            document("申請者 乙 7", (4, 5, "last_name")),
            document("窓口 丁", (3, 4, "last_name")),
            document("訪問は戊", (3, 4, "last_name"), kind="照会"),
        ]
        self.assertEqual([r["text"] for r in validation.select(docs, len(docs), 2)],
                         ["申請者 甲 ５", "顧客 丙", "窓口 丁", "訪問は戊"])

    def test_law_selection_uses_only_reviewed_context_lines(self):
        samples = [{"コンテキスト": "## 法律\n" + "\n".join(map(str, range(1, 10))),
                    "設問": "question"}] * 140
        rows = list(validation.law_rows(samples))
        self.assertEqual(len(rows), 24)
        self.assertEqual(len({r["doc_id"] for r in rows}), 24)
        self.assertTrue(all(r["text"].isdigit() and not r["spans"] for r in rows))
        self.assertIn(validation.LAW_REV, rows[0]["source_ref"])

    def test_reject_modified_cache(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "selection.json"
            path.write_text(json.dumps({"samples": []}), encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "SHA-256"):
                validation.fetch(path)
