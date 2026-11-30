---
name: plan
description: Stage 2 of the backend lifecycle — plan.md (approach, trade-offs, files affected, sequencing) and tasks.md (atomic tasks with an objective done check each) beside the spec; the plan gets its own approval, then planned.
disable-model-invocation: true
---

# Stage 2: plan

`aidlc` = `python3 "${CLAUDE_PLUGIN_ROOT}/scripts/aidlc.py"`. A fix (`/aegisops-harness:fix`) writes no plan.

1. **plan.md** from spec.md and the code, no implementation code: `## Approach`; `## Trade-offs` (the most valuable part: each real alternative and why not); `## Files Affected`; `## Sequencing`.
2. **tasks.md.** Atomic tasks, one agent session each: a complete path through the layers it needs, demoable alone; prefactor first. Split a task when its `Files:` spans more than 3 files across layers or its title or done check says "and" more than once (the gate warns). `Blocked by:` only what really gates it. `Covers:` every criterion except `Verify: none`. `What to build:` the behaviour from the user's side. Checkboxes are objective done checks; `Test:` names a test or command; `Files:` only to run tasks in parallel.
3. Leave every `Status: ready-for-agent`. `aidlc check <f> --to planned` lists what is missing (the approval last).
4. **Approval stop.** Ask in rounds until you are 99% sure (`skills/aidlc/SKILL.md`, Stops and Confidence): each round is one `AskUserQuestion` call with a question for each concern (a trade-off with no clear winner, a risk, a task too large) with the recommended option first, then `Approve plan <f> as written?`. Apply the user's choices, then `aidlc approve <f> --plan` (their `Approve` answer or typed `/aegisops-harness:approve <f> --plan` lets it through). Delegated input: `aidlc approve <f> --plan --delegated`. Then `aidlc advance <f> planned` and go on to build.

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
What to build: a support agent refunds a captured payment once.
- [ ] A full refund returns REFUNDED and writes one ledger entry
- [ ] An amount above the capture returns REFUND_EXCEEDS_CAPTURE
Test: npm test -- refunds
Files: src/refunds/**
```

Tick each check once a test shows it. `aidlc task-done` runs `Test:` (or `--cmd`) and sets `Status: done`. `Covers:` takes IDs and ranges (`RFD-3..RFD-6`). Only tasks that declare `Files:` share a parallel batch (`aidlc next`). The gate warns (split the task) when `Files:` spans more than 3 files across layers or the title or a check says "and" more than once. `risks.md`, `rollback.md`, `adr.md` are optional beside the plan.
