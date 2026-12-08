---
name: verify
description: "Stage 4: the pinned suite traced to each criterion, then one fresh reviewer, two rounds at most. Runs only when the user asked for the verify stage or /aegisops-harness:aidlc runs it."
argument-hint: "[spec slug]"
---

# Stage 4: verify

`aidlc` = `python3 "${CLAUDE_PLUGIN_ROOT}/scripts/aidlc.py"`, `<f>` = spec folder or slug. The book's Verify phase, both layers of ch. 8: the deterministic gates first (hard stops: a failure goes back to Execute), then the fresh-context review.

## 1. Spec stage
1. The spec is `executing` with every task done, the code committed. Review scope = the diff against the default branch.
2. **Layer 1, until green before any review.** `aidlc verify <f>` runs the pinned full suite once (the third and last test run; red and green ran only the new tests) and shows each `Verify: test` criterion with its passing tests and the run's totals; it writes nothing. A criterion with no passing test: write it test-first. Tests that would stay green without the change prove nothing: mutation testing on the touched files, run inside the pinned command, is the way to catch them. Integration or contract tests that need no new service: run them; one that needs a service you cannot start is BLOCKED, named in the report.
3. The pinned command is `.aidlc.json` on the default branch (format below); you do not choose it. None yet: `aidlc config init --stack java|node|go|rust|php|python` starts from a preset (command, JUnit glob, the three guardrails, what to install; edit it, and scope mutation testing to what you can run), or `aidlc config init --cmd "<the project's full lint, types, tests and secrets command>" --junit "<report glob>" --lint <tool> --secrets <tool> --mutation <tool>`, each a tool the command really runs or `"none — <reason>"` (a missing one warns, a tool the command does not run fails), make the runner write that report to a git-ignored folder, commit, and name the file first in the report: a person must read it before the merge.
4. **Layer 2: dispatch one `aegisops-harness:code-reviewer`** in the foreground, fresh context, with: the spec folder path, the diff command (`git diff <default>...HEAD`), and the round (1). It walks the checklist and returns findings in the format `agents/code-reviewer.md` fixes. Hand it no conclusion of yours. A review with no findings is accepted only when every checklist `pass` names its evidence (file:line or test). One that does not goes back to the reviewer once for it; do not fill the evidence in yourself.
5. **Filter before fixing.** Read each finding against the code. A wrong one is closed `cleared: <evidence>` (evidence is code, a test or the source ticket; never a Non-Goal or Assumption you wrote yourself); a finding that says the code departs from the ticket and you cannot show otherwise is closed `deferred: <what the owner must decide>`, which warns now and blocks integrating until the line also says `resolved: <who decided what>`; a real one is fixed test-first and closed `fixed: <commit or file:line>`. Do not fix what you have not confirmed.
6. **Write `review.md`** (format below): `round:`, the checklist as the reviewer returned it (security `n.a.` only when the diff touches no trust boundary, with the reason), every finding as a checkbox line, and `Verdict:`. **Acceptance boxes:** the engine ticks the `Verify: test` criteria in spec.md as `advance ... verified` passes; you tick, by hand and before it, the `Verify: check|manual` criteria the reviewer confirmed (`- [ ]` to `- [x]`; the gate only warns for those left open). Never fix an unticked criterion by editing the spec text.
7. **Round 2 only if a blocker was fixed:** commit, `aidlc verify <f>` again (the code changed), dispatch the reviewer once more on the fix diff with `round: 2`. Anything still open after round 2 goes to the user as an open item, or `aidlc advance <f> executing --back --reason "<finding>"`. No third round.
8. **`aidlc advance <f> verified`.** It checks the files and `review.md` (four checklist items, no open blocker, `Verdict: APPROVE`, at most 2 rounds), runs the pinned suite once more (nothing stored is trusted: the green result is the one just run) and needs a passing JUnit test per `Verify: test` criterion; then it ticks those criteria (never by hand; `--back` to `executing` or earlier unticks them all). Fix what the gate lists. Leave `review.md` and README uncommitted for `/aegisops-harness:integrate`.
9. Run long commands in the foreground with the Bash timeout raised (up to 600000 ms) so the user sees the output; a background run or `Monitor` only past 10 minutes, after saying what you wait for.

Update PROGRESS.md. Next: `/aegisops-harness:integrate`.

## 2. Without a spec (`/aegisops-harness:fix`)
Run the full suite and read exit code and counts; the regression test was seen failing before the fix. Then dispatch `aegisops-harness:code-reviewer` once on the diff (checklist item acceptance = the bug and its regression test); filter, fix or clear each finding as above, one re-review of the fix diff at most. Open blockers go to the user.

## 3. Review comments that arrive later
Verify each comment against the code before acting; a wrong one gets a reasoned reply, a right one a failing test, then the fix, then re-verify. Never agree to be agreeable.

## Format: `review.md`

```markdown
---
round: 1
---
## Checklist
- acceptance: pass — every criterion walked against the diff
- standards: pass — no violation
- tests: pass — assert results, not mocks
- security: n.a. — the diff touches no trust boundary

## Findings
- [x] R1 (blocker): src/refunds/model.py:3 — over-capture accepted — fixed: guard added in 4f2a1c

Verdict: APPROVE
```

A finding is `- [ ] R<n> (blocker|warning|nit): file:line — one-line fix`; a closed one says `fixed:`, `cleared:` or `deferred:` (`resolved:` to integrate). The gate needs four checklist items (security may be `n.a.` with a reason), no open blocker, `Verdict: APPROVE`, at most 2 rounds.

## Format: `.aidlc.json`

```json
{ "schema": 1, "verify": { "cmd": "npm run test:ci", "junit": "reports/*.xml",
  "guardrails": { "lint": "eslint", "secrets": "gitleaks", "mutation": "none — run nightly" } } }
```

- `verify.junit` is the glob of JUnit reports (the runner must write one: Gradle and Maven do; Go `gotestsum --junitfile`; Rust `cargo nextest` with a junit profile; PHP `phpunit --log-junit`; Node `vitest --reporter=junit` or `jest-junit`; pytest `--junitxml`), or `"none — <reason>"` (criteria are then traced by a text search, with a warning). Keep reports git-ignored. `"ci": "none — <reason>"` for a repository without CI.
- `verify.guardrails` is the book's Layer 1 made explicit: `lint` (linter, type check), `secrets` (scanner) and `mutation` (mutation testing on the touched files), each the name of a tool that appears in `verify.cmd`, or `"none — <reason>"` (the reason shows in the verify report and the `aidlc ci` claims). One not declared warns; a named tool the command does not run fails. The `security-gate` hook already scans every commit with gitleaks; name it here when the command also scans in CI. The check matches whole words of the command (comments and `splint` for `lint` do not count) but proves the command names the tool, not that it runs (`true || gitleaks` matches): the reviewer reads the command. What the command does not cover, the reviewer carries.
- It is read from the default branch (`origin/<default>`): a branch cannot change the command that verifies it. A file only on the branch is onboarding: used, with a warning a person must read.
- `verify.cmd` is the one pinned command: the full suite, every kind of test the repository has (unit, integration, Cucumber, ...), run once. Each task's `Test:` narrows it for red and green; there is no second configured command (`verify.unit` was removed in 9.1.0).
