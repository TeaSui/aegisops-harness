---
name: fix
description: "Fix a backend bug or small change that needs no spec: root cause, failing test, fix, verify, one review, PR. A feature goes to /aegisops-harness:aidlc."
argument-hint: "<bug, failing test or small change>"
---

# /aegisops-harness:fix

Input: `$ARGUMENTS`. Invoke each skill named below when you reach its step.

1. **Scope.** Stop and name `/aegisops-harness:aidlc` (one line, why) when the change adds an endpoint, event, schema, migration or dependency, needs more than one acceptance criterion, or makes a new decision at a trust boundary (PII, auth, money, a new external surface or vendor). A touch of an already-decided trust-boundary path is allowed if it is at most 30 production lines in 3 files and an existing security decision covers it (cite it); then before the first edit write 3-6 lines of assets, threats and controls, test the security behaviour, and list the threats in the PR.
2. **Root cause** (a bug or failing test): reproduce it first, read the whole error and trace it to its source before changing anything; fix the cause, not the symptom.
3. **Test first:** invoke the skill `aegisops-harness:test-driven-development`. The regression test fails for the expected reason before the fix and passes after. Every escaped defect leaves one.
4. **Verify:** invoke the skill `aegisops-harness:verify`, §2. A fix that changes what an endpoint answers also refreshes its contract: `python3 "${CLAUDE_PLUGIN_ROOT}/scripts/api-sync.py" --out docs/api/<slug>` (the `api` block of `.aidlc.json`; it also runs the collection, see verify step 5); commit the OpenAPI and Postman files it writes and name them in the PR.
5. **Review:** invoke the skill `aegisops-harness:review`, §2.
6. **Deliver:** invoke the skill `aegisops-harness:ship`, §2.

Stop and ask after 3 failed attempts at one cause, before deleting data or a migration, and for migrations, auth, payments, infra, CI files or destructive SQL. Report the root cause and the failing-then-passing test output.
