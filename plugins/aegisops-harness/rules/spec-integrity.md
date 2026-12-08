# Spec integrity
- After approval, `spec.md` and `plan.md` change only through the gate: `aidlc advance <f> proposed --back --reason "..."` (the plan: `accepted`), edit, approve again. Why: an approval covers the text that was approved. The `spec-guard` hook refuses the edit otherwise.
- Whatever the request did not say and you add carries `Assumption:` or `(added)`.
- Leave every acceptance box `[ ]` and every task `Status` to the engine (`advance ... verified`, `aidlc task-done`). Instead of ticking by hand, run the command that proves it.
