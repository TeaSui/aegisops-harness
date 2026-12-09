---
name: learn
description: "Stage 6: after the merge, five answers in learn.md and the spec amended. Runs only when the user asked for the learn stage or /aegisops-harness:aidlc runs it."
---

# Stage 6: learn

`aidlc` = `python3 "${CLAUDE_PLUGIN_ROOT}/scripts/aidlc.py"`, `<f>` = spec folder or slug. The book's Learn phase, "the one most teams skip, and the one that makes a spec compound instead of rot": after the merge, update the spec to what changed in the build, note in the rules what worked or went wrong, and queue what the spec revealed for the next iteration.

## 1. Spec stage
1. The spec is `integrated` and its PR merged. Work on the target branch, never in an implementation worktree.
2. **Write `learn.md`**: five one-line answers, each starting with its label. Read the task commit messages (`git log`) for what the build decided or surprised you with.
   - `Spec:` was it accurate? What changed during the build (an amendment is step 3).
   - `Plan:` did it miss a trade-off?
   - `Checks:` were any done checks wrong?
   - `Rules:` is a rule, skill or test worth capturing (a lesson for `.claude/rules/`, with its why)?
   - `Next:` what scope exceeds this cycle, as the next spec's slug?

   A defect that escaped becomes a regression test (`/aegisops-harness:fix`), not a note. For an AI incident, use the [evaluation intake](${CLAUDE_PLUGIN_ROOT}/references/evaluation.md) and link the reviewed regression case. "Nothing" is an answer when it says why.
3. **A yes to `Spec:` or `Plan:` amends `spec.md` or `plan.md`** (the implementation showed what they missed). Ask `Approve spec <slug> as amended?` (or `Approve plan …`), then `aidlc approve <f>` (`--plan` for the plan) records it again, with no stage change. The `spec-guard` hook lets this edit through at `integrated`.
4. **Rules.** A lesson that should bind the next feature goes into `.claude/rules/conventions.md` or `incidents.md` of the repository (`aidlc rules init` makes them), in the rule's shape: what to do, why, what instead. Ask first: the rules are the team's.
5. **Promote the docs:** `/aegisops-harness:upgrade-service-docs <service> <feature>` folds the verified behavior into the living docs, refreshes the `AGENTS.md` index (the next session's first read) and records `docs_promoted:` on the spec. A service with no living docs says so in `Next:`.
6. `aidlc advance <f> learned` (`aidlc check <f> --to learned` says why not). Commit `learn.md` and the amendments.

## 2. Without a spec (`/aegisops-harness:fix`)
The regression test is the lesson. A rule worth capturing goes to `.claude/rules/` as in step 4.

## Format

```markdown
## Learn
- Spec: accurate; RFD-3 gained a 1-minute bound in review (amended, approved again).
- Plan: missed that the ledger write needs its own transaction.
- Checks: none wrong.
- Rules: money writes go through the ledger service; added to conventions.md.
- Next: partial refunds, as spec `partial-refunds`.
```

`aidlc advance <f> learned` needs the five labelled answers, each with a word of substance; it warns when `docs_promoted:` is not set. It does not re-run the earlier gates: the PR is merged and its CI is gone.
