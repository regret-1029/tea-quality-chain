"""Tests for the five stages: grading boundaries and findings."""

import unittest

from tea_chain.models import Grade
from tea_chain.stages import STAGE_NAMES, inspect_all, inspect_stage

GOOD_GREEN = {"greenness": 0.9, "uniformity": 0.95, "dark_spot_ratio": 0.0,
              "yellow_ratio": 0.0, "brown_ratio": 0.0,
              "leaf_coverage": 0.95, "mean_luminance": 0.5}
FULL_CONTEXT = {"batch_id": "T-1", "origin": "云南", "cultivar": "大叶种",
                "harvest_date": "2026-12-07", "ledger_ok": True}


class TestStageBoundaries(unittest.TestCase):
    def test_perfect_inputs_score_high(self):
        # Processing expects dried leaf: greenness near 0.30, not fresh-leaf green.
        good = {"cultivation": GOOD_GREEN, "harvest": GOOD_GREEN,
                "processing": dict(GOOD_GREEN, greenness=0.30)}
        for stage, feats in good.items():
            result = inspect_stage(stage, feats)
            self.assertGreaterEqual(result.score, 85, stage)
            self.assertEqual(result.grade, Grade.A, stage)

    def test_bad_inputs_reject(self):
        bad = {"greenness": 0.05, "uniformity": 0.2, "dark_spot_ratio": 0.5,
               "yellow_ratio": 0.6, "brown_ratio": 0.4,
               "leaf_coverage": 0.1, "mean_luminance": 0.1}
        for stage in ("cultivation", "harvest", "processing", "packaging"):
            result = inspect_stage(stage, bad)
            self.assertEqual(result.grade, Grade.REJECT, stage)

    def test_cultivation_flags_disease(self):
        feats = dict(GOOD_GREEN, dark_spot_ratio=0.12)
        result = inspect_stage("cultivation", feats)
        self.assertTrue(any("disease" in f for f in result.findings))
        self.assertLess(result.score, 100)

    def test_harvest_flags_yellow_leaves(self):
        feats = dict(GOOD_GREEN, yellow_ratio=0.25)
        result = inspect_stage("harvest", feats)
        self.assertTrue(any("yellow" in f for f in result.findings))

    def test_processing_flags_burn(self):
        feats = dict(GOOD_GREEN, brown_ratio=0.12, greenness=0.30)
        result = inspect_stage("processing", feats)
        self.assertTrue(any("burnt" in f or "roast" in f for f in result.findings))

    def test_processing_flags_mould(self):
        feats = dict(GOOD_GREEN, dark_spot_ratio=0.10, greenness=0.30)
        result = inspect_stage("processing", feats)
        self.assertTrue(any("mould" in f for f in result.findings))

    def test_packaging_flags_dark_photo(self):
        feats = dict(GOOD_GREEN, mean_luminance=0.10)
        result = inspect_stage("packaging", feats)
        self.assertTrue(any("too dark" in f for f in result.findings))

    def test_packaging_flags_overexposure(self):
        feats = dict(GOOD_GREEN, mean_luminance=0.95)
        result = inspect_stage("packaging", feats)
        self.assertTrue(any("overexposed" in f for f in result.findings))

    def test_unknown_stage_raises(self):
        with self.assertRaises(ValueError):
            inspect_stage("brewing", GOOD_GREEN)


class TestTraceability(unittest.TestCase):
    def test_complete_record_and_good_ledger_scores_100(self):
        result = inspect_stage("traceability", {}, FULL_CONTEXT)
        self.assertEqual(result.score, 100.0)
        self.assertEqual(result.grade, Grade.A)

    def test_missing_fields_lower_score(self):
        result = inspect_stage("traceability", {}, {"batch_id": "T-1"})
        self.assertLess(result.score, 100)
        self.assertTrue(any("missing batch field" in f for f in result.findings))

    def test_failed_ledger_rejects(self):
        context = dict(FULL_CONTEXT, ledger_ok=False)
        result = inspect_stage("traceability", {}, context)
        self.assertEqual(result.grade, Grade.REJECT)
        self.assertTrue(any("FAILED" in f for f in result.findings))

    def test_no_ledger_is_partial(self):
        result = inspect_stage("traceability", {}, dict(FULL_CONTEXT, ledger_ok=None))
        self.assertEqual(result.score, 80.0)  # 60 completeness + 40 * 0.5


class TestInspectAll(unittest.TestCase):
    def test_five_stages_in_order(self):
        results = inspect_all(
            {s: GOOD_GREEN for s in STAGE_NAMES if s != "traceability"},
            context=FULL_CONTEXT)
        self.assertEqual([r.stage for r in results], STAGE_NAMES)

    def test_missing_image_stage_is_skipped(self):
        results = inspect_all({"harvest": GOOD_GREEN}, context=FULL_CONTEXT)
        self.assertEqual([r.stage for r in results], ["harvest", "traceability"])


if __name__ == "__main__":
    unittest.main()
