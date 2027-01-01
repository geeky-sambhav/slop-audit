# slop-audit

A cross-platform [Agent Skill](https://agentskills.io/) and multi-provider plugin for running thorough, read-only codebase slop audits with adversarial verification, isolated git worktree testing, and stackable cleanup patches.

Works out of the box with **Antigravity**, **Claude Code**, **Codex**, **Cursor**, **OpenCode**, and any agent supporting the open `SKILL.md` or Agent Plugins standard.

---

## Install by Pointing Any Agent at This Repo

You can simply tell your AI coding agent:

> Install the `slop-audit` skill from `https://github.com/geeky-sambhav/slop-audit`

### For AI Agents: Automatic Installation

If a user pointed you to this repository to install `slop-audit`, run the matching non-interactive method for your environment, then verify `<installed-path>/SKILL.md` and `<installed-path>/scripts/*.py` exist:

1. **Antigravity** (native plugin via `.antigravity-plugin/plugin.json`):
   ```bash
   agy plugin install https://github.com/geeky-sambhav/slop-audit
   ```
   *(Or copy `skills/slop-audit/` into `.agents/skills/slop-audit` for the current project, or `~/.gemini/config/skills/slop-audit` globally.)*
2. **Claude Code** (native plugin marketplace via `.claude-plugin/marketplace.json`):
   ```bash
   claude plugin marketplace add geeky-sambhav/slop-audit
   claude plugin install slop-audit@geeky-sambhav-slop-audit
   ```
   *(Or copy `skills/slop-audit/` into `.claude/skills/slop-audit` or `~/.claude/skills/slop-audit`.)*
3. **OpenAI Codex** (built-in `$skill-installer`):
   Install from `--repo geeky-sambhav/slop-audit --path skills/slop-audit` (or copy `skills/slop-audit/` into `.agents/skills/slop-audit` or `~/.codex/skills/slop-audit`).
4. **Cursor** (native manifest via `.cursor-plugin/plugin.json` and root `plugin.json`):
   Copy `skills/slop-audit/` into `.cursor/skills/slop-audit` (project) or `~/.cursor/skills/slop-audit` (global), or run `install.sh --agent cursor`.
5. **Universal CLI (`npx skills`, Node.js >= 22):**
   ```bash
   npx --yes skills add geeky-sambhav/slop-audit -y
   ```
   *(Add `-g` for user-global install, or `-a <agent>` to target a specific agent.)*
6. **Universal zero-dependency shell installer (no Node.js required):**
   ```bash
   curl -fsSL https://raw.githubusercontent.com/geeky-sambhav/slop-audit/main/install.sh | sh
   ```
   Flags supported via `sh -s -- <flags>`:
   - `--project` (default) or `--global`
   - `--agent auto|agents|antigravity|claude|codex|cursor|all` (default: `auto`, detects installed agent directories or falls back to `.agents/skills/slop-audit`)
   - `--dest <dir>` to install directly into a custom skills folder

Machine-readable index for agents: [`llms.txt`](./llms.txt).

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

## Repository Layout

```text
.
├── install.sh                            # Zero-dependency POSIX auto-installer (curl/tar or git)
├── llms.txt                              # Machine-readable agent index & auto-install instructions
├── plugin.json                           # Open Agent Plugins 1.0.0 manifest
├── .antigravity-plugin/plugin.json       # Native Antigravity plugin manifest
├── .claude-plugin/
│   ├── plugin.json                       # Native Claude Code plugin manifest
│   └── marketplace.json                  # Claude Code marketplace catalog
├── .cursor-plugin/plugin.json            # Native Cursor plugin manifest
├── skills/
│   └── slop-audit/
│       ├── SKILL.md                      # Main skill workflow (agentskills.io standard)
│       ├── references/
│       │   ├── catalog-taxonomy.md       # 10 slop categories, web research protocol, lookalikes, tool matrix
│       │   ├── schemas.md                # JSONL & Markdown schemas for .slop-audit/ and REPORT.md
│       │   └── subagent-briefs.md        # Self-contained briefs for Reader, Cross-File, & Verifiers
│       └── scripts/                      # Python 3.8+ standard library only (zero dependencies)
│           ├── init_audit.py             # Git validation, info/exclude, manifest.csv, scale gate, STATE.md
│           ├── batch_planner.py          # Directory-grouped batching with line & byte caps
│           ├── check_coverage.py         # 100% reader receipt & exact line-count verification
│           ├── merge_findings.py         # Schema validation, verdict join, overlap/deps check, tiering
│           └── patch_stats.py            # Exact added/deleted/net line stats directly from .patch files
└── tests/
    ├── test_scripts.py                   # Automated tests for all Python helper scripts
    └── test_install_and_manifests.py     # Automated tests for plugin manifests, SKILL.md, and install.sh
```

---

## Requirements & Development

- **Runtime:** `git` and Python 3.8+ (standard library only; no `pip install` required).
- **Tests:** Run the full test suite from the repository root:

```bash
python3 -m unittest discover -s tests -v
```

## License

[MIT](LICENSE)
