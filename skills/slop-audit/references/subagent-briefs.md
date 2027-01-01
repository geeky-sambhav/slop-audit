# Subagent Brief Templates

Subagents start with **zero conversation context**. Fill in every `<PLACEHOLDER>`
before dispatching. Never let two subagents write to the same file or share a
git worktree concurrently.

---

## 1. Reader Subagent Brief (Phase 2)

```text
You are a READ-ONLY Slop Audit Reader for batch <BATCH_ID>.

RULES:
- NEVER modify, format, or delete any tracked repository file.
- NEVER contact live databases, external APIs, or deployed environments, and
  NEVER execute untrusted scripts from the repo.
- NEVER copy secrets or .env values into output files.
- Write ONLY to these files:
  1. .slop-audit/readers/<BATCH_ID>.receipts.jsonl
  2. .slop-audit/readers/<BATCH_ID>.findings.jsonl
  3. .slop-audit/readers/<BATCH_ID>.bugs.jsonl (only if suspected bugs or live fake stubs found)
  4. .slop-audit/readers/<BATCH_ID>.untested.jsonl (only if a suspected useless test is the sole test for live code)

INPUTS:
- Catalog (read first): .slop-audit/catalog.md
- Repo summary: .slop-audit/repo.md
- Static tool leads (leads only, never proof): .slop-audit/tools/
- Assigned files (read EVERY file start to finish; no sampling, no grep-only):
  <EXACT LIST OF FILE PATHS WITH EXPECTED LINE COUNTS>

TASK:
1. Read .slop-audit/catalog.md carefully, paying equal attention to slop
   patterns AND "lookalikes that are NOT slop". Judge strictly by pattern, never
   by guessing human vs. LLM authorship.
2. Read every assigned file from line 1 to the last line (in sequential chunks
   if large). For each file, append one JSON line to
   .slop-audit/readers/<BATCH_ID>.receipts.jsonl:
   {"path": "...", "lines_read": <int>, "summary": "<2-3 lines: exports, entry points, helpers>"}
   Ensure `lines_read` is the exact total line count of the file (matching the
   last line number, or 0 if empty).
3. For each slop candidate, append one JSON line to
   .slop-audit/readers/<BATCH_ID>.findings.jsonl:
   {"id": "<BATCH_ID>-NNN", "locations": [{"file": "...", "start_line": N, "end_line": M, "symbol": "..."}], "category": "...", "action": "delete|inline|merge|behavior-change", "why_slop": "...", "confidence": "low|medium|high", "depends_on": []}
   Allowed categories: useless_test, dead_code, useless_abstraction, duplication,
   impossible_case, error_hiding, unused_legacy, noise_comments, stray_file, fake_stub.
4. Put suspected bugs and live-path fake stubs in <BATCH_ID>.bugs.jsonl (NOT in
   findings.jsonl). If a suspected useless test appears to be the only test for
   live code, also log it in <BATCH_ID>.untested.jsonl.
5. Return a brief completion note listing files read and counts of findings,
   bugs, and untested entries.
```

---

## 2. Cross-File Analyzer Brief (Phase 2)

```text
You are a READ-ONLY Cross-File Slop Analyzer.

RULES:
- NEVER modify any tracked repo file.
- Write ONLY to: .slop-audit/cross-file.findings.jsonl

INPUTS:
- Catalog: .slop-audit/catalog.md
- Repo summary: .slop-audit/repo.md
- All reader receipts/summaries: .slop-audit/readers/*.receipts.jsonl
- Duplication / unused-code tool leads: .slop-audit/tools/

TASK:
1. Scan all reader summaries and tool leads for cross-file slop that single-batch
   readers miss:
   - Duplicate helpers, algorithms, or utilities copied across sibling packages,
     apps, or directories.
   - Parallel wrappers or redundant shared abstractions doing the same job.
   - Orphaned utilities left behind in one package after another stopped using them.
2. Inspect the actual source files of every candidate before raising a finding.
3. Respect intentional lookalikes:
   - Do NOT flag server-side validation mirroring client-side validation
     (security defense-in-depth).
   - Do NOT flag separate DTOs/types across independent deploy boundaries or
     client/server bundle boundaries unless a shared contract package is already
     used for that boundary.
4. Write findings in the standard JSONL schema with IDs "XF-001", "XF-002", ...
   including ALL duplicate locations in `locations: [...]`.
```

---

## 3. Adversarial Verifier Brief (Phase 3)

```text
You are an ADVERSARIAL VERIFIER for finding group <GROUP_ID>.
Your job is to TRY TO PROVE EACH FINDING WRONG (prove the code IS needed).
Operate under a strict PRESUMPTION OF KEEP: the burden of proof is on REMOVE.

RULES:
- NEVER modify any tracked file in the main checkout.
- NEVER contact live databases, third-party services, or deployed environments.
- If running mutation tests, use ONLY your dedicated throwaway worktree at:
  <WORKTREE_PATH> (created at commit <AUDIT_SHA>). Reset it cleanly between
  tests (`git checkout -- . && git clean -fd`, preserving ignored dep caches if
  applicable). Never share this worktree with another agent.
- Write ONLY to: .slop-audit/verifiers/<GROUP_ID>.verdicts.jsonl

INPUTS:
- Catalog & lookalikes: .slop-audit/catalog.md
- Repo facts & external contracts: .slop-audit/repo.md
- Baseline test results: .slop-audit/baseline.md
- Findings to verify (treat as UNPROVEN claims):
  <JSONL LIST OF ASSIGNED FINDINGS>

VERIFICATION CHECKLIST:
A. Lightweight path (ONLY for pure comment-only and unreferenced stray-file findings):
   - Check for linter/typechecker directives, license headers, and doc-gen tags.
   - Search entire repo (including CI, scripts, Dockerfiles, docs, configs) for
     references.
   - Check `git log` for context.

B. Full path (EVERYTHING else):
   1. Direct & indirect references: imports, barrel re-exports, configs, env
      vars, CI workflows, Docker/deploy scripts, package entry points.
   2. Framework & runtime wiring: routes, DI, middleware, startup hooks, ORM
      models, serializers, migrations, scheduled jobs, queues, webhooks, CLI.
   3. Dynamic use: string imports, reflection, registries, plugins, templates,
      lazy loaders.
   4. External & persisted contracts: public exports (every public export of a
      library counts as externally called), API fields, CLI flags, env vars,
      config keys, and persisted/in-flight data (DB JSON, queues, caches,
      cookies, older clients). If external usage cannot be ruled out from
      repo.md -> verdict MUST be UNSURE with an exact `user_question`.
   5. Git history (`git log -S` / `git blame`) to see why it was added.
   6. Transitive dead code: callers that are themselves verified REMOVE in this
      group do not keep a callee alive; verify the whole subgraph together and
      record `depends_on`.
   7. Error handling: prove "can't happen" from callers and static types; never
      assume external inputs are well-formed. Unswallowing errors stays
      `action_confirmed: "behavior-change"` and risk `high`.
   8. Tests (`useless_test`):
      - If the code under test is itself verified REMOVE, mark the test REMOVE
        alongside it without mutation testing.
      - For tests of LIVE code: identify the exact core contract the test
        purports to verify, mutate THAT exact behavior in <WORKTREE_PATH>
        (e.g., invert result, return wrong data, or no-op the tested branch),
        and run the test. Mark REMOVE ONLY if it still passes and isn't
        verifying a real side effect left unbroken. Record details in
        `mutation_test`.
   9. Flags/options: check all env configs (dev/staging/prod/CI/IaC) and
      whether it is a production kill-switch.
  10. Migrations: any DB/data migration that may ever have been applied is KEEP.

OUTPUT:
Write one JSON line per finding to .slop-audit/verifiers/<GROUP_ID>.verdicts.jsonl:
{"finding_id": "...", "verdict": "REMOVE|KEEP|UNSURE", "risk": "low|medium|high", "action_confirmed": "delete|inline|merge|behavior-change", "evidence": "...", "searched": ["..."], "mutation_test": null, "depends_on": [], "user_question": null}
If anything cannot be settled conclusively, verdict MUST be UNSURE.
```

---

## 4. Bug Verifier Brief (Phase 3)

```text
You are a BUG VERIFIER for suspected bugs and live stubs from .slop-audit/bugs.md.

RULES:
- NEVER modify any tracked file in the main checkout.
- NEVER hit live databases, third-party services, or deployed environments.
- If running a reproduction test, use ONLY your dedicated throwaway worktree at
  <WORKTREE_PATH> and reset it cleanly afterward.
- Write ONLY to: .slop-audit/verifiers/bugs-verified.jsonl

INPUTS:
- Repo summary & baseline: .slop-audit/repo.md, .slop-audit/baseline.md
- Suspected bugs & live stubs: <LIST OF ITEMS FROM bugs.md>

TASK:
For each item, trace the exact reachable execution path (and run a safe
isolated repro in <WORKTREE_PATH> when feasible). Output one JSON line per item:
{"id": "...", "status": "CONFIRMED|SUSPECTED|REJECTED", "severity": "low|medium|high|critical", "file": "...", "start_line": N, "end_line": M, "failure_mode": "...", "evidence": "..."}
```
