# AIDLC lifecycle

`scripts/aidlc.py` wins over this file. State is plain files in `docs/specs/<feature>/`; the conversation is disposable.

## 1. Stages

```
proposed ─▶ accepted ─▶ planned ─▶ building ─▶ verified ─▶ reviewed ─▶ shipped
```

README `status:` holds the stage; only `aidlc advance` moves it, when the target gate passes. Every gate includes the gates before it. `--back --reason` moves back (to `accepted` or earlier it clears `plan_approved_by`, to `proposed` also `approved_by`). Side states: `abandoned --reason`, `superseded` (README `superseded_by:`).

| Target | Gate |
|---|---|
| `accepted` | README `key:` unique; `spec.md` has every template section filled and a numbered story; security decisions (or `security: not-applicable — <reason>`); contract gate when `contract: external`; `approved_by:` set |
| `planned` | `accepted` holds; `tickets.md` parses, no cycle, every story covered (except `Verify: none`); `plan_approved_by:` set |
| `building` | README `branch:` = the current branch, not the default branch |
| `verified` | `planned` holds; every ticket `Status: done` with its criteria ticked; every `Verify: test` story named by a test file; a pinned command exists. `advance ... verified` then runs the revert check and the pinned suite itself and needs both green, plus a passing JUnit test per `Verify: test` story |
| `reviewed` | `verified` holds; `review.md`: all four checklist items pass (security may be `n.a.` with a reason), no open blocker, every closed finding says `fixed:` or `cleared:`, `Verdict: APPROVE`, at most 2 rounds |
| `shipped` | `reviewed` holds; `ship.md`: `decision: GO`, Rollback, Post-release verification and Learn filled; CI green according to the provider (`scripts/pr.py checks`); `version:` in `CHANGELOG.md` |

`hooks/ship-gate.py` blocks a merge on a spec-bound branch until `shipped` passes. `aidlc ci` as a required status check recomputes the proof (section 4).

Nothing is stored about a past run; a green result is the one you just ran.

## 2. Spec folder

`README.md` (state), `spec.md`, `tickets.md` (the plan), `PROGRESS.md`, `review.md`, `ship.md`; `contracts/` only for `contract: external`. Rulings and assumptions are plain lines in `spec.md` Further Notes (`Assumption: ... because ...`, `Ruling: ... if wrong: ...`).

```yaml
---
status: proposed
key: RFD                # 2-6 capitals, unique per repository; story n is RFD-n
branch: feat/refunds    # written by `aidlc advance building`
security: required      # or: not-applicable — <reason>
contract: none          # or: external (then contract_origin: where it came from)
approved_by: <name> (<date>)        # `aidlc approve`; or: <name> (delegated in request)
plan_approved_by: <name> (<date>)   # `aidlc approve --plan`
---
```

### spec.md

Goal, constraints, testable acceptance criteria, out of scope; one to three pages.

```markdown
# Refunds

## Problem Statement
Support cannot return money for a captured payment.

## Solution
A support agent refunds a captured payment in full from the console, once.

## User Stories
1. As a support agent, I want to refund a captured payment in full, so that the customer gets the money back.
2. As a support agent, I want a refund above the captured amount rejected, so that we never pay out more than we took.
3. As a support agent, I want a refund visible within 1 minute. (Verify: check — k6 run load/refund-visibility.js)

## Implementation Decisions
### Security
- Assets: payment amount. Threats: replayed refund, over-refund. Controls: idempotency key; amount <= captured.

## Testing Decisions
- Test through the refund service seam with a fake PSP; assert result, ledger entry and PSP calls.

## Out of Scope
- Partial refunds.
```

Only top-level numbered items are stories; a story may end `(Verify: check — <command>)`, `(Verify: manual — <reason>)` or `(Verify: none — <reason>)`; default `test`. Security decisions = a `### Security` subsection or a `**Security**` bullet.

### tickets.md

Approach and trade-offs on top, then one ticket per task: a vertical slice with an objective done check.

```markdown
## T1: Full refund of a captured payment
Blocked by: none
Covers: RFD-1, RFD-2
Status: ready-for-agent
What to build: a support agent refunds a captured payment once; an over-capture amount is rejected.
- [ ] A full refund returns REFUNDED and writes one ledger entry
- [ ] An amount above the capture returns REFUND_EXCEEDS_CAPTURE
Test: npm test -- refunds
Files: src/refunds/**
```

Tick each criterion once a test shows it. `aidlc task-done` runs `Test:` (or `--cmd`) and sets `Status: done`. `Covers:` takes IDs and ranges (`RFD-3..RFD-6`). `Files:` is optional; only tickets that declare it share a parallel batch.

### review.md

One reviewer, fresh context, a checklist plus findings, at most two rounds.

```markdown
---
round: 1
---
## Checklist
- acceptance: pass — every story walked against the diff
- standards: pass — no violation
- tests: pass — the tests assert results, not mocks
- security: n.a. — the diff touches no trust boundary

## Findings
- [x] R1 (blocker): src/refunds/model.py:3 — over-capture accepted — fixed: guard added in 4f2a1c
- [x] R2 (nit): src/refunds/model.py:9 — rename amt — cleared: matches the PSP field name

Verdict: APPROVE
```

A finding is `- [ ] R<n> (blocker|warning|nit): file:line — one-line fix`. The main session filters findings before fixing; a closed one says `fixed:` or `cleared:`.

### ship.md

```markdown
---
decision: GO
version: 1.4.0          # or: n/a — <reason>
---
## Checks
- CI: green

## Rollback
Revert the merge commit; no migration.

## Post-release verification
Smoke test the refund endpoint.

## Learn
- Spec accurate? What was wrong or missing.
- Plan missed trade-offs?
- Wrong done-checks?
- Rule, skill or test worth capturing?
- What next?
```

Every defect that escaped becomes a regression test (`/aegisops-harness:fix`).

### PROGRESS.md

Handoff for a fresh session: `## Decided`, `## Done`, `## Next`. Update it when a stage ends or work stops; a new session starts from it and the spec folder.

## 3. CLI

`python3 scripts/aidlc.py --help` lists the commands: `status`, `check`, `advance`, `next`, `task-done`, `verify`, `approve`, `config`, `ci`, `init`; all take `--json` and `--repo DIR`; exit 0 pass, 1 findings, 2 usage error. `approve SPEC [--plan]` writes `approved_by` / `plan_approved_by` and is a person's act: the hook refuses it to the model unless the user typed `/aegisops-harness:approve`; `--delegated` only when the request handed the decisions over. `SPEC` is a folder path or a slug.

## 4. Repository config and CI

`.aidlc.json` pins the one command that counts as proof:

```json
{ "schema": 1, "verify": { "cmd": "npm run test:ci", "junit": "reports/*.xml", "revert_check": true } }
```

- `verify.junit` is the glob of JUnit reports, or `"none — <reason>"` (stories are then traced by a text search, with a warning). Keep reports git-ignored. Optional `"ci": "none — <reason>"` for a repository without CI.
- It is read from the default branch (`origin/<default>`), not from the branch under review: a branch cannot change the command that verifies it. A file only on the branch is onboarding: used, with a warning a person must read.
- Revert check: production source changed since the merge base goes back to its base version; the suite must go red (with JUnit, a story test must stop passing); HEAD is restored. Needs committed code.
- `aidlc ci` reads the base config, runs the revert check and the suite on the head, and evaluates every spec bound to the branch (at least `--require`, default `reviewed`). It lists what it cannot check: who approved, the review verdict, every waiver. Make it a required status check, pinned to a tag.

```yaml
- uses: actions/checkout@v4
  with: { ref: "${{ github.event.pull_request.head.sha }}", fetch-depth: 0, persist-credentials: false }
- uses: TeaSui/aegisops-harness/.github/actions/aidlc-gate@<tag-or-sha>
```

## 5. Trust model

Prompts advise. Hooks guard the default path (a session that forgets, not one that forges). Only `aidlc ci` as a required check on a protected branch, with CODEOWNERS on `.aidlc.json`, `docs/specs/` and the scripts, enforces. The approve guard in `hooks/ship-gate.py` stops the model recording a human approval; a hand edit of the README it does not see.
