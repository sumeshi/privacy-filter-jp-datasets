import collections
import json
import random
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import Mock

SCRIPTS = Path(__file__).resolve().parents[1] / "scripts"
sys.path.insert(0, str(SCRIPTS))
import validate_jsonl as validator
import convert_sumi as sumi
import gen_synthetic_boundary_jp as boundaries
import gen_synthetic_date_id_jp as dates
import gen_synthetic_docs_jp as docs
import gen_synthetic_log_pii_jp as logs
import gen_synthetic_negative_jp as negatives
import gen_synthetic_person_jp as people
import gen_synthetic_records_jp as records
import gen_synthetic_structured_pii_jp as structured
import pii_values as pv


class GeneratorTests(unittest.TestCase):
    def test_title_does_not_truncate_names(self):
        for name in ("林 拓也", "長谷川道子", "佐々木 真由美"):
            rng = Mock()
            rng.random.return_value = 0
            rng.choice.side_effect = [name, "{name}部長様"]
            row = boundaries.person_example(rng)
            self.assertEqual(row["text"], name + "部長様")
            self.assertEqual(row["spans"], [{"start": 0, "end": len(name), "label": "private_person"}])

    def test_wareki_uses_the_sampled_calendar_date(self):
        for year, month, day, expected in [
            (1989, 1, 7, "昭和64年1月7日"), (1989, 1, 8, "平成元年1月8日"),
            (2019, 4, 30, "平成31年4月30日"), (2019, 5, 1, "令和元年5月1日"),
        ]:
            self.assertEqual(pv.format_wareki(year, month, day), expected)
        for generate, style, expected in [
            (dates.random_date, "wareki", "平成31年2月23日"),
            (pv.random_date_jp, "wareki", "平成31年2月23日"),
            (pv.random_date_jp, "wareki_short", "平31.2.23"),
        ]:
            rng = Mock()
            rng.randint.side_effect = [2019, 2, 23]
            rng.choice.return_value = style
            rng.choices.return_value = [style]
            self.assertEqual(generate(rng, "recent"), expected)

    def test_sumi_keeps_offsets_and_source(self):
        row = {"doc_id": "example", "text": "📮12 東", "source_ref": "fixture",
               "spans": json.dumps([dict(start=1, end=3, label="POSTAL_CODE", text="12"),
                                    dict(start=4, end=5, label="ADDRESS", text="東")])}
        self.assertEqual(sumi.convert(row), {**row, "spans": [
            {"start": 1, "end": 3, "label": "private_address"},
            {"start": 4, "end": 5, "label": "private_address"}]})
        self.assertEqual(sumi.convert(dict(row, spans="[]"))["spans"], [])
        with self.assertRaisesRegex(ValueError, "offset"):
            sumi.convert(dict(row, text="12 東"))
        with self.assertRaises(KeyError):
            sumi.convert(dict(row, spans=row["spans"].replace("ADDRESS", "OTHER")))
        self.assertLessEqual(set(sumi.LABELS.values()), validator.load_labels(validator.DEFAULT_LABELS))

    def test_published_splits(self):
        root = SCRIPTS.parent
        manifest = json.loads((root / "manifest.json").read_text(encoding="utf-8"))
        self.assertEqual(root / manifest["labels"], validator.DEFAULT_LABELS)
        splits = manifest["splits"]
        train = {root / name for name in splits["train"]}
        self.assertEqual(train, set((root / "train").glob("*.jsonl")))
        self.assertEqual(sum(len(path.read_bytes().splitlines()) for path in train), 9818)
        for key, size in (("development", 52), ("formats", 64), ("holdout", 54)):
            path = root / splits[key]
            self.assertEqual(path.parent, root / "benchmark" / manifest["benchmark_version"])
            self.assertEqual(len(path.read_bytes().splitlines()), size)
        context = [json.loads(line) for line in (root / splits["context"]).read_text(encoding="utf-8").splitlines()]
        self.assertEqual(len(context), 64)
        self.assertEqual(sum(not r["spans"] for r in context), 32)
        self.assertEqual(sum(len(r["spans"]) for r in context), 42)
        subprocess.run([sys.executable, SCRIPTS / "validate_jsonl.py", "--quiet"],
                       cwd=SCRIPTS, check=True, stdout=subprocess.DEVNULL)

    def test_committed_benchmarks(self):
        with tempfile.TemporaryDirectory() as out:
            subprocess.run([sys.executable, SCRIPTS / "make_benchmark.py", "--outdir", out],
                           check=True, stdout=subprocess.DEVNULL)
            for split in ("development.jsonl", "holdout.jsonl"):
                expected = SCRIPTS.parent / "benchmark" / "v1" / split
                self.assertTrue(expected.read_text(encoding="utf-8") ==
                                (Path(out) / split).read_text(encoding="utf-8"), split)

    def test_standalone_labels(self):
        self.assertEqual(validator.DEFAULT_LABELS, SCRIPTS.parent / "labels.json")
        self.assertEqual(validator.load_labels(validator.DEFAULT_LABELS), {
            "private_person", "private_address", "private_phone", "private_email",
            "private_date", "account_number", "private_url", "secret",
        })

    def test_contact_records(self):
        rows = records.generate(2500, 16)
        self.assertEqual(rows, records.generate(2500, 16))
        self.assertEqual(len({r["text"] for r in rows}), 2500)
        self.assertEqual(sum(not r["spans"] for r in rows), 500)
        for row in rows:
            names = []
            for span in row["spans"]:
                value = row["text"][span["start"]:span["end"]]
                self.assertTrue(value and value == value.strip())
                if span["label"] == "private_person":
                    names.append(value)
                if span["label"] == "secret":
                    self.assertRegex(value, r"^demo_[0-9a-f]{16}(?:==|/\+7|-test)?$")

    def test_independent_context_pairs(self):
        rows = records.context_pairs(2400, 17)
        self.assertEqual(rows, records.context_pairs(2400, 17))
        self.assertEqual(len({r["text"] for r in rows}), 2400)
        public = {r["text"] for r in rows if not r["spans"]}
        self.assertEqual(len(public), 1200)
        labels = collections.Counter()
        for row in rows:
            if row["spans"]:
                span, = row["spans"]
                labels[span["label"]] += 1
                value = row["text"][span["start"]:span["end"]]
                self.assertTrue(value and any(value in text for text in public))
        self.assertEqual(labels, {"private_date": 600, "private_person": 300, "account_number": 300})
        with self.assertRaises(ValueError):
            records.context_pairs(3, 17)
            if len(names) > 1:
                self.assertIn(names[-1], names[:-1])

    def test_bearer_includes_scheme(self):
        rows = structured.generate(1200, 2)
        matches = 0
        for row in rows:
            # "Bearer tokenは" can be a field description before any value.
            start = row["text"].rfind("Bearer ")
            if start < 0 or row["text"].startswith("Bearer tokenは", start):
                continue
            matches += 1
            self.assertEqual(row["spans"][0]["start"], start)
        self.assertGreater(matches, 0)
        tracked = SCRIPTS.parent / "train/structured_fields.jsonl"
        self.assertEqual(rows, [json.loads(line) for line in tracked.read_text(encoding="utf-8").splitlines()])

    def test_repeated_names_rosters_and_accounts(self):
        def values(row, label):
            return [row["text"][s["start"]:s["end"]] for s in row["spans"] if s["label"] == label]

        rng = random.Random(61)
        surnames = {name for name, _, _ in docs.pv.SURNAMES}
        repeated = rosters = services = 0
        for _ in range(100):
            names = values(docs._doc_support_log(rng, [], False), "private_person")
            self.assertEqual(len(set(names)), 1)
            repeated += len(names) == 3 and names[0] in surnames
            names = values(docs._doc_minutes(rng, [], False), "private_person")
            self.assertTrue(3 <= len(names) <= 5)
            self.assertTrue(all(name.isalpha() for name in names))
            rosters += all(name in surnames for name in names)
            acct, = values(docs._doc_incident_report(rng, [], False), "account_number")
            services += acct.startswith(("svc", "sa", "bot", "robot"))
        self.assertGreater(min(repeated, rosters, services), 0)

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
