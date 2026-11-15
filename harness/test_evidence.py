"""Interpret ordered test records without treating missing evidence as success."""

from __future__ import annotations

import json
from typing import Any


def summarize_test_evidence(value: object) -> dict[str, Any]:
    """Preserve record positions and identify explicitly inconclusive evaluations."""
    records: list[dict[str, Any] | None] = []
    if isinstance(value, list):
        for record in value:
            if isinstance(record, str):
                try:
                    record = json.loads(record)
                except json.JSONDecodeError:
                    record = None
            records.append(record if isinstance(record, dict) else None)
    evaluator_failure = any(
        record is not None and record.get("failure_class") == "evaluator" for record in records
    )
    complete = bool(records) and all(
        record is not None and type(record.get("success")) is bool for record in records
    )
    first = records[0].get("success") if records and records[0] is not None else None
    last = records[-1].get("success") if records and records[-1] is not None else None
    transition = None
    if complete and not evaluator_failure:
        transition = first is False and last is True
    return {
        "records": records,
        "first_test_passed": first if type(first) is bool else None,
        "last_test_passed": last if type(last) is bool else None,
        "recovered_after_failure": transition,
        "evaluation_status": "evaluator_failure" if evaluator_failure else "no_evaluator_failure_observed",
        "test_records_complete": complete,
    }
