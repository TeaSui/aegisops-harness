---
name: aidlc
description: Run the whole backend lifecycle for one feature — spec, plan, build, verify, review, ship — from a request or a pasted spec, or resume a spec by its slug. No argument shows every spec's stage and the next command.
argument-hint: "[feature request | pasted spec | spec slug]"
disable-model-invocation: true
---

# /aegisops-harness:aidlc

`aidlc` = `python3 "${CLAUDE_PLUGIN_ROOT}/scripts/aidlc.py"`; run every command yourself. Input: `$ARGUMENTS`. State is the spec folder; start a resumed run from its `PROGRESS.md`.

- **Empty:** `aidlc status`; one row per spec (stage, first blocker, next command) and stop.
- **A slug** `aidlc status` knows: resume at its stage. **Anything else:** a new feature, start at `spec`.

**Show progress.** At the start create one task per remaining stage with `TaskCreate` (spec, plan, build, verify, review, ship); mark each `in_progress` with `TaskUpdate` when its stage starts and `completed` when its gate passes, and say in one line what the stage is doing as it starts. **Long commands in the foreground.** Run the suite and other long commands in the foreground with the Bash timeout raised (up to 600000 ms) so the user watches the output. Use a background run or `Monitor` only when it can exceed 10 minutes, and then say in one line what you start and what you wait for, and say when it finishes: never wait on a background run silently.

Read the stage's file, follow it to its end, go straight to the next row:

| Spec stage | Follow | Ends at |
|---|---|---|
| none, `proposed` | `${CLAUDE_PLUGIN_ROOT}/skills/spec/SKILL.md` | `accepted` |
| `accepted` | `${CLAUDE_PLUGIN_ROOT}/skills/plan/SKILL.md` (plan.md, tasks.md) | `planned` |
| `planned`, `building` with open tasks | `${CLAUDE_PLUGIN_ROOT}/skills/build/SKILL.md` | every task done |
| `building`, all done | `${CLAUDE_PLUGIN_ROOT}/skills/verify/SKILL.md` | `verified` |
| `verified` | `${CLAUDE_PLUGIN_ROOT}/skills/review/SKILL.md` | `reviewed` |
| `reviewed` | `${CLAUDE_PLUGIN_ROOT}/skills/ship/SKILL.md` | PR open, CI green, `shipped` |

## Stops (the only ones)

1. **Two stops: the spec and the plan.** Each is the approval stop of that stage's skill (`spec` step 6, `plan` step 4); this skill adds nothing to it. After the plan approval carry straight on to `ship`: no other question and no stop between the two. Input that hands the decisions over ("do not ask", "end to end", `Status: ready-for-agent`) records `aidlc approve ... --delegated` instead (nobody read it: say so first in the report).
2. **A missing contract:** ask once, stop BLOCKED until supplied; never assume an endpoint or field.
3. **Stop-and-ask:** 3 failed attempts at the same cause; data deletion or a migration; code that contradicts the spec; a path the bootstrap lists for a human (migrations, auth, payments, infra, CI files, destructive SQL: stop with the diff for them to read).
4. **Merge and deploy** need the user's words ("merge", "release", "deploy"); else stop with the PR open and `shipped`.

A gate that fails is not a stop: fix what it names and rerun. Open questions are asked at those two stops; what stays unanswered is an `Assumption:` line in spec.md Context; rulings go under Decided in PROGRESS.md.

## States and PROGRESS.md

Stages: `proposed → accepted → planned → building → verified → reviewed → shipped`; `aidlc status` shows them, `aidlc check <f> --to <stage>` names what a gate lacks. Only `aidlc advance` moves README `status:`. `advance <f> <stage> --back --reason "…"` goes back (to `accepted` or earlier it clears `plan_approved_by`, to `proposed` also `approved_by`). Side states: `abandoned --reason`, `superseded` (README `superseded_by:`).

PROGRESS.md is the handoff for a fresh session; update it at the end of each stage: `## Decided` (rulings: `Ruling: <what> — why: <evidence> — if wrong: <cost>`), `## Done`, `## Next`.

## Report
Stage reached, PR link, assumptions and rulings, open risks, the Learn answers, next command.
