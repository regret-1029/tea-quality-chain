# BUILD NOTES — tea-quality-chain

Built 2026-12-07 (local only, **not pushed**, no GitHub repo created).
User idea #1 from `~/workspace/github-daily/ideas.md` ("镜头茶叶产业链质量检测").

## What it is

Camera-based, rule-based, explainable tea industry-chain quality inspection
covering all five stages (not a single-point demo): cultivation → harvest →
processing → packaging → traceability. No trained ML model, no accuracy
claims; every threshold is documented in `docs/thresholds.md` with its
rationale and a calibration procedure for real samples.

## File list (1,882 lines of code/docs; 1,903 incl. pyproject.toml)

```
tea-quality-chain/
├── README.md                 bilingual (CN + EN), honest limitations up front
├── LICENSE                   MIT
├── pyproject.toml            Python 3.11+, no required deps; Pillow optional
├── .gitignore
├── BUILD_NOTES.md            this file
├── docs/
│   └── thresholds.md         every threshold + why + calibration procedure
├── tea_chain/
│   ├── __init__.py           package docstring, public API
│   ├── __main__.py           `python -m tea_chain ...`
│   ├── cli.py                inspect / batch / demo / verify-ledger
│   ├── models.py             Batch, StageResult, Grade (A ≥85, B ≥70, C ≥55, Reject <55)
│   ├── image.py              Pillow JPG/PNG loader + built-in PPM reader;
│   │                         colour features: greenness, uniformity/std,
│   │                         dark-spot, yellow/brown ratio, leaf coverage,
│   │                         mean luminance (core works on pixel arrays, no Pillow)
│   ├── stages.py             5 stages, weighted explainable scoring + findings
│   ├── ledger.py             append-only JSONL + SHA-256 hash chain, verify()
│   ├── report.py             deterministic JSON + Markdown batch report
│   └── demo.py               deterministic synthetic sample generator (seed 20261207;
│                             pixel-array drawing, PNG via Pillow else PPM)
└── tests/
    ├── test_models.py        grade boundaries, batch worst-grade rule, JSON determinism
    ├── test_image.py         feature correctness, PPM round-trip
    ├── test_stages.py        per-stage boundaries + findings, traceability rules
    ├── test_ledger.py        hash-chain links, tamper/delete detection
    └── test_cli.py           subprocess end-to-end: demo, inspect, batch,
                              verify-ledger (clean + tampered), determinism
```

## Test output (verified 2026-12-07, Python 3.12.3, Pillow 10.2.0)

```
$ python -m unittest discover -s tests -v
Ran 47 tests in ~6s
OK
```

47 tests, 0 failures. (First run had 3 failures, all fixed: a test that
"tampered" a record to its existing value, a rounding assertion, and a real
design gap — a failed ledger verification used to score C; it now caps the
traceability score at 49.99 → forced Reject.)

## Demo output (verified, deterministic across repeat runs)

```
$ python -m tea_chain demo
batch: DEMO-2026-1207-01
  cultivation    71.05  B
  harvest        64.02  C
  processing     82.45  B
  packaging      95.40  A
  traceability  100.00  A
overall: C (82.58/100) PASS
ledger: demo_samples/ledger.jsonl (verified OK)
```

Repeat run produces byte-identical stage scores/grades/findings/features
(verified programmatically; only timestamps and output paths differ).
CLI `inspect` on a generated sample and `batch` on the demo directory both
verified; `verify-ledger` returns OK on a clean ledger and FAIL (exit 1)
after tampering a record's score.

## How to run

```bash
cd tea-quality-chain
python -m tea_chain demo                                   # full demo
python -m tea_chain inspect --image demo_samples/harvest.png --stage harvest
python -m tea_chain batch --dir demo_samples --out out --batch-id YN-2026-1207-01
python -m tea_chain verify-ledger out/ledger.jsonl
python -m unittest discover -s tests -v
```

## Suggested GitHub repo

- **Name:** `tea-quality-chain`
- **Owner:** regret-1029 (push after the user creates the empty repo on
  github.com — the GitHub App cannot create repos directly)
- **About text:** `Camera-based tea industry-chain quality inspection: cultivation, harvest, processing, packaging & traceability — rule-based, explainable, with a tamper-evident hash-chained ledger.`
- **Topics:** `tea` `quality-inspection` `computer-vision` `food-safety` `traceability` `python`

## What was NOT done / not verified

- **Not pushed, no repo created** (per instructions; needs the user to create
  the empty repo first, then push).
- No real-world validation: thresholds are starting values, demo images are
  synthetic. `docs/thresholds.md` states this and gives the calibration
  procedure.
- Pillow-absent path (PPM-only) is implemented and unit-tested via the PPM
  reader, but was not end-to-end verified in a Pillow-free environment
  (Pillow 10.2.0 is installed here).
