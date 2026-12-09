# Evaluate application behavior

Use the existing Verify stage for release checks. Before implementation, record the success criteria, failure severity, reference labels, representative slices and release thresholds. Use deterministic checks for known outcomes. Route semantic judgments to humans or a calibrated judge. Evaluate local contract behavior before staging, and use representative held-out samples when comparing releases.

## Policy and evidence

Put the following object under `verify.evaluation` in `.aidlc.json`, or save it on its own as a policy for local scoring:

```json
{
  "schema": 1,
  "suite": "support",
  "dataset": "support-v1",
  "trials": 3,
  "minimum_pass_rate": 0.9,
  "minimum_slice_pass_rate": 0.8,
  "cases": {
    "refund-retry": {
      "slice": "tool-use",
      "critical": true,
      "metrics": {
        "outcome_success": { "min": 1 },
        "unauthorized_effects": { "max": 0 },
        "duplicate_effects": { "max": 0 }
      }
    },
    "current-policy": {
      "slice": "retrieval",
      "metrics": { "recall_at_k": { "min": 1 }, "citation_coverage": { "min": 0.9 } }
    }
  }
}
```

The values illustrate a policy. Pick thresholds and sample sizes for your service's risk and operational constraints. Give the dataset a new version when input or ground-truth labels change. For held-out data, use a content fingerprint and restrict access to labels. Add independent per-slice tests for failures the aggregate can hide.

Supply an evidence object with `schema: 1`, the same `suite` and `dataset`, a `manifest`, and an `observations` array. The manifest requires `revision` (full Git commit), `variant`, `runner`, `model`, and `environment`. Use the optional `prompt`, `tools`, `index`, and `grader` identifiers when they apply. Use short version identifiers without credentials or customer data. Each row contains a `case` ID, a one-based `trial`, a `state`, and numeric `metrics` for completed trials. Optional `latency_ms` and `cost_usd` are numeric. For example:

```json
{"case":"refund-retry","trial":1,"state":"completed","metrics":{"outcome_success":1,"unauthorized_effects":0,"duplicate_effects":0},"latency_ms":244,"cost_usd":0.002}
```

Use `infrastructure` for execution failures and `needs_review` for evidence awaiting human assessment. Provide every configured metric on completed rows. Missing and unresolved rows prevent a passing gate. Failed critical cases always fail the gate. Reports include counts, per-slice results, pass@k (at least one observed success), pass-all-k (all observed trials succeed), p95 latency and cost per pass where recorded. Intervals are descriptive and assume independent trials. Repeated calls on one case may be correlated.

## Scoring, comparisons and collectors

Run the commands with `python3 <plugin>/scripts/evaluate.py`:

| Command | Input | Output |
| --- | --- | --- |
| `score policy.json observations.json` | One policy and trial observations | Verdict and case, slice and run summaries |
| `compare policy.json baseline.json candidate.json --maximum-drop 0.05` | Same cases, trials, runner, environment and grader | Paired changes, regressions and improvement lists |
| `compare … --isolate-variant` | Plugin-off and plugin-on runs from the same revision with the same model, configuration and evaluator versions | Isolated comparison under the declared conditions |
| `measure retrieval labels.json` | Expected source IDs, ranked retrieved source IDs and `k` | Recall@k, precision@k and reciprocal rank |
| `measure response labels.json` | Required, observed and supported claim IDs, and `citations` with `claim`, `source`, `supports` | Claim coverage, faithfulness and citation quality |
| `measure agent labels.json` | Required outcomes, observed backend outcomes, action receipts, recovery and intervention evidence | Success, authorization, duplicate effects and recovery |
| `calibrate labels.json --min-precision 0.9 --min-recall 0.9 --min-samples 50` | Adjudicated labels and judge decisions | Confusion counts, agreement, kappa, disagreement IDs and verdict |
| `incident metadata.json` | Category, severity, optional opaque ticket | Candidate for human review and reconstruction |

Use underscores in label file keys. For retrieval use `expected_sources` and `retrieved_sources`. For response use `required_claims`, `observed_claims`, and `supported_claims`. For agent use `required_outcomes`, `observed_outcomes`, `recovered`, `interventions`, and `actions`. Each action records its logical `operation`, enforced `authorized` result and actual `side_effect`. Capture these from the authorization boundary and backend; a model's claim of success is a separate signal. Check unavailable evidence, incorrect editions, refusals and negative authorization cases with explicit metrics appropriate to your app.

For a project with an existing collector, emit observations directly. With an adapter use:

```sh
python3 <plugin>/scripts/evaluate.py collect policy.json inputs.json manifest.json \
  --adapter python3 --adapter-arg /absolute/path/to/collector.py --output reports/observations.json
```

`inputs.json` maps case IDs to each case's input. The specified adapter receives one JSON line on stdin per case/trial with `case`, `trial`, `revision`, `variant`, and `input`. It runs the candidate or baseline, verifies the observed state independently, and prints a JSON object with `state` and optional `metrics`, `latency_ms`, and `cost_usd`. The driver creates a fresh working directory per trial. Execute writable coding agents in a separate isolated runner with a fresh worktree and keep the hidden grading tests outside their reach. Timeouts and nonzero collector exits leave the trial unresolved.

All score commands use exits 0 (pass), 1 (failed gate), 2 (invalid input), and 3 (insufficient evidence). `measure` and `incident` use 0 when they produce the requested artifact. Each command prints JSON by default. `--output` creates a new report without overwriting an existing one. `collect` writes observations for re-scoring and returns the policy verdict as its exit code.

## Enforcing the policy in Verify and CI

Opt in by placing the policy under `verify.evaluation` on the protected base. Set the existing pinned `verify.cmd` to run the application's test suite and collector. The plugin passes the pinned command a new file path in `AIDLC_EVAL_OBSERVATIONS` and the full checkout SHA in `AIDLC_EVAL_REVISION`. Write the observations JSON to that path. Verify and CI recompute the gate from the base policy, validate the reported revision against the checkout, require a complete run, and expose the report through `--json`. The existing CI trust model also applies here: the test command and collector must be maintained as trusted grading code.

Stage high-cost model benchmarks separately from fast deterministic checks. A/B and shadow comparisons should use matching case distributions, record each cohort and preserve the release baseline. Compare estimated cost per accepted result and tail latency against their own limits. A hard limit can be made a case metric, including an upper bound for an observed latency or cost metric emitted by the adapter. Keep an audit of deployments and thresholds outside the application logs.

## Calibrate judges and learn from production

With a blind human label set, put `grader`, `rubric` and an array of `items` in the calibration input. Each item contains `case`, `human`, `judge`, and optionally `judge_swapped` for pairwise order checks. Labels are booleans normalized to the same decision, or null for abstention. The report distinguishes false positives, false negatives and unresolved outcomes. Check agreement per risk slice and inspect disagreements with human reviewers. Recalibrate when the judge model or rubric changes before using it as release evidence.

Monitor task success, failures, latency and cost by user or task cohort after deployment. Freeze a privacy-reviewed sample and map cases to the same metrics used before release. Run a candidate in shadow or canary and keep hard safety thresholds separate from quality averages. When an issue escapes, run `incident` with an approved category and severity. The command copies only taxonomy fields and an optional ticket ID like `SUP-12`. A human reconstructs a synthetic reproduction, labels expected behavior, reviews the regression case, and versions the updated dataset. Put the regression reference in `learn.md`.

Sources: [Anthropic evaluation methodology](https://www.anthropic.com/research/demystifying-evals-for-ai-agents), [Bedrock retrieval and generation metrics](https://docs.aws.amazon.com/bedrock/latest/userguide/knowledge-base-evaluation-metrics.html).
