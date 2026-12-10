# Changelog

## 9.4.1 — 2026-12-10

### Fixed
- **The `execute` stage task no longer turns into its tasks.** `aidlc` creates one task per stage and `execute` one per task of `tasks.md`, and nothing said how the two relate, so the stage task was renamed or replaced. The stage task stays until the work is done; the others are named `Execute · T<n>: <title>` and sit beside it.

## 9.4.0 — 2026-12-10

### Added
- **A criterion names the kinds of test that prove it.** `(Verify: test unit+feature)` needs a passing test of each named layer; `verify.layers` in `.aidlc.json` declares each layer as a name and a regex on the test's report path and class name. `Verify: test <text>` must now be a layer list.

## 9.3.0 — 2026-12-09

### Changed
- **`aidlc init` writes only `README.md` and `spec.md`.** `plan.md` and `tasks.md` are written by the `plan` stage, whose skill already carries their format; an empty skeleton in the folder during `specify` added nothing.
- **The readiness review of the plan runs only on delegated input.** Otherwise the user's own plan review at the approval stop is the book's check (ch. 6); the fresh-context reviewer (from BMAD, not the book) stands in only when nobody reads the plan.

## 9.2.0 — 2026-12-09

### Removed
- **Messages and tests about what no longer exists.** The warnings for an old `Status:` line, `verify.unit`, `verify.revert_check` and the `api` block, the hint that maps the old statuses to the new ones, the `tickets.md` hint and the old-template error are gone: a key, line or file the engine no longer knows is ignored in silence, a status it does not know is "not an AIDLC stage". About thirty tests that asserted something is absent (a removed command, file, hook or word) are gone with them.
- **`PROGRESS.md`.** Nothing enforced it (no gate read it), it sat as the last line of each stage skill and was skipped, and it was not in the book. Its Done and Next are what `aidlc status`, `tasks.md` and `git log` already show; a routine build choice, an assumption or a surprise now goes in the task's commit message, and the PR body and `learn.md` draw on them. `aidlc init` no longer writes it, a resumed run reads `aidlc status`, `tasks.md` and `git log`, and an old spec's `PROGRESS.md` is ignored.

## 9.1.0 — 2026-12-09

### Added
- **`AGENTS.md`, the index a new session reads first.** `generate-service-docs` writes it last, at the service root (and the system root), and `upgrade-service-docs` refreshes it after a merge: at most 80 lines of pointers, never copies, so a session loads a doc only when it needs it. Sections (layout §2.1): `## Commands` (from `.aidlc.json` and the build file), `## Read first` (the living docs and `GLOSSARY.md`), `## Open work` (the specs not yet `learned`), `## Rules` (`.claude/rules/`) and `## Notes`, which is the team's and is never touched.
- **`CLAUDE.md` imports it.** Claude Code loads `CLAUDE.md` at startup, not `AGENTS.md`, so the skills create a `CLAUDE.md` holding only `@AGENTS.md`, or add that one line to an existing one and say so; nothing else in it changes. The index stays readable by the other agents that read `AGENTS.md`.
- `learn` step 5 names the refresh as the next session's first read.
- **`aidlc verify` prints each `Verify: test` criterion with its passing tests and the run's totals** (a criterion with none, or a failed test, is a `WARN` line).
- **Rule `rules/execution.md`: never optimize around wrong code, rewrite it.** Outdated or wrong code the task must touch is rewritten as well as possible, inside the spec's scope, with the behavior that must stay pinned by a test first. No flag, special case, wrapper, shim, dead code, branch that preserves old behavior, or comment about what used to be (git history holds the past); the `code-reviewer` standards check flags them as a blocker. The rules' budget is 4.5 KB (was 4 KB).

### Changed
- **Skills read shorter** (50.1 KB to 47.2 KB). `specify`, `plan`, `execute`, `verify`, `integrate`, `learn`, `aidlc` and `test-driven-development` lose repeated passages and long run-on steps; situational text is read on demand from `references/`: the `.aidlc.json` format, the JUnit report per stack and the guardrail semantics (`verify-config.md`), the reviewer's readiness mode (`readiness-review.md`), the TDD edge cases (`tdd-edge-cases.md`) and the spec amendment during execute (`amend-spec.md`). `plan` numbers its readiness review as step 4 and the approval stop as step 5.

### Removed
- **`verify.unit` and `config init --unit`.** One pinned command, `verify.cmd`, runs the full suite (every kind of test the repository has) once at verify. Red and green run the task's `Test:`, narrowed to its own tests. `verify.unit` in an old `.aidlc.json` is ignored with a warning; the stack presets no longer write it.

### Changed (breaking)
- **A task has no status.** The book's `tasks.md` is a checklist of "Done when" boxes, and that is the whole status: a task is done when it has a done check and every one is ticked. The `Status: ready-for-agent | done` line (from the plugin's own `tickets.md`, not from the book) is gone, and with it `aidlc task-done`, which only wrote that line. A `Status:` line in an old `tasks.md` is ignored with a warning. `aidlc next` lists the tasks whose dependencies have every check ticked; the planned gate and `advance verified` fail a task with no done check; `advance verified` also fails one with an unticked check.
- **`Status: ready-for-agent` no longer hands the decisions over.** It had a second meaning, "the spec is handed over, do not ask", which the `integrate` gate hook read to allow `aidlc approve --delegated`. Only words in the request do now ("do not ask", "end to end", "without asking").
- `.claude/worktrees/` is ignored by the repository: `claude --worktree` and EnterWorktree create their folders there.

### Known limit
- Not run on a real service: the skills' text and the layout are tested, not what the model writes. Nothing checks that `AGENTS.md` stays under 80 lines or that its pointers resolve.

## 9.0.0 — 2026-12-08

The plugin loses what the book does not ask for and what no real service has proved. Everything removed is in the tag `v8.8.0`.

### Breaking
- **The contract machinery is gone:** `scripts/check-contract.py` (the contract gate on `contracts/`), `hooks/contract-gate.py`, `scripts/api-sync.py` (OpenAPI and Postman made from the running service), `scripts/gen-postman.py`, and the `api` block of `.aidlc.json`, with their three test files (about 1,050 lines of code, 970 of tests). Why: the book's spec has no contract section, the code leaned on Spring (`server.port`, springdoc), it had never run against a real service, and a contract gate is a CI guardrail the repository's own tool (oasdiff, Pact, a schema linter) does better; name it in `verify.guardrails` or the pinned command. A spec still states each interface once under Context, with where its contract lives.
- README `contract:` and `contract_origin:` are no longer written or read; an old README that has them is untouched.
- `aidlc next` lists the ready tasks in order (`ready: [ids]` in JSON) instead of conflict-free parallel batches, and two tasks that share `Files:` are no longer a plan error. `Files:` stays as information, and the split warning (more than 3 files across layers) stays. Why: the build runs one task at a time (`rules/execution.md`); the batching served a parallelism the plugin did not use.
- `spec` has five steps: the contract-files step is gone, the approval stop is step 5 (`aidlc` says "steps 3 and 5").

### The six stages of the book (ch. 6)
The lifecycle is now the book's loop, Specify, Plan, Execute, Verify, Integrate, Learn; before, it had `review` and `ship` stages the book does not have.
- **Skills:** `spec` → `specify`, `build` → `execute`, `ship` → `integrate`; `review` is folded into `verify` (the book's Verify holds both layers of ch. 8: the deterministic gates, then the fresh-context review); `learn` is new. `/aegisops-harness:aidlc`, `fix` and the docs skills keep their names.
- **Statuses:** `proposed → specified → planned → executing → verified → integrated → learned`. `accepted` is `specified`, `building` is `executing`, `reviewed` is gone (`advance verified` now also needs `review.md`: four checklist items, no open blocker, `Verdict: APPROVE`), `shipped` is `integrated`, and `learned` is new. An old README with `accepted`, `building`, `reviewed` or `shipped` needs its `status:` set by hand.
- **Files:** `ship.md` is `integrate.md` (GO, checks, rollback, post-release verification; no Learn section). `learn.md` holds the five answers (`Spec:`, `Plan:`, `Checks:`, `Rules:`, `Next:`); `advance learned` needs them after the merge and does not re-run the earlier gates (the PR's CI is gone), and it warns when `docs_promoted:` is not set.
- **Learn is a stage** (the book: "the phase most teams skip"): after the merge it amends the spec through approval (the spec guard lets that edit through at `integrated`), writes the lesson to `.claude/rules/`, queues the next scope, and calls `upgrade-service-docs`.
- **Integrate** now says the book's human review: a person reads the PR with the spec; what they reject goes back to Specify, Plan or Execute.
- `hooks/ship-gate.py` is `hooks/integrate-gate.py` and `AEGISOPS_HARNESS_SHIP_GATE` is `AEGISOPS_HARNESS_INTEGRATE_GATE`; `aidlc ci --require` is `verified` or `none` (default `verified`, the old `reviewed`), and so is the `require` input of the `aidlc-gate` action.

### Rules and hooks
- **`tdd-gate` is gone.** It reminded once per session and then let everything through (a hook cannot tell a change that needs a test from one that does not), so it enforced nothing; the proof is `verify` (a passing test per criterion, the `mutation` guardrail). What the engine took from it (which files are code, which are tests, Rust inline tests) now lives in `aidlc_lib/core.py`.
- **`rules-loader` is gone** (8.8.0's SessionStart hook, which put 4 KB into every session in every repository). The plugin's rules stay in `plugins/aegisops-harness/rules/`, and `aidlc rules init` copies them into the project's own `.claude/rules/` as `aegisops-<name>.md`, where Claude Code loads them natively, only in a project that opted in. `aidlc rules sync` refreshes the copies after a plugin update (the team's own files are never touched); `aidlc init` warns when they are missing or stale.
- The hooks left: the secret scan, the spec guard, the integrate gate with the approve guard.

### Compatibility
- A `.aidlc.json` with an `api` block still reads; `aidlc` warns that the block was removed and is ignored.

### Kept on purpose
- `generate-service-docs` and `upgrade-service-docs` (living docs) and `pr.py` with both GitHub and Bitbucket.

## 8.8.0 — 2026-12-08

The plugin audited against Claude Code's own components: each piece of content moved to where its job is.

### Added
- **`rules/`**: what is always true in any stage, short, each rule with its why and what to do instead (authority, evidence, execution, spec-integrity, stop-and-ask; 3.9 KB, budget 4 KB). Claude Code loads no `rules/` folder from a plugin, and 8.0.0 had removed nine such files because nothing loaded them; so `hooks/rules-loader.py` (SessionStart, no matcher: startup, resume, clear, compact) injects them as context and a rule survives compaction. Off with `AEGISOPS_HARNESS_RULES=off`. `check-setup.py` treats `rules/` as loaded whole when the loader exists.
- **`hooks/spec-guard.py`** (PreToolUse Edit|Write|MultiEdit): `spec.md` is editable while `proposed`, `plan.md` while `proposed` or `accepted`; after that the edit is refused and the message says to ask the user, then `advance --back`. Two things pass at any stage: ticking an acceptance box (review step 6), and the ship stage's Learn amendment at `reviewed`, which `aidlc approve` records again. An unknown status fails open. Before, "do not edit spec.md while building" was only prose. Off with `AEGISOPS_HARNESS_SPEC_GUARD=off`; it does not see a shell redirect.

### Changed
- `commands/` is gone: Claude Code calls it the legacy format and prefers skills. `generate-service-docs` and `upgrade-service-docs` are skills with `disable-model-invocation: true`; their `/aegisops-harness:` names are unchanged. The description lint treats such a skill as a user-started command.
- The stop-and-ask cases live once, in `rules/stop-and-ask.md`; `aidlc`, `build` and `fix` point to it instead of repeating them.
- The 8.2.0 test that forbade any SessionStart hook now allows exactly the rules loader: no bootstrap, no snapshot, no table is injected.

### Known limit
- The spec guard is a guard rail, not a seal: at `reviewed` it lets any spec.md or plan.md edit through (the ship Learn amendment needs it), the engine stores no hash of what was approved, so a silent edit there is not detected; a box tick is accepted on any checkbox line, not only a criterion.
- The rules are advice the model reads once per session; only the spec guard (and the existing gates) enforce. A long session can drift from a rule; compaction reloads them.
- The loader injects in every session where the plugin is enabled, in any repository: 3.9 KB of context, headed "for work under this plugin; ignore them elsewhere".
- Plugin agents ignore `hooks` and `permissionMode` (Claude Code's security rule), so the reviewer relies on its prompt, not on a hook.

## 8.7.0 — 2026-12-08

### Added
- Project rules in `.claude/rules/`, Claude Code's own folder. `aidlc rules init` writes `conventions.md`, `incidents.md` and `do-not-review.md` (never overwrites a file the team wrote); `aidlc init` warns when the repository has no rule file. Claude Code loads the folder into every session; `spec`, `plan`, `build` and the reviewer hold the work to it, and the skeleton asks for each rule as a lesson (what, why, what instead), as the book's ch. 7 advises. Before this, the reviewer read a `REVIEW.md` that nothing created.

### Added (stacks other than Java)
- `aidlc config init --stack java|node|go|rust|php|python`: a starting point per stack (the command with lint, a JUnit report, gitleaks and mutation testing; the three guardrails; the tools to install). An explicit flag beats the preset. Starting points, not verdicts: the flags of the mutation tools are the ones those tools document, not tried here.
- A Rust file with `#[test]` or `#[cfg(test)]` counts as a test file, so a `Verify: test` criterion is traced to an inline test, and the TDD reminder does not fire on an edit that adds one. A PHPUnit `*Test.php` is a test wherever it lives.
- Known limits of that: a Rust edit that adds a test and production code in one write is treated as a test write (the reminder is advisory and once per session); a PHP file named `*Test.php` is a test by name, so a production `LatestTest.php` would be too.
- A criterion ID is found in Go's `TestRFD_1_…` as well as `test_rfd_1_…`; `TestXRFD_1` and `TestRFD_10` still do not match.
- The `build` skill lists how to name the criterion in each language; `verify` says which runner writes the JUnit report per stack and that `api-sync` needs an OpenAPI document (`api.port` or `--base-url` outside Spring).

### Changed
- `spec.md` has no `## Contracts` section: the book's spec is Goal, Context, Constraints, Acceptance Criteria, Non-Goals. An interface is one line under Context pointing at its contract. The `contracts/` folder, `contract: external`, the contract gate and `api-sync` are unchanged (the contract gate is the book's ch. 8 guardrail, not part of the spec). The README had called Contracts part of the book's shape; it was not.
- The reviewer reads `.claude/rules/`; a repository that still has `REVIEW.md` with its three lists is read as before. `CLAUDE.md` is Claude Code's own `/init`; `GLOSSARY.md` stays with `generate-service-docs`.

### Known limit
- The presets and the Rust, Go and PHP matching are tested on fixtures, not on a real Rust, Go, PHP or Next.js repository. `phpunit` camelCase names (`testRfd1`) do not match: use `test_rfd_1_…` or the token in a string.
- Nothing checks that the rules are good or that the model follows them: the gate does not read them. A repository with no rule file only gets the warning at `aidlc init`.

## 8.6.0 — 2026-12-06

Book ch. 7 (BMAD) compared with the skills; three gaps closed. No personas: one reviewer stays.

### Changed
- A review that finds nothing must show its work. The gate fails a checklist `pass` with no evidence after the dash (`- tests: pass —`); the reviewer prompt asks for the file:line or the test behind every `pass`, and the `review` skill sends an evidence-free clean review back to the reviewer once. BMAD halts on zero findings; here a clean review is accepted, but only with proof, so false positives are not invited.
- `build` no longer stops dead on a wrong spec. With the user's agreement: `aidlc advance <f> proposed --back --reason "<why>"` (clears both approvals and unticks the spec's criteria), amend `spec.md`, `approve`, re-plan, note it under Decided. Editing spec.md or plan.md in place stays forbidden. (The engine already supported `--back`; the skill did not say to use it.)
- `plan` gets a readiness review before the approval stop (BMAD's implementation-readiness check): the same `code-reviewer`, `mode: readiness`, reads spec, plan, tasks and the code the plan names, and judges what the gate cannot (criteria that can be decided, a plan that fits the code, tasks that prove it). It is not a review round and writes no `review.md`.

### Known limit
- The readiness review is a skill step, not a gate: nothing stops a plan from being approved without it.
- The evidence check is that a `pass` says something, not that the evidence is true: the independent reviewer is still a model.

## 8.5.0 — 2026-12-05

### Added
- `verify.guardrails` in `.aidlc.json`: the deterministic guardrails (book ch. 8, Layer 1) the pinned command runs, `lint`, `secrets` and `mutation`, each a tool name that appears in `verify.cmd` or `"none — <reason>"`. A guardrail not declared warns (existing configs keep working); a named tool the command does not run fails; a waiver reason shows in `aidlc verify` and in the ship claims. `aidlc config init` takes `--lint`, `--secrets`, `--mutation` and warns for the ones left out.
- The `verify` skill says what each one is for and that the reviewer carries what the command does not run. The plugin does not run these tools itself: the repository's command does, so the stack (Gradle, npm, ...) stays the repository's choice. The match is on whole words of the command (comments ignored; a value under 3 characters fails): it shows the command names the tool, not that the tool runs. Known limit: a Windows path with backslashes does not match (fails closed: write the tool's name only, or `none — <reason>`).

## 8.4.2 — 2026-12-05

Sample prompts of the book (ch. 6) compared with the skills; the gaps closed.

### Changed
- `spec` asks first, writes after: the interview rounds (goal, trade-offs, edge cases, failure modes, concurrency, constraints, non-goals) run before `spec.md` exists, until you are 99% sure no later stage has to ask. An `Assumption:` line is only for what the user left to you or no file settles. Step 6 is the approval stop alone.
- `plan` reads how the existing code handles each concern of the spec before it writes `plan.md`.
- `build`: do not edit `spec.md` or `plan.md` while building; a blocker you cannot resolve means stop and report what you tried.

### Added
- `PROGRESS.md` has `## Surprises` (unexpected code, assumptions, non-obvious findings of the build, one line each with its task), written by `build`. It replaces the book's separate `implementation_notes.md`. Existing `PROGRESS.md` files without it still work.

## 8.4.1 — 2026-12-05

### Added
- `pr.py create` warns on stderr when the PR changes more than 2000 lines (`AEGISOPS_HARNESS_PR_MAX_LINES`), unless the body has a `Size:` line giving the reason. A warning, never a refusal.
- `code-reviewer` checklist (the four item names are unchanged): `standards` also covers stale docs, leftovers of an earlier attempt and costly queries or calls; `security` also applies when the diff logs, exports or sends personal data somewhere new; `REVIEW.md` has three lists (Conventions, Past incidents, Do not review).

### Fixed
- `gen-postman.py`: a collection made at the spec stage (no running service, no `servers` in the document) no longer points at `localhost:8080`: `baseUrl` is the `server.port` of the Spring configuration found above the contract file, up to the repository root, else 8080. `api-sync.py` still replaces it with the host the service really ran on. Known limit: a service whose configuration sits in a sub-folder while the contract lives elsewhere in the repository is not found (8080); pass `--base-url`.
- `tests/test_api_sync.py`: the check that `api.start` is stopped waited for the port to close with no delay, and failed now and then under load.

## 8.4.0 — 2026-12-01

### Added
- **`scripts/api-sync.py`: the contract and the Postman file come from the running code.** With an `api` block in `.aidlc.json` (`start`, `ready`, `openapi`, optional `port` and `token_env`) it starts the local service or uses the one already up, fetches its OpenAPI document (springdoc, swagger-core), writes `contracts/<name>.openapi.json` and `<name>.postman_collection.json`, sets README `contract: external`, and then **runs the collection file as Postman would**: no answer, a 5xx, a status the document does not list or a 2xx without its required properties fails; a documented 4xx for example data is a warning. `ready` and `openapi` are paths: the host is the one the service runs on (`api.port`, else `server.port` of its Spring configuration, else a free port; `${PORT}`, `PORT` and `SERVER_PORT` reach the start command). Every URL is on loopback; the bearer token comes from the environment variable `token_env` names and is never written. `--read-only` sends GET only; `--out DIR` serves `fix`.
- `build` (last step) and `verify` (step 5) run it when an endpoint changed; `fix` runs it with `--out`.

### Changed
- `gen-postman.py`: `baseUrl` is `--base-url`, else the first absolute `servers` URL of the document, else `http://localhost:8080` (it was always 8080); path variables hold the parameter's example instead of an empty value, so an imported request runs.
- `ship` Learn: a yes to "was the spec accurate" or "did the plan miss a trade-off" amends `spec.md` or `plan.md` in the PR and goes back through approval (`Approve spec <slug> as amended?`, then `aidlc approve`), with no stage change.

## 8.3.2 — 2026-12-01

### Changed
- `spec` step 1: a contract with no source is asked in rounds (recommended option first) until its source and every endpoint, path, topic and field are known, instead of once; the stop and the ban on guessing stay. `aidlc` points to it.

## 8.3.1 — 2026-12-05

### Fixed
- `build` says to force-add only the spec folder when git ignores `docs/`, never `git add -f` on code paths (two trial runs committed `.pyc` files that way).
- `aidlc advance <f> verified` can be run again when the spec is already at `verified` (it re-proves the suite and re-ticks the criteria); the `reviewed` gate told the user to do that, and the command refused it.

### Added
- **Acceptance criteria are ticked by the engine.** `aidlc advance <f> verified`, once it succeeds, changes `- [ ]` to `- [x]` in spec.md for every `Verify: test` criterion with a passing test in the proof (all traced ones when JUnit is waived); `Verify: check|manual|none` boxes are left to the main session. Nothing else in the file changes; a failed advance and `aidlc verify` write nothing. `advance --back` to `building` or earlier unticks every criterion.

### Changed
- **The `reviewed` gate fails an unticked `Verify: test` criterion** (re-run `aidlc advance <f> verified`) and warns, naming them, for unticked `Verify: check|manual` criteria. `none` criteria and numbered-list criteria are never reported. The review, verify, spec, plan and build skills and the README say who ticks what.

## 8.3.0 — 2026-12-04

Stay close to the book: features that *AI-Native Software Engineering* (chapters 5-10) does not teach and nothing in the plugin needs are deleted. The two approvals, the single reviewer, the contract rules, the docs commands, the question rounds, the task list, the three test runs, the TDD and secret gates, the ship gate and `aidlc ci`, PROGRESS.md and Learn, and the `deferred:` / `resolved:` guard stay.

### Breaking
- **The revert check is gone** (code, `verify.revert_check`, `aidlc config init --revert-check`, the `aidlc ci` part, the CI action text). The book's test-quality gate is mutation testing: run a mutation tool on the touched files inside the pinned `verify.cmd`. A leftover `verify.revert_check` key in `.aidlc.json` is ignored with a WARN; delete it.
- **`aidlc task-done` takes only the spec and the task.** `--run` and `--cmd` are removed (unknown arguments); it sets `Status: done` once every check is ticked. The done check is a ticked box backed by the red and green runs.
- **`aidlc verify` takes no `--cmd` or `--junit`**: the command is pinned by `.aidlc.json` on the default branch, so there is nothing to pass.
- **`aidlc config show` and `aidlc status --fast` are removed.** `aidlc config init` stays; `aidlc status` always evaluates the gates.
- **The old spec template (Problem Statement / User Stories / Implementation Decisions / Testing Decisions / Out of Scope) and `tickets.md` are no longer read.** `aidlc check` fails them with a message naming the book's sections (Goal, Context, Constraints, Acceptance Criteria, Non-Goals) and `tasks.md`. Rewrite the spec; rename `tickets.md` to `tasks.md`.
- **The side states `abandoned` and `superseded` are removed.** `aidlc advance <f> abandoned|superseded` is an unknown stage and a README with that `status:` fails with "not an AIDLC stage". Delete the spec folder of dropped work; a replaced spec keeps `status: shipped` and gets `superseded_by: <slug>` (the docs commands still write that key). The ship gate no longer special-cases them.
- **ship.md has no `version:` line and the shipped gate no longer checks CHANGELOG.md.** A leftover `version:` is ignored.
- **The task fields `Owner:`, `Exit:` and `What to build:` are no longer parsed** (nothing read them); `aidlc next` prints only the files of a task.
- **The `Ruling: <what> — why: … — if wrong: …` line is dropped.** Routine choices still go under Decided in PROGRESS.md, in plain words with their reason.
- **The agent `aegisops-harness:security-engineer-subagent` and the skill `aegisops-harness:systematic-debugging` are removed.** The spec's `### Security` section is written by the main session (assets, threats, numbered controls `SEC-1`, ...) and the reviewer walks `references/security-review/checklist.md` against it; `fix` and `build` say how to find a root cause in two lines.
- **`pr.py comments`, `pr.py reply` and `pr.py default-branch` are removed** (no skill ran them).
- **Python API of `aidlc.py`:** `find_spec`, `load_spec`, `active_specs` and `next_batches` are removed (the hooks use `stage`, `check`, `specs_for_branch`; `resolve_spec` and `status` stay).

### Changed
- `verify` §3 (evidence for a claim) is one paragraph; `test-driven-development` keeps one short Mocks section.
- documentation-layout.md: no old-template sentence, `superseded_by` marks a replaced spec.

## 8.2.1 — 2026-12-03

Three test runs per task: red, green, and the full suite once.

### Breaking
- **The revert check is opt-in.** `verify.revert_check` defaults to `false` (was `true`); `aidlc verify`, `advance verified` and `aidlc ci` run one suite, the pinned `verify.cmd`, unless the base config sets `revert_check: true`. `aidlc config init --no-revert-check` is replaced by `--revert-check`.
- **`aidlc task-done` runs no test by default.** It needs every done check ticked, then sets `Status: done`; `--cmd` now needs `--run`.

### Added
- `verify.unit` in `.aidlc.json` (optional): the fast unit-test command of the task loop; `aidlc config init --unit CMD`, shown by `aidlc config show`.
- `aidlc task-done --run [--cmd CMD]`: the old behaviour (runs the task's `Test:` or `--cmd`, done only on exit 0).
- The `planned` gate warns when a task's `Test:` is the pinned full command.

### Changed
- `build` and `test-driven-development`: write the failing test, run the task's unit `Test:` (red), make it pass, run it again (green); never the full suite in the task loop. `verify` runs the full suite once.

## 8.2.0 — 2026-12-02

Skills are called directly; the session bootstrap is gone.

### Breaking
- **Skills are model-invocable.** `disable-model-invocation: true` is removed from every skill, so the model can invoke one with the Skill tool and every skill's one-line description is in each session. The two docs commands (`generate-service-docs`, `upgrade-service-docs`) keep the flag and stay user-started. `check-setup.py` and the description lint no longer fail a model-invocable skill (the lint now fails a skill that still has the flag).
- **`session-bootstrap` and the SessionStart hook are removed** (`skills/session-bootstrap/`, `hooks/session-start`, its `hooks.json` entry, the bootstrap budget and the session-start checks). Its rules live where they are enforced: approvals in `hooks/ship-gate.py` and `approve`; TDD in `hooks/tdd-gate.py` and `build`; stop-and-ask and the path gate in `aidlc` and `build`; state files in `aidlc` and `spec`; one agent by default in `build`; the regression test in `fix`; evidence (output or `file:line`) in `review`; a block says why in the hook messages. The open-spec snapshot at session start is dropped; `aidlc status` shows it on request.

### Added
- **A hook refuses the `approve` skill when the model invokes it** (`Skill` tool, any spelling of `aegisops-harness:approve`): a person's sign-off is answered or typed, never invoked, now that skills are model-invocable.

### Changed
- **`aidlc` invokes each stage with the Skill tool** (`aegisops-harness:spec`, `plan`, `build`, `verify`, `review`, `ship`) instead of reading the stage's SKILL.md; `build` and `fix` do the same for `test-driven-development`, `systematic-debugging`, `verify`, `review` and `ship`. Paths to `references/` and `scripts/` are unchanged.
- **Descriptions are one line (about 30 words).** Each stage skill says it runs only when the user asked for that stage or `/aegisops-harness:aidlc` runs it; `approve` says the model never invokes it.

## 8.1.2 — 2026-12-01

A run you can watch.

### Changed
- **Visible progress.** `/aegisops-harness:aidlc` creates one task per stage (`TaskCreate`) and updates it as the stage starts and its gate passes; `build` creates one task per task of `tasks.md` and updates it as each is done.
- **Long commands run in the foreground** with the Bash timeout raised, so the user sees the output. A background run or `Monitor` is for what can exceed 10 minutes, and the session first says in one line what it starts and what it waits for. No more silent waiting on a monitor.

## 8.1.1 — 2026-12-01

The package no longer ships development tools.

### Removed
- `scripts/check-setup.py` and `scripts/map.py` leave the plugin package (38 files, 291 KB instead of 40 files, 321 KB). They are development tools (structure checks, the generated HOW-IT-WORKS.md) and now live in `tools/` at the repository root; CI, the tests and the description lint use them from there: `python3 tools/check-setup.py`, `python3 tools/map.py`.

## 8.1.0 — 2026-12-01

The two docs commands are back.

### Changed
- **The two stops ask until the agent is 99% sure.** At the spec and the plan the session asks in rounds (one `AskUserQuestion` call of up to 4 questions each, recommended option first) and revises after every answer, until a checklist (spec: testable criteria, contracts and every value a call needs, config, failure paths, risks, security; plan: done checks, trade-offs decided, files, the verify command can run, what ship needs) is all yes and a round finds nothing new. Only then it asks to approve. The same rounds and checklist apply when `/aegisops-harness:spec` or `/aegisops-harness:plan` runs alone: each skill carries its own. After the plan approval nothing is asked until the hard stops.

### Added
- **`/aegisops-harness:generate-service-docs [service]`** builds the living reference docs of a service that has none, from its code; **`/aegisops-harness:upgrade-service-docs <service> <feature>`** runs after the merge and folds the shipped spec into those docs. Both come back from 7.1.0 together with `references/documentation-layout.md` (the doc trees, who writes each file, the spec folder and its lifecycle).
- `ship` points at the promote step after the merge; the bootstrap, README, HOW-IT-WORKS, the security agent and the description lint list the commands again.

### Changed
- They speak the lean lifecycle: the spec folder is `spec.md`, `plan.md`, `tasks.md`, `PROGRESS.md`, `review.md`, `ship.md`; approvals are `approved_by` and `plan_approved_by`. There is no `implemented` stage and no `aidlc trace`, so the promote step writes README `## Traceability` by hand from each criterion's task and test, sets `source_revision` and `docs_promoted`, adds a line to `PROGRESS.md` Done, and the spec stays `shipped`.

### Removed
- **`references/aidlc.md`** (8.7 KB). Each stage skill now carries its own format (`spec`: README frontmatter and spec.md; `plan`: plan.md and tasks.md; `review`: review.md; `ship`: ship.md; `verify`: `.aidlc.json`; `aidlc`: states, side states, `--back`, PROGRESS.md), so a stage loads only what it needs. The README holds the `aidlc ci` paragraph and the trust model. The gate table is gone: `aidlc status` and `aidlc check <spec>` print what a gate lacks.
- Dead code: `REQ_ID`, `FIELD`, `BULLET`, `TASK_FILES` and `utc_now` in `scripts/aidlc_lib/core.py`; `opens_pull_request` in `hooks/invocations.py` (and its tests).

## 8.0.1 — 2026-12-01

`/aegisops-harness:aidlc` stops in two places only, the spec and the plan, and each stop gives choices instead of free-text questions.

### Changed
- **One batch per stop.** At the spec and at the plan the session asks once (`AskUserQuestion`): a question per concern with the recommended option first, then `Approve spec|plan <slug> as written?`. It drafts with the recommended answers before asking, applies the other choices, and then runs to `ship` with no further question. Open questions are no longer asked before the spec is drafted; each becomes a `Assumption: ... (added)` and a concern in the batch.
- **The user's answer is the approval.** `aidlc approve` is let through by the hook when the user answered `Approve ...` to that question (once per answer, state per session), or typed `/aegisops-harness:approve <slug> [--plan]` as before. Delegated input is unchanged.

## 8.0.0 — 2026-11-30

A lean lifecycle: spec → plan → build → verify → review → ship, with the evidence machinery cut to what a pull request head can recompute. The plugin goes from 75 tracked files / 488 KB (122 files / 1.14 MB on disk) to 38 files and 291 KB; `references/aidlc.md` from 28 KB to 8.5 KB.

### Breaking
- **State is plain files.** No `ledger.md`, `returns/`, code fingerprint, stamp, ruling or `accepted_by:`. Approvals are README `approved_by:` and `plan_approved_by:`; assumptions are `Assumption:` lines in spec.md Context and rulings go under Decided in PROGRESS.md. Existing specs need those two fields (and ship.md a `## Learn` section) before they pass their gates.
- **`aidlc` commands removed:** `attest`, `ruling`, `stamp`, `trace`, `lint`. The `implemented` and `partially-implemented` stages are gone (a merged spec stays `shipped`); so are legacy specs (`requirements.md`, `plan.md`, `spec-check.md`, `security.md`).
- **`review.md` has one format:** a `## Checklist` (acceptance, standards, tests, security: pass, fail or n.a.), findings `R<n> (blocker|warning|nit)`, `Verdict: APPROVE`, at most two rounds. The Spec/Standards/QA sections and `fingerprint:` are gone.
- **`planned` needs `plan_approved_by:`** (`aidlc approve <slug> --plan`); `ship.md` needs `## Learn`.

### Removed
- **Commands:** prompt-builder, generate-service-docs, upgrade-service-docs. **Skills:** grilling, reframe, expert-lens, grounding-claims, find-docs, backend-languages, database-patterns, messaging-patterns, api-contract-testing, bdd-cucumber, cdk-testing, observability, fintech-security, receiving-code-review. **Agents:** qa-subagent, backend-engineer-subagent; code-reviewer is now the one reviewer.
- **Hooks:** autopilot (stop reminder, subagent rules), question-gate, evidence-guard, record-returns, pr-review-gate (and `scripts/mark-pr-review.py`). `rules/`, `scripts/validate.sh`, `evals/headless/`, the eval workflow and the repository's own evidence-trust-anchor spec.
- References: ai-integration-patterns, data-privacy-patterns, observability-patterns, model-guide, sonar-way, documentation-layout, owasp-mapping.

### Changed
- **`aidlc advance <spec> verified` runs the proof itself** (revert check, then the pinned suite, then a passing JUnit test per `Verify: test` story) instead of reading a stored log. `aidlc verify` runs the same and prints. `aidlc ci` is unchanged in intent: the base config, the head, no stored evidence.
- **The approve guard** now lives in `hooks/ship-gate.py`: `aidlc approve` is refused to the model unless the user typed `/aegisops-harness:approve` (with `--plan` for a plan); `--delegated` only when the request text hands the decisions over.
- Bootstrap is ten one-line rules with reasons (1.9 KB). Hooks left: tdd-gate, security-gate, contract-gate, ship-gate (+ approve guard), session-start.
- Package budget in `check-setup.py`: 60 files, 500 KB, 3 KB of bootstrap.

### Added
- Review findings can be closed `deferred:` when the code departs from the ticket and only the owner can decide; it warns at `reviewed` and blocks `shipped` until the line says `resolved:`. A blocker `cleared:` by the spec's own Non-Goals or Assumptions warns. Agent-added spec text carries `(added)`; each criterion names its `Test:`.
- **Book-shaped templates** (Graziano, *AI-Native Software Engineering*, ch. 6). `spec.md` is `# SPEC:` with Goal, Context (assumptions marked `Assumption:` with a source or `no source`), Constraints (`### Security` for a trust boundary), Contracts (only `contract: external`), Acceptance Criteria (`- [ ] KEY-n: …` or a numbered list, `(Verify: …)` tags unchanged; money, data, security and external-integration changes add failure-mode, concurrency, observability and rollback criteria) and Non-Goals. The spec skill asks the open questions before it drafts. The 8.0.0 template (Problem Statement, User Stories, Out of Scope) is still accepted: stories read as criteria.
- **`plan.md`** (Approach, Trade-offs, Files Affected, Sequencing, no code), written from the spec and the code and approved with `aidlc approve --plan`; the `planned` gate needs the four sections. **`tasks.md`** replaces `tickets.md` (same parser, `aidlc next`, `task-done`); a repository that still has `tickets.md` is read as `tasks.md` with a WARN to rename. The gate warns on a task whose `Files:` spans more than 3 files across directories or whose title or done check says "and" more than once. `aidlc init` writes the new skeletons; `risks.md`, `rollback.md` and `adr.md` stay optional.
- **Plan approval** as a second human gate, delegable the same way as the spec's.
- **Learn step** in ship.md (spec accurate? plan missed trade-offs? wrong done-checks? rule, skill or test to capture? what next?); an escaped defect becomes a regression test.
- **`PROGRESS.md`** (Decided / Done / Next) created by `aidlc init`, for resuming in a fresh session.
- Stop-and-ask rules (three failed attempts at one cause, data deletion or a migration, a contradiction with the spec) and the path gate (migrations, auth, payments, infra, CI files, destructive SQL) in the bootstrap and the stage skills.

### Fixed
- The generated Postman collection stamps a short dash-grouped digest of the OpenAPI instead of a full sha256: gitleaks flagged the 64-hex string as a secret and blocked committing the contract (found in 7.1.0).

## 7.1.0 — 2026-11-30

Interfaces get a source and a deterministic test collection; the spec stage no longer assumes a contract.

### Changed
- **`contract: external` covers consumed interfaces too** (a REST fallback, a client of another service, an event the feature consumes), not only ones the feature exposes. `contract: none` needs a reason in the README.
- **A contract needs a source.** `/aegisops-harness:spec` starts with "Contract first": every interface the request provides or consumes is looked up in the repository, the linked pages and Rovo, and copied into `contracts/`. README `contract_origin:` (Rovo page ids, a repository path, or "provided by the user") is required and the contract gate fails when it is missing or reads as an assumption.
- **A missing contract stops the run.** The user is asked once for it and the spec stays at `proposed` until it arrives; delegated input ("do not ask", "end to end") does not waive this, and an assumption never replaces it. `hooks/question-gate.py` lets a question about a contract through in every mode.
- **Postman collection is generated, not written.** `scripts/gen-postman.py` turns the OpenAPI into a Postman v2.1 collection (one request per operation and documented response, status and required-property tests); the same OpenAPI always gives the same file. The contract gate fails a missing collection, an uncovered operation, a request without a test, and a collection older than its OpenAPI.
- **Event contracts.** A spec that mentions a topic, MSK, Kafka, outbox or redelivery needs an AsyncAPI document or `*.schema.json` with an example payload per message.

### Fixed
- A spec folder that git ignores (a global `docs/*`) is found and every gate fails it with the `git add -f` fix.
- `aidlc verify` clears git-ignored JUnit reports before each run (Gradle UP-TO-DATE left none); `/aegisops-harness:aidlc` runs every numbered section of a stage file.
- A QA return's numbered controls are not review findings (QA labels them `SEC-n`, findings `QA-Fn`) and a QA return never owns `S<n>`/`Q<n>` IDs, which collided with the standards reviewer's.

## 7.0.0 — 2026-11-27

A smaller install. The plugin is now its own folder, `plugins/aegisops-harness/`, and the marketplace points there: tests, evals, specs and CI stay in the repository and are no longer copied to every user (the package is 90 files, 544 KB, where the whole repository is 1.4 MB). Nothing a session loads changed, except what is listed under Removed.

### Breaking
- **`/aegisops-harness:eval-upgrade` is gone.** The tool behind it (`tools/eval-upgrade/`, a Node application with a web UI) has no part in the lifecycle and moves to its own repository.
- **A checkout is loaded from the plugin folder:** `claude --plugin-dir plugins/aegisops-harness`, not `--plugin-dir .`. Installing from the marketplace is unchanged.

### Changed
- `scripts/aidlc.py` (3,100 lines in one file) is the entry point and facade for `scripts/aidlc_lib/`, seven layers that import only downwards (`core`, `parsers`, `graph`, `model`, `gates`, `api`, `commands`); no module is over 1,000 lines. Function bodies are unchanged, `aidlc.py` still exports every name, and `tests/test_engine_layers.py` keeps the layering.
- `check-setup.py` now enforces what an install pays for: a package budget (120 files, 700 KB, 6 KB of bootstrap) and an error for a rule, reference or skill file that no other file names. Repository-level checks (README and changelog version, eval baseline) run only where the repository is present, so an installed copy checks itself.

### Removed
- Nine files that nothing named, so no session ever loaded them: `references/agent-discipline.md`, `aws-patterns.md`, `bootstrap-checklist.md`; `rules/agents.md`, `context7.md`, `dispatch-prompt-contract.md`, `reduce-hallucinations.md`, `strategic-output-persistence.md`; `skills/spec/visual-companion.md` with its local server (`skills/spec/scripts/`). They are in git history at 6.0.0; to bring one back, name it from a skill, command, agent or hook.

## 6.0.0 — 2026-11-26

The trust anchor moves to where the session cannot write. An assessment reproduced fourteen ways past the gates: every gate up to `shipped` passed on red tests (`aidlc verify --cmd true`, a story ID in a comment, a typed review), four text files passed the merge gate, an equivalent command or a GitHub MCP tool skipped each hook, the lifecycle eval gave that broken repository pass=True, and the eval job was green on sessions that never reached a model. Spec: `docs/specs/evidence-trust-anchor/`, built through the plugin's own lifecycle.

### Breaking
- **A repository needs `.aidlc.json`** (`aidlc config init --cmd "<full suite>" --junit "<report glob>"`). `aidlc verify` runs that command and no other; `--cmd` with another command is a usage error. The gates read the file from the default branch (`origin/<default>`, else the local branch), so a branch that edits or deletes it still runs the default branch's command. A file that exists only on the branch is onboarding: it is used, and every gate says so.
- **JUnit is the traceability proof.** With a JUnit glob, a run without a readable report fails the gate, and each `Verify: test` story needs a test case that ran and passed with its ID in the name. The text search stays only behind `"junit": "none — <reason>"`, with a warning.
- **Gates are cumulative.** `planned` includes `accepted`, `verified` includes `planned`, `reviewed` includes `verified`, `shipped` includes `reviewed`. A stage set by hand grants nothing up to `shipped` (`implemented` records a merge and is unchanged).
- **The revert check is on by default** (`"revert_check": false` turns it off, and `aidlc ci` lists that). `aidlc verify` refuses a checkout with uncommitted code, or uncommitted changes in a file the check rewrites, and the `verified` gate needs a red revert check of this code (or its skip with a reason).
- **`shipped` needs a result from CI.** When the provider reports no check, the gate fails; the `CI:` line of ship.md counts only when the config waives CI (`"ci": "none — <reason>"`).
- **An approval is an event.** `aidlc approve <spec>` logs the SHA-256 of spec.md; the accepted gate, and every later one, needs it to match, so an edit after the approval needs a new one. A name typed into `accepted_by` approves nothing. Specs in flight: run `aidlc approve` once.
- **`reviewed` needs the reviewers' returns** unless the config waives them (`"review": {"returns": "none — <reason>"}`).

### Added
- **Revert check.** Before the green run, `aidlc verify` puts the production source changed since the merge base back to its base version and runs the pinned command, which must fail (a timeout does not count). With JUnit, at least one story of the spec must have a test that stopped passing; stories whose tests still pass are listed. The tree is restored from HEAD, and a marker lets the next command finish the restore after a killed run.
- **`aidlc ci`**: reads the config from the base ref, runs the revert check and the pinned suite on the checked-out head, and evaluates every spec bound to the branch with that result. It reads no `verify` or `revert-check` line from a ledger and writes nothing to a spec folder. `--require reviewed` (default) fails a spec that is not there yet. The summary lists what it cannot check: who is said to have approved and reviewed, every waiver, and ONBOARDING. Packaged as `.github/actions/aidlc-gate`.
- **Reviewer returns.** `hooks/record-returns.py` stores what the review-stage code reviewer and QA agent return, verbatim, in `<spec>/returns/` with the agent, axis, code fingerprint and the hash of the text. The reviewed gate needs both axes and QA covered, every returned finding in review.md with the severity it was given, and the QA verdict of the latest QA return. `aidlc attest` stores a review done elsewhere.
- **`/aegisops-harness:approve <slug>`**, the command a person types to approve a spec as written.
- **Evidence guard** (`hooks/evidence-guard.py`): the model cannot run `aidlc approve` unless the user's latest command is `/aegisops-harness:approve` for that spec (`--delegated`: only when the request that started the work delegated the decisions, and the transcript shows it), cannot run `aidlc attest`, and cannot edit a spec's `ledger.md` or `returns/`.
- **The hooks read the command** (`hooks/invocations.py`): `git -C dir commit`, `/usr/bin/git push`, `bash -c "git commit"`, `gh api …/pulls`, `gh api -X PUT …/pulls/N/merge` and curl to either provider are gated like their canonical forms, and `hooks.json` routes the GitHub MCP `create_pull_request`, `merge_pull_request` and `enable_pr_auto_merge` tools to the PR and merge gates.
- **`schema: 1`** in the spec README and the config; a newer schema is refused. The formats and ledger events are frozen at schema 1 (`references/aidlc.md` "Compatibility").
- **Evals.** The lifecycle judge passes a run only when the test suite is green and every hidden check holds. `--arm control|both` runs the same cases without the plugin and reports the difference with its interval. Three cases with hidden checks proven on reference solutions: a fee across an existing ledger, wallet and statement; a storage migration from float units to cents; concurrent transfers over an asynchronous store.
- **`references/aidlc.md` "Trust model"**: prompts advise, hooks and local gates guard the default path, `aidlc ci` behind branch protection enforces. The README says how to switch that on.

### Fixed
- **First push of a new branch was blocked.** The secret gate scanned `@{u}..HEAD`; a branch without an upstream made gitleaks exit 1, and the gate reported "found a potential secret" for a clean branch. It scans the commits no remote has, and reports a scanner error as a scanner error. `git commit -a` now also scans tracked changes that were never staged, and `commit && push` scans both. Checked against gitleaks 8.21.2.
- **A merge whose PR number could not be resolved was let through** (no gh, as in a cloud session): it is judged by the checked-out branch.
- **Eval job green without signal.** A session that reached no model (no cost, no output tokens) is excluded as infrastructure; a suite with too few judged runs is `no-signal` and `--compare` exits 3; the baseline is never overwritten by such a run; `evals.yml` stops without the API key secret. The report and `check-setup` flag a baseline measured on another plugin version.
- **Rename defects of 5.0.0:** autopilot state was never pruned on a case-sensitive filesystem, question-gate state never at all; injected notes opened with `<AegisOps-Harness>` and closed with `</aegisops-harness>`; the README said 4.0.0. `check-setup` fails on a README or changelog version that differs from the manifest.

### Not measured
- The paid suites were not re-run: `evals/headless/baseline.json` still holds the 4.0.0 scores, and `L3` and the three new cases have none. Until they are, the numbers describe 4.0.0.
- The transcript tags the evidence guard reads (as the question gate does) are not a documented Claude Code interface. When they are missing the guard refuses an approval, and a person approves from a terminal.

### Verified
- 467 unit tests with node and gitleaks on the path (gitleaks 8.21.2 in CI, 8.30.1 on a developer machine; the secret-gate fixture token is high-entropy because 8.30 skips sequential ones), on Python 3.9 and 3.13 (CI runs 3.9 and 3.12); `check-setup` PASS; description lint PASS. Each proof of the assessment is a test that names its story (`ETA-n`); the forged-ledger repository of proof A passes the local gates and fails `aidlc ci`.

## 5.0.0 — 2026-11-22

Renamed from `tea-sdlc` to `AegisOps-Harness`. This is a breaking change: commands, the marketplace and the environment variables change name.

### Changed (breaking)
- Plugin identifier `aegisops-harness`. Every command is `/aegisops-harness:<name>` (for example `/aegisops-harness:aidlc`). Agents are `aegisops-harness:<agent>`.
- Marketplace `aegisops-harness`. Install with `/plugin marketplace add TeaSui/aegisops-harness`, then `/plugin install aegisops-harness@aegisops-harness`, and remove `tea-sdlc@tea-sdlc`.
- Environment variables `TEA_SDLC_*` are now `AEGISOPS_HARNESS_*`. Update any that were set in settings.
- State folder is `~/.claude/state/aegisops-harness/`. The old `~/.claude/state/tea-sdlc/` is no longer read.
- Repository moved to `TeaSui/aegisops-harness`. GitHub redirects the old URL.

Entries below keep the old name.

## 4.1.0 — 2026-11-22

Bitbucket Cloud support: the ship stage no longer stops at "gh is signed in to github.com only".

### Added
- **`scripts/pr.py`**, one PR interface: `provider`, `auth`, `view`, `create`, `checks [--watch]`, `merge`, `comments`, `reply`, `default-branch`. GitHub goes through `gh`; Bitbucket Cloud (origin on `bitbucket.org`, SSH or HTTPS) through REST API 2.0 with `BITBUCKET_EMAIL` + `BITBUCKET_API_TOKEN` (Atlassian API token, Basic) or `BITBUCKET_ACCESS_TOKEN` (Bearer). Tokens are read from the environment and never printed. Stdlib only.
- The `shipped` gate reads Bitbucket PR build statuses (latest state per key) the way it reads `gh pr checks`.

### Changed
- `ship`, `ship/no-spec.md`, `review`, `receiving-code-review` and the bootstrap use `pr.py` for every PR action. A refused push or rejected credentials is BLOCKED with the error and its fix, not a silent hand-off.
- `pr-review-gate` also guards `pr.py create` and raw `curl` POSTs to Bitbucket's `pullrequests`; `ship-gate` also guards `pr.py merge` and Bitbucket API merges, resolves Bitbucket PR numbers and URLs to their head branch, and compares Bitbucket's 12-character commit hashes by prefix.

## 4.0.1 — 2026-11-22

Fewer questions to the user inside a command. A Sonnet run on a ready-for-agent login spec asked 3 questions in 2 rounds, two of them before any Rovo search.

### Fixed
- **Question gate** (`hooks/question-gate.py`, PreToolUse `AskUserQuestion`), active only after a tea-sdlc work command (`aidlc`, a stage command, `fix`, `prompt-builder`; not `grilling`):
  - delegated input (`do not ask`, `not available for questions`, `end to end`, `Status: ready-for-agent`) blocks every question: the decision is recorded instead;
  - otherwise the first question of a command run is sent back when no Atlassian Rovo tool was called since the command started (a retry passes, so a session without Rovo is never stuck).
  - Off with `TEA_SDLC_QUESTION_GATE=off`.
- **§0 rules** (`references/aidlc.md`, `aidlc`, `build`): step 4 only after Rovo was searched for that question, one batch per stage; a missing integration contract with a configurable default is a recorded assumption, not a question; delegated input has no step 4, and a risk taken on the user's behalf is recorded as `RISK-ACCEPTANCE NEEDED:` and listed first in the final report.
- **Security engineer subagent** no longer asks or escalates as `BLOCKER`: what the files do not settle goes under `Open decisions` with a recommended answer, and the rules already assume it. Subagents return NEEDS_CONTEXT with a recommended answer and never ask the user.
- **No default jurisdiction.** `fintech-security` and `references/data-privacy-patterns.md` no longer default to Singapore (MAS TRM, PDPA): the regime comes from `docs/security.md`, the spec, the customers' country, then Rovo, else the stricter of that country's data-protection law and the group baseline, recorded. National IDs (SAID, NRIC, …) never appear raw in events or logs.

### Added
- `aidlc lint` warns when a spec names no compliance regime, or uses a national ID with no decision on how it appears in events and logs.
- `/tea-sdlc:prompt-builder` keeps the Markdown structure, adds the compliance regime, national-ID handling and external dependencies to `### Security`, tags stories other systems deliver `Verify: none`, and writes the delegation sentence when the user hands every choice over ("I approve your assumptions" does not cover later decisions).
- Lifecycle eval case `L3-delegated-pii` (ready-for-agent spec with a national ID in events and no Security section): passes only with zero `AskUserQuestion` calls; the judge reports `questions` and `risk_acceptance_records`.

## 4.0.0 — 2026-11-21

Command-driven backend lifecycle. Nothing in tea-sdlc starts from a keyword or the model's own choice.

### Breaking
- **Slash commands only.** Every skill and command has `disable-model-invocation: true` (check-setup and the description lint fail without it). The keyword router (`UserPromptSubmit`) and the passive follow-up notes (debugging after red runs, incident after a revert, docs after a merge, superpowers twins, goal state) are removed. Support skills (TDD, debugging, stack patterns, security catalogue, grounding, docs lookup) are also `user-invocable: false`: stage files Read them by path, chosen from repository files (`rules/workflow-routing.md`).
- **Commands:** `/tea-sdlc:aidlc` (whole lifecycle, resume by slug, no argument = status), stage commands `spec`, `plan`, `build`, `verify` (new: full suite, trace, placeholders → `verified`), `review`, `ship`, plus `fix` (bug or small change without a spec), `prompt-builder` (now builds a `/tea-sdlc:aidlc` input with a to-spec spec checked by the new `aidlc lint FILE`, or a `/tea-sdlc:fix` input), `eval-upgrade`, `grilling`, `receiving-code-review`, `upgrade-service-docs`, `generate-service-docs`, `reframe`, `expert-lens`.
- **No modes.** `TEA_SDLC_WORKFLOW`, lean/full mode and the fast-path tier are gone: `/tea-sdlc:aidlc` is the spec-driven lifecycle, `/tea-sdlc:fix` the no-spec path (trust boundary only under the escape hatch, with a security pass).
- **Backend only.** Removed agents: data-engineer, frontend-engineer, mobile-engineer, platform-engineer, ui-ux-designer (kept: security-engineer, backend-engineer, code-reviewer, qa). Removed skills: clarify, goal, incident-to-eval, measurement-planning, writing-software-docs, frontend-react, fintech-mobile, data-pipeline-patterns. Merged: verification-before-completion + validate-feature → `verify`; finishing-a-development-branch → `ship/no-spec.md`; dispatching-parallel-agents → `build`; spec-check → `spec` §5. Removed commands: debug-parallel, prove-it. The eval-upgrade auto-trigger hook is no longer registered (opt in from your own settings; `tools/eval-upgrade/README.md`).

### Added
- **Rovo first** (`references/aidlc.md` §0): a business or domain question goes to the files, then Atlassian Rovo MCP (`search`, then `fetch` / `getConfluencePage` / `getJiraIssue`), then a recorded assumption; the user is asked only for a security or compliance risk, money or regulatory behaviour with no source, an irreversible or production action, or contradictory sources. Sources and assumptions go into spec.md Further Notes and the final report. Subagents return NEEDS_CONTEXT instead of guessing a business rule.
- The bootstrap is a situation → command table; the session-start snapshot names the next command for each open spec.

### Measured (`claude-opus-5-5`)
| Suite | Result |
|---|---|
| passive (silence: 18 natural prompts that used to trigger skills) | **17/17 invoked nothing of tea-sdlc** (1 session crashed, excluded) · $6.43 |
| tdd (`/tea-sdlc:fix`, 4 cases × 2) | 8/8 failing test first · $7.40 |
| lifecycle (`/tea-sdlc:aidlc`, 2 cases × 2) | 4/4 reach `shipped`, 6/6 outcome checks each · L2 handed spec $3.81–4.74, 10–14 min · L1 $4.79–6.12, 14–16 min |

### Evals
- `routing/` removed (there is no router). The `passive` suite now checks silence: natural prompts must invoke no tea-sdlc skill or agent. tdd and lifecycle prompts start with `/tea-sdlc:fix` and `/tea-sdlc:aidlc`.

## 3.3.0 — 2026-11-21

The spec format is the to-spec template; stage skills are named by stage; one generated page explains the plugin.

### Changed
- **Spec = `spec.md` in the to-spec template** (Problem Statement, Solution, numbered User Stories, Implementation Decisions with `### Security`, Testing Decisions, Out of Scope, Further Notes). It replaces `requirements.md`, `design.md`, `security.md`, `ui-design.md`, and the mandatory `spec-check.md`. Story n is requirement `<KEY>-n`.
- **A handed-over spec is the spec:** the router detects the template and saves it verbatim; `Status: ready-for-agent` skips grilling.
- **`tickets.md`:** tracer-bullet vertical slices (`Blocked by`, `Covers`, acceptance checkboxes, `Status: ready-for-agent|done`). `Files:` is optional; a ticket without it builds in the main session.
- **New `grilling` skill:** a one-question-at-a-time interview that writes `GLOSSARY.md` and, sparingly, ADRs.
- **Renamed stage skills:** `brainstorming` → `spec`, `writing-plans` → `plan`, `subagent-driven-development` → `build` (absorbs `executing-plans`), `requesting-code-review` → `review`, `shipping` → `ship`. None of them shares a name with Superpowers any more.
- **`HOW-IT-WORKS.md`:** a one-page map generated by `scripts/map.py`; `check-setup` fails when it is stale or a skill has no phase.
- Legacy specs (`requirements.md`, `plan.md`) are still gated by the old rules.

### Measured (full mode, `claude-opus-5-5`)
| | 3.2.0 | 3.3.0 |
|---|---|---|
| Spec handed over (L2, 3 runs) | $6.14–10.49, 17–32 min, 244–342 doc lines, spec kept ~17% | **$3.81–4.91, 9–22 min, 163–195 lines, spec kept 95–100%** |
| Outcome prompt (L1, 2 runs) | $5.52–5.78, 19–20 min | **$4.67–5.13, 12–13 min** |
| Hidden refund checks + PR + threats | 5/5 | 5/5 |
| passive / tdd | 16/18 / 12/12 | 15/18 (17-review-out 3/3 on rerun) / 12/12 |

The lifecycle judge now also scores outcome in full mode and reads `--body-file` PR bodies. Pre-existing gap: `13-review-in` misses `receiving-code-review` on both versions.

## 3.2.0 — 2026-11-20

Terse prompts. The skills, agents, rules, references and commands were written for a model that had to be taught; a frontier model needs only what it would not do by default.

### Changed
- **Shorter prompts:**
  - Every skill, agent, rule, reference and command is rewritten with standard domain terms (RED-GREEN-REFACTOR, STRIDE, EARS, transactional outbox, expand-contract…) instead of explanations.
  - Examples are kept only where code or another agent parses the format.
  - Total size goes from 710 KB to 294 KB (−59%), and the always-loaded session bootstrap from 8.7 KB to 4.2 KB.
  - Frontmatter `name` and `description` are unchanged, so skill triggering is untouched.
- **Flat references:** the longest file → file chain goes from 21 links to 4. Rules and references no longer point to each other, except three pointers to separate procedures. 9 supporting files were folded into their `SKILL.md`, and 2 reference files into the rules of the same name.
- **Full-mode cost cuts:**
  - One blind spec-check pass.
  - Review: Spec and Standards once each, then at most one diff-only re-review by one `tea-sdlc:code-reviewer` with `AXIS: both`.
  - Coming back to review after a fix or NO-GO re-reviews only the diff.
  - Artifact budgets, e.g. `design.md` ≤ ~120 lines.
  - `references/aidlc.md` is read per stage.
  - `tea-sdlc:code-reviewer` and `tea-sdlc:security-engineer-subagent` run on `sonnet`.
- **Opening a PR:** the session runs `gh pr create` and decides from what `gh` answers, never from the remote URL. This line is now in the bootstrap and `finishing-a-development-branch`. In lean mode, 3/3 sessions had given up on the PR without trying `gh`.

### Fixed (found by an independent review of the rewrite)
- **Implementer template:**
  - It carries its own guard rails again: no `docs/specs/**` edits, a broken contract is NEEDS_CONTEXT, never revert others' work, a TDD RED run first.
  - 2 failed fix attempts → BLOCKED.
  - It has `Out of scope` and `Bailout` fields.
- **Reviewers and QA:** the per-task spec reviewer gets `AXIS: spec`, and QA receives the running target so live API checks run.
- **Loop limits:** at the limit the session stops and waits for the user.
- **`references/aidlc.md`:** it again explains `security: not-applicable`, and it lists `**/docs/specs/**` among the files the code fingerprint excludes.
- **`security.md` header:** has `Data classes:` again.

### Measured
Same refund prompt, `claude-opus-5-5`, 3 runs per mode. A new `L1-refund-lean` case is scored on outcome: `npm test`, hidden refund checks, PR opened, threats listed. The headless runner now applies a case's `env`.

| | 3.1.0 | 3.2.0 |
|---|---|---|
| Lean (default) | $1.34–1.43, 5/6 checks (no PR) | **$1.01–1.09, 6/6** |
| Full (`TEA_SDLC_WORKFLOW=full`) | $8.87–10.22 (3.0.0), 23–44 min | **$6.18–7.78, 17–23 min**, 6/6 stages, `shipped` |
| tdd | — | 4/4 |
| passive | 16/18 (baseline) | 16/18 |

## 3.1.0 — 2026-11-20

### Changed
- **Lean is the default workflow mode.** Specialist subagents multiplied the token cost of every trust-boundary change. Now every change stays in the main session unless the user opts in:
  - a trust boundary gets the **fast path with a security pass**: 3-6 lines of assets, threats and controls before the first edit (`fintech-security` as the catalogue), tests for the security behaviour, and the threats listed in the PR description;
  - the pre-PR pass runs the built-in `code-review` at `low` effort;
  - `debug-parallel` is not suggested, and the autopilot no longer points to the Security subagent.
- **Full mode** brings back the AIDLC lifecycle with subagents. It applies when any of these holds:
  - `TEA_SDLC_WORKFLOW=full` is set (for example in `.claude/settings.json` `env`);
  - the prompt asks for it ("full workflow", "AIDLC", "use subagents");
  - a spec bound to the branch is already in progress.
- The session-start note states the mode (`Workflow mode: lean` or `full`). `rules/workflow-routing.md`, the bootstrap tier table, `brainstorming`, `fintech-security`, `pre-pr-review` and the README describe both modes.
- The routing eval has a `secure` tier for the lean trust-boundary route, plus 5 mode cases (149 cases).

## 3.0.1 — 2026-11-20

### Fixed
- Dispatching a plugin agent failed with `Agent type 'backend-engineer-subagent' not found`: Claude Code registers plugin agents as `tea-sdlc:<name>`, but skills, rules, references, commands and the README named them bare. Every agent reference the model reads now uses the namespaced name (`tea-sdlc:backend-engineer-subagent`, `tea-sdlc:code-reviewer`, …), including plan `owner:` examples in `references/aidlc.md`.
- `scripts/check-setup.py` fails on a bare agent name in any bundled Markdown file or the autopilot, and accepts `tea-sdlc:<agent>` references, so the regression cannot ship again.

## 3.0.0 — 2026-11-19

AIDLC: a full-workflow change now moves through **spec → plan → build → test → review → ship → promote** as a stage machine whose gates are code. Each gate checks that the evidence exists and still matches the code; none of them asks a model. No plugin compared (superpowers, addy-osmani/agent-skills, mattpocock-skills, ponytail) enforces its lifecycle in code or traces requirements to tests; this release does both.

### Added
- **`scripts/aidlc.py`**, the lifecycle engine (stdlib only, Python 3.9+), and **`references/aidlc.md`**, its contract. Stages `proposed → accepted → planned → building → verified → reviewed → shipped → implemented`, plus `partially-implemented`, `superseded`, `abandoned`. Commands: `status`, `check`, `advance` (with `--back --reason`), `next`, `task-done`, `verify`, `ruling`, `stamp`, `trace`, `init`; every command has `--json`. Gates:
  - `accepted`: a unique `key`, keyed requirements (`RFD-1`) each with acceptance criteria and a `Verify:` method, a blind spec check with every guess closed, `security.md`, the contract gate, a recorded approval.
  - `planned`: a task graph where every requirement is covered, dependencies resolve, there is no cycle, and tasks that may run in parallel share no file.
  - `building`: the feature branch is recorded.
  - `verified`: every task ticked by a passing test command; every requirement referenced by a test (exact ID, or `test_rfd_1…` in a test name); with JUnit, every requirement has a passing test; the latest suite run is green on the current code.
  - `reviewed`: `review.md` with a Spec axis and a Standards axis that are never merged, no open finding, a QA verdict, the review stamped on the verified code, and the code committed.
  - `shipped`: `ship.md` with GO, a rollback plan and a post-release verification; CI green; the changelog mentions the version; the code unchanged since review.
  - `implemented`: the traceability table written into the spec README.
- **One evidence chain.** The code fingerprint is a hash over git blob IDs of every file except docs, Markdown, changelog and licence. It is equal for the working tree and the commit, so "the tests ran on this code, the review saw this code, this commit is that code, the PR head is this commit" is a chain of equalities. It runs in 0.2 s on 50,000 files.
- **Requirement → test traceability:** `aidlc trace` lists requirement → tasks → tests → last result, and `--write` puts the table in the spec.
- **Parallel build:** `aidlc next` gives the ready tasks in batches that share no file. `task-done` holds a lock and ticks by ID, so parallel implementers do not lose updates.
- **Decisions instead of stalls:** `aidlc ruling` records the decision, why, and what it costs if wrong. The ledger is the decision record.
- **`hooks/ship-gate.py`**: `gh pr merge` waits for the `shipped` gate.
  - It checks the branch being merged; another branch is checked out in a temporary worktree.
  - It re-checks specs already marked shipped, refuses abandoned specs, refuses a PR head that differs from the checked commit, and refuses a PR named through a variable.
  - `pr-review-gate.py` accepts a branch-bound spec that passes `reviewed`, so committing the spec files after review keeps the PR open.
- **SubagentStart rules** (`autopilot.py subagent`): every non-read-only subagent gets the house rules it never saw in the bootstrap — leaf only, return contract, TDD, requirement IDs in test names, stay in your files, contract findings go back to the dispatcher. Learned from ponytail.
- **New skills:**
  - `spec-check`: a fresh agent that reads only the spec lists what it would have to guess. Learned from superpowers' builder check.
  - `shipping`: PR, CI, version and changelog, GO/NO-GO, merge through the gate, post-release verification, promote.
- **Router:** ship/release/deploy go to `shipping`; "where are we / what's next" goes to `aidlc status`. The session-start snapshot shows each active spec's stage, the blockers of its next gate and its next parallel batch, using a fast status mode inside the 10 s hook budget.
- **`evals/`**, learned from addy-osmani/agent-skills and ponytail:
  - 144 deterministic routing cases, 0 known gaps; precision and recall per skill.
  - A description lint with a TF-IDF collision check.
  - A headless runner for paid suites with Wilson intervals and a baseline compare:
    - `passive`: 18 prompts that do not name the skill.
    - `tdd`: was the test red before the code?
    - `lifecycle`: one money feature taken from spec to ship. The fixture has a local origin and a fake `gh` whose checks run the tests.
- **CI** (`.github/workflows/ci.yml`): unit tests, `check-setup` and the free evals on Python 3.9 and 3.12. `evals.yml` runs the paid suites weekly or on demand and fails on a regression.

### Changed
- **Skills on the stage machine:** brainstorming (spec with `aidlc init`, one approval), writing-plans (task graph), executing-plans and subagent-driven-development (batches from `aidlc next`; a fresh implementer one model tier up after two failed fix rounds; version bump before the final verify), requesting- and receiving-code-review (two axes plus QA into `review.md`), finishing-a-development-branch (fast path only), verification-before-completion (the gate is the evidence), `/upgrade-service-docs` (promote stage), `/prompt-builder` (generates AIDLC prompts).
- **Docs and rules:** `writing-software-docs` writes keyed change-spec requirements. The documentation layout, workflow-routing, pre-PR review, agents registry, code-reviewer and qa-subagent all follow the stages. `rules/review-loop-limits.md` allows one fresh re-dispatch one tier up instead of a third fix round.
- **Router precision:**
  - "write", "store", "validate" and "persist" count as change verbs.
  - A monitoring alarm for errors is not a bug report; "iOS Safari" is not mobile.
  - "validate the mobile number" is not branch validation; a bare "deploy script" is not a release.

### Fixed
- **README:** a duplicated half hooks table left by the 2.9.0 edit is gone.
- **Headless eval durations:** a session that waits on background agents emits several `result` events, so durations are now wall clock instead of the last segment (84 s reported for a 12-minute run).

### Verified
- 307 unit tests; `check-setup.py` PASS; routing eval 144/144; description lint PASS.
- An independent review of the engine and hooks found 6 high and 8 medium issues, each reproduced; all are fixed test-first. The new tests fail on the pre-hardening engine: 21 failures and 9 errors.
- First lifecycle run (before hardening, no remote or CI in the fixture), one money feature from a prompt that names no skill, stage or command:
  - Both sessions passed five gates through `aidlc advance` (`proposed → … → reviewed`), with 7 and 8 keyed requirements, 14 and 15 spec guesses closed, and 4 and 7 rulings.
  - Both stopped at `reviewed` because no CI existed. One session wrote `ship.md` and recorded "no CI" instead of inventing a result.
- After hardening (default model, one run per case unless noted):
  - `tdd` 8/8 (baseline 12/12).
  - `passive` 13/17, one run excluded as a cutoff; baseline 16/18; within noise. The misses (02, 09, 14, 16) did the right work without loading the skill (fixed the bug from the test output, wrote and ran the query, re-ran the suite to prove it, confirmed eight problems by script).
  - `lifecycle` **3/3, every run 6/6 stages, score 1.0, $29 for three runs, 23–44 min each**. From a prompt that names no skill, stage or command, each session did all of the following:
    - wrote keyed requirements (7–8) and closed every blind-spec-check guess;
    - planned a task graph;
    - built with `task-done`;
    - verified on a fingerprint;
    - ran a two-axis review plus QA;
    - opened a PR through `gh`, waited for CI that really runs the tests, wrote `ship.md` and passed the `shipped` gate through `aidlc advance`.

    `aidlc trace` shows every requirement covered by a task and a passing test. No session merged: the prompt asked for "ready to ship", and the shipping skill merges only when the request covers delivery.
- The road there, recorded because each step was a real defect:
  - The first post-hardening run scored 0/3. All three sessions had hit the account's 5-hour usage limit at the same moment, and the harness counted that as failure. It now excludes runs that a limit or the API cut short, using short system notices only, so a model's summary that mentions rate limits does not count.
  - The next run scored 3/3 once the judge ignored the template's commented example guess. One session there stopped before opening a PR because the remote "looked local"; `shipping` now decides from what `gh` answers. The rerun above opened a PR in every session.

## 2.9.0 — 2026-11-19

Autopilot: the user no longer has to remember or type a slash command or a skill name.

### Added
- `hooks/autopilot.py` (`tests/test_autopilot.py`, 52 tests), registered for three events:
  - **UserPromptSubmit**: a keyword router for English prompts. It adds a short `<tea-sdlc-autopilot>` note naming the skills to load and in what order (`brainstorming` → `systematic-debugging` → `test-driven-development`; `goal`, `clarify`, `expert-lens`, `reframe` first when asked for), the trust-boundary items the prompt mentions (→ Full workflow), up to three domain skills, and the command that fits (`finishing-a-development-branch` + pre-PR review, `generate-service-docs`, `upgrade-service-docs`, `incident-to-eval`, `prove-it`, `debug-parallel`). Trust items and domain skills are named only for code work. It stays silent for slash commands, questions (a prompt ending in `?`, where only `goal`, `clarify`, `expert-lens`, `reframe` and `prove-it` still apply), small talk, past-tense reports, and changes to prose or git/ops (prompts, rules, README, branches, versions, commits). Change verbs inside command names (`/eval-upgrade`, `create-pr`) do not count, a flow written as `spec → adr → … → create PR` is not a request for its steps, and Claude vocabulary is not auth (“a new session”, `<role>` tags, LLM tokens, “author”).
  - **PostToolUse**: tracks code edited since the last test run; after three failing runs in a row it points to `systematic-debugging`, after `git revert` to `incident-to-eval`, and after a merge while a spec is still `accepted` to `upgrade-service-docs`.
  - **Stop**: verification gate. When code changed since the last test run, the session is sent back once per change set (at most three times per session) to run the tests or state why none applies. It never blocks a continuation (`stop_hook_active`). Off with `TEA_SDLC_VERIFY_GATE=off`.
- `hooks/session-start` adds a project snapshot after the bootstrap: active specs with status, contract and plan progress plus their next step, a resumable `.goal/state.md`, open plans in `docs/plans/`, a repository with no `docs/`, the superpowers plugin enabled alongside (merged user, project and local `enabledPlugins`; the session is told to use the tea-sdlc twin of each of the 11 shared skills and not to run both versions of a step), and a missing `gitleaks`, which is also shown to the user with the install command instead of surfacing only when a commit is blocked. It now also runs on `resume`, prunes per-session gate state older than 30 days (`~/.claude/state/{tdd,contract-gate,tea-sdlc/autopilot}`), and reads its JSON input (the heredoc used to consume stdin).
- `session-bootstrap`: an Autopilot paragraph. The session treats the notes as a checklist, runs fitting commands itself (`upgrade-service-docs` after GO or a merge, `generate-service-docs` offered once, `prove-it` before claiming completion, `debug-parallel` across services), does what a gate asks and retries, and asks the user only for what only the user can do.
- `scripts/check-setup.py` fails when a hook does not compile or when a `tea-sdlc:<name>` reference, or any name the autopilot can emit (`autopilot.SKILL_NAMES`), is not a skill or command of the plugin, so renaming a skill cannot leave the router pointing at nothing. 3 tests on a scratch copy of the plugin.
- `TEA_SDLC_AUTOPILOT=off` turns off the prompt and follow-up notes and the session snapshot.

### Fixed
- `skills/cdk-testing/SKILL.md` never shipped: a personal global `cdk*` exclude kept it out of git, so no install ever had the skill. The repository `.gitignore` now re-includes it, and `scripts/check-setup.py` fails when any bundled file is ignored by git (it worked in the author's checkout, so nothing else noticed).
- `tdd-gate.py` blocked read-only commands such as `cat src/math.js; ls 2>/dev/null` because any `>` (including `2>/dev/null`) made every code path in the command count as written. Seen in a real session, where it cost a turn. Shell writes are now detected by target: `>`/`>>` (not `2>`, `&>`, `>&2`), `tee <file>`, and code paths in a segment that edits in place (`sed -i`, `perl -i`) or writes from inline code. `contract-gate.py` shares the detection.
- `tdd-gate.py` recognised few test runners, so failing runs under pnpm, yarn, bun, `python -m unittest`, `mvn verify`, `gradle check`, Playwright, tox, Cargo nextest, Swift, Deno, RSpec, PHPUnit and others were not recorded as RED.

### Changed
- Descriptions of `upgrade-service-docs`, `generate-service-docs`, `prove-it`, `debug-parallel`, `executing-plans`, `writing-plans`, `subagent-driven-development` and `validate-feature` now say when to use them, which is what the session reads to invoke them without being asked.
- `plugin.json` no longer names `./hooks/hooks.json`: Claude Code loads the standard file on its own (its debug log said “names the standard hooks/hooks.json, which loads on its own”).
- README: an Autopilot section (what fires on its own, with the switches), the hooks table and the version line, which still said 2.4.0.

### Passive-trigger audit
Every skill, command, rule, reference and agent was checked for whether it works when the session reaches it on its own (from a description, the bootstrap, a hook note or a pointer), in parallel: 18 headless sessions with prompts that describe a situation without naming the skill, four read-only audits split by area (workflow skills, quality/thinking/docs, domain skills and agents, rules/references reachability) and an independent review of the hook code. Fixes were applied by four agents with disjoint file ownership.
- **Router** (from the headless misses): “tests are red” is a bug; domain skills are named even without a change verb, with tighter keywords (no Datadog skill for CloudWatch alarms, no React skill for React Native, no messaging skill for Pact consumers) and a new `backend-languages` entry; “threat model” points to `security-engineer-subagent`; a question that opens with does/is/how stays a question even when it ends with an ask; new intents for readiness before a PR (`validate-feature`), “get it reviewed” (`requesting-code-review`) and “give me the source” (`find-docs`).
- **Hook code** (from the review): shell writes missed by the new detector are caught again (`1>`, `&>`, `&>>`, `>|`, every `tee` operand, `sed --in-place`, `perl -p -i`, inline Python writes across lines); a test run is a segment that starts with a runner, so `npm install -D jest`, `cat jest.config.js` or `mvn verify -DskipTests` no longer clear the verification gate or record RED, and a write chained after a test run is tracked; path detection is linear (a 40k-character command took 51 s before); state files are written atomically and not rewritten by read-only calls; `check-setup.py` loads each root's autopilot privately and runs the session-start hook with a scratch HOME so it never prunes real state; `rules_bytes` is replaced by `bootstrap_bytes` (the always-on cost).
- **Bootstrap and workflow skills**: skills are named `tea-sdlc:<name>` and win over same-named superpowers skills; opener skills (`goal`, `clarify`, `expert-lens`, `reframe`) may precede brainstorming (a headless “end-to-end” prompt never loaded `goal` before); brainstorming walks the trust-boundary check first and writes the spec folder (README frontmatter, requirements, design, contracts, ADRs) with one approval point in the full workflow only; `finishing-a-development-branch` commits, records the pre-PR review before `gh pr create`, finds the base branch itself, keeps the worktree after a PR and promotes docs after a merge; `subagent-driven-development` names its prompt templates and closes with QA and `upgrade-service-docs`; `dispatching-parallel-agents` no longer fires on the fast path; `writing-plans` uses one checkbox per task (what the snapshot and `executing-plans` read).
- **Quality skills and commands**: one owner per “before done” role (`verification-before-completion` routine, `prove-it` when the user doubts, `validate-feature` for a whole change set); `requesting-code-review` follows `rules/pre-pr-review.md` per tier and records `mark-pr-review.py`; `generate-service-docs` runs on the current repository when no service is named; `writing-software-docs` saves spec artifacts and creates the spec README; `find-polluter.sh` no longer reports “all clean” when no test file matched; `incident-to-eval` stops for a local revert; `context7-mcp` is removed (a subset of `find-docs`); superpowers leftovers removed from `receiving-code-review`.
- **Rules and references**: `workflow-routing.md` agrees with the bootstrap (brainstorming first, two tiers only); `rules/agents.md` is a short registry; the staleness check counts commits since the doc and uses the README `updated:` field; the dispatch contract reference lost its TechLead/BA wording and half its size; the README template no longer disables the contract gate; one canonical `references/observability-patterns.md`; unsourced regulatory deadlines removed from `data-privacy-patterns.md`; CONTRIBUTING gains a reachability rule.
- **Domain skills and agents**: `backend-languages` reads its language files by path and is usable on the fast path; `data-engineer` uses the reference's PII scale; agents preload only their core skill (data-engineer about 13k tokens lighter per dispatch); every agent ends with the status/evidence/exit-check contract; implementers escalate contract-gate findings instead of editing `contracts/`; `fintech-security` is a candidate-control catalogue for the security agent; corrected code that would mislead an implementer (money as floats, 2-decimal currency assumption, axum 0.8 paths, pact-go v2, Delta Z-order on a partition column, unbound JDBC watermark, NULL-blind SCD2, expand/contract rename, Gradle without `useJUnitPlatform()`, X-Ray wildcard IAM test), library facts checked with Context7 or the package registries where noted in the agent report.

### Verified
- `python3 -m unittest discover -s tests`: 109 tests pass. `python3 scripts/check-setup.py`: PASS.
- Headless runs with `claude -p --plugin-dir` (Claude Code 2.1.319, `sonnet`), one run per scenario. The prompt note reached the model verbatim. On “add mul()” the session loaded `brainstorming`, stated Fast path, and wrote and ran a failing test before the code. On a “pure rename” it first finished with “I ran no tests”; the Stop gate sent it back, and it checked the callers and ran `npm test` before reporting.
- Passive triggering, 18 headless sessions (Claude Code 2.1.319, default model, one run per case, prompts that describe the situation without naming the skill): 9/18 loaded an expected skill before the audit, 14/18 after it, 16/18 after the last router and brainstorming fixes. The two left are a one-line failing test the session fixed from the test output without `systematic-debugging`, and a single SQL query it wrote and ran without `database-patterns`.
- Trimmed `test-driven-development` (363 → 154 lines) and `systematic-debugging` (307 → 112 lines), the two skills loaded on almost every code prompt; every rule kept, duplicated rationale and a long platform-specific example removed. Measured on 12 headless sessions per version (4 code-change and bug prompts × 3 runs): a failing test run before the first production edit in 12/12 before and 12/12 after, tests run after the last edit in 12/12 both times, session cost $6.44 → $5.93 (small sample).
- Library facts in domain skills checked against primary sources (Rust 1.85 release notes, Maven Central, Delta and Spark source, MySQL and PostgreSQL manuals, Apple HIG, pub.dev, Datadog docs): the observability example no longer tags payment amounts and uses one tracing API; the CDK wildcard-IAM test no longer flags `…/index/*` ARNs; the mobile agent defaults to drift instead of Hive/Isar (no release since 2022/2023); local-database encryption points to maintained packages.
- Router precision, replayed locally on 198 distinct past prompts of one user (not committed): the first version annotated 82 of them, mostly questions, prompt/README edits and git chores; this release annotates 16, each a code change, a bug report or a pasted implementation prompt.

## 2.8.0 — 2026-11-17

### Removed (breaking)
- `agents/tech-lead-subagent.md` and `agents/business-analyst-subagent.md`. Their runs added cost without value when acceptance criteria were given and no external contract changed. The main session now writes `requirements.md`, `design.md`, `contracts/`, ADRs and `glossary.md` (skills `brainstorming`, `writing-plans`, `writing-software-docs`); Security and UI/UX keep their agents. `references/documentation-layout.md` and `rules/strategic-output-persistence.md` name the main session as the single writer of those files.
- The orchestrator tier and the skill `orchestrating-multi-domain-work`: a trust-boundary change is now a full workflow whatever the number of domains (independent domain tasks run in parallel when safe, then code review, then QA).
- The coordinated-fast-path tier: fast path covers several domains without a trust boundary (task order in 2-3 lines, dependency order, integration check before merge). Routing now has two tiers.

### Added
- Skill `measurement-planning`: the measurement and growth part of the former BA agent (North Star, funnel, event taxonomy, experiments, GTM) as a specification skill; it writes `measurement.md`.
- Contract gate: `scripts/check-contract.py` checks a spec's `contracts/` when its README declares `contract: external` (OpenAPI full document or delta: operationId, 2xx response, `{error:{code,message}}` envelope, resolvable `$ref`; breaking-change detection against the authoritative source unless `breaking: approved`). YAML is parsed with PyYAML when installed, else with ruby (preinstalled on macOS); with neither, the gate warns and does not report a clean pass. `hooks/contract-gate.py` blocks the first production change of a session once when an active spec fails it; `hooks/pr-review-gate.py` blocks `gh pr create` while it fails. `qa-subagent` runs it. 23 unit tests.

### Changed
- `contract: none | external`, `contract_source` and `breaking` join the spec README frontmatter.

## 2.7.0 — 2026-11-17

### Changed
- `brainstorming` runs first for any code-changing request, like Superpowers: `session-bootstrap` makes it the first action (before reading files, choosing a tier or asking questions), including when the prompt comes from `/prompt-builder`. The skill scales by tier (2-3 lines for a routine fix, a full design for trust-boundary work), confirms inputs that are already given, and never blocks a non-interactive or delegated run.
- `session-bootstrap` carries the tier table and the six trust-boundary items inline, so the tier is stated before any edit instead of depending on the model reading `rules/workflow-routing.md`.
- `/prompt-builder`: a contract is "external" only when it has consumers outside the changed module (HTTP/RPC API, event, shared schema, public library API). TechLead (contract-mode) and its ADRs are used only for an external contract change, and BA only when requirements are unresolved or need measurement; otherwise the main session writes `design.md`, `requirements.md` and the ADR. Generated SDLC prompts start with the `brainstorming` step.
- Agent definitions: when-to-use guidance for the Playwright tools (frontend, QA), the Slack / Microsoft 365 / web research tools (BA, read-only, cited, optional) and the draw.io tools (tech lead, UI/UX), each with a fallback when the connector is missing. `code-reviewer` frontmatter matches the other agents (`name` quoted, `color`).

- TDD runs passively: `session-bootstrap` requires the `test-driven-development` skill before production edits on behavior changes and bug fixes, and the skill opens with a gate that requires a shown failing run. Measured on one small rule change, 5 runs per configuration, TDD counted only with a failing test run before the production edit: no plugin 0/5; the 2.6.0 plugin as released 4/5; this release (bootstrap rule, skill gate and hook, each tried alone and together) 5/5. At this sample size the differences among the plugin variants are not distinguishable; the hook did intervene in 3 of the 5 hook-only runs, each time turning a combined test-and-code write into test, failing run, then code.

- New advisory hook `hooks/tdd-gate.py` (`tests/test_tdd_gate.py`): a `PostToolUse` Bash hook records a failing test run per session; a `PreToolUse` hook (Edit/Write/MultiEdit/Bash) blocks the first production-code change of a session that has no recorded failing run, once, with a reminder to write the test and see it fail. Later attempts pass, so refactors and doc/config changes cost one turn. Skipped for test files, non-code files, repositories without a test setup and with `TEA_SDLC_TDD_GATE=off`; it never blocks on its own errors.

### Removed
- `rules/user-facing-output.md`, `rules/session-scope.md`: nothing referenced them and the behavior already held without them; their essentials are now two short paragraphs in `session-bootstrap`.
- `rules/security.md`: duplicated each implementation agent's embedded security checklist and the Security agent's rules; secrets are enforced by the `security-gate` hook. References now point to the checklists.

### Moved
- `rules/single-source-of-truth.md` → `CONTRIBUTING.md`: it is an authoring rule for maintainers, not an agent runtime rule, so it is no longer a bundled rule.

## 2.6.0 — 2026-11-16

### Fixed
- Project instructions reach dispatched agents: before dispatching into a worktree or another checkout, the dispatcher checks that each cited instruction file exists there and is non-empty, else cites the main checkout's absolute paths (`rules/dispatch-prompt-contract.md`). `scripts/check-setup.py` warns when `CLAUDE.md` is tracked but empty at HEAD or `.claude/rules/` is untracked or ignored.
- Ignored docs: layout §6.7 requires docs to be tracked (`!/docs/` and `!/docs/**` in the repository `.gitignore` override a personal `core.excludesFile`); `/upgrade-service-docs` stops instead of creating a living file that is ignored or present in another checkout, and runs after `GO` on the merged or integration branch; `check-setup.py` warns when `docs/` paths are ignored.
- Spec status inflation: `source_revision` must name a commit that contains the change; an uncommitted or unmerged change stays `accepted` (layout §5 step 5).
- Test totals are read only from the result set of the command that ran, never aggregated across result directories such as Gradle's `build/test-results/*` (`references/agent-discipline.md` § Verification).
- CI YAML command items containing `: ` or starting with a YAML indicator are quoted and verified by parsing (`agents/platform-engineer-subagent.md`).
- Every count in a subagent return names what was counted and the command that produced it (`rules/subagent-return-format.md`).

### Changed
- Coordinated fast path: lanes run in parallel unless one needs another's output (e.g. a RED test before the fix); the plan states the order.
- Pre-PR review with a non-GitHub remote: the `gh` hook does not apply, so the pass is still run and recorded with `scripts/mark-pr-review.py`, and the PR description is handed to the user.
- `check-setup.py` takes `--project` (default: current directory) for the warnings above, skips them for the plugin's own repository, and reports `project` in its JSON. Covered by `tests/test_check_setup.py` (stdlib `unittest`, isolated from the user's git config).

## 2.5.0 — 2026-11-15

### Removed
- `/new-project`, `/tdd-feature` and `/map-codebase`, with the `codebase-mapper` agent and everything only they used: `references/planning/` and the whole `templates/planning/` tree. The TDD flow lives in the `test-driven-development` skill and the fast path in `rules/workflow-routing.md`; project initialization and `.planning/codebase/` maps are no longer part of the plugin.

### Changed
- Living docs absorb what the codebase maps covered: `architecture.md` gains **Code conventions** and **Test strategy**, `troubleshooting.md` gains **Known concerns / tech debt** (layout §2). `/generate-service-docs` builds them from source, `/upgrade-service-docs` refreshes them after a change, and `/prompt-builder` has implementers read them before writing tests.
- `references/documentation-layout.md`, `rules/`, `references/model-guide.md` and the README no longer mention the removed commands. `.planning/` is no longer referenced anywhere: the `Traces:` field in `requirements.md`, layout resolution rule 6 (`.planning/` workflow state; former rule 7 *Fast path* is now §6.6), the Spec Kit/GSD note and the `commit_docs` preference are removed.

## 2.4.0 — 2026-11-14

### Added
- Three thinking-tool skills that trigger from the situation (no slash command needed) and remain callable by name:
  - `clarify` — inspect the project first, then ask only the questions whose answers change the work, each with the default that applies if unanswered.
  - `expert-lens` — what the field's best practitioner would notice, do first and refuse to do, with evidence per observation.
  - `reframe` — strongest case against the current view, its load-bearing assumption, a different framing and the cheapest check that settles it.
- The eval-upgrade tool is bundled at `tools/eval-upgrade/` (Node ≥ 20, zero dependencies). `/eval-upgrade` no longer needs `$EVAL_UPGRADE_HOME` or any external checkout. Results, proposals, arena ledgers and the optional `config.json` live in `~/.claude/state/eval-upgrade` (`$EVAL_UPGRADE_STATE_DIR` overrides), so they survive plugin updates.
- `hooks/hooks.json` registers the eval-upgrade auto-trigger (`PostToolUse`, async). It is inert unless `autoTrigger.enabled` is set in the state `config.json`.

### Changed
- eval-upgrade arena: the challenger is auto-promoted only if it reaches `arena.pointsToWin` (10) before the champion reaches `arena.pointsToDefend` (4). The previous symmetric first-to-10 race promoted a challenger of equal quality half the time; the new rule does so about 5% of the time.
- eval-upgrade: models are family aliases (`sonnet`, `opus`) instead of pinned ids; headless calls run without tools or skills so an installed copy of the asset under test cannot leak into a duel; the judge scores the answers rather than the instruction-file rubric; promotion and apply are confined to the directory that was evaluated, so `--target` arenas can promote; plugin-namespaced skill and agent names resolve in the auto-trigger; dashboard output is HTML-escaped and `server.mjs --open` passes the session token straight to the browser.
- `/prove-it` covers factual claims (root cause, code facts, external API facts) as well as completion claims, requires each check to be one that would fail if the claim were false, and reports `VERIFIED` / `NARROWED` / `REFUTED` / `UNVERIFIED` with the record corrected.
- `verification-before-completion` rewritten in the plugin's plain register (142 → 43 lines): same four-step gate and claim/evidence table, reasons in place of threats, plus explicit handling for checks that cannot run or that the user waived. A 72-session comparison on Sonnet and Haiku found no behavioral difference from the previous text; the change is for consistency and size.

## 2.3.1 — 2026-11-12

### Fixed
- `/prompt-builder` SDLC-flow prompt now matches `references/documentation-layout.md` and the service-docs commands: scoped paths (`<service>/docs/` or system root), read-layout-first and reuse of existing locations, single writer per spec file, `plan.md` for coordinated tiers, ADR ownership/numbering/immutability, fast-path living-doc update, implementers never edit specs/ADRs/living docs, and protected folders are never moved or deleted.

## 2.3.0 — 2026-11-12

### Changed
- `/generate-service-docs` and `/upgrade-service-docs` now ensure `<service>/docs/adr/` (and the system-root `docs/adr/`) exists, index ADRs in the service `README.md`, and report missing/candidate ADRs. ADR content is still owned by tech-lead-subagent and never written by these commands.
- `/prompt-builder` has an SDLC-flow track for software changes: generated prompts follow spec → adr → tdd → implement → test → create PR with a gate per stage. Non-software prompts keep the minimal/full tracks.

## 2.2.0 — 2026-11-12

### Added
- `references/sonar-way.md`: SonarQube "Sonar way" quality gate and code rules for implementation agents (backend, frontend, mobile, data, platform), referenced from their required reading and from `rules/patterns.md`.

## 2.1.0 — 2026-11-10

### Removed
- Vendored `building-with-the-claude-api` skill (3.2 MB, self-described as largely obsolete). Replaced by Claude Code's built-in `/claude-api` skill plus live sources (docs `.md` pages, `llms.txt`, docs MCP server, Context7) listed in `references/ai-integration-patterns.md`.

### Changed
- Model guidance is version-agnostic: agents use family aliases that resolve to the latest release; API code resolves the latest ID via the Models API (`line`, `lifecycle`) and pins it in config. `check-setup.py` rejects versioned IDs in agent frontmatter.

## 2.0.0 — 2026-11-10

### Breaking
- Subagents consolidated 17 → 12:
  - `devops-engineer-subagent` + `aws-infrastructure-subagent` → `platform-engineer-subagent`
  - `ai-engineer-subagent` → merged into `backend-engineer-subagent`
  - `growth-marketer-subagent` → merged into `business-analyst-subagent` (measurement mode, `measurement.md`)
  - `api-test-agent` → merged into `qa-subagent` (Phase 2b live API validation)
  - `agent-orchestrator` → skill `orchestrating-multi-domain-work`, run by the main session (no nested subagents)
- Project documentation paths unified under `references/documentation-layout.md`: change specs in `docs/specs/<feature>/`, ADRs in `docs/adr/`, living reference docs in `docs/*.md`. Role folders (`docs/requirements/`, `docs/security/`, `docs/contracts/`, `docs/design/`, `docs/domain/`) are read as legacy only.

### Changed
- Model/effort per agent follow `references/model-guide.md`: Opus for tech-lead, security and code review; Sonnet for implementers, BA, UI/UX and QA; Haiku for codebase mapping.
- `/generate-service-docs` and `/upgrade-service-docs` share the canonical layout, never touch `specs/`, `adr/`, `plans/` or legacy folders, and `/upgrade-service-docs` owns spec promotion.
- Bundled files are referenced via `${CLAUDE_PLUGIN_ROOT}` (agents, commands, skills) or plugin-root-relative paths (rules, references) instead of `~/.claude/`. Planning templates are bundled under `templates/planning/` and `references/planning/`.
- `scripts/check-setup.py` rewritten as the plugin validator (manifests, frontmatter, bundled references, SessionStart contract).
