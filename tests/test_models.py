"""Tests for models: grade boundaries, batch aggregation, determinism."""

import json
import unittest

from tea_chain.models import Batch, Grade, StageResult


def _result(stage: str, score: float) -> StageResult:
    return StageResult(stage=stage, score=score, grade=Grade.from_score(score))


class TestGradeBoundaries(unittest.TestCase):
    def test_boundaries(self):
        self.assertEqual(Grade.from_score(100), Grade.A)
        self.assertEqual(Grade.from_score(85), Grade.A)
        self.assertEqual(Grade.from_score(84.99), Grade.B)
        self.assertEqual(Grade.from_score(70), Grade.B)
        self.assertEqual(Grade.from_score(69.99), Grade.C)
        self.assertEqual(Grade.from_score(55), Grade.C)
        self.assertEqual(Grade.from_score(54.99), Grade.REJECT)
        self.assertEqual(Grade.from_score(0), Grade.REJECT)

    def test_passed(self):
        self.assertTrue(Grade.A.passed)
        self.assertTrue(Grade.B.passed)
        self.assertTrue(Grade.C.passed)
        self.assertFalse(Grade.REJECT.passed)

    def test_stage_result_clamps_score(self):
        r = StageResult(stage="harvest", score=150, grade=Grade.A)
        self.assertEqual(r.score, 100.0)
        r = StageResult(stage="harvest", score=-5, grade=Grade.A)
        self.assertEqual(r.score, 0.0)
        self.assertEqual(r.grade, Grade.REJECT)


class TestBatch(unittest.TestCase):
    def test_overall_grade_is_worst_stage(self):
        batch = Batch(batch_id="T-1")
        batch.add_result(_result("cultivation", 95))
        batch.add_result(_result("harvest", 60))
        self.assertEqual(batch.overall_grade, Grade.C)
        self.assertFalse(batch.passed is False)  # C still passes
        batch.add_result(_result("processing", 40))
        self.assertEqual(batch.overall_grade, Grade.REJECT)
        self.assertFalse(batch.passed)

    def test_overall_score_is_mean(self):
        batch = Batch(batch_id="T-2")
        batch.add_result(_result("cultivation", 80))
        batch.add_result(_result("harvest", 90))
        self.assertEqual(batch.overall_score, 85.0)

    def test_empty_batch_is_reject(self):
        batch = Batch(batch_id="T-3")
        self.assertEqual(batch.overall_grade, Grade.REJECT)
        self.assertEqual(batch.overall_score, 0.0)

    def test_json_round_trip(self):
        batch = Batch(batch_id="T-4", origin="云南", cultivar="大叶种",
                      harvest_date="2026-12-07")
        batch.add_result(_result("harvest", 82.5))
        data = json.loads(batch.to_json())
        self.assertEqual(data["batch_id"], "T-4")
        self.assertEqual(data["overall_grade"], "B")
        self.assertEqual(data["stages"][0]["score"], 82.5)

    def test_to_json_is_deterministic(self):
        batch = Batch(batch_id="T-5", created_at="2026-12-07T00:00:00+00:00")
        batch.add_result(StageResult(stage="harvest", score=82.5,
                                     grade=Grade.B,
                                     inspected_at="2026-12-07T00:00:00+00:00"))
        first = batch.to_json()
        second = Batch(batch_id="T-5", created_at="2026-12-07T00:00:00+00:00")
        second.add_result(StageResult(stage="harvest", score=82.5,
                                      grade=Grade.B,
                                      inspected_at="2026-12-07T00:00:00+00:00"))
        self.assertEqual(first, second.to_json())


if __name__ == "__main__":
    unittest.main()
