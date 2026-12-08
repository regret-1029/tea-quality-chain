"""The five inspection stages of the tea industry chain.

Each stage is a pure, explainable rule set over the image features from
:mod:`tea_chain.image` (plus, for traceability, batch metadata).
Every threshold below is documented with its rationale in
``docs/thresholds.md`` — change the numbers there and here together.

Scoring: each stage returns a 0–100 score built from named weighted
components, so any score can be explained feature by feature.
Grades follow the shared boundaries in :class:`tea_chain.models.Grade`
(A >= 85, B >= 70, C >= 55, Reject < 55).
"""

from __future__ import annotations

from typing import Callable

from tea_chain.models import Grade, StageResult

# -- shared penalty helpers -------------------------------------------------

def _clamp01(x: float) -> float:
    return max(0.0, min(1.0, x))


def _penalty(ratio: float, scale: float) -> float:
    """Turn a defect ratio into a 0–1 quality factor.

    ``scale`` is the ratio at which the factor reaches zero, e.g.
    ``_penalty(dark_spot_ratio, 0.20)`` is 1.0 with no dark spots and
    0.0 once 20% of the frame is dark spots.
    """
    return _clamp01(1.0 - ratio / scale)


# -- stage 1: cultivation / 种植监测 ---------------------------------------
# Field photo of the tea canopy. Healthy canopy: strong even green,
# few dark (diseased / dead) patches.

def inspect_cultivation(features: dict, context: dict | None = None,
                        image_path: str = "") -> StageResult:
    green = features.get("greenness", 0.0)
    uniformity = features.get("uniformity", 0.0)
    dark = features.get("dark_spot_ratio", 0.0)
    coverage = features.get("leaf_coverage", 0.0)

    score = (45 * green
             + 30 * uniformity
             + 15 * _penalty(dark, 0.20)
             + 10 * _clamp01(coverage))
    findings: list[str] = []
    if green < 0.35:
        findings.append(f"canopy greenness low ({green:.2f} < 0.35): "
                        "possible nutrient deficiency or drought stress")
    if uniformity < 0.60:
        findings.append(f"canopy colour uneven (uniformity {uniformity:.2f} < 0.60): "
                        "patchy growth, check irrigation / fertiliser")
    if dark > 0.05:
        findings.append(f"dark patches cover {dark:.1%} of frame (> 5%): "
                        "possible disease or dead bushes, inspect on site")
    if coverage < 0.50:
        findings.append(f"canopy covers only {coverage:.0%} of frame (< 50%): "
                        "sparse planting or photo taken too far away")
    if not findings:
        findings.append("canopy looks healthy: even green, no visible disease patches")
    return StageResult(stage="cultivation", score=score,
                       grade=Grade.from_score(score), findings=findings,
                       features=features, image_path=image_path)


# -- stage 2: harvest / 采摘分级 -------------------------------------------
# Photo of freshly picked leaves. Top grade: tender, evenly green,
# almost no yellow (over-mature) leaves, frame filled with leaf.

def inspect_harvest(features: dict, context: dict | None = None,
                    image_path: str = "") -> StageResult:
    green = features.get("greenness", 0.0)
    uniformity = features.get("uniformity", 0.0)
    yellow = features.get("yellow_ratio", 0.0)
    coverage = features.get("leaf_coverage", 0.0)

    score = (40 * green
             + 30 * uniformity
             + 20 * _penalty(yellow, 0.30)
             + 10 * _clamp01(coverage))
    findings = []
    if green < 0.45:
        findings.append(f"leaf greenness low ({green:.2f} < 0.45): "
                        "leaves may be over-mature or wilted")
    if yellow > 0.10:
        findings.append(f"yellow leaves are {yellow:.1%} of frame (> 10%): "
                        "too many over-mature leaves in the pick")
    if uniformity < 0.65:
        findings.append(f"pick is uneven (uniformity {uniformity:.2f} < 0.65): "
                        "mixed tender and coarse leaves, sort before processing")
    if coverage < 0.60:
        findings.append(f"leaves cover only {coverage:.0%} of frame (< 60%): "
                        "sample too small or photo too wide")
    if not findings:
        findings.append("fresh pick looks top grade: tender, evenly green")
    return StageResult(stage="harvest", score=score,
                       grade=Grade.from_score(score), findings=findings,
                       features=features, image_path=image_path)


# -- stage 3: processing / 加工 --------------------------------------------
# Photo of dried / finished leaf. Good processing: even colour,
# no burnt (brown) leaf, no mould (dark spots). Some greenness loss
# vs fresh leaf is expected, so greenness is scored in a band.

def inspect_processing(features: dict, context: dict | None = None,
                       image_path: str = "") -> StageResult:
    green = features.get("greenness", 0.0)
    uniformity = features.get("uniformity", 0.0)
    brown = features.get("brown_ratio", 0.0)
    dark = features.get("dark_spot_ratio", 0.0)

    # Dried leaf should still hold some green (0.15–0.45); both
    # under-dried (too green, grassy) and over-roasted (no green) lose points.
    green_band = 1.0 - min(abs(green - 0.30) / 0.30, 1.0)
    score = (30 * _penalty(brown, 0.15)
             + 30 * _penalty(dark, 0.15)
             + 25 * uniformity
             + 15 * green_band)
    findings = []
    if brown > 0.05:
        findings.append(f"burnt/over-roasted leaf is {brown:.1%} of frame (> 5%): "
                        "roasting temperature or time too high")
    if dark > 0.03:
        findings.append(f"dark spots cover {dark:.1%} of frame (> 3%): "
                        "possible mould from damp storage or under-drying")
    if green > 0.55:
        findings.append(f"leaf still very green ({green:.2f} > 0.55): "
                        "may be under-dried, check moisture content")
    if green < 0.08:
        findings.append(f"leaf has almost no green left ({green:.2f} < 0.08): "
                        "likely over-roasted, flavour will be flat")
    if uniformity < 0.60:
        findings.append(f"dried leaf colour uneven (uniformity {uniformity:.2f} < 0.60): "
                        "uneven roasting or mixed batches")
    if not findings:
        findings.append("dried leaf looks well processed: even colour, no burn or mould")
    return StageResult(stage="processing", score=score,
                       grade=Grade.from_score(score), findings=findings,
                       features=features, image_path=image_path)


# -- stage 4: packaging / 包装 ---------------------------------------------
# Photo of the sealed package. Checks: package fills the frame,
# no stains / damage (dark spots), brightness in a readable range
# (too dark = unreadable label, too bright = glare / overexposure).

def inspect_packaging(features: dict, context: dict | None = None,
                      image_path: str = "") -> StageResult:
    coverage = features.get("leaf_coverage", 0.0)  # here: package vs background
    dark = features.get("dark_spot_ratio", 0.0)
    luminance = features.get("mean_luminance", 0.0)

    brightness = 1.0 - min(abs(luminance - 0.55) / 0.45, 1.0)
    score = (40 * _clamp01(coverage)
             + 30 * _penalty(dark, 0.10)
             + 30 * brightness)
    findings = []
    if coverage < 0.60:
        findings.append(f"package covers only {coverage:.0%} of frame (< 60%): "
                        "retake photo closer, or package may be undersized")
    if dark > 0.03:
        findings.append(f"stains or damage cover {dark:.1%} of frame (> 3%): "
                        "check seal and outer packaging")
    if luminance < 0.25:
        findings.append(f"photo too dark (luminance {luminance:.2f} < 0.25): "
                        "label unreadable, retake with more light")
    if luminance > 0.85:
        findings.append(f"photo overexposed (luminance {luminance:.2f} > 0.85): "
                        "glare may hide label details, retake")
    if not findings:
        findings.append("package looks intact: fills frame, clean, label readable")
    return StageResult(stage="packaging", score=score,
                       grade=Grade.from_score(score), findings=findings,
                       features=features, image_path=image_path)


# -- stage 5: traceability / 溯源 ------------------------------------------
# Not image-based: checks that the batch record is complete and that
# the append-only ledger for this batch verifies (hash chain intact).
# Context keys: batch_id, origin, cultivar, harvest_date, ledger_ok.

TRACEABILITY_FIELDS = ("batch_id", "origin", "cultivar", "harvest_date")

def inspect_traceability(features: dict | None = None,
                         context: dict | None = None,
                         image_path: str = "") -> StageResult:
    context = context or {}
    findings = []
    present = 0
    for field in TRACEABILITY_FIELDS:
        if context.get(field):
            present += 1
        else:
            findings.append(f"missing batch field: {field}")
    completeness = present / len(TRACEABILITY_FIELDS)

    ledger_ok = context.get("ledger_ok")
    if ledger_ok is True:
        ledger_factor = 1.0
    elif ledger_ok is False:
        ledger_factor = 0.0
        findings.append("ledger verification FAILED: hash chain broken or "
                        "records tampered — do not trust this batch's history")
    else:
        ledger_factor = 0.5
        findings.append("no ledger provided for verification: "
                        "traceability cannot be fully confirmed")

    score = 60 * completeness + 40 * ledger_factor
    if ledger_ok is False:
        # A broken hash chain means the batch's history cannot be trusted,
        # no matter how complete the metadata is: force a Reject.
        score = min(score, 49.99)
    if not findings:
        findings.append("batch record complete and ledger hash chain verifies")
    return StageResult(stage="traceability", score=score,
                       grade=Grade.from_score(score), findings=findings,
                       features={"completeness": round(completeness, 4),
                                 "ledger_ok": 1.0 if ledger_ok is True else 0.0},
                       image_path=image_path)


# -- registry ----------------------------------------------------------------

STAGE_INSPECTORS: dict[str, Callable[..., StageResult]] = {
    "cultivation": inspect_cultivation,
    "harvest": inspect_harvest,
    "processing": inspect_processing,
    "packaging": inspect_packaging,
    "traceability": inspect_traceability,
}

STAGES: list[dict[str, str]] = [
    {"name": "cultivation", "name_zh": "种植监测",
     "description": "Canopy health from field photos (greenness, uniformity, disease spots)."},
    {"name": "harvest", "name_zh": "采摘分级",
     "description": "Fresh-leaf grade from picking photos (tenderness, yellow-leaf ratio)."},
    {"name": "processing", "name_zh": "加工",
     "description": "Dried-leaf quality from processing photos (burn, mould, evenness)."},
    {"name": "packaging", "name_zh": "包装",
     "description": "Package integrity from pack photos (fill, stains, label readability)."},
    {"name": "traceability", "name_zh": "溯源",
     "description": "Batch record completeness + append-only ledger hash-chain verification."},
]

STAGE_NAMES = [s["name"] for s in STAGES]


def inspect_stage(name: str, features: dict | None = None,
                  context: dict | None = None,
                  image_path: str = "") -> StageResult:
    """Run one stage by name. Raises ``ValueError`` for an unknown stage."""
    if name not in STAGE_INSPECTORS:
        raise ValueError(f"unknown stage {name!r}; choose from {STAGE_NAMES}")
    return STAGE_INSPECTORS[name](features or {}, context, image_path)


def inspect_all(features_by_stage: dict[str, dict],
                context: dict | None = None,
                image_paths: dict[str, str] | None = None) -> list[StageResult]:
    """Run all five stages in chain order.

    ``features_by_stage`` maps stage name -> feature dict (traceability
    may be omitted; it uses ``context`` only). Missing image stages are
    skipped, not faked.
    """
    image_paths = image_paths or {}
    results = []
    for name in STAGE_NAMES:
        if name == "traceability" or name in features_by_stage:
            results.append(inspect_stage(
                name, features_by_stage.get(name, {}), context,
                image_paths.get(name, "")))
    return results
