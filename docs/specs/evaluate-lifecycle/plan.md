# Plan

## Approach

Start with labeled workflow and code review tasks. Build a common policy and an observation contract, then reuse them for product metrics and a protected Verify gate. Add calibration and incident intake after the scoring path is in place.

## Trade-offs

Synthetic fixtures give repeatable labels and inexpensive smoke tests. Real agent sessions and application collectors exercise the deployed system more fully and require their own runtime and data. The framework retains numeric evidence and identifiers so teams can keep sensitive source material in their own systems.

## Files affected

Maintainer cases and driver under `evals/`. Customer scoring, CLI and optional integration under the plugin's `scripts/`. The Verify and Learn reference links, tests and maintainer CI document and exercise the public paths.

## Sequencing

1. Create workflow and reviewer graders and synthetic cases.
2. Add repeat trials, comparison and reports, then wire eligible product evidence into Verify and CI.
3. Add judge calibration and incident intake, exercise offline and document the live entry point.
