"""Validate a summary JSONL against the source company IDs and viewer schema."""

from __future__ import annotations

import argparse
import json
from collections import Counter
from pathlib import Path
from typing import Any


ROOT = Path(__file__).resolve().parents[1]
DEFAULT_SOURCE = ROOT / "data" / "companies.jsonl"
DEFAULT_SUMMARIES = ROOT / "summaries" / "codex-v1.jsonl"
MIN_WORDS = 60
MAX_WORDS = 200


def read_jsonl(path: Path) -> list[dict[str, Any]]:
    rows = []
    for line_number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), start=1):
        if not line.strip():
            continue
        try:
            row = json.loads(line)
        except json.JSONDecodeError as error:
            raise ValueError(f"Invalid JSON on line {line_number}: {error.msg}") from error
        if not isinstance(row, dict):
            raise ValueError(f"Line {line_number} is not a JSON object")
        rows.append(row)
    return rows


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", type=Path, default=DEFAULT_SOURCE)
    parser.add_argument("--summaries", type=Path, default=DEFAULT_SUMMARIES)
    args = parser.parse_args()

    source_rows = read_jsonl(args.source)
    summary_rows = read_jsonl(args.summaries)
    source_ids = [row.get("registrationNumber") for row in source_rows]
    output_ids = [row.get("registrationNumber") for row in summary_rows]
    duplicates = [key for key, count in Counter(output_ids).items() if count > 1]
    if duplicates:
        raise ValueError(f"Duplicate summary IDs: {duplicates}")
    missing = sorted(set(source_ids) - set(output_ids))
    unexpected = sorted(set(output_ids) - set(source_ids))
    if missing or unexpected:
        raise ValueError(f"ID coverage mismatch; missing={missing}, unexpected={unexpected}")

    names = {row["registrationNumber"]: row.get("profile", {}).get("companyName") for row in source_rows}
    lengths = []
    for row in summary_rows:
        identifier = row["registrationNumber"]
        if set(row) != {"registrationNumber", "summary"}:
            raise ValueError(f"Unexpected fields for {identifier}: {sorted(row)}")
        summary = row.get("summary")
        if not isinstance(summary, str) or not summary.strip():
            raise ValueError(f"Empty or non-text summary for {identifier}")
        count = len(summary.split())
        if not MIN_WORDS <= count <= MAX_WORDS:
            raise ValueError(f"{identifier} has {count} words; expected {MIN_WORDS}-{MAX_WORDS}")
        if names[identifier] and names[identifier] not in summary:
            raise ValueError(f"Company name is absent from summary for {identifier}")
        lengths.append(count)

    print(f"Validated {len(summary_rows)} summaries; word count range {min(lengths)} to {max(lengths)}.")


if __name__ == "__main__":
    main()
