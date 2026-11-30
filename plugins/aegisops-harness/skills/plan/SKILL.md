---
name: plan
description: Stage 2 of the backend lifecycle — approach, trade-offs and tracer-bullet tickets with an objective done check each, in tickets.md beside the spec; the plan gets its own approval, then planned.
disable-model-invocation: true
---

# Stage 2: plan

`aidlc` = `python3 "${CLAUDE_PLUGIN_ROOT}/scripts/aidlc.py"`. Format: `${CLAUDE_PLUGIN_ROOT}/references/aidlc.md` §2 (`tickets.md`). A fix (`/aegisops-harness:fix`) writes no plan.

1. **Approach first.** At the top of `tickets.md`: the approach in a few lines, the trade-offs you weighed and the one you took, what you will not do.
2. **Tickets.** Vertical slices: each a complete path through every layer, demoable alone, sized for one fresh context; prefactor first. `Blocked by:` only what really gates it. `Covers:` every story except `Verify: none`. `What to build:` the behaviour from the user's side. Acceptance checkboxes are objective done checks (a command or an observable result); `Test:` the runnable command; `Files:` only to run tickets in parallel.
3. Leave every `Status: ready-for-agent`. `aidlc check <f> --to planned` lists what is missing (the approval last).
4. **Approval.** Present the approach, trade-offs and tickets. Delegated input: `aidlc approve <f> --plan --delegated`. Otherwise ask the user to type `/aegisops-harness:approve <f> --plan` and stop. Then `aidlc advance <f> planned`.

Update PROGRESS.md. Next: `/aegisops-harness:build`.
