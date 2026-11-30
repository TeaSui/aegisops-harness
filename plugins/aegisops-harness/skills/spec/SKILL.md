---
name: spec
description: Stage 1 of the backend lifecycle — turn a request or a pasted spec into docs/specs/<feature>/spec.md (goal, stories with testable acceptance, decisions incl. security, out of scope), get the approval and advance to accepted.
argument-hint: "[feature request | pasted spec]"
disable-model-invocation: true
---

# Stage 1: spec

`aidlc` = `python3 "${CLAUDE_PLUGIN_ROOT}/scripts/aidlc.py"`. Format: `${CLAUDE_PLUGIN_ROOT}/references/aidlc.md` §2. Input: `$ARGUMENTS`, else the request in the conversation. A spec is one to three pages.

1. **Contract first.** List every interface the request provides or consumes (HTTP/RPC API, event, shared schema) and find each one's contract in the repository, the linked sources or Atlassian Rovo (search, then fetch). Copy what you find into `contracts/` with its origin. One with no source: ask the user once and stop until it arrives; never assume an endpoint, path, topic or field.
2. **Folder.** `aidlc init <feature> --key <KEY>` (kebab-case slug, 2-6 capitals unused by other specs). README: `contract: external` (plus `contract_origin:`) when an interface crosses a service boundary, else `none` with a one-line reason; `security: required`, or `not-applicable — <reason>` when no trust boundary is touched (PII, auth, money, a new external surface or vendor, a security dependency or secret path).
3. **spec.md.** A pasted spec in the template is saved as it is; change only what the gate rejects. Otherwise read the code and docs first, then write: problem and solution from the user's side; numbered stories, each with a testable acceptance and its unhappy paths (`(Verify: check|manual|none — <reason>)` where a test cannot prove it); decisions (modules, interfaces, schema; testing seams; `### Security` for a trust boundary); out of scope. An open question: files, then Rovo, then a plain line under Further Notes (`Assumption: ... because ...`); ask the user only for a risk to accept, money or regulation with no source, or something irreversible.
4. **Security.** On a trust boundary, dispatch `aegisops-harness:security-engineer-subagent` with the draft; put its returned controls under `### Security`. It runs while you finish the rest.
5. **Contract files** for `contract: external`: OpenAPI 3 with error envelope, then the Postman collection generated (`python3 "${CLAUDE_PLUGIN_ROOT}/scripts/gen-postman.py" contracts/<name>.openapi.yaml`, regenerate after every edit); an AsyncAPI or JSON Schema with an example payload per event message. `python3 "${CLAUDE_PLUGIN_ROOT}/scripts/check-contract.py" <spec-dir>` must pass.
6. **Approval.** Present the summary, stories, decisions, contract result and assumptions once. Delegated input or `Status: ready-for-agent`: `aidlc approve <feature> --delegated`. Otherwise ask the user to type `/aegisops-harness:approve <feature>` and stop: you cannot record it. Then `aidlc advance <feature> accepted`; fix what the gate lists. A later edit of an approved spec goes back through approval.

Write PROGRESS.md (Decided / Done / Next). Next: `/aegisops-harness:plan`.
