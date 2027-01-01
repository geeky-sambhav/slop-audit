#!/usr/bin/env python3
"""Compute exact added, deleted, and net removed line counts from .patch files.

Parses git unified diffs directly (never estimating from line ranges) and breaks
down totals into source, tests, and config_docs_other, both per patch and
overall.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional

TEST_DIR_SEGMENTS = {"test", "tests", "__tests__", "spec", "specs", "e2e", "integration", "testdata"}
TEST_FILENAME_RE = re.compile(
    r"(?i)(?:^test_.*|.*_test\.[^.]+$|.*\.test\.[^.]+$|.*\.spec\.[^.]+$|.*_spec\.[^.]+$|.*Tests?\.(?:java|kt|cs|swift|m)$|.*Spec\.(?:scala|kt|groovy)$|conftest\.py$)"
)

CONFIG_DOC_EXTENSIONS = {
    ".md", ".mdx", ".rst", ".txt", ".adoc",
    ".json", ".jsonc", ".yaml", ".yml", ".toml", ".ini", ".cfg", ".conf",
    ".properties", ".xml", ".env", ".editorconfig", ".gitignore", ".gitattributes",
    ".dockerignore", ".npmrc", ".nvmrc", ".prettierrc", ".eslintrc", ".browserslistrc",
    ".lock", ".csv", ".tsv", ".svg",
}

CONFIG_DOC_FILENAMES = {
    "dockerfile", "makefile", "justfile", "procfile", "license", "licence",
    "notice", "authors", "changelog", "codeowners", "gemfile", "rakefile",
    "vagrantfile", "jenkinsfile", "brewfile",
}

CONFIG_DOC_DIRS = {"docs", "doc", ".github", ".gitlab", ".circleci", ".vscode", ".idea", "config", "configs"}


def classify_path(posix_path: str) -> str:
    parts = [p.lower() for p in posix_path.split("/")]
    filename = parts[-1]
    dir_parts = set(parts[:-1])
    ext = Path(filename).suffix

    if (dir_parts & TEST_DIR_SEGMENTS) or TEST_FILENAME_RE.match(filename):
        return "tests"

    if (
        (dir_parts & CONFIG_DOC_DIRS)
        or ext in CONFIG_DOC_EXTENSIONS
        or filename in CONFIG_DOC_FILENAMES
        or filename.startswith("dockerfile.")
        or filename.startswith(".env")
    ):
        return "config_docs_other"

    return "source"


def unquote_diff_path(raw: str) -> str:
    s = raw.strip()
    if s.startswith('"') and s.endswith('"'):
        try:
            unescaped = s[1:-1].encode("latin-1").decode("unicode_escape")
            s = unescaped.encode("latin-1").decode("utf-8", errors="replace")
        except Exception:
            s = s[1:-1]
    if s.startswith(("a/", "b/")):
        return s[2:]
    return s


def parse_diff_git_header(line: str) -> Optional[str]:
    rest = line[len("diff --git "):].strip()
    if not rest:
        return None
    if rest.startswith('"'):
        m = re.match(r'^"((?:[^"\\]|\\.)*)"\s+"((?:[^"\\]|\\.)*)"$', rest)
        if m:
            return unquote_diff_path('"' + m.group(2) + '"')
    parts = rest.split(" b/", 1)
    if len(parts) == 2:
        return unquote_diff_path("b/" + parts[1])
    tokens = rest.split()
    return unquote_diff_path(tokens[-1]) if tokens else None


def parse_patch_file(patch_path: Path) -> Dict[str, Any]:
    files: Dict[str, Dict[str, Any]] = {}
    current_path: Optional[str] = None
    old_path: Optional[str] = None
    current_registered = False
    in_hunk = False

    def ensure_file(p: str) -> Dict[str, Any]:
        nonlocal current_registered
        current_registered = True
        if p not in files:
            files[p] = {
                "path": p,
                "bucket": classify_path(p),
                "added": 0,
                "deleted": 0,
                "net_removed": 0,
                "binary": False,
            }
        return files[p]

    def finalize_pending() -> None:
        if current_path and not current_registered:
            ensure_file(current_path)

    with patch_path.open("r", encoding="utf-8", errors="replace") as fh:
        for raw_line in fh:
            line = raw_line.rstrip("\r\n")
            if line.startswith("diff --git "):
                finalize_pending()
                current_path = parse_diff_git_header(line)
                old_path = current_path
                current_registered = False
                in_hunk = False
                continue
            if line.startswith("--- "):
                in_hunk = False
                candidate = line[4:].split("\t", 1)[0].strip()
                if candidate != "/dev/null":
                    old_path = unquote_diff_path(candidate)
                continue
            if line.startswith("+++ "):
                in_hunk = False
                candidate = line[4:].split("\t", 1)[0].strip()
                if candidate == "/dev/null":
                    if old_path:
                        current_path = old_path
                else:
                    current_path = unquote_diff_path(candidate)
                if current_path:
                    ensure_file(current_path)
                continue
            if line.startswith("@@ "):
                in_hunk = True
                continue
            if line.startswith("Binary files "):
                if current_path:
                    ensure_file(current_path)["binary"] = True
                continue

            if not in_hunk or not current_path:
                continue

            if line.startswith("+"):
                ensure_file(current_path)["added"] += 1
            elif line.startswith("-"):
                ensure_file(current_path)["deleted"] += 1
            elif line.startswith("\\ No newline"):
                continue

    finalize_pending()

    buckets: Dict[str, Dict[str, int]] = {
        "source": {"added": 0, "deleted": 0, "net_removed": 0, "files": 0},
        "tests": {"added": 0, "deleted": 0, "net_removed": 0, "files": 0},
        "config_docs_other": {"added": 0, "deleted": 0, "net_removed": 0, "files": 0},
    }
    total_added = 0
    total_deleted = 0

    for entry in files.values():
        entry["net_removed"] = entry["deleted"] - entry["added"]
        b = buckets[entry["bucket"]]
        b["added"] += entry["added"]
        b["deleted"] += entry["deleted"]
        b["net_removed"] += entry["net_removed"]
        b["files"] += 1
        total_added += entry["added"]
        total_deleted += entry["deleted"]

    return {
        "patch": patch_path.name,
        "files_touched": len(files),
        "added": total_added,
        "deleted": total_deleted,
        "net_removed": total_deleted - total_added,
        "by_bucket": buckets,
        "files": sorted(files.values(), key=lambda x: x["path"]),
    }


def render_markdown_table(totals: Dict[str, Any]) -> str:
    rows = [
        "| Bucket | Files | Added | Deleted | Net Removed |",
        "| --- | ---: | ---: | ---: | ---: |",
    ]
    labels = [
        ("source", "Source"),
        ("tests", "Tests"),
        ("config_docs_other", "Config / Docs / Other"),
    ]
    for key, label in labels:
        b = totals["by_bucket"][key]
        rows.append(f"| {label} | {b['files']} | {b['added']} | {b['deleted']} | {b['net_removed']} |")
    rows.append(
        f"| **Total** | **{totals['unique_files_touched']}** | **{totals['added']}** | **{totals['deleted']}** | **{totals['net_removed']}** |"
    )
    return "\n".join(rows)


def main() -> int:
    parser = argparse.ArgumentParser(description="Compute exact line-count statistics from verified .patch files.")
    parser.add_argument("--patches-dir", required=True, help="Directory containing *.patch files")
    parser.add_argument("--json-out", help="Optional path to write full JSON stats")
    parser.add_argument("--markdown", action="store_true", help="Print Markdown summary table instead of JSON")
    args = parser.parse_args()

    patches_dir = Path(args.patches_dir)
    if not patches_dir.exists():
        print(json.dumps({"error": f"Patches directory not found: {patches_dir}"}))
        return 1

    patch_files = sorted(patches_dir.glob("*.patch"))
    per_patch: List[Dict[str, Any]] = []
    agg_buckets: Dict[str, Dict[str, Any]] = {
        "source": {"added": 0, "deleted": 0, "net_removed": 0, "_files": set()},
        "tests": {"added": 0, "deleted": 0, "net_removed": 0, "_files": set()},
        "config_docs_other": {"added": 0, "deleted": 0, "net_removed": 0, "_files": set()},
    }
    all_files = set()
    total_added = 0
    total_deleted = 0

    for pf in patch_files:
        info = parse_patch_file(pf)
        per_patch.append(info)
        total_added += info["added"]
        total_deleted += info["deleted"]
        for f in info["files"]:
            all_files.add(f["path"])
            b = agg_buckets[f["bucket"]]
            b["added"] += f["added"]
            b["deleted"] += f["deleted"]
            b["net_removed"] += f["net_removed"]
            b["_files"].add(f["path"])

    totals = {
        "patch_count": len(patch_files),
        "unique_files_touched": len(all_files),
        "added": total_added,
        "deleted": total_deleted,
        "net_removed": total_deleted - total_added,
        "by_bucket": {
            k: {
                "files": len(v["_files"]),
                "added": v["added"],
                "deleted": v["deleted"],
                "net_removed": v["net_removed"],
            }
            for k, v in agg_buckets.items()
        },
    }

    report = {
        "totals": totals,
        "markdown_table": render_markdown_table(totals),
        "patches": per_patch,
    }

    if args.json_out:
        out_path = Path(args.json_out)
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")

    if args.markdown:
        print(report["markdown_table"])
    else:
        print(json.dumps(report, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
