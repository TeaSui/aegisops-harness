---
name: execute
description: "Stage 3: execute a planned spec's tasks test-first, each done when its done checks are ticked. Runs only when the user asked for the execute stage or /aegisops-harness:aidlc runs it."
argument-hint: "[spec slug]"
---

# Stage 3: execute

`aidlc` = `python3 "${CLAUDE_PLUGIN_ROOT}/scripts/aidlc.py"`, `<f>` = spec folder or slug. Resuming: read `PROGRESS.md` and `tasks.md`; never redo a task whose done checks are all ticked.

1. `aidlc status`: the spec is `planned` (else run the missing stage). Work on a feature branch (`git switch -c feat/<slug>`), then `aidlc advance <f> executing`.
2. **Show the work.** One `TaskCreate` per task of `tasks.md` (`T<n>: <title>`); `TaskUpdate` to `in_progress` when you start it, `completed` when all its done checks are ticked. Run long commands in the foreground with the Bash timeout raised (up to 600000 ms); `Monitor` only past 10 minutes, after saying what you wait for.
3. **Per task**, one at a time, in this session (`aidlc next <f>` lists what is ready):
   - Invoke `aegisops-harness:test-driven-development`.
   - Write the failing test named with the criterion ID it proves. The engine finds the ID as the token `RFD-1` in the test's text, or as an identifier `test_rfd_1_…`: Java `@DisplayName("RFD-1 …")`; JS `it('RFD-1 …')`; Go `t.Run("RFD-1 …", …)` or `TestRFD_1_…`; Rust `fn test_rfd_1_…` (inline `#[cfg(test)]` counts); PHP `test_rfd_1_…`, never `testRfd1`; Python `test_rfd_1_…`.
   - Run it with the task's `Test:` command (narrowed to the new test, never the full suite), see it fail for the expected reason, make it pass, run it again green, refactor. The code follows `.claude/rules/`. The full suite runs once, at `verify`.
   - Tick each done check (`- [ ]` to `- [x]`) once a test shows it. The task is done when all its checks are ticked; `aidlc next <f>` lists the next.
   - Commit after each task. Never tick the spec's acceptance criteria: the engine does at `advance ... verified`.
4. **Subagents** only for read-heavy or independent work (a wide search, a lookup). You read what they return and check the diff; never delegate the decision of what to build.
5. **Stop and ask** in the cases of the `stop-and-ask` rule (show the diff, wait). A failure you cannot explain: reproduce it and trace it to its source before changing code.
6. **Never edit spec.md or plan.md in place.** A blocker you cannot resolve: stop and report what you tried. When the spec itself is wrong (a criterion that cannot hold, a constraint the code contradicts) and the user agrees: `aidlc advance <f> proposed --back --reason "<why>"`. It clears both approvals and unticks the spec's acceptance criteria; the task checks stay ticked. Amend spec.md, get `approve`, re-plan (done tasks stay done), note it under Decided in PROGRESS.md, build on.
   A routine choice no criterion fixes: decide, and write choice and reason under Decided. Unexpected code, an assumption you work under, or anything non-obvious: one or two lines under `## Surprises`, with the task (`T2: …`).
7. **Commit** with a plain `git add <paths>`. When git ignores `docs/` (a global `docs/*`), `git add -f docs/specs/<slug>` for the spec folder only; never `-f` on code paths, it pulls in ignored files such as bytecode.

Done: every done check of every task ticked, code committed, PROGRESS.md updated. Next: `/aegisops-harness:verify`.
