# The pinned verify command: `.aidlc.json`

```json
{ "schema": 1, "verify": { "cmd": "npm run test:ci", "junit": "reports/*.xml",
  "guardrails": { "lint": "eslint", "secrets": "gitleaks", "mutation": "none — run nightly" } } }
```

- `verify.cmd` is the one pinned command: the full suite, every kind of test the repository has (unit, integration, Cucumber, ...), run once. Each task's `Test:` narrows it for red and green; there is no second configured command (`verify.unit` was removed in 9.1.0).
- `verify.junit` is the glob of JUnit reports. The runner must write one: Gradle and Maven do; Go `gotestsum --junitfile`; Rust `cargo nextest` with a junit profile; PHP `phpunit --log-junit`; Node `vitest --reporter=junit` or `jest-junit`; pytest `--junitxml`. Or `"none — <reason>"`: criteria are then traced by a text search, with a warning. Keep reports git-ignored. `"ci": "none — <reason>"` for a repository without CI.
- `verify.guardrails` is the book's Layer 1 made explicit: `lint` (linter, type check), `secrets` (scanner) and `mutation` (mutation testing on the touched files). Each is the name of a tool that appears in `verify.cmd`, or `"none — <reason>"` (the reason shows in the verify report and the `aidlc ci` claims). One not declared warns; a named tool the command does not run fails. The check matches whole words of the command (comments and `splint` for `lint` do not count) but proves only that the command names the tool, not that it runs (`true || gitleaks` matches): the reviewer reads the command. What the command does not cover, the reviewer carries. The `security-gate` hook already scans every commit with gitleaks; name it here when the command also scans in CI.
- The file is read from the default branch (`origin/<default>`): a branch cannot change the command that verifies it. A file only on the branch is onboarding: used, with a warning a person must read.
- `aidlc config init --stack java|node|go|rust|php|python` writes a preset (command, JUnit glob, the three guardrails, what to install); or `--cmd "<full lint, types, tests and secrets command>" --junit "<glob>" --lint <tool> --secrets <tool> --mutation <tool>`, each a tool the command really runs or `"none — <reason>"`.
