---
name: fix
description: Fix a backend bug or make a small change that needs no spec — root cause, failing test, fix, verify, one review, PR. A feature, a new endpoint or schema, or a new trust-boundary decision goes to /aegisops-harness:aidlc instead.
argument-hint: "<bug, failing test or small change>"
disable-model-invocation: true
---

# /aegisops-harness:fix

Input: `$ARGUMENTS`. Read each file named below when you reach its step.

1. **Scope.** Stop and name `/aegisops-harness:aidlc` (one line, why) when the change adds an endpoint, event, schema, migration or dependency, needs more than one acceptance criterion, or makes a new decision at a trust boundary (PII, auth, money, a new external surface or vendor). A touch of an already-decided trust-boundary path is allowed if it is at most 30 production lines in 3 files and an existing security decision covers it (cite it); then before the first edit write 3-6 lines of assets, threats and controls, test the security behaviour, and list the threats in the PR.
2. **Root cause** (a bug or failing test): `${CLAUDE_PLUGIN_ROOT}/skills/systematic-debugging/SKILL.md`. Reproduce first.
3. **Test first:** `${CLAUDE_PLUGIN_ROOT}/skills/test-driven-development/SKILL.md`. The regression test fails for the expected reason before the fix and passes after. Every escaped defect leaves one.
4. **Verify:** `${CLAUDE_PLUGIN_ROOT}/skills/verify/SKILL.md` §2.
5. **Review:** `${CLAUDE_PLUGIN_ROOT}/skills/review/SKILL.md` §2.
6. **Deliver:** `${CLAUDE_PLUGIN_ROOT}/skills/ship/SKILL.md` §2.

Stop and ask after 3 failed attempts at one cause, before deleting data or a migration, and for migrations, auth, payments, infra, CI files or destructive SQL. Report the root cause and the failing-then-passing test output.
