#!/usr/bin/env python3
"""Merge reader/cross-file findings with adversarial verdicts.

Validates JSONL schemas, joins findings with verdicts, checks depends_on
integrity, detects overlapping REMOVE line ranges so no line is double-counted
or double-edited, and groups verified REMOVE items into strict action tiers.
"""

from __future__ import annotations

import argparse
import glob
import json
import sys
from collections import defaultdict
from pathlib import Path
from typing import Any, Dict, List, Set, Tuple

VALID_CATEGORIES = {
    "useless_test",
    "dead_code",
    "useless_abstraction",
    "duplication",
    "impossible_case",
    "error_hiding",
    "unused_legacy",
    "noise_comments",
    "stray_file",
    "fake_stub",
}
VALID_ACTIONS = {"delete", "inline", "merge", "behavior-change"}
VALID_CONFIDENCE = {"low", "medium", "high"}
VALID_VERDICTS = {"REMOVE", "KEEP", "UNSURE"}
VALID_RISKS = {"low", "medium", "high"}


def load_jsonl_files(paths: List[str]) -> Tuple[List[Tuple[str, int, Dict[str, Any]]], List[Dict[str, Any]]]:
    records: List[Tuple[str, int, Dict[str, Any]]] = []
    errors: List[Dict[str, Any]] = []
    for fpath in sorted(dict.fromkeys(paths)):
        p = Path(fpath)
        if not p.exists():
            continue
        with p.open("r", encoding="utf-8") as fh:
            for lineno, raw in enumerate(fh, start=1):
                line = raw.strip()
                if not line:
                    continue
                try:
                    obj = json.loads(line)
                except json.JSONDecodeError as exc:
                    errors.append({"file": fpath, "line": lineno, "error": f"Invalid JSON: {exc}"})
                    continue
                if not isinstance(obj, dict):
                    errors.append({"file": fpath, "line": lineno, "error": "Record must be a JSON object"})
                    continue
                records.append((fpath, lineno, obj))
    return records, errors


def validate_finding(fpath: str, lineno: int, obj: Dict[str, Any]) -> List[Dict[str, Any]]:
    errs: List[Dict[str, Any]] = []

    def add(msg: str) -> None:
        errs.append({"file": fpath, "line": lineno, "finding_id": obj.get("id"), "error": msg})

    if not obj.get("id") or not isinstance(obj["id"], str):
        add("Missing or invalid string 'id'")
    if obj.get("category") not in VALID_CATEGORIES:
        add(f"Invalid category: {obj.get('category')!r}")
    if obj.get("action") not in VALID_ACTIONS:
        add(f"Invalid action: {obj.get('action')!r}")
    if obj.get("confidence") not in VALID_CONFIDENCE:
        add(f"Invalid confidence: {obj.get('confidence')!r}")
    locs = obj.get("locations")
    if not isinstance(locs, list) or not locs:
        add("Field 'locations' must be a non-empty list")
    else:
        for idx, loc in enumerate(locs):
            if not isinstance(loc, dict):
                add(f"locations[{idx}] must be an object")
                continue
            if not loc.get("file") or not isinstance(loc["file"], str):
                add(f"locations[{idx}].file missing")
            s = loc.get("start_line")
            e = loc.get("end_line")
            if (
                not isinstance(s, int)
                or not isinstance(e, int)
                or isinstance(s, bool)
                or isinstance(e, bool)
                or s < 1
                or e < s
            ):
                add(f"locations[{idx}] invalid line range: {s}..{e}")
    return errs


def validate_verdict(fpath: str, lineno: int, obj: Dict[str, Any]) -> List[Dict[str, Any]]:
    errs: List[Dict[str, Any]] = []

    def add(msg: str) -> None:
        errs.append({"file": fpath, "line": lineno, "finding_id": obj.get("finding_id"), "error": msg})

    if not obj.get("finding_id") or not isinstance(obj["finding_id"], str):
        add("Missing or invalid string 'finding_id'")
    if obj.get("verdict") not in VALID_VERDICTS:
        add(f"Invalid verdict: {obj.get('verdict')!r}")
    if obj.get("risk") not in VALID_RISKS:
        add(f"Invalid risk: {obj.get('risk')!r}")
    if obj.get("action_confirmed") not in VALID_ACTIONS:
        add(f"Invalid action_confirmed: {obj.get('action_confirmed')!r}")
    if obj.get("verdict") == "UNSURE" and not str(obj.get("user_question") or "").strip():
        add("Verdict UNSURE requires non-empty 'user_question'")
    return errs


def detect_overlaps(remove_items: List[Dict[str, Any]]) -> Tuple[List[Dict[str, Any]], int]:
    """Detect overlapping ranges among REMOVE items and compute deduped raw span count."""
    by_file: Dict[str, List[Tuple[int, int, str]]] = defaultdict(list)
    for item in remove_items:
        fid = item["id"]
        for loc in item["locations"]:
            by_file[loc["file"]].append((loc["start_line"], loc["end_line"], fid))

    overlaps: List[Dict[str, Any]] = []
    deduped_lines = 0

    for fpath, spans in sorted(by_file.items()):
        spans.sort(key=lambda t: (t[0], -t[1], t[2]))
        merged_start, merged_end = spans[0][0], spans[0][1]
        cluster_ids: List[str] = [spans[0][2]]

        for start, end, fid in spans[1:]:
            if start <= merged_end:
                if fid not in cluster_ids:
                    cluster_ids.append(fid)
                if end > merged_end:
                    merged_end = end
            else:
                deduped_lines += merged_end - merged_start + 1
                if len(cluster_ids) > 1:
                    overlaps.append(
                        {
                            "file": fpath,
                            "start_line": merged_start,
                            "end_line": merged_end,
                            "finding_ids": cluster_ids,
                        }
                    )
                merged_start, merged_end = start, end
                cluster_ids = [fid]

        deduped_lines += merged_end - merged_start + 1
        if len(cluster_ids) > 1:
            overlaps.append(
                {
                    "file": fpath,
                    "start_line": merged_start,
                    "end_line": merged_end,
                    "finding_ids": cluster_ids,
                }
            )

    return overlaps, deduped_lines


def tier_for_action(action: str) -> str:
    if action == "delete":
        return "tier_1_delete"
    if action in ("inline", "merge"):
        return "tier_2_refactor"
    return "tier_3_behavior_change"


def main() -> int:
    parser = argparse.ArgumentParser(description="Merge slop audit findings and adversarial verdicts.")
    parser.add_argument("--findings-glob", action="append", default=[], help="Glob for finding JSONL files (repeatable)")
    parser.add_argument("--extra-findings", action="append", default=[], help="Explicit finding JSONL file path (repeatable)")
    parser.add_argument("--verdicts-glob", action="append", default=[], help="Glob for verdict JSONL files (repeatable)")
    parser.add_argument("--out", required=True, help="Output merged JSON path (e.g., .slop-audit/merged.json)")
    args = parser.parse_args()

    finding_files: List[str] = []
    for pattern in args.findings_glob:
        finding_files.extend(glob.glob(pattern))
    finding_files.extend(args.extra_findings)

    verdict_files: List[str] = []
    for pattern in args.verdicts_glob:
        verdict_files.extend(glob.glob(pattern))

    raw_findings, errors = load_jsonl_files(finding_files)
    raw_verdicts, v_errors = load_jsonl_files(verdict_files)
    errors.extend(v_errors)

    findings_by_id: Dict[str, Dict[str, Any]] = {}
    for fpath, lineno, obj in raw_findings:
        f_errs = validate_finding(fpath, lineno, obj)
        if f_errs:
            errors.extend(f_errs)
            continue
        fid = obj["id"]
        if fid in findings_by_id:
            errors.append({"file": fpath, "line": lineno, "finding_id": fid, "error": "Duplicate finding id"})
            continue
        obj = dict(obj)
        obj["_source_file"] = fpath
        findings_by_id[fid] = obj

    verdicts_by_id: Dict[str, Dict[str, Any]] = {}
    for fpath, lineno, obj in raw_verdicts:
        v_errs = validate_verdict(fpath, lineno, obj)
        if v_errs:
            errors.extend(v_errs)
            continue
        fid = obj["finding_id"]
        obj = dict(obj)
        obj["_source_file"] = fpath
        verdicts_by_id[fid] = obj

    unverified_ids: List[str] = []
    orphan_verdict_ids: List[str] = sorted(fid for fid in verdicts_by_id if fid not in findings_by_id)
    dependency_warnings: List[Dict[str, Any]] = []
    merged_items: List[Dict[str, Any]] = []

    counts_by_verdict: Dict[str, int] = defaultdict(int)
    counts_by_category_remove: Dict[str, int] = defaultdict(int)
    tiers: Dict[str, List[str]] = {
        "tier_1_delete": [],
        "tier_2_refactor": [],
        "tier_3_behavior_change": [],
    }

    for fid in sorted(findings_by_id.keys()):
        f = findings_by_id[fid]
        v = verdicts_by_id.get(fid)
        if v is None:
            unverified_ids.append(fid)
            verdict = "UNVERIFIED"
            effective_action = f["action"]
            effective_risk = None
            depends_on = list(f.get("depends_on") or [])
        else:
            verdict = v["verdict"]
            effective_action = v["action_confirmed"]
            effective_risk = v["risk"]
            merged_deps: Set[str] = set(f.get("depends_on") or []) | set(v.get("depends_on") or [])
            depends_on = sorted(merged_deps)

        counts_by_verdict[verdict] += 1
        item = {
            "id": fid,
            "locations": f["locations"],
            "category": f["category"],
            "proposed_action": f["action"],
            "action": effective_action,
            "confidence": f["confidence"],
            "why_slop": f.get("why_slop", ""),
            "verdict": verdict,
            "risk": effective_risk,
            "evidence": v.get("evidence") if v else None,
            "searched": v.get("searched") if v else [],
            "mutation_test": v.get("mutation_test") if v else None,
            "user_question": v.get("user_question") if v else None,
            "depends_on": depends_on,
        }
        merged_items.append(item)
        if verdict == "REMOVE":
            counts_by_category_remove[f["category"]] += 1
            tiers[tier_for_action(effective_action)].append(fid)

    # Check depends_on integrity for REMOVE items
    items_by_id = {item["id"]: item for item in merged_items}
    for item in merged_items:
        if item["verdict"] != "REMOVE":
            continue
        for dep_id in item["depends_on"]:
            dep = items_by_id.get(dep_id)
            if dep is None:
                dependency_warnings.append(
                    {"finding_id": item["id"], "depends_on": dep_id, "warning": "Referenced dependency ID not found"}
                )
            elif dep["verdict"] != "REMOVE":
                dependency_warnings.append(
                    {
                        "finding_id": item["id"],
                        "depends_on": dep_id,
                        "warning": f"REMOVE finding depends on {dep_id} whose verdict is {dep['verdict']}",
                    }
                )

    remove_items = [item for item in merged_items if item["verdict"] == "REMOVE"]
    overlap_groups, deduped_raw_span_lines = detect_overlaps(remove_items)

    out_path = Path(args.out)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    result = {
        "valid": len(errors) == 0 and len(unverified_ids) == 0 and len(orphan_verdict_ids) == 0,
        "summary": {
            "total_findings": len(merged_items),
            "counts_by_verdict": dict(sorted(counts_by_verdict.items())),
            "remove_by_category": dict(sorted(counts_by_category_remove.items())),
            "remove_by_tier": {k: len(v) for k, v in tiers.items()},
            "deduped_remove_span_lines_estimate": deduped_raw_span_lines,
            "overlap_group_count": len(overlap_groups),
            "unverified_count": len(unverified_ids),
            "orphan_verdict_count": len(orphan_verdict_ids),
            "dependency_warning_count": len(dependency_warnings),
            "schema_error_count": len(errors),
        },
        "tiers": tiers,
        "overlap_groups": overlap_groups,
        "unverified_ids": unverified_ids,
        "orphan_verdict_ids": orphan_verdict_ids,
        "dependency_warnings": dependency_warnings,
        "schema_errors": errors,
        "items": merged_items,
    }
    out_path.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")

    stdout_summary = {k: v for k, v in result.items() if k != "items"}
    stdout_summary["out_path"] = str(out_path)
    print(json.dumps(stdout_summary, indent=2))
    return 0 if result["valid"] else 1


if __name__ == "__main__":
    sys.exit(main())
