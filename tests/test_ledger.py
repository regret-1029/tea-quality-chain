"""Tests for the append-only ledger: hash chain and tamper detection."""

import json
import os
import tempfile
import unittest

from tea_chain.ledger import append_record, read_records, verify


class TestLedger(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.path = os.path.join(self.tmp.name, "ledger.jsonl")

    def tearDown(self):
        self.tmp.cleanup()

    def _write_three(self):
        append_record(self.path, "B-1", "cultivation", 90, "A", ["ok"])
        append_record(self.path, "B-1", "harvest", 82, "B", ["fine"])
        append_record(self.path, "B-1", "processing", 76, "B", ["fine"])

    def test_append_and_verify_clean(self):
        self._write_three()
        ok, problems = verify(self.path)
        self.assertTrue(ok)
        self.assertEqual(problems, [])
        self.assertEqual(len(read_records(self.path)), 3)

    def test_hash_chain_links(self):
        self._write_three()
        records = read_records(self.path)
        self.assertEqual(records[0]["prev_hash"], "0" * 64)
        self.assertEqual(records[1]["prev_hash"], records[0]["hash"])
        self.assertEqual(records[2]["prev_hash"], records[1]["hash"])
        self.assertEqual([r["seq"] for r in records], [1, 2, 3])

    def test_tampered_score_detected(self):
        self._write_three()
        with open(self.path, encoding="utf-8") as fh:
            lines = fh.read().splitlines()
        record = json.loads(lines[1])
        record["score"] = 100.0  # attacker upgrades a grade
        lines[1] = json.dumps(record, sort_keys=True, separators=(",", ":"))
        with open(self.path, "w", encoding="utf-8") as fh:
            fh.write("\n".join(lines) + "\n")
        ok, problems = verify(self.path)
        self.assertFalse(ok)
        self.assertTrue(any("line 2" in p and "hash mismatch" in p for p in problems))

    def test_tampered_first_record_breaks_chain(self):
        self._write_three()
        with open(self.path, encoding="utf-8") as fh:
            lines = fh.read().splitlines()
        record = json.loads(lines[0])
        record["score"] = 1.0  # attacker downgrades the first record
        lines[0] = json.dumps(record, sort_keys=True, separators=(",", ":"))
        with open(self.path, "w", encoding="utf-8") as fh:
            fh.write("\n".join(lines) + "\n")
        ok, problems = verify(self.path)
        self.assertFalse(ok)
        # Tampering a payload breaks that record's own hash. The next
        # record's prev_hash still matches the stored (now invalid) hash
        # string, so exactly one problem is reported — for line 1.
        self.assertEqual(len(problems), 1)
        self.assertIn("line 1", problems[0])
        self.assertIn("hash mismatch", problems[0])

    def test_deleted_record_detected(self):
        self._write_three()
        with open(self.path, encoding="utf-8") as fh:
            lines = fh.read().splitlines()
        with open(self.path, "w", encoding="utf-8") as fh:
            fh.write("\n".join([lines[0], lines[2]]) + "\n")
        ok, problems = verify(self.path)
        self.assertFalse(ok)

    def test_missing_file_fails(self):
        ok, problems = verify(os.path.join(self.tmp.name, "nope.jsonl"))
        self.assertFalse(ok)
        self.assertTrue(any("not found" in p for p in problems))

    def test_empty_file_fails(self):
        open(self.path, "w").close()
        ok, problems = verify(self.path)
        self.assertFalse(ok)


if __name__ == "__main__":
    unittest.main()
