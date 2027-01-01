# slop-audit

A cross-platform [Agent Skill](https://agentskills.io/) for running thorough, read-only codebase slop audits with adversarial verification, isolated git worktree testing, and stackable cleanup patches.

Works with **Antigravity**, **Claude Code**, **Codex**, **Cursor**, **OpenCode**, and any other agent supporting the open `SKILL.md` standard.

---

## What It Does

`slop-audit` guides an AI coding agent through a structured, evidence-first cleanup workflow without modifying a single tracked file until you approve:

1. **Phase 0 — Inventory, Scale Gate, & Baseline:** Audits the clean `HEAD` commit, ignores `.slop-audit/` locally via `git rev-parse --git-path info/exclude` (never touching `.gitignore`), classifies exclusions (lockfiles, binaries, vendored/generated/minified files, huge fixtures/snapshots), pauses on huge repos (`>100k` lines or `>500` files) unless scoped, captures baseline test/typecheck/lint/build results in a throwaway worktree, and gathers static tool leads.
2. **Phase 1 — Web-Grounded, Repo-Calibrated Catalog:** Searches the web for real-world LLM slop examples (PRs, issues, maintainer posts, studies) with verified source links (never fabricated), adapts examples to the target repo's languages, and adds both universal and repo-specific **lookalikes that are NOT slop**.
3. **Phase 2 — Full Read & Cross-File Pass:** Reads 100% of in-scope files start to finish in line- and byte-capped directory batches (enforced by receipt line-count verification), runs a dedicated cross-file duplication pass, and logs suspected bugs/live stubs (`bugs.md`) and sole-test coverage targets (`untested.md`) separately.
4. **Phase 3 — Adversarial Verification:** Sends every finding to a *different* subagent under a strict presumption of `KEEP`. Checks indirect/dynamic/external/persisted callers and `git blame`, verifies dead call-graphs together, and proves `useless_test` findings on live code by mutating the test's claimed contract in a worktree.
5. **Phase 4 — Tiered, Stackable Patches:** Strictly separates **Tier 1 (`delete`)**, **Tier 2 (`inline`/`merge`)**, and opt-in **Tier 3 (`behavior-change`)** patches, verifies each stacked patch and the full combined stack in throwaway worktrees against baseline, and calculates exact line stats directly from `git diff`.
6. **Phase 5 — Cleanup & Report:** Removes all throwaway worktrees, writes `.slop-audit/REPORT.md`, summarizes in chat, and stops for your approval.
7. **Phase 6 — Optional Post-Approval Apply:** Only after you explicitly approve specific patches, applies them cleanly on a branch, reruns baseline checks, and optionally cleans up `.slop-audit/`.

---

## Installation

### Quick install (`npx skills`)

Install into your current project (or add `-g` for user-wide install):

```bash
npx skills add geeky-sambhav/slop-audit
```

Target a specific agent if preferred:

```bash
npx skills add geeky-sambhav/slop-audit -a claude-code
npx skills add geeky-sambhav/slop-audit -a codex
npx skills add geeky-sambhav/slop-audit -a cursor
```

### Manual install (any Agent Skills client)

Copy `skills/slop-audit/` into your agent's skills directory:

- **Cross-agent project convention / Antigravity:** `.agents/skills/slop-audit/`
- **Claude Code:** `.claude/skills/slop-audit/` (project) or `~/.claude/skills/slop-audit/` (global)
- **Codex:** `.agents/skills/slop-audit/` (project) or `~/.agents/skills/slop-audit/` (global)
- **Cursor:** `.cursor/skills/slop-audit/` (project) or `~/.cursor/skills/slop-audit/` (global)

```bash
git clone --depth 1 https://github.com/geeky-sambhav/slop-audit.git /tmp/slop-audit
mkdir -p .agents/skills
cp -R /tmp/slop-audit/skills/slop-audit .agents/skills/slop-audit
rm -rf /tmp/slop-audit
```

---

## Usage

Once installed, ask your agent to run a slop audit on any git repository:

> Run the `slop-audit` skill on this repository.

Optionally supply known repo facts upfront to reduce `UNSURE` items:

```text
Run the slop-audit skill on this repo.

Repo facts:
- Scope: packages/api, packages/web
- Commands: pnpm test, pnpm typecheck, pnpm lint, pnpm build
- External callers: mobile clients call /api/v1/* and /api/v2/*
- Off limits: migrations/, packages/sdk/src/public.ts
```

After reviewing `.slop-audit/REPORT.md`, reply with which patches you want applied (for example: *"Apply patches 01 through 03 on a new branch and remove `.slop-audit/` afterward"*).

---

## Package Structure

```text
skills/slop-audit/
├── SKILL.md                          # Main skill workflow (Agent Skills spec)
├── references/
│   ├── catalog-taxonomy.md           # 10 slop categories, web research protocol, non-slop lookalikes, tool matrix
│   ├── schemas.md                    # JSONL & Markdown schemas for all .slop-audit/ artifacts and REPORT.md
│   └── subagent-briefs.md            # Self-contained briefs for Reader, Cross-File, Adversarial, & Bug Verifiers
└── scripts/                          # Python 3.8+ standard library only (zero external dependencies)
    ├── init_audit.py                 # Git validation, info/exclude, manifest.csv, scale gate, STATE.md
    ├── batch_planner.py              # Directory-grouped batching with line & byte caps
    ├── check_coverage.py             # 100% reader receipt & exact line-count verification
    ├── merge_findings.py             # Schema validation, verdict join, overlap & dependency checks, tiering
    └── patch_stats.py                # Exact added/deleted/net line stats directly from .patch files
```

---

## Requirements & Development

- **Runtime:** `git` and Python 3.8+ (standard library only; no `pip install` required).
- **Tests:** Run the script test suite from the repository root:

```bash
python3 -m unittest -v tests/test_scripts.py
```

## License

[MIT](LICENSE)
