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

1. **Two stops: the spec and the plan.** At each one, ask in rounds until you are 99% sure that the stages after it can finish without asking the user anything (see Confidence below). A round is one `AskUserQuestion` call of up to 4 questions: one per concern (an open decision, a risk to accept, a point the sources do not settle, a departure from the request), 2-3 options each, the recommended one first and labelled `(Recommended)`. After each answer revise the artifact, check your confidence again, and ask the next round while you are below 99%; a round that turns up nothing new ends the loop. Then ask `Approve spec <slug> as written?` (at the plan: `Approve plan <slug> as written?`) with the options `Approve spec as written (Recommended)` and `Change something first`. Then `aidlc approve <slug>` (at the plan add `--plan`): the user's `Approve` answer lets the hook through once, and typing `/aegisops-harness:approve <slug> [--plan]` does too. After the plan approval carry straight on to `ship`: no other question and no stop between the two. Input that hands the decisions over ("do not ask", "end to end", `Status: ready-for-agent`) records `aidlc approve ... --delegated` instead (nobody read it: say so first in the report).
2. **A missing contract:** ask once, stop BLOCKED until supplied; never assume an endpoint or field.
3. **Stop-and-ask:** 3 failed attempts at the same cause; data deletion or a migration; code that contradicts the spec; a path the bootstrap lists for a human (migrations, auth, payments, infra, CI files, destructive SQL: stop with the diff for them to read).
4. **Merge and deploy** need the user's words ("merge", "release", "deploy"); else stop with the PR open and `shipped`.

A gate that fails is not a stop: fix what it names and rerun. Open questions are asked before the spec is written; what stays unanswered is an `Assumption:` line in spec.md Context; rulings go under Decided in PROGRESS.md.

## Confidence (what 99% means)

Before the approval question, answer each item yes from the files and the user's answers; a no is a question for the next round. For every later stage ask yourself "what would this stage have to ask me?" and ask it now.
- **Spec:** every criterion is testable alone and names its test or check; every interface has a source contract and every value a call needs (host or config property, auth, timeout) is known; every config key, flag, message or notification the build or ship needs is known or decided; every failure path, concurrency case and rollback is a criterion or a decided Non-Goal; every risk, money or regulatory rule has an owner's answer; the security controls are decided.
- **Plan:** every task has a done check naming a test and is small enough for one session; every trade-off without a clear winner is decided; the files to change exist or are new on purpose; the pinned verify command can run here (database, Docker, credentials); the version and changelog convention, CI, migration order and flags for `ship` are known.

## States and PROGRESS.md

Stages: `proposed → accepted → planned → building → verified → reviewed → shipped`; `aidlc status` shows them, `aidlc check <f> --to <stage>` names what a gate lacks. Only `aidlc advance` moves README `status:`. `advance <f> <stage> --back --reason "…"` goes back (to `accepted` or earlier it clears `plan_approved_by`, to `proposed` also `approved_by`). Side states: `abandoned --reason`, `superseded` (README `superseded_by:`).

PROGRESS.md is the handoff for a fresh session; update it at the end of each stage: `## Decided` (rulings: `Ruling: <what> — why: <evidence> — if wrong: <cost>`), `## Done`, `## Next`.

## Report
Stage reached, PR link, assumptions and rulings, open risks, the Learn answers, next command.
