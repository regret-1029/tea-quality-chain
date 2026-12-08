"""Batch reports: deterministic JSON and human-readable Markdown."""

from __future__ import annotations

from tea_chain.models import Batch

GRADE_EMOJI = {"A": "✅", "B": "✅", "C": "⚠️", "Reject": "❌"}

STAGE_ZH = {
    "cultivation": "种植监测",
    "harvest": "采摘分级",
    "processing": "加工",
    "packaging": "包装",
    "traceability": "溯源",
}


def render_json(batch: Batch) -> str:
    """Deterministic JSON report (sorted keys, indent 2)."""
    return batch.to_json() + "\n"


def render_markdown(batch: Batch) -> str:
    """Markdown report for a batch, in Chinese with English labels."""
    lines = [
        f"# 茶叶质检报告 · Tea Quality Report — {batch.batch_id}",
        "",
        f"- 产地 Origin: {batch.origin or '—'}",
        f"- 品种 Cultivar: {batch.cultivar or '—'}",
        f"- 采摘日期 Harvest date: {batch.harvest_date or '—'}",
        f"- 报告时间 Reported at: {batch.created_at}",
        "",
        f"## 总评 Overall: {batch.overall_grade.value} "
        f"({batch.overall_score:.1f}/100) "
        f"{'通过 PASS' if batch.passed else '不通过 REJECT'}",
        "",
        "| 阶段 Stage | 评分 Score | 等级 Grade | 结论 |",
        "|---|---|---|---|",
    ]
    for result in batch.results:
        zh = STAGE_ZH.get(result.stage, result.stage)
        lines.append(
            f"| {zh} ({result.stage}) | {result.score:.1f} | "
            f"{result.grade.value} | "
            f"{'通过' if result.grade.passed else '不通过'} |")
    lines.append("")
    for result in batch.results:
        zh = STAGE_ZH.get(result.stage, result.stage)
        lines.append(f"### {zh} · {result.stage} — "
                     f"{result.score:.1f}/100 · {result.grade.value}")
        if result.image_path:
            lines.append(f"图片 Image: `{result.image_path}`")
        for finding in result.findings:
            lines.append(f"- {finding}")
        if result.features:
            feats = ", ".join(f"{k}={v:.3f}" for k, v in result.features.items())
            lines.append(f"- 特征 Features: {feats}")
        lines.append("")
    lines.append("_本报告由规则式质检系统生成，未使用机器学习模型；"
                 "阈值需用真实样本标定。_")
    lines.append("_Rule-based report, no ML model; thresholds need "
                 "calibration with real samples._")
    return "\n".join(lines) + "\n"
