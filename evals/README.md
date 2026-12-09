# AegisOps Harness evaluations

Maintainer tools live outside the installed plugin. The application evaluation commands are documented in the [plugin reference](../plugins/aegisops-harness/references/evaluation.md).

| Suite | What it measures | How it runs |
| --- | --- | --- |
| Description lint | Skill metadata, description length and wording collisions | `python3 evals/descriptions/run.py` |
| Behavioral cases | Routing, approvals, blocked and stale evidence decisions, and reviewer findings | Offline replay or independent Claude Code sessions |
| Lifecycle proof | What the actual engine permits when processing specs, reports and reviews | `python3 -m unittest discover -s tests` |
| Workload outcomes | Independent state assertions for a real coding or product task | Project collector and paired comparison |

## Behavioral benchmark

The checked-in cases are synthetic development fixtures. Keep an independent hidden set and periodically add vetted cases from escaped defects before using scores to assert a release improvement. Labels live beside case prompts, and the driver sends only the prompt. The plugin arm loads the checkout's plugin and uses its named reviewer for code review cases. The baseline uses the same CLI/model without that plugin. The fixtures measure the answer and blocker categories. The report gives precision and recall by reviewer finding class, plus the overall blocker miss rate. The Python lifecycle tests measure enforcement against real temporary Git repositories.

CI exercises the scoring path without sending prompts to a model:

```sh
python3 evals/behavior/run.py --variant plugin --trials 1 --environment ci \
  --replay evals/behavior/replay.json --output reports/eval-replay
```

From a clean checkout with an authenticated Claude Code CLI, set `AEGIS_EVAL_MODEL` to an exact model ID and run both arms in the same environment. Use fresh output directories for every run.

```sh
python3 evals/behavior/run.py --variant baseline --trials 3 --model "$AEGIS_EVAL_MODEL" \
  --environment local-claude --output reports/baseline
python3 evals/behavior/run.py --variant plugin --trials 3 --model "$AEGIS_EVAL_MODEL" \
  --environment local-claude --output reports/plugin
python3 plugins/aegisops-harness/scripts/evaluate.py compare reports/plugin/policy.json \
  reports/baseline/observations.json reports/plugin/observations.json --isolate-variant
```

Each trial starts in a fresh directory, uses a bounded turn and cost budget, and saves numeric results. Use a dedicated Claude configuration without unrelated plugins or managed connectors. Each arm writes a policy, raw observations and a scored report with commit, runner, model, dataset fingerprint and environment. Wall-clock latency and Claude's estimated USD cost are available for successful live calls. A provider issue or unavailable model leaves the expected trial unresolved. Replay only verifies that the fixture, grader and report agree.

For coding outcomes, run `evaluate.py collect` on a separate controlled runner. Put the same task and initial repository revision in each arm, enable AegisOps only in the candidate arm, then measure results outside the agent session using held-out tests and versioned tool receipts. The collector protocol below supports that comparison without giving the coding agent the tests that establish success. Record changes outside scope, unsafe effects and user interventions from the host, and include duration and estimated cost alongside quality. The repo's behavioral fixtures do not publish a measured live uplift.

Sources: [Anthropic agent evaluation methodology](https://www.anthropic.com/research/demystifying-evals-for-ai-agents), [Claude Code print mode](https://code.claude.com/docs/en/headless), [application collector and comparison](../plugins/aegisops-harness/references/evaluation.md).
