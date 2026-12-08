# Evidence
- **A claim carries its proof: the command output or `file:line`.** "Should work" is not a result. Why: the next stage and the reviewer trust what you wrote and will not repeat it.
- **A check you skipped or could not run is named as skipped.** Why: a skipped check reported as passed is the one failure nobody looks for. Instead: write "not run: <reason>" and what stands in for it.
- **A test counts only after you saw it fail for the expected reason, then pass.** Why: a test that was only ever green may test nothing. Instead of a green-only test, show the red run, or say you could not get one.
- **A review finding is cleared by code, a test or the source ticket, never by a Non-Goal or an Assumption you wrote yourself.** Why: that is grading your own exam. Instead: close it `deferred:` for the owner to decide.
