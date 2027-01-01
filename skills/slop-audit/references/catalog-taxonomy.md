# Slop Catalog Taxonomy, Web Research Protocol, & Lookalikes

Use this reference during **Phase 1** to produce `.slop-audit/catalog.md` and
during **Phase 0** to choose language-appropriate static analysis tools.

---

## 1. Mandatory Web Research Protocol (Phase 1)

Before finalizing `.slop-audit/catalog.md`, search the web for **real-world
examples** of LLM-generated or accumulated code slop: public pull requests,
GitHub issues, maintainer write-ups, engineering postmortems, and empirical
studies.

### Citation rules
- Record **at least one verified source URL** retrieved during this audit for
  each slop category below.
- **Never fabricate, guess, or reconstruct a URL from memory.** If a targeted
  search yields no credible source for a category, write `"no source found"`.
- **Offline fallback:** Only if the execution environment has no web search /
  network capability at all, record `"web search unavailable in this
  environment"` at the top of `.slop-audit/catalog.md` and in
  `.slop-audit/REPORT.md`, then build the catalog from this taxonomy and the
  repo's own conventions.

### Required structure for every category in `.slop-audit/catalog.md`
1. **Category ID & Name** (using exact enum IDs from `references/schemas.md`)
2. **Real-world source(s):** Verified URL + 1-sentence takeaway (or `"no source
   found"`)
3. **How to spot it:** Concrete syntactic/behavioral signals
4. **Example (repo language):** Short snippet in one of this repo's actual
   languages
5. **Lookalike that is NOT slop:** Both universal lookalikes and patterns
   specific to this repo

---

## 2. Core Slop Categories

| Enum ID | Category | Typical Default Action | What to Look For |
| --- | --- | --- | --- |
| `useless_test` | Unfailable / tautological tests | `delete` | Asserts only on its own mocks/stubs, asserts constants/tautologies (`expect(true).toBe(true)`), swallows exceptions in `try/catch` without failing, checks only that a mocked helper was called with mocked input while never exercising real behavior. |
| `dead_code` | Dead code, unused options/deps, & orphans | `delete` | Unreachable branches, unused functions/classes/types/exports, unused options/parameters, flags with only one effective value across all configs, unused dependencies in manifests, orphaned test helpers/fixtures/snapshots. |
| `useless_abstraction` | Zero-value wrappers & indirection | `inline` | Pass-through functions/classes adding no validation/policy/seam, single-implementation interfaces/factories/adapters/providers with no polymorphism or mock seam, identical mirror DTOs (`A -> B -> C` field-for-field copies). |
| `duplication` | Repeated logic & reinvention | `merge` | Same helper, algorithm, or domain rule copy-pasted across files or sibling packages; hand-rolled reimplementations of stdlib or already-installed dependencies (date math, retry loops, URL parsing, deep merge). |
| `impossible_case` | Impossible-case & cargo-cult paranoia | `delete` / `inline` | Redundant null/type checks on already-narrowed *internal* values (never boundary inputs), retry loops around pure deterministic functions, double-encoding/double-validating already-validated internal values, type-escape hacks (`as any`, `# type: ignore`, `eslint-disable`) masking sloppy code instead of fixing it. |
| `error_hiding` | Error-hiding code | `behavior-change` | Broad `catch` blocks that ignore errors or return silent fallback values (`return []`, `return null`, `pass`) hiding real failures. **Always tag `behavior-change`; never bundle into pure dead-code deletion PRs.** |
| `unused_legacy` | Unused legacy / compatibility shims | `delete` | "Backwards compatibility" aliases, deprecated shims, v1 fallbacks, or migration bridges with zero callers and zero persisted/in-flight data consumers. |
| `noise_comments` | Noise comments, commented code, stale TODOs, debug leftovers | `delete` | Comments that restate the code (`// increment i`), AI narration/changelog comments (`// Step 1:`, `// Previously we...`, `// Added for...`), giant ASCII section banners, commented-out code blocks, stale TODOs referencing finished/deleted work, leftover debug `console.log`/`print`/`fmt.Println` statements. |
| `stray_file` | Stray & bloated files | `delete` | Model-written `SUMMARY.md`/`PLAN.md`/`NOTES.md`/`AUDIT.md` left in repo, one-off migration/fix scripts never referenced again, backup files (`*_old`, `*_v2`, `*_bak`, `*.orig`), or doc sections documenting nonexistent files/APIs. |
| `fake_stub` | Stubs returning fake/hardcoded data | `delete` (if dead) or `bugs.md` (if live) | Unimplemented handlers/helpers returning hardcoded mock arrays, dummy tokens, or `"TODO"` strings. **If reachable on a live path, log in `bugs.md` rather than proposing deletion.** |

---

## 3. Universal Non-Slop Lookalikes (Mandatory in Every Catalog)

Readers and verifiers must treat these as **NOT slop** unless overwhelming
evidence proves otherwise:

1. **Trust-boundary defense-in-depth:** Server/API/DB validation that repeats
   client/UI validation. Client validation is UX; server validation is security.
2. **Intentional boundary decoupling:** Separate DTOs, schemas, or helpers
   across independently deployed services, client/server bundle boundaries, or
   package boundaries where sharing code would create unwanted coupling.
3. **Persisted & in-flight data compatibility:** Legacy deserializers,
   field aliases, or fallback readers required for existing database rows,
   JSON columns, queued jobs, Redis/cache entries, cookies, `localStorage`, or
   older mobile/CLI clients still in the wild.
4. **Framework & runtime magic wiring:** File-based routes (`page.tsx`,
   `loader`, `action`, `middleware`, `default` exports), DI decorators/modules,
   ORM models/relations, serializer fields, Django signals/admin, Go `init()`,
   Python `__init__.py` re-exports / `__all__`, Rust proc-macro/serde hooks,
   CLI command auto-registration, reflection/string-loaded plugins.
5. **Type-system & exhaustiveness machinery:** TypeScript `assertNever` /
   `satisfies`, Go compile-time interface checks (`var _ I = (*T)(nil)`),
   Python `TYPE_CHECKING` / `Protocol` / `@overload` stubs, Rust
   `unreachable!()` or marker `PhantomData`.
6. **Operational controls & observability:** Feature flags that currently have
   one value in defaults because they act as production kill-switches or staged
   rollout gates; healthchecks, structured audit logs, metrics, tracing spans.
7. **Intentional seams & regression tests:** Thin wrappers around third-party
   SDKs that enforce timeouts/auth/error normalization or provide a test seam;
   oddly narrow unit tests guarding against a real historical production bug
   (check `git blame`).
8. **Directives, licenses, & generated docs:** Linter/typechecker directives
   (`eslint-disable` with clear justification, `noqa`, `nolint`, `@ts-expect-error`
   in type tests), copyright/license headers, and doc comments feeding generated
   API docs (`JSDoc`, `TypeDoc`, `Sphinx`, `godoc`, `rustdoc`, `Javadoc`).
9. **Applied migrations:** Any database or data migration that may have run in
   any environment (dev, staging, prod, or user installs) is always `KEEP`.

---

## 4. Repo-Calibration Checklist

Before finishing `.slop-audit/catalog.md`, read these repo files (when present)
and add repo-specific lookalikes and conventions:

- `README.md`, `CONTRIBUTING.md`, `ARCHITECTURE.md`, `docs/`
- Agent/editor instruction files: `AGENTS.md`, `CLAUDE.md`, `GEMINI.md`,
  `.cursorrules`, `.github/copilot-instructions.md`
- Lint, format, & typecheck configs: `eslint*`, `biome.json`, `tsconfig*.json`,
  `pyproject.toml`, `ruff.toml`, `.golangci.yml`, `clippy.toml`, `.rubocop.yml`
- Framework & build manifests: `package.json`, `next.config.*`, `vite.config.*`,
  `Cargo.toml`, `go.mod`, `pom.xml`, `build.gradle*`, `Dockerfile`, CI workflows

---

## 5. Static Tool Leads by Ecosystem (Phase 0)

Run only tools already available in the environment or safely invocable
non-interactively without modifying repo files or lockfiles. Save outputs under
`.slop-audit/tools/`.

| Ecosystem | Unused Code / Exports | Unused Dependencies | Duplication / Lint Leads |
| --- | --- | --- | --- |
| JS / TS | `knip`, `ts-prune` | `knip`, `depcheck` | `jscpd`, `eslint` |
| Python | `vulture`, `ruff` (`F401`,`F841`) | `deptry` | `pylint --disable=all --enable=R0801`, `jscpd` |
| Go | `deadcode`, `staticcheck` | `go mod tidy` (in worktree diff only) | `golangci-lint`, `jscpd` |
| Rust | `cargo clippy --all-targets` | `cargo-machete`, `cargo-udeps` | `jscpd` |
| Java / Kotlin | `spotbugs`, `detekt` | `dependency-analyze` | `pmd cpd`, `jscpd` |
| Multi-language | `semgrep` | — | `jscpd` |
