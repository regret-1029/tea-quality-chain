"""Command-line interface.

Commands::

    python -m tea_chain inspect --image <file> --stage <stage>
        Inspect one image at one stage.

    python -m tea_chain batch --dir <samples>
        Inspect a directory of stage images (``cultivation.png``,
        ``harvest.png``, ...), write the ledger and JSON + Markdown
        reports into ``--out``.

    python -m tea_chain demo
        Generate deterministic synthetic samples and run a full
        5-stage inspection (see :mod:`tea_chain.demo`).

    python -m tea_chain verify-ledger <file>
        Verify a ledger's hash chain and report tampering.
"""

from __future__ import annotations

import argparse
import json
import os
import sys

from tea_chain import __version__
from tea_chain.demo import run_demo
from tea_chain.image import extract_features, load_image
from tea_chain.ledger import append_record, verify
from tea_chain.models import Batch
from tea_chain.report import render_json, render_markdown
from tea_chain.stages import STAGE_NAMES, inspect_all, inspect_stage


def _cmd_inspect(args: argparse.Namespace) -> int:
    try:
        image = load_image(args.image)
    except (FileNotFoundError, ValueError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    features = extract_features(image)
    result = inspect_stage(args.stage, features, image_path=args.image)
    print(f"stage: {result.stage} ({result.score:.2f}/100, grade {result.grade.value})")
    print("features: " + ", ".join(f"{k}={v:.3f}" for k, v in features.items()))
    for finding in result.findings:
        print(f"  - {finding}")
    if args.json:
        print(json.dumps(result.to_dict(), sort_keys=True, indent=2, ensure_ascii=False))
    return 0


def _cmd_batch(args: argparse.Namespace) -> int:
    if not os.path.isdir(args.dir):
        print(f"error: directory not found: {args.dir}", file=sys.stderr)
        return 2
    features_by_stage: dict[str, dict] = {}
    image_paths: dict[str, str] = {}
    for stage in STAGE_NAMES:
        if stage == "traceability":
            continue
        for ext in (".png", ".jpg", ".jpeg", ".ppm"):
            candidate = os.path.join(args.dir, stage + ext)
            if os.path.exists(candidate):
                image_paths[stage] = candidate
                features_by_stage[stage] = extract_features(load_image(candidate))
                break
    if not features_by_stage:
        print(f"error: no stage images found in {args.dir} "
              f"(expected e.g. cultivation.png, harvest.png, ...)", file=sys.stderr)
        return 2
    missing = [s for s in STAGE_NAMES if s != "traceability" and s not in features_by_stage]
    if missing:
        print(f"note: missing stages (skipped): {', '.join(missing)}")

    batch = Batch(batch_id=args.batch_id, origin=args.origin,
                  cultivar=args.cultivar, harvest_date=args.harvest_date)
    os.makedirs(args.out, exist_ok=True)
    ledger_path = os.path.join(args.out, "ledger.jsonl")

    results = inspect_all(features_by_stage, context={}, image_paths=image_paths)
    for result in [r for r in results if r.stage != "traceability"]:
        batch.add_result(result)
        append_record(ledger_path, batch.batch_id, result.stage,
                      result.score, result.grade.value, result.findings)
    ledger_ok, problems = verify(ledger_path)
    context = {"batch_id": batch.batch_id, "origin": batch.origin,
               "cultivar": batch.cultivar, "harvest_date": batch.harvest_date,
               "ledger_ok": ledger_ok}
    trace_result = inspect_all({}, context=context)[0]
    batch.add_result(trace_result)
    append_record(ledger_path, batch.batch_id, trace_result.stage,
                  trace_result.score, trace_result.grade.value, trace_result.findings)

    with open(os.path.join(args.out, "report.json"), "w", encoding="utf-8") as fh:
        fh.write(render_json(batch))
    with open(os.path.join(args.out, "report.md"), "w", encoding="utf-8") as fh:
        fh.write(render_markdown(batch))

    print(f"batch: {batch.batch_id}")
    for result in batch.results:
        print(f"  {result.stage:<13} {result.score:6.2f}  {result.grade.value}")
    print(f"overall: {batch.overall_grade.value} "
          f"({batch.overall_score:.2f}/100) {'PASS' if batch.passed else 'REJECT'}")
    print(f"ledger: {ledger_path} ({'verified OK' if ledger_ok else 'FAILED'})")
    print(f"reports: {args.out}/report.json, {args.out}/report.md")
    return 0


def _cmd_demo(args: argparse.Namespace) -> int:
    run_demo(out_dir=args.out, batch_id=args.batch_id)
    return 0


def _cmd_verify_ledger(args: argparse.Namespace) -> int:
    ok, problems = verify(args.file)
    if ok:
        print(f"OK: ledger {args.file} verifies — hash chain intact.")
        return 0
    print(f"FAIL: ledger {args.file} does not verify:")
    for problem in problems:
        print(f"  - {problem}")
    return 1


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="tea_chain",
        description="Camera-based tea industry-chain quality inspection "
                    "(rule-based, explainable; no ML model).")
    parser.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    sub = parser.add_subparsers(dest="command", required=True)

    p = sub.add_parser("inspect", help="inspect one image at one stage")
    p.add_argument("--image", required=True, help="image file (JPG/PNG, or PPM)")
    p.add_argument("--stage", required=True, choices=STAGE_NAMES,
                   help="chain stage to inspect")
    p.add_argument("--json", action="store_true", help="also print the full result as JSON")
    p.set_defaults(func=_cmd_inspect)

    p = sub.add_parser("batch", help="inspect a directory of stage images")
    p.add_argument("--dir", required=True, help="directory with <stage>.png files")
    p.add_argument("--out", default="out", help="output directory (default: out)")
    p.add_argument("--batch-id", default="BATCH-001")
    p.add_argument("--origin", default="")
    p.add_argument("--cultivar", default="")
    p.add_argument("--harvest-date", default="")
    p.set_defaults(func=_cmd_batch)

    p = sub.add_parser("demo", help="run a full inspection on synthetic samples")
    p.add_argument("--out", default="demo_samples")
    p.add_argument("--batch-id", default="DEMO-2026-1207-01")
    p.set_defaults(func=_cmd_demo)

    p = sub.add_parser("verify-ledger", help="verify a ledger's hash chain")
    p.add_argument("file", help="ledger .jsonl file")
    p.set_defaults(func=_cmd_verify_ledger)
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    raise SystemExit(main())
