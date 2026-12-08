---
name: plan
description: "Stage 2: write plan.md (approach, trade-offs) and tasks.md for an accepted spec. Runs only when the user asked for the plan stage or /aegisops-harness:aidlc runs it."
---

# Stage 2: plan

`aidlc` = `python3 "${CLAUDE_PLUGIN_ROOT}/scripts/aidlc.py"`. A fix (`/aegisops-harness:fix`) writes no plan.

1. **plan.md** from spec.md, after reading how the existing code handles each concern the spec raises (the patterns, files and tests it already has) and `.claude/rules/`; no implementation code: `## Approach`; `## Trade-offs` (the most valuable part: each real alternative and why not); `## Files Affected`; `## Sequencing`.
2. **tasks.md.** Atomic tasks, one agent session each: a complete path through the layers it needs, demoable alone; prefactor first. Split a task when its `Files:` spans more than 3 files across layers or its title or done check says "and" more than once (the gate warns). `Blocked by:` only what really gates it. `Covers:` every criterion except `Verify: none`. Checkboxes are objective done checks; `Test:` names a test or command; `Files:` only to run tasks in parallel.
3. Leave every new task `Status: ready-for-agent`; when the plan is redone after `aidlc advance <f> proposed --back` (see `build` step 6), keep the `Status: done` tasks and their ticked checks and add or change only the tasks the amended spec needs. `aidlc check <f> --to planned` lists what is missing (the approval last).
   **Readiness review.** Before the approval stop, dispatch one `aegisops-harness:code-reviewer` in the foreground with `mode: readiness` and the spec folder. It judges what the gate cannot: criteria that can be decided, a plan that fits the code, tasks that prove it. Fix each blocker (plan.md or tasks.md; a spec flaw goes to the user in the approval stop), re-dispatch once, and bring what stays open to the approval stop. The reviewer's reply is not written to review.md. It runs the same way inside `/aegisops-harness:aidlc` and on delegated input; the approval stop below is unchanged.
4. **Approval stop, in rounds, whether this stage runs alone or inside `/aegisops-harness:aidlc`.** Ask until you are 99% sure that every stage after this one (build, verify, review, ship) can finish without asking the user anything. Each round is one `AskUserQuestion` call of up to 4 questions, one per concern (a trade-off with no clear winner, a risk, a task too large), the recommended option first labelled `(Recommended)`; revise plan.md and tasks.md after each answer, check again, and ask the next round while you are below 99%; a round that turns up nothing new ends the loop. **Confidence, each item yes (a no is a question):** every task has a done check naming a test and is small enough for one session; every trade-off without a clear winner is decided; the files to change exist or are new on purpose; the pinned verify command can run here (database, Docker, credentials); CI, migration order and flags for `ship` are known. For each later stage ask yourself what it would have to ask, and ask it now. Then `Approve plan <f> as written?`. Apply the user's choices, then `aidlc approve <f> --plan` (their `Approve` answer or typed `/aegisops-harness:approve <f> --plan` lets it through). Delegated input: `aidlc approve <f> --plan --delegated`. Then `aidlc advance <f> planned` and go on to build.

Update PROGRESS.md. Next: `/aegisops-harness:build`.

## Format

```markdown
# PLAN: Refunds

## Approach
One refund service behind the console.

## Trade-offs
- Console vs batch job: a batch pays out unseen.

## Files Affected
- src/refunds/model.py (new), src/refunds/api.py

## Sequencing
Model and guard first (T1), then the endpoint (T2).
```

tasks.md, one task per agent session, each with an objective done check:

```markdown
## T1: Full refund of a captured payment
Blocked by: none
Covers: RFD-1, RFD-2
Status: ready-for-agent
- [ ] A full refund returns REFUNDED and writes one ledger entry
- [ ] An amount above the capture returns REFUND_EXCEEDS_CAPTURE
Test: npm test -- refunds
Files: src/refunds/**
```

Tick each check once a test shows it (these are the task's checks; the spec's acceptance criteria are ticked by the engine at `verified`, never by hand before then). `Test:` is a unit-test command narrowed to the task's tests, run for red and green (the gate warns when it is the full suite `verify.cmd`). `aidlc task-done` runs no test: it sets `Status: done` once every check is ticked. `Covers:` takes IDs and ranges (`RFD-3..RFD-6`). Only tasks that declare `Files:` share a parallel batch (`aidlc next`). The gate warns (split the task) when `Files:` spans more than 3 files across layers or the title or a check says "and" more than once. `risks.md`, `rollback.md`, `adr.md` are optional beside the plan.
