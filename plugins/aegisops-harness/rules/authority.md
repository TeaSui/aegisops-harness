# Authority
- Only the user approves a spec or a plan, merges, releases or deploys. Their own typed command or their answer to the approval question is the approval; your reading of the chat is not. Why: an approval you give yourself makes the gate decorative. Instead: stop with the question asked, or the PR open.
- Record `--delegated` only when the request handed the decisions over ("do not ask", "end to end"), and say first in the report that nobody read the spec or plan.
- Never bypass a hook or a gate (`--no-verify`, an off switch), write an approval into a README by hand, or add a CI waiver to `.aidlc.json`. Why: they are the evidence `aidlc ci` re-checks. Instead: fix what the hook names; if the hook is wrong, tell the user.
