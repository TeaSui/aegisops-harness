---
name: spec
description: Stage 1 of the backend lifecycle — turn a request or a pasted to-spec spec into docs/specs/<feature>/spec.md (stories, decisions incl. security, testing seams), get the one approval and advance the spec to accepted.
argument-hint: "[feature request | pasted spec]"
disable-model-invocation: true
---

# Stage 1: spec

`aidlc` = `python3 "${CLAUDE_PLUGIN_ROOT}/scripts/aidlc.py"`; run it yourself. Format: `${CLAUDE_PLUGIN_ROOT}/references/aidlc.md` §2 (`spec.md`, README frontmatter). Open questions: §0 (files, then Rovo, then a recorded assumption). Input: `$ARGUMENTS`, else the request in the conversation.

## 0. Contract first
Before the folder or the spec: list every interface the request provides or consumes (an HTTP/RPC API, an event or topic, a shared schema). For each, look for its contract in the repository, the sources the request links and Rovo (`references/aidlc.md` §0). Every one found is copied into `contracts/` with its origin. Any without a source: ask the user for it once, batched, and stop until it arrives (`references/aidlc.md` §0 "Missing contract"); never assume an endpoint, path, topic or field, and never continue on "assume something" or a refusal, even when the input delegates every decision.

## 1. Folder
Stable kebab-case slug; a 2-6 letter key unused by other specs (`aidlc status`). `aidlc init <feature> --key <KEY>` (a folder path when the spec does not belong in the repository's own `docs/specs/`). README frontmatter: `scope`, `affects`, `contract: none|external`, `contract_origin: <Rovo page ids, repository path or "provided by <user> in the request">` for `external`, `security: required` (or `not-applicable — <reason>` when the trust-boundary check in `${CLAUDE_PLUGIN_ROOT}/rules/workflow-routing.md` is all NO).

## 2. spec.md
- **Pasted spec in the to-spec template:** save it verbatim as `spec.md`; change only what the `accepted` gate rejects (say each change in one line). Do not re-derive it into other files and do not re-ask what it decides.
- **Otherwise write it:** read the code, `GLOSSARY.md`, ADRs and living docs, then Rovo (§0) for the business rules, terms and existing decisions the request names. Problem Statement and Solution from the user's side; a long numbered list of user stories (`As a <actor>, I want <feature>, so that <benefit>`) covering every behaviour incl. unhappy paths; Implementation Decisions (modules, interfaces, schema, contracts, architecture; no file paths or code); Testing Decisions (the highest existing seam, else the fewest new ones, ideally one; external behaviour only; prior art); Out of Scope; Further Notes with `Sources:` (Rovo pages and issues used) and `Assumptions:` (what no source settled). Glossary terms throughout; respect ADRs. A story this repository does not deliver → `(Verify: none — <owner>)`.
- New domain term settled → add it to `GLOSSARY.md`. A decision that is hard to reverse, surprising and a real trade-off → an ADR in `docs/adr/`.

## 3. Security
Trust boundary → Read `${CLAUDE_PLUGIN_ROOT}/skills/fintech-security/SKILL.md`, dispatch `aegisops-harness:security-engineer-subagent` on the draft spec, and put its returned assets, threats and numbered controls under `### Security` in Implementation Decisions (a pasted spec's own Security section is kept and extended, not replaced). It runs while you finish the rest.

## 4. Contract
`contract: external` whenever the feature provides **or consumes** an interface across a service boundary: an HTTP/RPC API it exposes or calls (a REST fallback, a client of another service), an event it publishes or consumes, a shared schema. `contract: none` only when no interface is added, called or changed (tighter validation on an existing endpoint is not one); say why in one line in the README.

Then write `contracts/`, and `python3 "${CLAUDE_PLUGIN_ROOT}/scripts/check-contract.py" <spec-dir>` must pass:
- **HTTP/RPC API:** one OpenAPI 3 file (operationId, success and error responses in the `{error:{code,message}}` envelope), **plus the Postman collection, generated, never hand-written:** `python3 "${CLAUDE_PLUGIN_ROOT}/scripts/gen-postman.py" contracts/<name>.openapi.yaml` writes `<name>.postman_collection.json` (v2.1, one request per operation and documented response code, status and required-property tests, variables for base URL, token and path parameters). Document every response you want tested in the OpenAPI (success, each error status), then regenerate after every OpenAPI edit; the gate fails a stale collection. An API the repository only consumes still gets both: document the provider's operations as the repository uses them, with the retry and timeout behaviour.
- **Event (published or consumed):** an AsyncAPI document or JSON Schema per event with its channel/topic, key, headers, and an example payload for every message (success, failed and redelivery variants where the rules differ). A spec that mentions a topic, MSK, Kafka, outbox or redelivery needs one: the gate fails without it.
- **Other shared schema:** the schema file with an example.
Take names and fields from the sources (Rovo contract pages); a field no source settles is an assumption in spec.md.

## 5. Blind check
Only for a spec you wrote that was not grilled with the user: dispatch one fresh `general-purpose` agent with `${CLAUDE_PLUGIN_ROOT}/skills/spec/checker-prompt.md` (absolute spec folder, first guess number 1). It appends guesses to `spec-check.md`. Close each in spec.md: `— resolved: <where>` (Rovo first for business answers) or `— accepted risk: <why>`. No second run.

## 6. One approval
Present once: summary, stories, decisions incl. security, seams, contract result, assumptions and sources. The approval is of `spec.md` as it is written now (`aidlc approve` logs its hash and writes `accepted_by`):
- **Input that delegated it, or a pasted spec marked `Status: ready-for-agent`:** `aidlc approve <feature> --delegated`. It records that nobody read the spec; say so first in the final report.
- **Otherwise:** ask the user to type `/aegisops-harness:approve <feature>` and stop. An "ok" in the conversation is not an approval, and you cannot record a person's approval yourself: `hooks/evidence-guard.py` refuses it.

Then `aidlc advance <feature> accepted`; fix what the gate lists and rerun. A fix that changes `spec.md` needs a new approval, and so does any later edit: a decision taken during the build is an `aidlc ruling`, never a change to the spec. Approval never authorizes destructive actions, external publishing or bypassing native controls.

Next: `/aegisops-harness:plan` (inside `/aegisops-harness:aidlc`: continue).
