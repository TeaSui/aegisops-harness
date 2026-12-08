---
name: aidlc
description: Run the whole backend lifecycle for one feature, from a request or a slug; no argument lists specs. Runs only when asked for by the user or by /aegisops-harness:aidlc.
argument-hint: "[feature request | pasted spec | spec slug]"
---

# /aegisops-harness:aidlc

`aidlc` = `python3 "${CLAUDE_PLUGIN_ROOT}/scripts/aidlc.py"`; run every command yourself. Input: `$ARGUMENTS`. State is the spec folder; start a resumed run from its `PROGRESS.md`.

- **Empty:** `aidlc status`; one row per spec (stage, first blocker, next command) and stop.
- **A slug** `aidlc status` knows: resume at its stage. **Anything else:** a new feature, start at `specify`.

**Show progress.** At the start create one task per remaining stage with `TaskCreate` (specify, plan, execute, verify, integrate, learn); mark each `in_progress` with `TaskUpdate` when its stage starts and `completed` when its gate passes, and say in one line what the stage is doing as it starts. **Long commands in the foreground.** Run the suite and other long commands in the foreground with the Bash timeout raised (up to 600000 ms) so the user watches the output. Use a background run or `Monitor` only when it can exceed 10 minutes, and then say in one line what you start and what you wait for, and say when it finishes: never wait on a background run silently.

Invoke the stage's skill with the Skill tool, follow it to its end, go straight to the next row:

| Spec stage | Invoke (Skill tool) | Ends at |
|---|---|---|
| none, `proposed` | `aegisops-harness:specify` | `specified` |
| `specified` | `aegisops-harness:plan` (plan.md, tasks.md) | `planned` |
| `planned`, `executing` with open tasks | `aegisops-harness:execute` | every task done |
| `executing`, all done | `aegisops-harness:verify` (the suite, then the review) | `verified` |
| `verified` | `aegisops-harness:integrate` | PR open, CI green, `integrated` |
| `integrated`, PR merged | `aegisops-harness:learn` | `learned` |

## Stops (the only ones)

1. **Two stops: the spec and the plan.** Each is the questions and approval stop of that stage's skill (`specify` steps 3 and 5, `plan` step 4); this skill adds nothing to it. After the plan approval carry straight on to `integrate`: no other question and no stop between the two. Input that hands the decisions over ("do not ask", "end to end", `Status: ready-for-agent`) records `aidlc approve ... --delegated` instead (nobody read it: say so first in the report).
2. **A missing contract:** `specify` step 1 asks in rounds until its source and fields are known; stop BLOCKED until supplied; never assume an endpoint or field.
3. **Stop-and-ask:** the cases of the `stop-and-ask` rule (loaded at session start), with the diff.
4. **Merge and deploy** need the user's words ("merge", "release", "deploy"); else stop with the PR open and `integrated`; once it is merged, `/aegisops-harness:aidlc <slug>` runs `learn`.

A gate that fails is not a stop: fix what it names and rerun. Open questions are asked in those two stages (the `specify` step 3 rounds, the `plan` step 4 rounds); what stays unanswered is an `Assumption:` line in spec.md Context; routine choices go under Decided in PROGRESS.md.

## States and PROGRESS.md

The book's six phases, as statuses: `proposed → specified → planned → executing → verified → integrated → learned`; `aidlc status` shows them, `aidlc check <f> --to <stage>` names what a gate lacks. Only `aidlc advance` moves README `status:`. `advance <f> <stage> --back --reason "…"` goes back (to `specified` or earlier it clears `plan_approved_by`, to `proposed` also `approved_by`).

PROGRESS.md is the handoff for a fresh session; update it at the end of each stage: `## Decided` (routine choices no criterion fixes, each with its reason), `## Surprises` (unexpected code, assumptions, non-obvious findings from the build, one line each with its task), `## Done`, `## Next`.

## Report
Stage reached, PR link, assumptions and decisions, open risks, the Learn answers, next command.
