---
name: review
description: "Stage 5: one fresh reviewer with a checklist, at most two rounds, closed in review.md. Runs only when the user asked for the review stage or /aegisops-harness:aidlc runs it."
---

# Stage 5: review

`aidlc` = `python3 "${CLAUDE_PLUGIN_ROOT}/scripts/aidlc.py"`, `<f>` = spec folder or slug..

## 1. Spec stage
1. The spec is `verified` and the code committed. Scope = the diff against the default branch.
2. **Dispatch one `aegisops-harness:code-reviewer`** in the foreground, fresh context, with: the spec folder path, the diff command (`git diff <default>...HEAD`), and the round (1). It walks the checklist and returns findings in the format `agents/code-reviewer.md` fixes. Hand it no conclusion of yours.
   A review with no findings is accepted only when every checklist `pass` names its evidence (file:line or test). One that does not goes back to the reviewer once for it; do not fill the evidence in yourself.
3. **Filter before fixing.** Read each finding against the code. A wrong one is closed `cleared: <evidence>` (evidence is code, a test or the source ticket; never a Non-Goal or Assumption you wrote yourself); a finding that says the code departs from the ticket and you cannot show otherwise is closed `deferred: <what the owner must decide>`, which warns now and blocks shipping until the line also says `resolved: <who decided what>`; a real one is fixed test-first and closed `fixed: <commit or file:line>`. Do not fix what you have not confirmed. Claims need evidence: quote the command output or `file:line`; "should work" is not a result.
4. **Write `review.md`** (format below): `round:`, the checklist as the reviewer returned it (security `n.a.` only when the diff touches no trust boundary, with the reason), every finding as a checkbox line, and `Verdict:`.
5. **Round 2 only if a blocker was fixed:** commit, `aidlc verify <f>` (the code changed), dispatch the reviewer once more on the fix diff with `round: 2`. Anything still open after round 2 goes to the user as an open item, or `aidlc advance <f> building --back --reason "<finding>"`. No third round.
6. **Acceptance boxes.** The engine ticked the `Verify: test` criteria in spec.md when `advance ... verified` passed. The reviewer walks every criterion; you tick, by hand and before the next step, the `Verify: check|manual` criteria it confirmed (`- [ ]` to `- [x]`; the gate only warns for those left open). An unticked criterion is never a finding to fix by editing the spec text: a `Verify: test` box that is empty means re-run `aidlc advance <f> verified`.
7. `aidlc advance <f> reviewed`; fix what the gate lists. Leave `review.md` and README uncommitted for `/aegisops-harness:ship`.

Update PROGRESS.md. Next: `/aegisops-harness:ship`.

## 2. One pass without a spec (`/aegisops-harness:fix`)
Dispatch `aegisops-harness:code-reviewer` once on the diff (checklist items acceptance = the bug and its regression test). Filter, fix or clear each finding as above, one re-review of the fix diff at most. Open blockers go to the user.

## 3. Review comments that arrive later
Verify each comment against the code before acting; a wrong one gets a reasoned reply, a right one a failing test, then the fix, then re-verify. Never agree to be agreeable.

## Format

```markdown
---
round: 1
---
## Checklist
- acceptance: pass — every criterion walked against the diff
- standards: pass — no violation
- tests: pass — assert results, not mocks
- security: n.a. — the diff touches no trust boundary

## Findings
- [x] R1 (blocker): src/refunds/model.py:3 — over-capture accepted — fixed: guard added in 4f2a1c

Verdict: APPROVE
```

A finding is `- [ ] R<n> (blocker|warning|nit): file:line — one-line fix`; a closed one says `fixed:`, `cleared:` or `deferred:` (`resolved:` to ship). The gate needs four checklist items (security may be `n.a.` with a reason), no open blocker, `Verdict: APPROVE`, at most 2 rounds.
