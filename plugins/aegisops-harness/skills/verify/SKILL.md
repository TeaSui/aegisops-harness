---
name: verify
description: "Stage 4: run the pinned full suite once, trace each criterion to a passing test. Runs only when the user asked for the verify stage or /aegisops-harness:aidlc runs it."
argument-hint: "[spec slug]"
---

# Stage 4: verify

`aidlc` = `python3 "${CLAUDE_PLUGIN_ROOT}/scripts/aidlc.py"`, `<f>` = spec folder or slug.

## 1. Spec stage
1. The spec is `building` with every task done, the code committed.
2. **One deterministic gate, until green before any review:** `aidlc advance <f> verified`. It checks the files, then runs the pinned full suite once (the third and last test run; red and green ran only unit tests) and needs a passing JUnit test per `Verify: test` criterion. Nothing is stored: the green result is the one just run. `aidlc verify <f>` runs the same without moving the stage and writes nothing. When `advance ... verified` passes, it ticks `- [ ]` to `- [x]` in spec.md for each `Verify: test` criterion with a passing test (never by hand; `--back` to `building` or earlier unticks them all). Already at `verified` (after a fix in review), run it again: it re-proves the suite and re-ticks the criteria.
3. The pinned command is `.aidlc.json` on the default branch (format below); you do not choose it. None yet: `aidlc config init --stack java|node|go|rust|php|python` starts from a preset (command, JUnit glob, the three guardrails, what to install; edit it, and scope mutation testing to what you can run), or `aidlc config init --cmd "<the project's full lint, types, tests, secrets and contract-diff command>" --junit "<report glob>" --lint <tool> --secrets <tool> --mutation <tool>`, each a tool the command really runs or `"none — <reason>"` (a missing one warns, a tool the command does not run fails), make the runner write that report to a git-ignored folder, commit, and name the file first in the report: a person must read it before the merge.
4. A criterion with no passing test: write it test-first. Tests that would stay green without the change prove nothing: mutation testing on the touched files, run inside the pinned command, is the way to catch them.
5. **API changed? The contract is made from the running code, and the Postman file is run.** Only for a service that serves an OpenAPI document (springdoc for Spring; other stacks: swaggo, utoipa, l5-swagger, a route handler in Next.js): set `api.port` or pass `--base-url` when it is not a Spring `server.port`. When the diff adds or changes an endpoint (a controller, route or handler) and `.aidlc.json` has an `api` block: `python3 "${CLAUDE_PLUGIN_ROOT}/scripts/api-sync.py" <f>` (`--read-only` sends GET only). It starts the service (`api.start`) on its own port (`api.port`, else `server.port` of its Spring configuration, else a free one) or uses the one already up, fetches its OpenAPI document (springdoc, swagger-core), writes `contracts/<name>.openapi.json` and `contracts/<name>.postman_collection.json` (baseUrl = the host it ran on, path variables = the examples), sets README `contract: external`, then **runs the collection file as Postman would**: no answer, a 5xx, a status the document does not list, or a 2xx without its required properties fails; a documented 4xx for the example data is a WARN (put a real id in the collection variable). `build` already ran it at its end: run it again only after later code changes. Commit the two files and name their paths in the report: the user imports the collection into Postman. No `api` block: add it to `.aidlc.json`; a service that cannot start is BLOCKED, named in the report.
6. Integration or contract tests that need no new service: run them; one that needs a service you cannot start is BLOCKED, named in the report.
7. Run long commands in the foreground with the Bash timeout raised (up to 600000 ms) so the user sees the output; a background run or `Monitor` only past 10 minutes, after saying what you wait for.

Update PROGRESS.md. Next: `/aegisops-harness:review`.

## 2. Without a spec (`/aegisops-harness:fix`)
Run the full suite and read exit code and counts; the regression test was seen failing before the fix.

## 3. Evidence for any claim
A claim carries the command output behind it: the exit code and counts of the full suite on this code, the symptom no longer reproducing, `aidlc check <f> --to <stage>` quoted for a stage reached. Keep PASS, FAIL, SKIPPED and BLOCKED distinct; "should" and "probably" are claims ahead of evidence.

## Format: `.aidlc.json`

```json
{ "schema": 1, "verify": { "cmd": "npm run test:ci", "unit": "npm run test:unit", "junit": "reports/*.xml",
  "guardrails": { "lint": "eslint", "secrets": "gitleaks", "mutation": "none — run nightly" } } }
```

- `verify.junit` is the glob of JUnit reports (the runner must write one: Gradle and Maven do; Go `gotestsum --junitfile`; Rust `cargo nextest` with a junit profile; PHP `phpunit --log-junit`; Node `vitest --reporter=junit` or `jest-junit`; pytest `--junitxml`), or `"none — <reason>"` (criteria are then traced by a text search, with a warning). Keep reports git-ignored. `"ci": "none — <reason>"` for a repository without CI.
- `verify.guardrails` is the book's Layer 1 made explicit: `lint` (linter, type check), `secrets` (scanner) and `mutation` (mutation testing on the touched files), each the name of a tool that appears in `verify.cmd`, or `"none — <reason>"` (the reason shows in the verify report and the ship claims). One not declared warns; a named tool the command does not run fails. The `security-gate` hook already scans every commit with gitleaks; name it here when the command also scans in CI. The check matches whole words of the command (comments and `splint` for `lint` do not count) but proves the command names the tool, not that it runs (`true || gitleaks` matches): the reviewer reads the command. What the command does not cover, the reviewer carries.
- It is read from the default branch (`origin/<default>`): a branch cannot change the command that verifies it. A file only on the branch is onboarding: used, with a warning a person must read.
- `api` (optional): the local service the contract is generated from, `{"start": "./gradlew bootRun", "ready": "/actuator/health", "openapi": "/v3/api-docs"}`. `ready` and `openapi` are paths (the host is the one the service runs on; `${PORT}` in `start` and the variables `PORT` and `SERVER_PORT` carry its port) or URLs on localhost, 127.0.0.1 or ::1; `port` fixes the port; `token_env` names the environment variable that holds a bearer token for a service that needs one (sent as `Authorization`, never written to a file; unset = FAIL) (`api-sync.py`).
- `verify.unit` (optional) is the fast unit-test command of the task loop (`Test:` of each task narrows it); `verify.cmd` stays the full pinned command and runs once.
