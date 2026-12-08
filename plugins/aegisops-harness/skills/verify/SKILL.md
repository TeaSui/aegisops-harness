---
name: verify
description: "Stage 4: run the pinned full suite once, trace each criterion to a passing test. Runs only when the user asked for the verify stage or /aegisops-harness:aidlc runs it."
argument-hint: "[spec slug]"
---

# Stage 4: verify

`aidlc` = `python3 "${CLAUDE_PLUGIN_ROOT}/scripts/aidlc.py"`, `<f>` = spec folder or slug.

## 1. Spec stage
1. The spec is `building` with every task done, the code committed.
2. **One deterministic gate, until green before any review:** `aidlc advance <f> verified`. It checks the files, then runs the pinned full suite once (the third and last test run; red and green ran only unit tests) and needs a passing JUnit test per `Verify: test` criterion. Nothing is stored: the green result is the one just run. `aidlc verify <f>` runs the same without moving the stage and writes nothing. When `advance ... verified` passes, it ticks `- [ ]` to `- [x]` in spec.md for each `Verify: test` criterion with a passing test (never by hand; `--back` to `building` or earlier unticks them all). Already at `verified` (after a fix in review), run it again: it re-proves the suite and re-ticks the criteria.
3. The pinned command is `.aidlc.json` on the default branch (format below); you do not choose it. None yet: `aidlc config init --stack java|node|go|rust|php|python` starts from a preset (command, JUnit glob, the three guardrails, what to install; edit it, and scope mutation testing to what you can run), or `aidlc config init --cmd "<the project's full lint, types, tests, secrets and contract-diff command>" --junit "<report glob>" --lint <tool> --secrets <tool> --mutation <tool>`, each a tool the command really runs or `"none — <reason>"` (a missing one warns, a tool the command does not run fails), make the runner write that report to a git-ignored folder, commit, and name the file first in the report: a person must read it before the merge.
4. A criterion with no passing test: write it test-first. Tests that would stay green without the change prove nothing: mutation testing on the touched files, run inside the pinned command, is the way to catch them.
5. Integration or contract tests that need no new service: run them; one that needs a service you cannot start is BLOCKED, named in the report.
7. Run long commands in the foreground with the Bash timeout raised (up to 600000 ms) so the user sees the output; a background run or `Monitor` only past 10 minutes, after saying what you wait for.

Update PROGRESS.md. Next: `/aegisops-harness:review`.

## 2. Without a spec (`/aegisops-harness:fix`)
Run the full suite and read exit code and counts; the regression test was seen failing before the fix.

## 3. Evidence for any claim
A claim carries the command output behind it: the exit code and counts of the full suite on this code, the symptom no longer reproducing, `aidlc check <f> --to <stage>` quoted for a stage reached. Keep PASS, FAIL, SKIPPED and BLOCKED distinct; "should" and "probably" are claims ahead of evidence.

## Format: `.aidlc.json`

```json
{ "schema": 1, "verify": { "cmd": "npm run test:ci", "unit": "npm run test:unit", "junit": "reports/*.xml",
  "guardrails": { "lint": "eslint", "secrets": "gitleaks", "mutation": "none — run nightly" } } }
```

- `verify.junit` is the glob of JUnit reports (the runner must write one: Gradle and Maven do; Go `gotestsum --junitfile`; Rust `cargo nextest` with a junit profile; PHP `phpunit --log-junit`; Node `vitest --reporter=junit` or `jest-junit`; pytest `--junitxml`), or `"none — <reason>"` (criteria are then traced by a text search, with a warning). Keep reports git-ignored. `"ci": "none — <reason>"` for a repository without CI.
- `verify.guardrails` is the book's Layer 1 made explicit: `lint` (linter, type check), `secrets` (scanner) and `mutation` (mutation testing on the touched files), each the name of a tool that appears in `verify.cmd`, or `"none — <reason>"` (the reason shows in the verify report and the ship claims). One not declared warns; a named tool the command does not run fails. The `security-gate` hook already scans every commit with gitleaks; name it here when the command also scans in CI. The check matches whole words of the command (comments and `splint` for `lint` do not count) but proves the command names the tool, not that it runs (`true || gitleaks` matches): the reviewer reads the command. What the command does not cover, the reviewer carries.
- It is read from the default branch (`origin/<default>`): a branch cannot change the command that verifies it. A file only on the branch is onboarding: used, with a warning a person must read.
- `verify.unit` (optional) is the fast unit-test command of the task loop (`Test:` of each task narrows it); `verify.cmd` stays the full pinned command and runs once.
