import collections
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

SCRIPTS = Path(__file__).resolve().parents[1] / "scripts"
sys.path.insert(0, str(SCRIPTS))
import gen_synthetic_docs_jp as docs
import gen_synthetic_log_pii_jp as logs
import gen_synthetic_negative_jp as negatives
import gen_synthetic_person_jp as people
import gen_synthetic_structured_pii_jp as structured


class GeneratorTests(unittest.TestCase):
    def test_unique_and_balanced(self):
        data = structured.generate(1200, 2)
        self.assertEqual(collections.Counter(r["spans"][0]["label"] for r in data),
                         {label: 1200 for label in structured.LABELS})
        for rows, n in [(data, 4800), (people.generate(4000, 12)[0], 4000),
                        (negatives.generate(2000, 13), 2000), (logs.generate(1500, 15), 1500)]:
            self.assertEqual(len(rows), n)
            self.assertEqual(len({r["text"] for r in rows}), n)

    def test_address_source(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "a.jsonl"
            with self.assertRaises(FileNotFoundError):
                docs._load_address_pool(path)
            path.write_text('{"text":"test","spans":[]}\n', encoding="utf-8")
            with self.assertRaises(ValueError):
                docs._load_address_pool(path)
            row = {"text": "宛先：架空町", "spans": [{"start": 3, "end": 6, "label": "private_address"}]}
            path.write_text((json.dumps(row) + "\n") * 2, encoding="utf-8")
            self.assertEqual(docs._load_address_pool(path), ["架空町"])

    def test_strict_duplicate_across_files(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "a.jsonl"
            labels = Path(tmp) / "labels.json"
            labels.write_text('{"labels":[]}', encoding="utf-8")
            path.write_text('{"text":"test","spans":[]}\n', encoding="utf-8")
            args = [sys.executable, SCRIPTS / "validate_jsonl.py", "--labels", labels, path, path]
            self.assertEqual(subprocess.run(args, capture_output=True).returncode, 0)
            result = subprocess.run(args + ["--strict-duplicates"], capture_output=True)
            self.assertEqual(result.returncode, 1)
            self.assertIn(b"duplicate text", result.stdout)
