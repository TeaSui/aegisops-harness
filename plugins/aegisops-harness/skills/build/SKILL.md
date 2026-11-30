---
name: build
description: Stage 3 of the backend lifecycle — build the tasks of a planned spec test-first in this session, finishing each through aidlc task-done; also resumes a build in a fresh session.
argument-hint: "[spec slug]"
disable-model-invocation: true
---

# Stage 3: build

`aidlc` = `python3 "${CLAUDE_PLUGIN_ROOT}/scripts/aidlc.py"`, `<f>` = spec folder or slug. Resuming: read `PROGRESS.md` and `tasks.md`; never redo a task at `Status: done`.

1. `aidlc status`: the spec is `planned` (else run the missing stage). Work on a feature branch (`git switch -c feat/<slug>`), then `aidlc advance <f> building`.
2. **Show the work.** Create one task per task of `tasks.md` with `TaskCreate` (`T<n>: <title>`); `TaskUpdate` it to `in_progress` when you start it and `completed` after `aidlc task-done` passes. **Long commands in the foreground.** Run the suite and other long commands in the foreground with the Bash timeout raised (up to 600000 ms) so the user watches the output. Use a background run or `Monitor` only when it can exceed 10 minutes, and then say in one line what you start and what you wait for, and say when it finishes: never wait on a background run silently.
3. **Per task** (`aidlc next <f>` lists what is ready), in this session, one at a time: read `${CLAUDE_PLUGIN_ROOT}/skills/test-driven-development/SKILL.md`; write the failing test named with the criterion ID it proves (`RFD-1 rejects over-capture`), run it and see it fail for the expected reason, make it pass, refactor. Tick each done check once a test shows it, then `aidlc task-done <f> T<n>` (runs `Test:`; on exit 0 sets `Status: done`; never set it by hand). Commit after each task.
4. **Subagents** only for read-heavy or independent work (a wide search, tasks with disjoint `Files:` in the same `aidlc next` batch); you read what they return and check the diff. Never for the decision of what to build.
5. **Stop and ask:** the same failure three times; a change that deletes data or needs a migration; code that contradicts the spec; a diff that touches migrations, auth, payments, infra, CI files or destructive SQL (show the diff and wait). Use `${CLAUDE_PLUGIN_ROOT}/skills/systematic-debugging/SKILL.md` for a failure you cannot explain.
6. A routine choice no criterion fixes: decide, and write `Ruling: <what> — why: <evidence> — if wrong: <cost>` under Decided in PROGRESS.md. A change to a criterion or constraint is a spec change: back through approval.

Done: every task `Status: done`, code committed, PROGRESS.md updated. Next: `/aegisops-harness:verify`.
