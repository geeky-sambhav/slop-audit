#!/usr/bin/env python3
"""Verify 100% reader receipt coverage and exact line counts against manifest.csv.

Exits with code 0 only when every in-scope file has a valid receipt whose
lines_read matches manifest.csv and whose summary is non-empty, with zero JSON
parse errors. Exits with code 1 otherwise.
"""

from __future__ import annotations

import argparse
import csv
import json
import sys
from pathlib import Path
from typing import Any, Dict, List, Tuple


def load_expected(manifest_path: Path) -> Dict[str, int]:
    expected: Dict[str, int] = {}
    with manifest_path.open("r", encoding="utf-8", newline="") as fh:
        for row in csv.DictReader(fh):
            if str(row.get("in_scope", "")).strip().lower() == "true":
                expected[row["path"]] = int(row["lines"])
    return expected


def load_receipts(receipts_dir: Path) -> Tuple[Dict[str, Dict[str, Any]], List[Dict[str, Any]]]:
    receipts: Dict[str, Dict[str, Any]] = {}
    parse_errors: List[Dict[str, Any]] = []

    files = sorted(receipts_dir.glob("*.receipts.jsonl")) if receipts_dir.exists() else []
    for rfile in files:
        with rfile.open("r", encoding="utf-8") as fh:
            for lineno, raw in enumerate(fh, start=1):
                line = raw.strip()
                if not line:
                    continue
                try:
                    obj = json.loads(line)
                except json.JSONDecodeError as exc:
                    parse_errors.append({"file": str(rfile), "line": lineno, "error": str(exc)})
                    continue
                if not isinstance(obj, dict) or "path" not in obj or "lines_read" not in obj:
                    parse_errors.append(
                        {"file": str(rfile), "line": lineno, "error": "Missing required fields 'path' or 'lines_read'"}
                    )
                    continue
                path = str(obj["path"])
                receipts[path] = {
                    "path": path,
                    "lines_read": obj["lines_read"],
                    "summary": str(obj.get("summary", "")).strip(),
                    "source_file": str(rfile),
                    "source_line": lineno,
                }
    return receipts, parse_errors


def main() -> int:
    parser = argparse.ArgumentParser(description="Verify reader receipt coverage against manifest.csv.")
    parser.add_argument("--manifest", required=True, help="Path to .slop-audit/manifest.csv")
    parser.add_argument("--receipts-dir", required=True, help="Directory containing *.receipts.jsonl files")
    args = parser.parse_args()

    manifest_path = Path(args.manifest)
    receipts_dir = Path(args.receipts_dir)
    if not manifest_path.exists():
        print(json.dumps({"error": f"Manifest not found: {manifest_path}"}))
        return 1

    expected = load_expected(manifest_path)
    receipts, parse_errors = load_receipts(receipts_dir)

    matched: List[str] = []
    missing: List[Dict[str, Any]] = []
    mismatched: List[Dict[str, Any]] = []
    empty_summary: List[Dict[str, Any]] = []
    unexpected: List[str] = []

    for path, exp_lines in sorted(expected.items()):
        rec = receipts.get(path)
        if rec is None:
            missing.append({"path": path, "expected_lines": exp_lines})
            continue
        actual_lines = rec["lines_read"]
        if not isinstance(actual_lines, int) or isinstance(actual_lines, bool) or actual_lines != exp_lines:
            mismatched.append(
                {
                    "path": path,
                    "expected_lines": exp_lines,
                    "lines_read": actual_lines,
                    "source_file": rec["source_file"],
                }
            )
            continue
        if not rec["summary"]:
            empty_summary.append({"path": path, "source_file": rec["source_file"]})
            continue
        matched.append(path)

    for path in sorted(receipts.keys()):
        if path not in expected:
            unexpected.append(path)

    total = len(expected)
    complete = (
        len(missing) == 0
        and len(mismatched) == 0
        and len(empty_summary) == 0
        and len(parse_errors) == 0
    )

    report = {
        "complete": complete,
        "in_scope_total": total,
        "matched_count": len(matched),
        "coverage_pct": round((len(matched) / total * 100.0), 2) if total else 100.0,
        "missing_count": len(missing),
        "mismatched_count": len(mismatched),
        "empty_summary_count": len(empty_summary),
        "parse_error_count": len(parse_errors),
        "unexpected_count": len(unexpected),
        "missing": missing,
        "mismatched": mismatched,
        "empty_summary": empty_summary,
        "parse_errors": parse_errors,
        "unexpected": unexpected,
    }
    print(json.dumps(report, indent=2))
    return 0 if complete else 1


if __name__ == "__main__":
    sys.exit(main())
