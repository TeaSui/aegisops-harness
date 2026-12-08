# Spec integrity
- **After approval, `spec.md` and `plan.md` change only through the gate:** `aidlc advance <f> proposed --back --reason "..."` (for the plan: `accepted`), edit, approve again. Why: an approval covers the text that was approved. The `spec-guard` hook refuses the edit otherwise. Instead of editing around a blocker, report it.
- **What the request did not say and you add carries `Assumption:` or `(added)`.** Why: a reader must tell the owner's words from yours, and the review may not use yours to clear a finding.
- **Leave every acceptance box `[ ]` and every task `Status` to the engine** (`advance ... verified`, `aidlc task-done`). Why: they record proof, not intent. Instead of ticking by hand, run the command that proves it.
