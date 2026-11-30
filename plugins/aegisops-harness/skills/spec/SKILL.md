---
name: spec
description: Stage 1 of the backend lifecycle — turn a request or a pasted spec into docs/specs/<feature>/spec.md (goal, context, constraints incl. security, testable acceptance criteria, non-goals), get the approval and advance to accepted.
argument-hint: "[feature request | pasted spec]"
disable-model-invocation: true
---

# Stage 1: spec

`aidlc` = `python3 "${CLAUDE_PLUGIN_ROOT}/scripts/aidlc.py"`. Format: `${CLAUDE_PLUGIN_ROOT}/references/aidlc.md` §2. Input: `$ARGUMENTS`, else the request in the conversation. A spec answers what we build, what must not break, what done looks like, in one to three pages, with no technology choices, file paths or code (except what a contract fixes).

1. **Contract first.** List every interface the request provides or consumes (HTTP/RPC API, event, shared schema) and find each one's contract in the repository, the linked sources or Atlassian Rovo (search, then fetch). Copy what you find into `contracts/` with its origin. One with no source: ask the user once and stop until it arrives; never assume an endpoint, path, topic or field.
2. **Folder.** `aidlc init <feature> --key <KEY>` (kebab-case slug, 2-6 capitals unused by other specs). README: `contract: external` (plus `contract_origin:`) when an interface crosses a service boundary, else `none` with a one-line reason; `security: required`, or `not-applicable — <reason>` when no trust boundary is touched (PII, auth, money, a new external surface or vendor, a security dependency or secret path).
3. **Interview, then spec.md.** A pasted spec in the template is saved as it is; change only what the gate rejects (the old Problem Statement / User Stories shape still passes). Otherwise read the code and docs first and list the open questions: answer each from files, then Rovo; ask the user the rest (a risk to accept, money or regulation with no source, something irreversible) in one message. Do not write the spec until they are answered or recorded as `Assumption: <it> (source: <where> | no source)` under Context. Then write: Goal (1-2 sentences), Context, Constraints (`### Security` for a trust boundary), Contracts (only `contract: external`), Acceptance Criteria (`- [ ] KEY-n: …`, each testable alone and naming its test or check, with `(Verify: check|manual|none — <reason>)` where a test cannot prove it), Non-Goals. A risky change (money, data, security, external integration) gets failure-mode, concurrency, observability and rollback criteria; a low-risk one may skip them.
4. **Security.** On a trust boundary, dispatch `aegisops-harness:security-engineer-subagent` with the draft; put its returned controls under `### Security`. It runs while you finish the rest.
5. **Contract files** for `contract: external`: OpenAPI 3 with error envelope, then the Postman collection generated (`python3 "${CLAUDE_PLUGIN_ROOT}/scripts/gen-postman.py" contracts/<name>.openapi.yaml`, regenerate after every edit); an AsyncAPI or JSON Schema with an example payload per event message. `python3 "${CLAUDE_PLUGIN_ROOT}/scripts/check-contract.py" <spec-dir>` must pass.
6. **Approval.** Present the goal, criteria, constraints, contract result and assumptions once. Delegated input or `Status: ready-for-agent`: `aidlc approve <feature> --delegated`. Otherwise ask the user to type `/aegisops-harness:approve <feature>` and stop: you cannot record it. Then `aidlc advance <feature> accepted`; fix what the gate lists. A later edit of an approved spec goes back through approval.

Write PROGRESS.md (Decided / Done / Next). Next: `/aegisops-harness:plan`.
