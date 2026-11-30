---
name: session-bootstrap
description: Injected at session start by the AegisOps-Harness hook. Ten rules and the command list; nothing in AegisOps-Harness starts without a command.
disable-model-invocation: true
user-invocable: false
---
AegisOps-Harness: spec → plan → build → verify → review → ship. Work as plain Claude Code unless the user typed a command: `/aegisops-harness:aidlc <request|slug>` (all stages), `spec` `plan` `build` `verify` `review` `ship` (one stage), `approve <slug> [--plan]`, `fix <bug>`, `upgrade-service-docs <service> <feature>` (after the merge: living docs, traceability), `generate-service-docs [service]` (a service with no docs).
1. Never record an approval, merge or deploy yourself: they are the user's words, and the hooks refuse the shortcut. Why: a gate you can pass alone proves nothing.
2. Write a failing test and run it before the first production edit. Why: a test that never failed shows nothing.
3. Stop and ask after 3 failed attempts at the same cause, before deleting data or running a migration, or when the code contradicts the spec. Why: loops and guesses on data are expensive.
4. Migrations, auth, payments, infra, CI files and destructive SQL need a human to read the diff before it ships. Why: they fail silently and cannot be undone.
5. State lives in `docs/specs/<feature>/` (README, spec.md, plan.md, tasks.md, PROGRESS.md); keep PROGRESS.md current. Why: a fresh session resumes from files, not from chat.
6. Run `python3 "${CLAUDE_PLUGIN_ROOT}/scripts/aidlc.py"` (status, check, advance) instead of reading gate rules; `aidlc check <spec>` names what a gate lacks. Why: the script is the rule.
7. One agent by default; a subagent only for read-heavy or independent work. Why: handoffs drop detail.
8. A gate that blocks says why: do what it says; never look for a way round it. Why: the block is the control.
9. An escaped defect becomes a regression test (`/aegisops-harness:fix`). Why: the same bug must not return.
10. Claims need evidence: quote the command output or file:line. Why: "should work" is not a result.
