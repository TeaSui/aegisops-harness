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

1. **Two approvals.** After `spec`: the user types `/aegisops-harness:approve <slug>`. After `plan` (plan.md and tasks.md): `/aegisops-harness:approve <slug> --plan`. Each continues this run. Input that hands the decisions over ("do not ask", "end to end", `Status: ready-for-agent`) records `aidlc approve ... --delegated` instead (nobody read it: say so first in the report).
2. **A missing contract:** ask once, stop BLOCKED until supplied; never assume an endpoint or field.
3. **Stop-and-ask:** 3 failed attempts at the same cause; data deletion or a migration; code that contradicts the spec; a path the bootstrap lists for a human (migrations, auth, payments, infra, CI files, destructive SQL: stop with the diff for them to read).
4. **Merge and deploy** need the user's words ("merge", "release", "deploy"); else stop with the PR open and `shipped`.

A gate that fails is not a stop: fix what it names and rerun. Open questions are asked before the spec is written; what stays unanswered is an `Assumption:` line in spec.md Context; rulings go under Decided in PROGRESS.md.

## Report
Stage reached, PR link, assumptions and rulings, open risks, the Learn answers, next command.
