# Execution
- **Run the suite and any long command in the foreground, with the Bash timeout raised (up to 600000 ms).** Why: the user watches the output, and a silent background wait looks like a hang. Instead of a background run, use `Monitor` only past 10 minutes, and say what you wait for.
- **Show progress with `TaskCreate` and `TaskUpdate`:** one task per stage, or per task of `tasks.md`. Why: the user sees where the run is without asking.
- **Build one task at a time, in this session.** A subagent is for read-heavy or independent work, never for deciding what to build. Why: that decision is the one you answer for, and a subagent's answer is data to check, not a decision.
