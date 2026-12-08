"""Tea industry-chain quality inspection — camera-based, rule-based, explainable.

This package covers the full tea production chain in five stages:

1. cultivation  — 种植监测 (canopy health from field photos)
2. harvest     — 采摘分级 (fresh-leaf grade from picking photos)
3. processing  — 加工 (dried-leaf quality from processing photos)
4. packaging   — 包装 (seal / label / fill check from package photos)
5. traceability — 溯源 (batch record completeness + ledger integrity)

Grading is rule-based and fully explainable: every score is a weighted
sum of named, documented image features (see ``docs/thresholds.md``).
There is no trained ML model here, and no accuracy claim is made against
real-world samples — the thresholds are starting points that must be
calibrated against real labelled samples before production use.

The core grading logic works on plain pixel arrays, so it can be tested
without any third-party dependency. Pillow is used only to load JPEG/PNG
files; a minimal PPM reader is included as a fallback.
"""

from tea_chain.models import Batch, Grade, StageResult
from tea_chain.stages import STAGES, inspect_all, inspect_stage

__all__ = ["Batch", "Grade", "StageResult", "STAGES", "inspect_all", "inspect_stage"]
__version__ = "0.1.0"
