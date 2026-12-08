---
name: build
description: "Stage 3: build a planned spec's tasks test-first, each finished through aidlc task-done. Runs only when the user asked for the build stage or /aegisops-harness:aidlc runs it."
argument-hint: "[spec slug]"
---

# Stage 3: build

`aidlc` = `python3 "${CLAUDE_PLUGIN_ROOT}/scripts/aidlc.py"`, `<f>` = spec folder or slug. Resuming: read `PROGRESS.md` and `tasks.md`; never redo a task at `Status: done`.

1. `aidlc status`: the spec is `planned` (else run the missing stage). Work on a feature branch (`git switch -c feat/<slug>`), then `aidlc advance <f> building`.
2. **Show the work.** Create one task per task of `tasks.md` with `TaskCreate` (`T<n>: <title>`); `TaskUpdate` it to `in_progress` when you start it and `completed` after `aidlc task-done` passes. Run long commands in the foreground with the Bash timeout raised (up to 600000 ms) so the user sees the output; a background run or `Monitor` only past 10 minutes, after saying what you wait for.
3. **Per task** (`aidlc next <f>` lists what is ready), in this session, one at a time: invoke the skill `aegisops-harness:test-driven-development`; write the failing test named with the criterion ID it proves (`RFD-1 rejects over-capture`; the engine finds the ID as the token `RFD-1` in the test's text, or as an identifier `test_rfd_1_…`: Java `@DisplayName("RFD-1 …")`; JS `it('RFD-1 …')`; Go `t.Run("RFD-1 …", …)` or `TestRFD_1_…`; Rust `fn test_rfd_1_…` (inline `#[cfg(test)]` counts); PHP `test_rfd_1_…`, never `testRfd1`; Python `test_rfd_1_…`), run it with the task's `Test:` command (a unit-test command narrowed to the new test, never the full suite) and see it fail for the expected reason, make it pass, run the same command again and see it green, refactor; the code follows `.claude/rules/`. Never run the full suite in the task loop: it runs once, at `verify`. Tick each done check once a test shows it, then `aidlc task-done <f> T<n>` (runs no test; needs every check ticked, then sets `Status: done`; never set it by hand). Commit after each task. Never tick the spec's acceptance criteria: the engine ticks them at `advance ... verified`.
4. **Subagents** only for read-heavy or independent work (a wide search, tasks with disjoint `Files:` in the same `aidlc next` batch); you read what they return and check the diff. Never for the decision of what to build.
5. **Stop and ask:** the same failure three times; a change that deletes data or needs a migration; code that contradicts the spec; a diff that touches migrations, auth, payments, infra, CI files or destructive SQL (show the diff and wait). A failure you cannot explain: reproduce it and trace it to its source before changing code.
6. Never edit spec.md or plan.md in place while building. A blocker you cannot resolve: stop and report what you tried. When the spec itself is wrong (a criterion that cannot hold, a constraint the code contradicts) and the user agrees, `aidlc advance <f> proposed --back --reason "<why>"`: it clears both approvals and unticks the spec's acceptance criteria (the done checks in tasks.md stay ticked). Amend spec.md, get `approve`, re-plan (`plan` skill; done tasks stay done), note it under Decided in PROGRESS.md, then build on. A routine choice no criterion fixes: decide, and write the choice and its reason under Decided in PROGRESS.md. Anything unexpected in the existing code, an assumption you work under, or what a later reader would find non-obvious: one or two lines under `## Surprises` in PROGRESS.md, with the task (`T2: …`).

7. **Commit.** Commit the code with a plain `git add <paths>`. When git ignores `docs/` (a global `docs/*`), force-add only the spec folder, `git add -f docs/specs/<slug>`; never `-f` on code paths, it pulls ignored files such as bytecode into the commit.

8. **API changed?** When a task added or changed an endpoint and `.aidlc.json` has an `api` block, last of all run `python3 "${CLAUDE_PLUGIN_ROOT}/scripts/api-sync.py" <f>` (details: `verify` step 5): it writes the OpenAPI and Postman files from the running service and runs the collection. Fix what it fails here, commit the two files.

Done: every task `Status: done`, code committed, PROGRESS.md updated. Next: `/aegisops-harness:verify`.
