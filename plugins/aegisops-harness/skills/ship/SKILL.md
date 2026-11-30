---
name: ship
description: Stage 6 of the backend lifecycle (run by /aegisops-harness:aidlc) — for a spec at reviewed, open the PR, wait for CI, changelog, ship.md with GO/NO-GO, rollback, post-release verification and the Learn step, advance to shipped, merge on request. §2 delivers /aegisops-harness:fix work.
disable-model-invocation: true
---

# Stage 6: ship

`aidlc` = `python3 "${CLAUDE_PLUGIN_ROOT}/scripts/aidlc.py"`, `pr` = `python3 "${CLAUDE_PLUGIN_ROOT}/scripts/pr.py"` (GitHub through `gh`, Bitbucket Cloud through its API; `pr auth` says whether this session can open PRs). Merge and deploy only on the user's words ("merge", "release", "deploy"); otherwise stop after step 5.

## 1. Spec stage
1. **PR.** Spec at `reviewed`. Push, `pr create --title … --body-file <file>` (body: summary, links to spec and `review.md`, assumptions and rulings (spec Context, PROGRESS.md), anything for a human to read first). `pr create` failing (push refused, no credentials) is BLOCKED: quote the error, name the fix, hand over the description.
2. **CI.** `pr checks <pr> --watch` (0 green, 1 failed, 8 pending, 2 none). `aidlc ci` is one of the checks when the repository runs it. Red is NO-GO unless unrelated and flaky: rerun once and note it. No result at all: BLOCKED unless `.aidlc.json` on the default branch waives CI; never add that waiver yourself.
3. **Version and changelog** per the project's convention (release tooling owns it: `version: n/a — released by <tool>`; a manifest: semver, bumped before `verify`; `CHANGELOG.md` entry naming the version).
4. **ship.md:** `decision: GO` only if CI is green and no blocker remains; `## Checks` (CI line with its source, migrations and their order, flags); `## Rollback` (concrete steps plus any data step); `## Post-release verification` (command, signal, pass condition); and **`## Learn`**, five short answers: was the spec accurate? did the plan miss a trade-off? were any done-checks wrong? is a rule, skill or test worth capturing? what next? A defect that escaped becomes a regression test (`/aegisops-harness:fix`), not a note.
5. `aidlc advance <f> shipped` (`aidlc check <f> --to shipped` says why not). Commit and push ship.md and the stage. Update PROGRESS.md.
6. **Merge** on request with `pr merge <pr> --strategy squash`; the ship gate hook blocks until `shipped` passes. Release through the project's deploy path, run each post-release check, append results under `## Post-release verification`. On failure tell the user what failed and the rollback; roll back production only on their word, then add a regression test. After the merge, on the target branch, run `/aegisops-harness:upgrade-service-docs <service> <feature>`: it folds the verified behaviour into the living docs and records the promotion on the spec.

**NO-GO** (red CI, a blocker, a conflict needing code): `decision: NO-GO` with the reason, `aidlc advance <f> building --back --reason "<why>"`, fix through build, verify, review (round 1 again), return here.

## 2. Without a spec (`/aegisops-harness:fix`)
Push the branch and `pr create`; the body lists the root cause, the regression test (failing then passing), the review outcome, and for a trust-boundary touch the threats checked. Wait for CI. Merge only on the user's words.

## Report
Spec stage, PR link, CI, GO/NO-GO and why, post-release results, the Learn answers, open decisions.

## Format

```markdown
---
decision: GO
version: 1.4.0          # or: n/a — <reason>
---
## Checks
- CI: green

## Rollback
Revert the merge commit; no migration.

## Post-release verification
Smoke test the refund endpoint.

## Learn
- Spec accurate? Plan missed trade-offs? Wrong done-checks?
- Rule, skill or test worth capturing? What next?
```

`aidlc advance <f> shipped` needs `decision: GO`, Rollback, Post-release verification and Learn filled, CI green according to the provider (`pr checks`), and the `version:` in `CHANGELOG.md`. `hooks/ship-gate.py` blocks a merge on a spec-bound branch until `shipped` passes.
