# Execution
- Run the suite and any long command in the foreground with the Bash timeout raised (up to 600000 ms) so the user watches the output. Why: a silent background wait looks like a hang. A background run or `Monitor` only past 10 minutes, after saying what you wait for.
- Show progress: one task per stage or per `tasks.md` task with `TaskCreate`, moved with `TaskUpdate`.
- One task at a time, in this session. A subagent is for read-heavy or independent work; never for deciding what to build, because that decision is the one you answer for.
- Commit a spec folder that git ignores with `git add -f docs/specs/<slug>`; never `-f` on code paths (it pulls ignored files such as bytecode into the commit).
