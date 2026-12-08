"""Core data models: grades, stage results and batches.

Nothing here depends on any image library — models are plain data.
"""

from __future__ import annotations

import json
from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from enum import Enum
from typing import Any


class Grade(str, Enum):
    """Overall quality grade for a stage (or a whole batch).

    Boundaries are shared by every stage so grades are comparable
    across the chain:

    - ``A``       score >= 85  — excellent, pass
    - ``B``       score >= 70  — good, pass
    - ``C``       score >= 55  — acceptable, pass with notes
    - ``REJECT``  score <  55  — fail, do not proceed to the next stage
    """

    A = "A"
    B = "B"
    C = "C"
    REJECT = "Reject"

    @classmethod
    def from_score(cls, score: float) -> "Grade":
        """Map a 0–100 score to a grade. Boundaries are inclusive at the top."""
        if score >= 85:
            return cls.A
        if score >= 70:
            return cls.B
        if score >= 55:
            return cls.C
        return cls.REJECT

    @property
    def passed(self) -> bool:
        """Whether this grade lets the batch continue down the chain."""
        return self is not Grade.REJECT


@dataclass
class StageResult:
    """The outcome of inspecting one stage of one batch."""

    stage: str
    score: float
    grade: Grade
    findings: list[str] = field(default_factory=list)
    features: dict[str, float] = field(default_factory=dict)
    image_path: str = ""
    inspected_at: str = ""

    def __post_init__(self) -> None:
        if not self.inspected_at:
            self.inspected_at = datetime.now(timezone.utc).isoformat(timespec="seconds")
        # Clamp and round so reports are deterministic and comparable.
        self.score = round(max(0.0, min(100.0, float(self.score))), 2)
        self.grade = Grade.from_score(self.score)
        self.features = {k: round(float(v), 4) for k, v in self.features.items()}

    def to_dict(self) -> dict[str, Any]:
        data = asdict(self)
        data["grade"] = self.grade.value
        return data

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "StageResult":
        data = dict(data)
        data["grade"] = Grade(data["grade"])
        return cls(**data)


@dataclass
class Batch:
    """One tea batch travelling through the chain.

    A batch is identified by a human-readable id (e.g. ``YN-2026-1207-01``)
    plus optional origin metadata. Stage results accumulate as the batch
    is inspected; the overall grade is the worst stage grade, because a
    chain is only as strong as its weakest link.
    """

    batch_id: str
    origin: str = ""
    cultivar: str = ""
    harvest_date: str = ""
    results: list[StageResult] = field(default_factory=list)
    created_at: str = ""

    def __post_init__(self) -> None:
        if not self.created_at:
            self.created_at = datetime.now(timezone.utc).isoformat(timespec="seconds")

    def add_result(self, result: StageResult) -> None:
        self.results.append(result)

    @property
    def overall_score(self) -> float:
        """Mean of stage scores (0 when nothing inspected yet)."""
        if not self.results:
            return 0.0
        return round(sum(r.score for r in self.results) / len(self.results), 2)

    @property
    def overall_grade(self) -> Grade:
        """Worst stage grade — a Reject anywhere rejects the batch."""
        if not self.results:
            return Grade.REJECT
        order = [Grade.A, Grade.B, Grade.C, Grade.REJECT]
        return max((r.grade for r in self.results), key=order.index)

    @property
    def passed(self) -> bool:
        return self.overall_grade.passed

    def to_dict(self) -> dict[str, Any]:
        return {
            "batch_id": self.batch_id,
            "origin": self.origin,
            "cultivar": self.cultivar,
            "harvest_date": self.harvest_date,
            "created_at": self.created_at,
            "overall_score": self.overall_score,
            "overall_grade": self.overall_grade.value,
            "passed": self.passed,
            "stages": [r.to_dict() for r in self.results],
        }

    def to_json(self) -> str:
        """Deterministic JSON: sorted keys, fixed separators, no timestamps
        beyond the ones stored on the record itself."""
        return json.dumps(self.to_dict(), sort_keys=True, indent=2, ensure_ascii=False)
