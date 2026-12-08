"""Append-only batch ledger with a SHA-256 hash chain.

Every record is one JSON line. Each record stores the SHA-256 hash of
the previous record, and its own hash covers the previous hash plus its
own canonical content — so changing, deleting or reordering any earlier
line breaks every hash after it. ``verify()`` replays the chain and
reports the first broken line.

Record format (one JSON object per line)::

    {"seq": 1, "batch_id": "...", "stage": "harvest", "score": 82.5,
     "grade": "B", "prev_hash": "0"*64, "hash": "<sha256>", ...}

The first record's ``prev_hash`` is 64 zeroes (the genesis hash).
"""

from __future__ import annotations

import hashlib
import json
import os
from datetime import datetime, timezone
from typing import Any

GENESIS_PREV_HASH = "0" * 64


def _canonical(payload: dict[str, Any]) -> str:
    """Canonical JSON for hashing: sorted keys, compact separators."""
    return json.dumps(payload, sort_keys=True, separators=(",", ":"),
                      ensure_ascii=False)


def _record_hash(prev_hash: str, payload: dict[str, Any]) -> str:
    material = _canonical({"prev_hash": prev_hash, "payload": payload})
    return hashlib.sha256(material.encode("utf-8")).hexdigest()


def append_record(path: str, batch_id: str, stage: str, score: float,
                  grade: str, findings: list[str] | None = None,
                  extra: dict[str, Any] | None = None) -> dict[str, Any]:
    """Append one record to the ledger at ``path`` and return it.

    Creates the file (and parent directories) if needed. The record's
    ``prev_hash`` is the hash of the last existing record, or the
    genesis hash for the first record.
    """
    findings = findings or []
    payload: dict[str, Any] = {
        "batch_id": batch_id,
        "stage": stage,
        "score": round(float(score), 2),
        "grade": grade,
        "findings": findings,
        "recorded_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
    }
    if extra:
        payload.update(extra)

    prev_hash, seq = GENESIS_PREV_HASH, 1
    if os.path.exists(path) and os.path.getsize(path) > 0:
        last = _read_last_record(path)
        prev_hash = last["hash"]
        seq = last["seq"] + 1

    record = {"seq": seq, "prev_hash": prev_hash, "hash": _record_hash(prev_hash, payload)}
    record.update(payload)
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    with open(path, "a", encoding="utf-8") as fh:
        fh.write(_canonical(record) + "\n")
    return record


def read_records(path: str) -> list[dict[str, Any]]:
    """Read all ledger records in order. Raises ``FileNotFoundError``."""
    records = []
    with open(path, encoding="utf-8") as fh:
        for line_no, line in enumerate(fh, start=1):
            line = line.strip()
            if not line:
                continue
            try:
                records.append(json.loads(line))
            except json.JSONDecodeError as exc:
                raise ValueError(f"ledger {path}: line {line_no} is not valid JSON: {exc}") from exc
    return records


def _read_last_record(path: str) -> dict[str, Any]:
    records = read_records(path)
    if not records:
        raise ValueError(f"ledger {path} is empty")
    return records[-1]


def verify(path: str) -> tuple[bool, list[str]]:
    """Verify the whole hash chain.

    Returns ``(ok, problems)`` — ``ok`` is True only if every record's
    hash recomputes, every ``prev_hash`` links to the previous record's
    hash, and sequence numbers are consecutive from 1. ``problems``
    lists each broken line in plain language.
    """
    if not os.path.exists(path):
        return False, [f"ledger file not found: {path}"]
    try:
        records = read_records(path)
    except ValueError as exc:
        return False, [str(exc)]
    if not records:
        return False, ["ledger is empty"]

    problems: list[str] = []
    expected_prev = GENESIS_PREV_HASH
    for i, record in enumerate(records):
        line_no = i + 1
        if record.get("seq") != line_no:
            problems.append(
                f"line {line_no}: seq is {record.get('seq')}, expected {line_no} "
                "(records deleted, inserted or reordered?)")
        if record.get("prev_hash") != expected_prev:
            problems.append(
                f"line {line_no}: prev_hash does not match the previous record's hash")
        payload = {k: v for k, v in record.items()
                   if k not in ("seq", "prev_hash", "hash")}
        if record.get("hash") != _record_hash(record.get("prev_hash", ""), payload):
            problems.append(
                f"line {line_no}: hash mismatch — this record's content was changed "
                f"after it was written (batch {record.get('batch_id')}, "
                f"stage {record.get('stage')})")
        expected_prev = record.get("hash", "")
    return (not problems), problems
