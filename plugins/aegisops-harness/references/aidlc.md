# AIDLC lifecycle

`scripts/aidlc.py` wins over this file. State is plain files in `docs/specs/<feature>/`.

## 1. Stages

```
proposed ─▶ accepted ─▶ planned ─▶ building ─▶ verified ─▶ reviewed ─▶ shipped
```

README `status:` holds the stage; only `aidlc advance` moves it, when the target gate passes (each gate includes the earlier ones). `--back --reason` moves back (to `accepted` or earlier it clears `plan_approved_by`, to `proposed` also `approved_by`). Side states: `abandoned --reason`, `superseded` (README `superseded_by:`).

| Target | Gate |
|---|---|
| `accepted` | README `key:` unique; `spec.md` has every template section filled and an acceptance criterion; security controls (or `security: not-applicable — <reason>`); contract gate when `contract: external`; `approved_by:` set |
| `planned` | `accepted` holds; `plan.md` has Approach, Trade-offs, Files Affected, Sequencing filled; `tasks.md` parses, no cycle, every criterion covered (except `Verify: none`); `plan_approved_by:` set. WARN: a task with more than 3 files across layers or more than one "and" |
| `building` | README `branch:` = the current branch, not the default branch |
| `verified` | `planned` holds; every task `Status: done`, checks ticked; every `Verify: test` criterion named by a test file; a pinned command exists. `advance ... verified` runs the revert check and the pinned suite and needs both green, plus a passing JUnit test per `Verify: test` criterion |
| `reviewed` | `verified` holds; `review.md`: four checklist items pass (security may be `n.a.` with a reason), no open blocker, closed findings say `fixed:`, `cleared:` or `deferred:` (owner decision, needs `resolved:` to ship), `Verdict: APPROVE`, at most 2 rounds |
| `shipped` | `reviewed` holds; `ship.md`: `decision: GO`, Rollback, Post-release verification and Learn filled; CI green according to the provider (`scripts/pr.py checks`); `version:` in `CHANGELOG.md` |

`hooks/ship-gate.py` blocks a merge on a spec-bound branch until `shipped` passes; `aidlc ci` recomputes the proof (section 4).

## 2. Spec folder

`README.md` (state), `spec.md`, `plan.md`, `tasks.md`, `PROGRESS.md`, `review.md`, `ship.md`; `contracts/` for `contract: external`. `risks.md`, `rollback.md`, `adr.md` are optional. `tickets.md` and the old User Stories template still pass (WARN).

```yaml
---
status: proposed
key: RFD                # 2-6 capitals, unique per repository; criterion n is RFD-n
branch: feat/refunds    # written by `aidlc advance building`
security: required      # or: not-applicable — <reason>
contract: none          # or: external (then contract_origin: where it came from)
approved_by: <name> (<date>)        # `aidlc approve`; or: <name> (delegated in request)
plan_approved_by: <name> (<date>)   # `aidlc approve --plan`
---
```

### spec.md

What are we building, what must we not break, what does done look like: one to three pages, no technology choices, file paths or code (except what a contract fixes). Ask the open questions first; write when they are answered or recorded as `Assumption:`.

```markdown
# SPEC: Refunds

## Goal
A support agent refunds a captured payment in full, once, so the customer gets the money back.

## Context
- Assumption: one currency per payment (source: payments README)

## Constraints
- A refund never exceeds the captured amount.

### Security
Assets: payment amount. Threats: replayed refund, over-refund.
1. A refund carries an idempotency key. 2. Amount <= captured.

## Acceptance Criteria
- [ ] RFD-1: A full refund of a captured payment returns REFUNDED once; test_refund_full.
- [ ] RFD-2: An amount above the capture is rejected; test_refund_over_capture.
- [ ] RFD-3: A refund is visible within 1 minute. (Verify: check — k6 run load/refund-visibility.js)

## Non-Goals
- Partial refunds.
```

`## Contracts` (only for `contract: external`): each interface once with its source, the API's result rules in one place. Criteria: `- [ ] KEY-n: …` or a numbered list (item n is KEY-n), each testable alone and naming its test or check; it may end `(Verify: check|manual|none — <reason>)`, default `test`. Risky changes (money, data, security, external integration) add failure-mode, concurrency, observability and rollback criteria. Security: a `### Security` subsection under Constraints.

### plan.md

From the spec and the code; approved with `aidlc approve --plan`; no implementation code.

```markdown
# PLAN: Refunds

## Approach
One refund service behind the console.

## Trade-offs
- Console vs batch job: a batch pays out unseen.

## Files Affected
- src/refunds/model.py (new), src/refunds/api.py

## Sequencing
Model and guard first (T1), then the endpoint (T2).
```

### tasks.md

One task per agent session, each with an objective done check. WARN, split it: `Files:` spans more than 3 files across layers, or the title or a check says "and" more than once.

```markdown
## T1: Full refund of a captured payment
Blocked by: none
Covers: RFD-1, RFD-2
Status: ready-for-agent
What to build: a support agent refunds a captured payment once.
- [ ] A full refund returns REFUNDED and writes one ledger entry
- [ ] An amount above the capture returns REFUND_EXCEEDS_CAPTURE
Test: npm test -- refunds
Files: src/refunds/**
```

Tick each check once a test shows it. `aidlc task-done` runs `Test:` (or `--cmd`) and sets `Status: done`. `Covers:` takes IDs and ranges (`RFD-3..RFD-6`). Only tasks that declare `Files:` share a parallel batch (`aidlc next`).

### review.md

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

A finding is `- [ ] R<n> (blocker|warning|nit): file:line — one-line fix`; a closed one says `fixed:`, `cleared:` or `deferred:`.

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
- Spec accurate? Plan missed trade-offs? Wrong done-checks?
- Rule, skill or test worth capturing? What next?
```

### PROGRESS.md

Handoff for a fresh session (the book's implementation notes): `## Decided` (rulings: `Ruling: <what> — why: <evidence> — if wrong: <cost>`), `## Done`, `## Next`. Update it at the end of a stage.

## 3. CLI

`python3 scripts/aidlc.py --help`: `status`, `check`, `advance`, `next`, `task-done`, `verify`, `approve`, `config`, `ci`, `init`; `--json`, `--repo DIR`; exit 0 pass, 1 findings, 2 usage error. `approve SPEC [--plan]` is a person's act: the hook refuses it to the model unless the user typed `/aegisops-harness:approve`; `--delegated` only when the request handed the decisions over. `SPEC` is a folder or a slug.

## 4. Repository config and CI

`.aidlc.json` pins the command that counts as proof:

```json
{ "schema": 1, "verify": { "cmd": "npm run test:ci", "junit": "reports/*.xml", "revert_check": true } }
```

- `verify.junit` is the glob of JUnit reports, or `"none — <reason>"` (criteria are then traced by a text search, with a warning). Keep reports git-ignored. `"ci": "none — <reason>"` for a repository without CI.
- It is read from the default branch (`origin/<default>`): a branch cannot change the command that verifies it. A file only on the branch is onboarding: used, with a warning a person must read.
- Revert check: production source changed since the merge base goes back to its base version; the suite must go red (with JUnit, a criterion's test must stop passing); HEAD is restored.
- `aidlc ci` reads the base config, runs the revert check and the suite on the head, and evaluates every spec bound to the branch (at least `--require`, default `reviewed`). It lists what it cannot check (who approved, the verdict, waivers). Make it a required status check, pinned to a tag.

```yaml
- uses: actions/checkout@v4
  with: { ref: "${{ github.event.pull_request.head.sha }}", fetch-depth: 0, persist-credentials: false }
- uses: TeaSui/aegisops-harness/.github/actions/aidlc-gate@<tag-or-sha>
```

## 5. Trust model

Prompts advise. Hooks guard the default path (a session that forgets, not one that forges). Only `aidlc ci` as a required check on a protected branch, with CODEOWNERS on `.aidlc.json`, `docs/specs/` and the scripts, enforces. The approve guard stops the model recording a human approval; a hand edit of the README it does not see.
