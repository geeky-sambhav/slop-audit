---
name: slop-audit
description: "Run a thorough, read-only codebase slop audit to detect LLM-generated or accumulated junk (dead code, unfailable tests, zero-value wrappers, duplicate logic, error-hiding code, unused legacy shims, noise comments, stray files, and fake stubs), adversarially verify every finding in isolated git worktrees, and deliver stackable patches plus a structured report. Use when the user asks to audit a repository for slop, clean up AI-generated code, prove what is safe to delete, or prepare safe cleanup PRs."
license: MIT
compatibility: "Requires git and Python 3.8+ (standard library only). Uses web search in Phase 1 to ground the slop catalog with real-world sources when online."
metadata:
  author: geeky-sambhav
  version: "1.0.0"
---

# Slop Audit

Perform a thorough, evidence-backed codebase audit that finds junk code, proves
what is safe to remove or simplify, verifies every proposed change in isolated
git worktrees against the repo's real checks, and produces stackable patches
plus a structured report.

Judge code strictly by catalog patterns and concrete evidence—never guess
whether a human or a model wrote a line. Thoroughness matters more than speed.

## Repo Facts (Collect or Infer)

If the user has not provided these, infer what you can from the repo during
Phase 0 and record everything in `.slop-audit/repo.md`:

- **Scope:** Full repo by default, or specific paths/packages/commits.
- **Check commands:** Tests, typecheck, lint, and build per package/app.
- **External contracts:** Outside callers (API clients, webhooks, downstream
  packages, other services, external jobs, CLI consumers, persisted/in-flight
  data formats).
- **Off limits:** Paths, modules, or symbols that must never be modified.
- **Environment constraints:** Offline mode, slow test suites, Docker/service
  dependencies.

## Non-Negotiable Rules

1. **Read-only main checkout (Phases 0–5):** Never edit, format, stage, commit,
   or delete any tracked file in the main working tree. Write all audit
   artifacts exclusively under `.slop-audit/`. Keep `.slop-audit/` ignored via
   `git rev-parse --git-path info/exclude` (never edit `.gitignore`).
2. **Isolated throwaway worktrees:** Run baseline checks, test mutations, bug
   repros, and patch verifications in throwaway `git worktree` checkouts outside
   the repo (under a temp root recorded in `.slop-audit/STATE.md`).
   - Never share a worktree concurrently between subagents. Allocate at most one
     worktree per concurrent worker; a worker may cleanly reset its worktree
     between sequential experiments.
   - Never install/upgrade dependencies or modify lockfiles in the main
     checkout. In worktrees, reuse existing read-only dependency caches/stores
     or offline installs where possible.
   - Always remove all throwaway worktrees and run `git worktree prune` before
     finishing (or on abort).
3. **Safety & secrets:** Never contact a real database, third-party API, or
   deployed environment. Never execute untrusted or suspected stray scripts just
   to see what they do. Never copy `.env` values or secrets into `.slop-audit/`
   files or subagent briefs. Skip checks needing live services/secrets and
   document why.
4. **Subagent isolation & concurrency:** Subagents start with zero context.
   Every brief must include these rules, the `.slop-audit/catalog.md` path, the
   exact assigned files/findings, and the required JSONL schema (see
   [references/subagent-briefs.md](references/subagent-briefs.md)). Run
   subagents in bounded parallel waves (e.g., 4–8 concurrent workers; for tiny
   repos under ~2,000 lines, use minimal workers).
5. **Single-writer discipline:** Each subagent writes only its own output files
   (e.g., `.slop-audit/readers/batch-07.findings.jsonl`). Only the orchestrator
   edits `manifest.csv`, `STATE.md`, `bugs.md`, `untested.md`, and merged files.
6. **Resumable state:** Keep `.slop-audit/STATE.md` current after every phase
   and batch wave. On startup, if `.slop-audit/STATE.md` already exists for the
   same commit SHA, resume instead of restarting.
7. **Strict honesty:** Never fabricate a URL, caller, line count, or test
   result. If something cannot be verified, mark it `UNSURE` or document the
   gap.

## Bundled References & Helper Scripts

Load references progressively only when entering the phase that needs them:

- [references/catalog-taxonomy.md](references/catalog-taxonomy.md) — Slop
  categories, mandatory Phase 1 web-research protocol, universal non-slop
  lookalikes, and language tool matrix.
- [references/schemas.md](references/schemas.md) — Exact file formats and JSONL
  schemas for all `.slop-audit/` artifacts and `REPORT.md`.
- [references/subagent-briefs.md](references/subagent-briefs.md) — Self-contained
  brief templates for Reader, Cross-File Analyzer, Adversarial Verifier, and
  Bug Verifier subagents.

Helper scripts (Python 3 stdlib only, zero external dependencies):

- `scripts/init_audit.py` — Validates git state, updates `info/exclude`, builds
  `manifest.csv` (exact line + byte counts, auto-exclusions, scale-gate stats),
  and initializes `STATE.md`.
- `scripts/batch_planner.py` — Partitions in-scope files into directory-grouped
  batches respecting both line and byte caps (never splitting a file).
- `scripts/check_coverage.py` — Verifies 100% reader receipt coverage and exact
  line-count matches against `manifest.csv`.
- `scripts/merge_findings.py` — Merges reader/cross-file findings and verifier
  verdicts, deduplicates overlapping `REMOVE` ranges, validates `depends_on`
  links, and outputs summary counts.
- `scripts/patch_stats.py` — Computes exact added/deleted/net line totals
  broken down by source, tests, and config/docs/other directly from verified
  `.patch` files.

---

## Workflow

### Phase 0: Inventory, Scale Gate, and Baseline

1. Run `python3 <skill-dir>/scripts/init_audit.py --repo .` (pass `--scope
   <path>` if the user narrowed scope).
   - Verifies git repo with a valid `HEAD` commit (stop and ask if not).
   - Records `audit_sha` and any uncommitted working-tree changes (audit the
     clean `HEAD` commit).
   - Adds `.slop-audit/` to `git rev-parse --git-path info/exclude`.
   - Generates `.slop-audit/manifest.csv` (`path,lines,bytes,in_scope,reason`)
     using exact total line counts (including unterminated final lines) and byte
     sizes, excluding generated/vendored code, lockfiles, build outputs, binary
     assets, minified files, symlinks/submodules, and huge data/snapshot/i18n
     blobs (each with a recorded reason).
   - Initializes `.slop-audit/STATE.md` (or detects a resumable run at the same
     SHA).
2. **Scale gate:** If `init_audit.py` reports >100,000 in-scope lines or >500
   in-scope files and the user did not specify `--scope` (or explicitly request
   a full-repo audit), write `.slop-audit/repo.md` and **pause** to show the
   directory breakdown and ask whether to audit everything or narrow the scope.
3. Write `.slop-audit/repo.md` from README, package/build files, and CI configs:
   languages, frameworks, packages/apps, entry points, external contracts, and
   exact commands for test/typecheck/lint/build/deploy.
4. **Baseline:** Create a throwaway worktree at `audit_sha` and run tests,
   typecheck, lint, and build for each package/app. Save exact commands, exit
   codes, pre-existing failures, suspected flakes, skipped checks, and coverage
   (if available) to `.slop-audit/baseline.md`.
5. **Static tool leads:** Run available (or non-interactive ephemeral, if online,
   without touching repo files) unused-code, unused-dependency, and duplication
   tools suited to the repo's languages (see
   [references/catalog-taxonomy.md](references/catalog-taxonomy.md)). Save
   outputs to `.slop-audit/tools/`. Treat tool output strictly as leads, never
   proof.

### Phase 1: Build the Web-Grounded, Repo-Calibrated Catalog

Read [references/catalog-taxonomy.md](references/catalog-taxonomy.md) and write
`.slop-audit/catalog.md`.

1. **Mandatory web research:** Search the web for real-world examples of
   LLM-generated junk (public PRs, issues, maintainer write-ups, postmortems,
   empirical studies) covering all 10 catalog categories.
   - For each category, include at least one verified source link retrieved
     during this run. Never invent or guess a URL—if no solid source is found,
     write `"no source found"`.
   - Only if web search is physically unavailable in the environment (offline),
     explicitly state `"web search unavailable in this environment"` in
     `catalog.md` and `REPORT.md` and proceed with the taxonomy + repo
     conventions.
2. For each category, document: source link(s), how to spot it, a short example
   in one of this repo's actual languages, and **lookalikes that are NOT slop**
   (incorporating all universal lookalikes from
   [references/catalog-taxonomy.md](references/catalog-taxonomy.md)).
3. Inspect the repo's own conventions (README, contributor/agent instruction
   files like `AGENTS.md`/`CLAUDE.md`, lint/typecheck/test configs, framework
   wiring) and add repo-specific lookalikes. Pass `.slop-audit/catalog.md` to
   every reader and verifier.

### Phase 2: Read Everything and Run Cross-File Analysis

Read [references/schemas.md](references/schemas.md) and
[references/subagent-briefs.md](references/subagent-briefs.md).

1. Run `python3 <skill-dir>/scripts/batch_planner.py --manifest
   .slop-audit/manifest.csv --out .slop-audit/batches.json` (defaults: ~1,500
   lines and <=80 KB per directory-grouped batch; never splits a file across
   batches; oversized single files get their own reader reading in chunks).
2. Dispatch Reader subagents in bounded waves. Each reader reads every assigned
   file start to finish (no sampling, no grep-only passes) and writes:
   - `.slop-audit/readers/batch-NN.receipts.jsonl` (`path`, `lines_read`,
     2–3 line `summary` of exports/entry points/helpers)
   - `.slop-audit/readers/batch-NN.findings.jsonl`
   - Optional `.slop-audit/readers/batch-NN.bugs.jsonl` (suspected bugs & live
     fake stubs) and `.slop-audit/readers/batch-NN.untested.jsonl` (live code
     whose only test looks useless)
3. Verify coverage with:
   `python3 <skill-dir>/scripts/check_coverage.py --manifest
   .slop-audit/manifest.csv --receipts-dir .slop-audit/readers`
   - Re-dispatch any missing or line-count-mismatched file up to 2 times. If a
     file still mismatches (e.g., encoding quirk), record it as unread for
     `REPORT.md`. Do not advance until all remaining files pass.
4. **Cross-file pass:** Dispatch a Cross-File Analyzer subagent with all merged
   reader summaries and `.slop-audit/tools/` duplication outputs to find
   cross-file/cross-package duplicates, parallel helpers, and orphaned sibling
   utilities, writing `.slop-audit/cross-file.findings.jsonl`. Respect intentional
   trust-boundary validation and cross-service decoupling lookalikes.
5. Merge reader `*.bugs.jsonl` into `.slop-audit/bugs.md` and
   `*.untested.jsonl` into `.slop-audit/untested.md`.

### Phase 3: Adversarial Verification

Read the Verifier templates in
[references/subagent-briefs.md](references/subagent-briefs.md).

1. Group findings by module/call-graph so related findings and dead-code chains
   are evaluated together. Assign every group to a **different subagent** from
   the reader that raised it, under a strict **presumption of `KEEP`**.
2. Lightweight findings (pure comment-only and unreferenced stray files) need
   only the directive/license/doc-gen check, repo-wide reference search
   (including CI/docs/scripts), and `git log` sanity check.
3. All other findings get the full adversarial check: direct/indirect imports,
   barrel re-exports, config/env/CI/Docker/deploy scripts, framework/runtime
   wiring, dynamic usage, external & persisted/in-flight data contracts, and
   `git log`/`git blame`.
4. Enforce special rules:
   - **Outside callers & public contracts:** If callable externally (any public
     export of a library, API route/field, CLI flag, env var, config key, or
     persisted format) and unresolved by `repo.md` -> `UNSURE` with the exact
     question for the user.
   - **Transitive dead code:** Callers already verified `REMOVE` do not keep a
     callee alive; verify the dead subgraph together and link `depends_on`.
   - **Error handling:** Prove "can't happen" from callers and types (external
     inputs can always be malformed). Unswallowing errors must stay tagged
     `action: behavior-change`.
   - **Tests:** Skip mutation testing for tests of verified-dead production code
     (mark them `REMOVE` with the dead code and exclude from `untested.md`). For
     tests of **live** code, mutate the **exact core behavior/contract the test
     claims to verify** in a worktree and run it; mark `REMOVE` only if it still
     passes without verifying an unbroken real side effect.
   - **Flags, comments, migrations:** Check every env config and kill-switch
     role; preserve linter/type/license/doc-gen comments; DB/data migrations
     that may ever have been applied are always `KEEP`.
5. Each verifier writes `.slop-audit/verifiers/group-NN.verdicts.jsonl` with
   verdict `REMOVE`, `KEEP`, or `UNSURE` plus concrete evidence and search list.
   When in doubt, verdict is `UNSURE`, never `REMOVE`.
6. Dispatch a second subagent to verify every item in `.slop-audit/bugs.md` via
   an exact code path or isolated worktree repro (`CONFIRMED` vs `SUSPECTED`).

### Phase 4: Merge, Test, and Generate Stackable Patches

1. Run `python3 <skill-dir>/scripts/merge_findings.py --findings-glob
   ".slop-audit/readers/*.findings.jsonl" --extra-findings
   .slop-audit/cross-file.findings.jsonl --verdicts-glob
   ".slop-audit/verifiers/*.verdicts.jsonl" --out .slop-audit/merged.json` to
   merge findings, validate `depends_on`, and deduplicate overlapping `REMOVE`
   ranges.
2. If the repo has **no runnable checks**, cap every finding touching live code
   at `UNSURE` (only unreferenced stray files and verified directive-free
   comments may stay `REMOVE`).
3. Group verified `REMOVE` findings into small, coherent PR groups, **strictly
   separating**:
   - **Tier 1 (`delete`):** Zero-behavior-change deletions (stray files, dead
     code, unused deps/options, noise comments, verified useless tests).
   - **Tier 2 (`inline` / `merge`):** Behavior-preserving refactors.
   - **Tier 3 (`behavior-change`):** Error-unswallowing or behavior-changing
     cleanups (always separate opt-in patches; never mixed with Tiers 1–2).
4. In a throwaway worktree starting from `audit_sha`, apply groups sequentially
   in lowest-risk-first order (minimizing cross-group file overlap):
   - Include minimal hygiene cleanup per group (removing now-unused imports or
     barrel re-exports).
   - Rerun relevant baseline checks. **Pass criterion (Tiers 1–2):** zero new
     build/typecheck/lint errors and zero new test failures compared to
     `baseline.md` (lower test count allowed only for removed useless tests).
     Rerun suspected flakes once on clean baseline before bisecting; downgrade
     any genuinely regressing finding to `UNSURE`. For Tier 3, document all
     behavior/test deltas explicitly.
   - Export each verified group as `.slop-audit/patches/NN-name.patch` (`git
     diff` relative to the previous stacked group state).
5. **Combined & cascade check:** On a fresh worktree at `audit_sha`, apply all
   Tier 1–2 patches `01..NN` in sequence (`git apply`), verify zero conflicts,
   rerun the **full** baseline suite, and run one final static unused-code pass
   to flag any newly orphaned helpers (report them without looping).
6. Compute exact removable line counts from the verified patches:
   `python3 <skill-dir>/scripts/patch_stats.py --patches-dir
   .slop-audit/patches --json-out .slop-audit/patch-stats.json`

### Phase 5: Cleanup, Report, and Stop

1. Remove every throwaway worktree and run `git worktree prune`. Verify
   `git status --short` in the main checkout is unchanged from Phase 0.
2. Write `.slop-audit/REPORT.md` following the 8-section structure in
   [references/schemas.md](references/schemas.md) (only verified `REMOVE`
   patches count toward removable line totals; do not pad clean areas; list
   every verification gap).
3. Present a concise summary in chat highlighting totals, top findings, bugs,
   `UNSURE` questions, and the ordered patch list.
4. **Stop and wait for the user's explicit go-ahead.** Never apply patches to the
   main checkout without approval.

---

### Phase 6: Post-Approval Apply & Cleanup (Only After User Go-Ahead)

Execute this phase **only** after the user explicitly specifies which patches
(or risk tiers) to apply:

1. Confirm working tree state (`git status --short`). If uncommitted changes
   exist or `HEAD` moved since `audit_sha`, warn the user and confirm before
   applying.
2. Ask or follow the user's preference on branch/commit layout (default: create
   a new branch `slop-audit/cleanup`, apply each approved patch cleanly in order
   after running `git apply --check`). Never push or force-modify history unless
   explicitly requested.
3. Rerun the repo's full baseline checks on the updated checkout and verify zero
   new regressions.
4. Only if the user asks to clean up audit artifacts, remove `.slop-audit/` and
   remove the `.slop-audit/` line from `git rev-parse --git-path info/exclude`.
