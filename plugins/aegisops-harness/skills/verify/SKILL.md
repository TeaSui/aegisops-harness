---
name: verify
description: "Stage 4 of the backend lifecycle — prove the built change works now: aidlc advance verified runs the pinned suite and the revert check itself and traces every acceptance criterion to a passing test. Also the evidence rules for any done, fixed or passing claim."
argument-hint: "[spec slug]"
disable-model-invocation: true
---

# Stage 4: verify

`aidlc` = `python3 "${CLAUDE_PLUGIN_ROOT}/scripts/aidlc.py"`, `<f>` = spec folder or slug.

## 1. Spec stage
1. The spec is `building` with every task done, the code committed. A version bump in a manifest goes in now.
2. **Long commands in the foreground.** Run the suite and other long commands in the foreground with the Bash timeout raised (up to 600000 ms) so the user watches the output. Use a background run or `Monitor` only when it can exceed 10 minutes, and then say in one line what you start and what you wait for, and say when it finishes: never wait on a background run silently. **One deterministic gate, until green before any review:** `aidlc advance <f> verified`. It checks the files, then runs the revert check (the suite must go red with this branch's production code put back to its base) and the pinned suite, and needs a passing JUnit test per `Verify: test` criterion. Nothing is stored: the green result is the one just run. `aidlc verify <f>` runs the same without moving the stage.
3. The pinned command is `.aidlc.json` on the default branch (format below); you do not choose it. None yet: `aidlc config init --cmd "<the project's full lint, types, tests, secrets and contract-diff command>" --junit "<report glob>"`, make the runner write that report to a git-ignored folder, commit, and name the file first in the report: a person must read it before the merge.
4. A suite that stays green without the change proves nothing: write the test that exercises it, never weaken the check. A criterion with no passing test: write it test-first.
5. Integration or contract tests that need no new service: run them; one that needs a service you cannot start is BLOCKED, named in the report.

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
{ "schema": 1, "verify": { "cmd": "npm run test:ci", "junit": "reports/*.xml", "revert_check": true } }
```

- `verify.junit` is the glob of JUnit reports, or `"none — <reason>"` (criteria are then traced by a text search, with a warning). Keep reports git-ignored. `"ci": "none — <reason>"` for a repository without CI.
- It is read from the default branch (`origin/<default>`): a branch cannot change the command that verifies it. A file only on the branch is onboarding: used, with a warning a person must read.
- Revert check: production source changed since the merge base goes back to its base version; the suite must go red (with JUnit, a criterion's test must stop passing); HEAD is restored.
