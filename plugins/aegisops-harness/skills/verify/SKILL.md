---
name: verify
description: "Stage 4: run the pinned full suite once, trace each criterion to a passing test. Runs only when the user asked for the verify stage or /aegisops-harness:aidlc runs it."
argument-hint: "[spec slug]"
---

# Stage 4: verify

`aidlc` = `python3 "${CLAUDE_PLUGIN_ROOT}/scripts/aidlc.py"`, `<f>` = spec folder or slug.

## 1. Spec stage
1. The spec is `building` with every task done, the code committed. A version bump in a manifest goes in now.
2. **One deterministic gate, until green before any review:** `aidlc advance <f> verified`. It checks the files, then runs the pinned full suite once (the third and last test run; red and green ran only unit tests) and needs a passing JUnit test per `Verify: test` criterion. Nothing is stored: the green result is the one just run. `aidlc verify <f>` runs the same without moving the stage. The revert check is off unless `.aidlc.json` sets `revert_check: true`.
3. The pinned command is `.aidlc.json` on the default branch (format below); you do not choose it. None yet: `aidlc config init --cmd "<the project's full lint, types, tests, secrets and contract-diff command>" --junit "<report glob>"`, make the runner write that report to a git-ignored folder, commit, and name the file first in the report: a person must read it before the merge.
4. With the revert check on, a suite that stays green without the change proves nothing: write the test that exercises it, never weaken the check. A criterion with no passing test: write it test-first.
5. Integration or contract tests that need no new service: run them; one that needs a service you cannot start is BLOCKED, named in the report.
6. Run long commands in the foreground with the Bash timeout raised (up to 600000 ms) so the user sees the output; a background run or `Monitor` only past 10 minutes, after saying what you wait for.

Update PROGRESS.md. Next: `/aegisops-harness:review`.

## 2. Without a spec (`/aegisops-harness:fix`)
Run the full suite and read exit code and counts; the regression test was seen failing before the fix.

## 3. Evidence for any claim
| Claim | Needs | Not enough |
|---|---|---|
| Tests pass | 0 failures, full suite, this code | a stale run; a selection |
| Bug fixed | the symptom no longer reproduces | code changed |
| Regression test | failed before the fix, passes after | passes once |
| Stage reached | `aidlc check <f> --to <stage>` passes, quoted | your reading of the files |

Keep PASS, FAIL, SKIPPED and BLOCKED distinct. "Should" and "probably" are claims ahead of evidence.

## Format: `.aidlc.json`

```json
{ "schema": 1, "verify": { "cmd": "npm run test:ci", "unit": "npm run test:unit", "junit": "reports/*.xml" } }
```

- `verify.junit` is the glob of JUnit reports, or `"none — <reason>"` (criteria are then traced by a text search, with a warning). Keep reports git-ignored. `"ci": "none — <reason>"` for a repository without CI.
- It is read from the default branch (`origin/<default>`): a branch cannot change the command that verifies it. A file only on the branch is onboarding: used, with a warning a person must read.
- `verify.unit` (optional) is the fast unit-test command of the task loop (`Test:` of each task narrows it); `verify.cmd` stays the full pinned command and runs once.
- `verify.revert_check` (optional, default `false`): an extra suite run for repositories that want it. Production source changed since the merge base goes back to its base version; the suite must go red (with JUnit, a criterion's test must stop passing); HEAD is restored.
