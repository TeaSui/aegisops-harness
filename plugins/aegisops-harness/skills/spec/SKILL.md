---
name: spec
description: "Stage 1: write docs/specs/<feature>/spec.md (goal, criteria, security constraints) and get it accepted. Runs only when the user asked for the spec stage or /aegisops-harness:aidlc runs it."
argument-hint: "[feature request | pasted spec]"
---

# Stage 1: spec

`aidlc` = `python3 "${CLAUDE_PLUGIN_ROOT}/scripts/aidlc.py"`. Input: `$ARGUMENTS`, else the request in the conversation. A spec answers what we build, what must not break, what done looks like, in one to three pages, with no technology choices, file paths or code (except what an interface fixes). Read `.claude/rules/` first (`aidlc rules init` writes the skeleton when it is missing): its rules and past incidents are Constraints the spec must respect.

1. **Interfaces first.** List every interface the request provides or consumes (HTTP/RPC API, event, shared schema) and find each one's contract in the repository, the linked sources or Atlassian Rovo (search, then fetch). Copy what you find into `contracts/` with its origin, and record each interface once under Context (what it is, where its contract lives). One with no source: ask the user in rounds (step 3 format, recommended option first) until you are 99% sure of its source and every endpoint, path, topic and field; stop until the answers arrive; never assume any of them.
2. **Folder.** `aidlc init <feature> --key <KEY>` (kebab-case slug, 2-6 capitals unused by other specs). README: `contract: external` (plus `contract_origin:`) when an interface crosses a service boundary, else `none` with a one-line reason; `security: required`, or `not-applicable — <reason>` when no trust boundary is touched (PII, auth, money, a new external surface or vendor, a security dependency or secret path).
3. **Interview, then draft spec.md.** `aidlc init` leaves a skeleton: draft no spec.md content until the rounds end. A pasted spec in the template is saved as it is once any gap rounds end, and changed only where the gate rejects it; the confidence check below still runs on it, with rounds only for the gaps it shows. Delegated input (`Status: ready-for-agent`, "do not ask") skips the rounds: every item below that is a no is recorded as `Assumption:` instead. Otherwise read the code and docs first and list the open questions (goal, trade-offs, edge cases, failure modes, concurrency, constraints, non-goals): answer each from files, then Rovo. Ask the user the rest in rounds. Ask until you are 99% sure that every stage after this one (plan, build, verify, review, ship) can finish without asking the user anything. Each round is one `AskUserQuestion` call of up to 4 questions, one per concern, the recommended option first labelled `(Recommended)`; ask the next round while you are below 99%; a round that turns up nothing new ends the loop. **Confidence, each item yes from the files and the answers (a no is a question):** every criterion can be made testable alone and name its test or check; every interface has a source contract and every value a call needs (host or config property, auth, timeout) is known; every config key, flag, message or notification the build or ship needs is known or decided; every failure path, concurrency case and rollback is decided; every risk, money or regulatory rule has an owner's answer; the security controls are decided. For each later stage ask yourself what it would have to ask, and ask it now. Then draft from the answers: what the user left to you ("your call") or no file settles is recorded as `Assumption: <it> (source: <where> | no source)` under Context. Anything you add that the request did not say (an assumption, a Non-Goal, a constraint) carries `(added)`; the review may not use it to clear a finding. Each criterion ends with `Test: <class, command or check>` so the proof is named, not described. Then write: Goal (1-2 sentences), Context, Constraints (`### Security` for a trust boundary), Acceptance Criteria (`- [ ] KEY-n: …`, each testable alone and naming its test or check, with `(Verify: check|manual|none — <reason>)` where a test cannot prove it), Non-Goals. A risky change (money, data, security, external integration) gets failure-mode, concurrency, observability and rollback criteria; a low-risk one may skip them.
4. **Security.** On a trust boundary, write `### Security` under Constraints yourself: assets, the threats against them, and numbered controls (`SEC-1`, `SEC-2`, …), each testable and stating what must be true; the reviewer later walks `references/security-review/checklist.md` against them. A security choice you cannot settle from the files is a question in the rounds of step 3.
5. **Contract files** for `contract: external`: OpenAPI 3 with error envelope, then the Postman collection generated (`python3 "${CLAUDE_PLUGIN_ROOT}/scripts/gen-postman.py" contracts/<name>.openapi.yaml`, regenerate after every edit; its `baseUrl` is the `server.port` of the repository's Spring configuration, or pass `--base-url` when the service runs elsewhere); an AsyncAPI or JSON Schema with an example payload per event message. `python3 "${CLAUDE_PLUGIN_ROOT}/scripts/check-contract.py" <spec-dir>` must pass.
6. **Approval stop, whether this stage runs alone or inside `/aegisops-harness:aidlc`.** The questions are already asked (step 3); a change the user asks for here is one more round. Then `Approve spec <feature> as written?`. Apply the user's choices to spec.md, then `aidlc approve <feature>` (the user's `Approve` answer or their typed `/aegisops-harness:approve <feature>` lets it through; you cannot record it otherwise). Delegated input or `Status: ready-for-agent`: `aidlc approve <feature> --delegated`. Then `aidlc advance <feature> accepted`; fix what the gate lists. A later edit of an approved spec goes back through approval.

Write PROGRESS.md (Decided / Surprises / Done / Next). Next: `/aegisops-harness:plan`.

## Format

Spec folder: `README.md` (state), `spec.md`, `plan.md`, `tasks.md`, `PROGRESS.md`, `review.md`, `ship.md`; `contracts/` for `contract: external`; `risks.md`, `rollback.md`, `adr.md` are optional. README frontmatter:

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
SEC-1: a refund carries an idempotency key. SEC-2: amount <= captured.

## Acceptance Criteria
- [ ] RFD-1: A full refund of a captured payment returns REFUNDED once; test_refund_full.
- [ ] RFD-2: An amount above the capture is rejected; test_refund_over_capture.
- [ ] RFD-3: A refund is visible within 1 minute. (Verify: check — k6 run load/refund-visibility.js)

## Non-Goals
- Partial refunds.
```

Criteria: `- [ ] KEY-n: …` or a numbered list (item n is KEY-n), each testable alone and naming its test or check; one may end `(Verify: check|manual|none — <reason>)`, default `test`. Criteria take one of two shapes, checkboxes `- [ ] KEY-n: …` or a numbered list (the book's shape); only checkbox criteria are ticked by the engine, numbered ones are never edited or reported as unticked, and their proof is the JUnit test per `Verify: test` criterion plus the task's `Covers:` and checkbox. Leave every box `[ ]`: the engine ticks the `Verify: test` criteria at `advance ... verified`, never by hand before then. Security controls: a `### Security` subsection under Constraints. PROGRESS.md: `## Decided` (routine choices with their reason), `## Surprises`, `## Done`, `## Next`.
