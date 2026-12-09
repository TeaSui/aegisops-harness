# SPEC: Evaluation for AI-DLC

## Goal

Measure how reliably AegisOps and AI features meet their intended outcomes and surface attributable evidence at Verify and Learn.

## Context

AegisOps already proves conventional changes with a pinned command, JUnit, and independent review. The owner approved adding behavior and reviewer evaluation, baseline comparisons, application evaluation, calibration, and the incident feedback loop in that order.

## Constraints

Keep the existing lifecycle and schema-1 config compatible. Make live model runs opt-in.

### Security

Treat observations and inference output as untrusted data. Keep the gate policy on the trusted base. The benchmark sends only synthetic fixtures and constrains the Claude session tools. Reports omit raw prompts, responses, and incident payloads. Consumer collectors run within the existing pinned test command trust boundary.

## Acceptance Criteria

- [ ] EVL-1: Score labeled workflow and reviewer scenarios and expose missed blockers and false positives. Test: test_evl_1
- [ ] EVL-2: Compare runs under the same policy and environment, with repeat trials and commit/version provenance. Test: test_evl_2
- [ ] EVL-3: Evaluate configured application metrics from fresh evidence during Verify and CI. Test: test_evl_3
- [ ] EVL-4: Calibrate judge decisions against human labels and preserve disagreement counts. Test: test_evl_4
- [ ] EVL-5: Convert structured incident metadata into a candidate for human review. Test: test_evl_5

## Non-Goals

A hosted telemetry backend, an automatic production rollout controller, or a release claim based on synthetic benchmark scores.
