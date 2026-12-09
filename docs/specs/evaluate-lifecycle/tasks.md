# Tasks

## T1: Behavioral evaluation and comparison
Blocked by: none
Covers: EVL-1, EVL-2
Test: python3 -m unittest discover -s tests -p test_evaluation.py
- [x] Behavioral cases produce measured results and comparable reports.

## T2: Product gates and calibration
Blocked by: T1
Covers: EVL-3, EVL-4
Test: python3 -m unittest discover -s tests -p test_evaluation.py
- [x] Verify consumes fresh observations and judge calibration reports disagreements.

## T3: Incident feedback
Blocked by: T2
Covers: EVL-5
Test: python3 -m unittest discover -s tests -p test_evaluation.py
- [x] The incident workflow emits a reviewable candidate.
