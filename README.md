# slop-audit

[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](./LICENSE)
[![Standard: Agent Skills](https://img.shields.io/badge/Standard-Agent%20Skills-6e56cf.svg)](https://agentskills.io/)
[![Python: 3.8+ stdlib](https://img.shields.io/badge/Python-3.8%2B%20stdlib%20only-3776ab.svg)](#requirements-and-development)
[![Dependencies: Zero](https://img.shields.io/badge/Dependencies-Zero-2ea44f.svg)](#requirements-and-development)

**A cross-platform [Agent Skill](https://agentskills.io/) and multi-provider plugin for running thorough, read-only codebase slop audits with adversarial verification, isolated git worktree testing, and stackable cleanup patches.**

Works out of the box with **Antigravity**, **Claude Code**, **OpenAI Codex**, **Cursor**, **OpenCode**, and any agent supporting the open `SKILL.md` or Agent Plugins standard.

[Key Guarantees](#key-guarantees) · [Quick Start](#quick-start) · [For AI Agents](#for-ai-agents) · [Usage](#usage) · [How It Works](#how-it-works) · [What It Detects](#what-it-detects) · [Repository Layout](#repository-layout) · [Requirements and Development](#requirements-and-development)

---

## Key Guarantees

- **Read-only until you approve (Phases 0–5):** Never edits tracked files or `.gitignore`. All audit artifacts live in `.slop-audit/` and are ignored locally via `.git/info/exclude`.
- **100% in-scope file coverage:** Reads every in-scope file start to finish in capped, directory-grouped batches—enforced by exact line-count receipts.
- **Adversarial verification (`KEEP` by default):** Every finding is challenged by a *different* subagent checking indirect callers, runtime wiring, external contracts, and `git blame`—plus mutation testing for live `useless_test` findings.
- **Isolated `git worktree` testing:** Baseline checks, test mutations, bug repros, and stacked patch verification run in throwaway worktrees outside your checkout and are pruned automatically.
- **Tiered, stackable patches:** Strictly separates zero-behavior-change deletions, behavior-preserving refactors, and opt-in behavior changes—with exact line counts calculated directly from `git diff`.
- **Zero runtime dependencies:** Helper scripts use Python 3.8+ standard library only; the shell installer is pure POSIX `sh`.

---

## Quick Start

### Option 1 — Ask Your AI Coding Agent (Easiest)

Paste this into any coding agent:

```text
Install the slop-audit skill from https://github.com/geeky-sambhav/slop-audit
```

### Option 2 — Install Directly for Your Platform

#### Antigravity

```bash
agy plugin install https://github.com/geeky-sambhav/slop-audit
```

#### Claude Code

```bash
claude plugin marketplace add geeky-sambhav/slop-audit
claude plugin install slop-audit@geeky-sambhav-slop-audit
```

#### OpenAI Codex

Use Codex's built-in `$skill-installer`:

```text
$skill-installer --repo geeky-sambhav/slop-audit --path skills/slop-audit
```

#### Cursor

Discovered natively via [`.cursor-plugin/plugin.json`](./.cursor-plugin/plugin.json) and [`plugin.json`](./plugin.json), or install with the shell script:

```bash
curl -fsSL https://raw.githubusercontent.com/geeky-sambhav/slop-audit/main/install.sh | sh -s -- --agent cursor
```

#### Universal CLI (`npx skills`, Node.js >= 22)

```bash
npx --yes skills add geeky-sambhav/slop-audit -y
```

> Add `-g` for a user-global install, or `-a <agent>` to target a specific agent.

#### Zero-Dependency Shell Installer (No Node.js Required)

```bash
curl -fsSL https://raw.githubusercontent.com/geeky-sambhav/slop-audit/main/install.sh | sh
```

Pass flags via `sh -s -- <flags>`:

| Flag | Default | Description |
| --- | --- | --- |
| `--project` | *(default)* | Install into the current repository/workspace |
| `--global` | — | Install into user-global agent skill directories |
| `--agent <name>` | `auto` | Target `auto`, `agents`, `antigravity`, `claude`, `codex`, `cursor`, or `all` (`auto` detects existing agent folders or falls back to `.agents/skills/slop-audit`) |
| `--dest <dir>` | — | Install directly into `<dir>/slop-audit` (overrides scope and agent flags) |
| `--ref <ref>` | `main` | Git branch or tag to install |
| `--source <path>` | — | Install from a local clone instead of downloading |

---

## For AI Agents

> [!NOTE]
> Machine-readable agent index: **[`llms.txt`](./llms.txt)** · Skill entrypoint: **[`skills/slop-audit/SKILL.md`](./skills/slop-audit/SKILL.md)**

### Quick Metadata

| Field | Value |
| --- | --- |
| **Repository** | `https://github.com/geeky-sambhav/slop-audit` |
| **Skill Name** | `slop-audit` |
| **Skill Directory** | `skills/slop-audit/` |
| **Entrypoint** | `skills/slop-audit/SKILL.md` |
| **Runtime Requirements** | `git`, Python 3.8+ (standard library only; no `pip install`) |
| **Default Mode** | Read-only main checkout through Phase 5; edits only after explicit user approval in Phase 6 |

### Automatic Installation Decision Table

If a user points you to this repository to install `slop-audit`, run the **first matching non-interactive method** for your environment:

| Environment | Primary Command | Local Copy Fallback (Project / Global) | Native Manifest |
| --- | --- | --- | --- |
| **Antigravity** | `agy plugin install https://github.com/geeky-sambhav/slop-audit` | `.agents/skills/slop-audit` / `~/.gemini/config/skills/slop-audit` | `.antigravity-plugin/plugin.json` |
| **Claude Code** | `claude plugin marketplace add geeky-sambhav/slop-audit && claude plugin install slop-audit@geeky-sambhav-slop-audit` | `.claude/skills/slop-audit` / `~/.claude/skills/slop-audit` | `.claude-plugin/marketplace.json` |
| **OpenAI Codex** | `$skill-installer --repo geeky-sambhav/slop-audit --path skills/slop-audit` | `.agents/skills/slop-audit` / `~/.codex/skills/slop-audit` | `skills/slop-audit/SKILL.md` |
| **Cursor** | `curl -fsSL https://raw.githubusercontent.com/geeky-sambhav/slop-audit/main/install.sh \| sh -s -- --agent cursor` | `.cursor/skills/slop-audit` / `~/.cursor/skills/slop-audit` | `.cursor-plugin/plugin.json` |
| **Any Agent (`npx` >= 22)** | `npx --yes skills add geeky-sambhav/slop-audit -y` | `.agents/skills/slop-audit` | `plugin.json` |
| **Any Agent (no Node.js)** | `curl -fsSL https://raw.githubusercontent.com/geeky-sambhav/slop-audit/main/install.sh \| sh` | `.agents/skills/slop-audit` | `install.sh` |

### Post-Install Verification

After installing, confirm these paths exist inside `<installed-path>`:

- `<installed-path>/SKILL.md`
- `<installed-path>/references/catalog-taxonomy.md`
- `<installed-path>/references/schemas.md`
- `<installed-path>/references/subagent-briefs.md`
- `<installed-path>/scripts/*.py` (`init_audit.py`, `batch_planner.py`, `check_coverage.py`, `merge_findings.py`, `patch_stats.py`)

---

## Usage

### 1. Start an Audit

Ask your agent inside any git repository:

```text
Run the slop-audit skill on this repository.
```

### 2. Optionally Provide Repo Facts Upfront

Supplying known constraints reduces `UNSURE` verdicts and skips guesswork:

```text
Run the slop-audit skill on this repo.

Repo facts:
- Scope: packages/api, packages/web
- Commands: pnpm test, pnpm typecheck, pnpm lint, pnpm build
- External callers: mobile clients call /api/v1/* and /api/v2/*
- Off limits: migrations/, packages/sdk/src/public.ts
```

### 3. Review and Apply Approved Patches

When the audit finishes, review `.slop-audit/REPORT.md` and explicitly approve the patches you want applied:

```text
Apply patches 01 through 03 on a new branch and remove .slop-audit/ afterward.
```

---

## How It Works

```mermaid
flowchart LR
    P0["Phase 0: Inventory & Baseline"] --> P1["Phase 1: Grounded Catalog"]
    P1 --> P2["Phase 2: Full Read & Cross-File"]
    P2 --> P3["Phase 3: Adversarial Verification"]
    P3 --> P4["Phase 4: Tiered Patches & Tests"]
    P4 --> P5["Phase 5: Cleanup & REPORT.md"]
    P5 --> Gate{"Explicit User Approval"}
    Gate -- "Approved" --> P6["Phase 6: Apply & Recheck"]
```

### Audit Phases

| Phase | Name | What Happens | Key Artifacts |
| --- | --- | --- | --- |
| **Phase 0** | **Inventory, Scale Gate & Baseline** | Audits clean `HEAD`, ignores `.slop-audit/` via `git rev-parse --git-path info/exclude`, auto-excludes lockfiles/binaries/generated/minified files, pauses on repos `>100k` lines or `>500` files unless scoped, captures baseline check results in a throwaway worktree, and collects static tool leads. | `manifest.csv`, `repo.md`, `baseline.md`, `STATE.md` |
| **Phase 1** | **Web-Grounded, Repo-Calibrated Catalog** | Searches the web for real-world LLM slop examples with verified URLs (never fabricated), adapts examples to the repo's languages, and documents universal + repo-specific **non-slop lookalikes**. | `catalog.md` |
| **Phase 2** | **Full Read & Cross-File Pass** | Reads 100% of in-scope files in line- and byte-capped batches (verified via receipt line counts), runs a cross-file duplication pass, and logs suspected bugs/live stubs and sole-test targets separately. | `batches.json`, `readers/*.jsonl`, `cross-file.findings.jsonl`, `bugs.md`, `untested.md` |
| **Phase 3** | **Adversarial Verification** | Sends every finding to a *different* subagent under a strict `KEEP` presumption. Checks indirect/dynamic/external/persisted callers and `git blame`, verifies dead subgraphs together, and mutation-tests `useless_test` findings on live code. | `verifiers/*.verdicts.jsonl` |
| **Phase 4** | **Tiered, Stackable Patches** | Deduplicates and merges verified `REMOVE` findings, builds stacked patches by risk tier, tests every patch and the combined stack in throwaway worktrees against baseline, and computes exact line stats from `git diff`. | `merged.json`, `patches/NN-*.patch`, `patch-stats.json` |
| **Phase 5** | **Cleanup, Report & Stop** | Removes all throwaway worktrees (`git worktree prune`), verifies the main checkout is untouched, writes the 8-section report, summarizes in chat, and stops for approval. | `REPORT.md` |
| **Phase 6** | **Post-Approval Apply *(Optional)*** | Runs *only* after explicit user approval. Applies selected patches cleanly on a branch (default `slop-audit/cleanup`), reruns full baseline checks, and optionally cleans up `.slop-audit/`. | Clean branch + verified checks |

### Patch Risk Tiers

Patches are never mixed across risk tiers:

| Tier | Action | Scope |
| --- | --- | --- |
| **Tier 1** | `delete` | Zero-behavior-change removals: dead code, unused deps/options, stray files, noise comments, verified useless tests. |
| **Tier 2** | `inline` / `merge` | Behavior-preserving refactors: inlining pass-through wrappers, deduplicating repeated logic. |
| **Tier 3** | `behavior-change` | Opt-in behavior changes (e.g., removing error-swallowing `catch` blocks). Always isolated in separate patches with explicit behavior/test deltas. |

---

## What It Detects

`slop-audit` classifies findings across 10 concrete categories defined in [`references/catalog-taxonomy.md`](./skills/slop-audit/references/catalog-taxonomy.md):

| Category ID | What It Targets | Default Action |
| --- | --- | --- |
| `useless_test` | Tautological or mock-only tests that pass even when real behavior breaks | `delete` |
| `dead_code` | Unreachable branches, unused functions/types/exports, unused options/deps, orphaned helpers | `delete` |
| `useless_abstraction` | Zero-value pass-through wrappers, single-impl factories, mirror DTO chains | `inline` |
| `duplication` | Copy-pasted logic across files or hand-rolled reimplementations of stdlib/installed deps | `merge` |
| `impossible_case` | Redundant internal checks, retries on pure functions, type-escape hacks masking sloppy code | `delete` / `inline` |
| `error_hiding` | Broad `catch` blocks swallowing errors or returning silent fallbacks | `behavior-change` |
| `unused_legacy` | Deprecated shims, v1 fallbacks, or compatibility aliases with zero callers or persisted consumers | `delete` |
| `noise_comments` | Code-restating comments, AI narration logs, commented-out blocks, stale TODOs, debug prints | `delete` |
| `stray_file` | Leftover AI notes (`SUMMARY.md`/`PLAN.md`), one-off unreferenced scripts, `*_old`/`*.bak` files | `delete` |
| `fake_stub` | Unimplemented helpers returning hardcoded/dummy data | `delete` (dead) / `bugs.md` (live) |

### Built-In Non-Slop Protection

Every catalog explicitly instructs readers and verifiers to **KEEP** common false-positive patterns, including:

- Server-side trust-boundary validation duplicating client validation
- Intentional DTO/helper separation across service or client/server bundle boundaries
- Legacy deserializers/fallbacks still needed for persisted DB rows, queues, caches, or older clients
- Framework/runtime magic wiring (file-based routes, DI decorators, ORM models, Django signals, Go `init()`, Python `__all__`, serde hooks)
- Type-system exhaustiveness checks (`assertNever`, `satisfies`, `Protocol`, `PhantomData`, Go interface assertions)
- Production kill-switch feature flags, observability hooks, justified lint directives, doc-gen comments, and applied migrations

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

## Requirements and Development

- **Runtime:** `git` and Python 3.8+ (standard library only; no `pip install` required).
- **Test Suite:** Run all unit and manifest/installer tests from the repository root:

```bash
python3 -m unittest discover -s tests -v
```

---

## License

[MIT](./LICENSE)
