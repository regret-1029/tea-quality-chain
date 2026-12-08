"""End-to-end tests: CLI via subprocess and report determinism."""

import json
import os
import subprocess
import sys
import tempfile
import unittest

PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def run_cli(*args, cwd=None):
    env = dict(os.environ)
    env["PYTHONPATH"] = PROJECT_ROOT
    return subprocess.run(
        [sys.executable, "-m", "tea_chain", *args],
        capture_output=True, text=True, cwd=cwd or PROJECT_ROOT, env=env)


class TestCli(unittest.TestCase):
    def test_demo_runs(self):
        with tempfile.TemporaryDirectory() as tmp:
            result = run_cli("demo", "--out", os.path.join(tmp, "demo"), cwd=tmp)
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertIn("overall:", result.stdout)
            self.assertIn("ledger:", result.stdout)
            self.assertTrue(os.path.exists(os.path.join(tmp, "demo", "report.json")))
            self.assertTrue(os.path.exists(os.path.join(tmp, "demo", "report.md")))
            self.assertTrue(os.path.exists(os.path.join(tmp, "demo", "ledger.jsonl")))

    def test_demo_is_deterministic(self):
        with tempfile.TemporaryDirectory() as tmp:
            out1 = os.path.join(tmp, "run1")
            out2 = os.path.join(tmp, "run2")
            self.assertEqual(run_cli("demo", "--out", out1, cwd=tmp).returncode, 0)
            self.assertEqual(run_cli("demo", "--out", out2, cwd=tmp).returncode, 0)
            with open(os.path.join(out1, "report.json"), encoding="utf-8") as fh:
                report1 = json.load(fh)
            with open(os.path.join(out2, "report.json"), encoding="utf-8") as fh:
                report2 = json.load(fh)
            # Same scores/grades/findings; only timestamps and image paths differ.
            for r1, r2 in zip(report1["stages"], report2["stages"]):
                self.assertEqual(r1["score"], r2["score"])
                self.assertEqual(r1["grade"], r2["grade"])
                self.assertEqual(r1["findings"], r2["findings"])
                self.assertEqual(r1["features"], r2["features"])
            self.assertEqual(report1["overall_score"], report2["overall_score"])
            self.assertEqual(report1["overall_grade"], report2["overall_grade"])

    def test_inspect_on_demo_sample(self):
        with tempfile.TemporaryDirectory() as tmp:
            demo_dir = os.path.join(tmp, "demo")
            self.assertEqual(run_cli("demo", "--out", demo_dir, cwd=tmp).returncode, 0)
            image = os.path.join(demo_dir, "harvest.png")
            if not os.path.exists(image):  # Pillow missing -> PPM fallback
                image = os.path.join(demo_dir, "harvest.ppm")
            result = run_cli("inspect", "--image", image, "--stage", "harvest", cwd=tmp)
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertIn("stage: harvest", result.stdout)
            self.assertIn("grade", result.stdout)

    def test_inspect_missing_image_fails(self):
        result = run_cli("inspect", "--image", "nope.png", "--stage", "harvest")
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("error", result.stderr)

    def test_verify_ledger_ok_and_tampered(self):
        with tempfile.TemporaryDirectory() as tmp:
            demo_dir = os.path.join(tmp, "demo")
            self.assertEqual(run_cli("demo", "--out", demo_dir, cwd=tmp).returncode, 0)
            ledger = os.path.join(demo_dir, "ledger.jsonl")
            ok = run_cli("verify-ledger", ledger, cwd=tmp)
            self.assertEqual(ok.returncode, 0, ok.stdout)
            self.assertIn("OK", ok.stdout)
            # Tamper with one record's score.
            with open(ledger, encoding="utf-8") as fh:
                lines = fh.read().splitlines()
            record = json.loads(lines[0])
            record["score"] = 1.0
            lines[0] = json.dumps(record, sort_keys=True, separators=(",", ":"))
            with open(ledger, "w", encoding="utf-8") as fh:
                fh.write("\n".join(lines) + "\n")
            bad = run_cli("verify-ledger", ledger, cwd=tmp)
            self.assertNotEqual(bad.returncode, 0)
            self.assertIn("FAIL", bad.stdout)

    def test_batch_command(self):
        with tempfile.TemporaryDirectory() as tmp:
            demo_dir = os.path.join(tmp, "samples")
            self.assertEqual(run_cli("demo", "--out", demo_dir, cwd=tmp).returncode, 0)
            out_dir = os.path.join(tmp, "out")
            result = run_cli("batch", "--dir", demo_dir, "--out", out_dir,
                             "--batch-id", "B-TEST", "--origin", "云南",
                             "--cultivar", "大叶种", "--harvest-date", "2026-12-07",
                             cwd=tmp)
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertIn("overall:", result.stdout)
            report = json.load(open(os.path.join(out_dir, "report.json"),
                                    encoding="utf-8"))
            self.assertEqual(report["batch_id"], "B-TEST")
            self.assertEqual(len(report["stages"]), 5)


if __name__ == "__main__":
    unittest.main()
