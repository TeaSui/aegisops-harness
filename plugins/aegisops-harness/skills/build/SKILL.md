---
name: build
description: Stage 3 of the backend lifecycle — build the tickets of a planned spec test-first in this session, finishing each through aidlc task-done; also resumes a build in a fresh session.
argument-hint: "[spec slug]"
disable-model-invocation: true
---

# Stage 3: build

`aidlc` = `python3 "${CLAUDE_PLUGIN_ROOT}/scripts/aidlc.py"`, `<f>` = spec folder or slug. Resuming: read `PROGRESS.md` and `tickets.md`; never redo a ticket at `Status: done`.

1. `aidlc status`: the spec is `planned` (else run the missing stage). Work on a feature branch (`git switch -c feat/<slug>`), then `aidlc advance <f> building`.
2. **Per ticket** (`aidlc next <f>` lists what is ready), in this session, one at a time: read `${CLAUDE_PLUGIN_ROOT}/skills/test-driven-development/SKILL.md`; write the failing test named with the story ID it proves (`RFD-1 rejects over-capture`), run it and see it fail for the expected reason, make it pass, refactor. Tick each acceptance checkbox once a test shows it, then `aidlc task-done <f> T<n>` (runs `Test:`; on exit 0 sets `Status: done`; never set it by hand). Commit after each ticket.
3. **Subagents** only for read-heavy or independent work (a wide search, tickets with disjoint `Files:` in the same `aidlc next` batch); you read what they return and check the diff. Never for the decision of what to build.
4. **Stop and ask** (`references/aidlc.md` is not needed): the same failure three times; a change that deletes data or needs a migration; code that contradicts the spec; a diff that touches migrations, auth, payments, infra, CI files or destructive SQL (show the diff and wait). Use `${CLAUDE_PLUGIN_ROOT}/skills/systematic-debugging/SKILL.md` for a failure you cannot explain.
5. A routine choice no story fixes: decide, and write `Ruling: <what> — why: <evidence> — if wrong: <cost>` under Further Notes in spec.md. A change to a story or decision is a spec change: back through approval.

Done: every ticket `Status: done`, code committed, PROGRESS.md updated. Next: `/aegisops-harness:verify`.
