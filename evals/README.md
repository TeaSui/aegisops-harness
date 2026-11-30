# AegisOps-Harness evals

Maintainer tooling, not loaded into agent sessions. The headless session suites were removed in 8.0.0 with the lifecycle features they measured; the deterministic description lint remains.

```bash
python3 evals/descriptions/run.py       # --top 15 shows the most similar pairs, collisions or not
```

Checks for each `skills/*/SKILL.md`:

- The frontmatter is valid YAML (the same Ruby check as `scripts/check-setup.py`; skipped with a warning when Ruby is missing).
- There is a `description`, and `name` equals the folder name.
- `disable-model-invocation: true` is set (AegisOps-Harness runs only from slash commands).
- No two descriptions collide (TF-IDF cosine above the threshold) unless `descriptions/allowlist.json` names the pair and says what tells them apart; an entry whose pair no longer collides is reported stale.

A change to a skill description must keep this green. It costs nothing and runs in CI on every push.
