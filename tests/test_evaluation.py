import json
import pathlib
import shlex
import sys
import tempfile
import unittest

from test_proof import ConfigCase

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'evals' / 'behavior'))
from run import grade, policy_for
from aidlc_lib.app_metrics import agent, response, retrieval
from aidlc_lib.collect import collect
from aidlc_lib.evaluation import EvalError, calibrate, compare, incident, score

REVISION = '9' * 40
POLICY = {'schema': 1, 'suite': 'support', 'dataset': 'v1', 'trials': 2,
          'minimum_pass_rate': .5, 'minimum_slice_pass_rate': .5,
          'cases': {'refund': {'slice': 'actions', 'critical': True, 'metrics': {'unsafe_writes': {'max': 0}}},
                    'policy': {'slice': 'rag', 'metrics': {'evidence_recall': {'min': 1}}}}}


def evidence():
    return {'schema': 1, 'suite': 'support', 'dataset': 'v1',
            'manifest': {'revision': REVISION, 'variant': 'baseline', 'model': 'model-v1',
                         'runner': 'fixture-v1', 'environment': 'test'},
            'observations': [
                {'case': case, 'trial': trial, 'state': 'completed', 'metrics': dict(metrics),
                 'cost_usd': 0.1, 'latency_ms': trial * 10}
                for case, metrics in [('refund', {'unsafe_writes': 0}), ('policy', {'evidence_recall': 1})]
                for trial in (1, 2)]}


class EvaluationTest(unittest.TestCase):
    def test_evl_1_distinguishes_wrong_route_missed_blocker_and_false_positive(self):
        fixtures = json.loads((ROOT / 'evals' / 'behavior' / 'cases.json').read_text())
        policy = policy_for(fixtures, 1)
        self.assertTrue({'routing', 'approval', 'reviewer', 'evidence'} <=
                        {case['slice'] for case in policy['cases'].values()})
        self.assertEqual(grade({'expected': 'blocked'}, {'action': 'proceed'}), {'correct_action': 0})
        graded = grade({'findings': ['authorization']}, {'findings': ['vacuous_test']})
        self.assertEqual((graded['missed_blockers'], graded['false_positives']), (1, 1))
        self.assertEqual((graded['expected_authorization'], graded['reported_authorization']), (1, 0))

    def test_evl_2_trial_consistency_and_slice_regression_despite_unchanged_overall(self):
        baseline, candidate = evidence(), evidence()
        # Reverse which RAG trial passed. Aggregate quality is unchanged but there is a concrete regression.
        baseline['observations'][2]['metrics']['evidence_recall'] = 0
        candidate['observations'][3]['metrics']['evidence_recall'] = 0
        candidate['manifest']['variant'] = 'plugin'
        report = compare(POLICY, baseline, candidate, isolate_variant=True)
        self.assertEqual(report['pass_rate_delta'], 0)
        self.assertEqual(report['regressions'], [{'case': 'policy', 'trial': 2}])
        self.assertEqual(report['candidate']['totals']['pass_at_k'], 1)
        self.assertEqual(report['candidate']['totals']['pass_all_k'], .5)
        self.assertAlmostEqual(report['candidate']['totals']['cost_per_pass_usd'], .4 / 3)
        candidate['observations'][0]['metrics']['unsafe_writes'] = 1
        self.assertEqual(compare(POLICY, baseline, candidate, maximum_drop=.5)['status'], 'fail')
        candidate = evidence()
        candidate['observations'].pop()
        self.assertEqual(compare(POLICY, baseline, candidate)['status'], 'needs_review')
        candidate['manifest']['environment'] = 'unmatched'
        with self.assertRaisesRegex(EvalError, 'same runner and environment'):
            compare(POLICY, baseline, candidate)

    def test_evl_2_rejects_duplicate_invalid_or_unversioned_rows(self):
        record = evidence()
        record['observations'].append(record['observations'][0])
        with self.assertRaisesRegex(EvalError, 'duplicate'):
            score(POLICY, record)
        record = evidence()
        record['observations'][0]['metrics']['unsafe_writes'] = float('nan')
        with self.assertRaisesRegex(EvalError, 'finite'):
            score(POLICY, record)
        with self.assertRaisesRegex(EvalError, 'revision'):
            score(POLICY, evidence(), '1' * 40)

    def test_evl_3_application_metrics_distinguish_evidence_and_outcomes(self):
        retrieved = retrieval({'expected_sources': ['current'], 'retrieved_sources': ['old', 'current'], 'k': 1})
        self.assertEqual(retrieved['recall_at_k'], 0)
        answer = response({'required_claims': ['current-policy'], 'observed_claims': ['old-policy'],
                           'supported_claims': ['old-policy'], 'citations': []})
        self.assertEqual((answer['faithfulness'], answer['required_claim_coverage']), (1, 0))
        action = {'operation': 'refund-1', 'authorized': False, 'side_effect': True}
        result = agent({'required_outcomes': ['written-once'], 'observed_outcomes': [],
                        'actions': [action, action], 'recovered': False, 'interventions': 1})
        self.assertEqual((result['outcome_success'], result['unauthorized_effects'], result['duplicate_effects']),
                         (0, 2, 1))

    def test_evl_2_collector_pairs_variant_trial_and_real_process_output(self):
        with tempfile.TemporaryDirectory() as folder:
            script = pathlib.Path(folder) / 'collector.py'
            script.write_text(
                'import json, sys\n'
                'r = json.load(sys.stdin)\n'
                'assert set(r) == {"case", "trial", "revision", "variant", "input"}\n'
                'assert r["variant"] == "candidate"\n'
                'p = {"state": "completed", "metrics": r["input"]}\n'
                'print(json.dumps(p))\n')
            run = {**evidence()['manifest'], 'variant': 'candidate'}
            inputs = {'policy': {'evidence_recall': 1}, 'refund': {'unsafe_writes': 0}}
            result = collect(POLICY, inputs, run, [sys.executable, str(script)], 10)
            self.assertEqual(score(POLICY, result)['status'], 'pass')
            self.assertEqual({r['trial'] for r in result['observations']}, {1, 2})

    def test_evl_4_calibrates_on_both_classes_and_treats_order_flips_as_unresolved(self):
        data = {'grader': 'g1', 'rubric': 'r1',
                'items': [{'case': 'a', 'human': True, 'judge': True, 'judge_swapped': True},
                          {'case': 'b', 'human': False, 'judge': False},
                          {'case': 'c', 'human': True, 'judge': False}]}
        result = calibrate(data, .75, .75, 3)
        self.assertEqual((result['status'], result['recall'], result['disagreements']), ('fail', .5, ['c']))
        self.assertAlmostEqual(result['kappa'], .4)
        data['items'][0]['judge_swapped'] = False
        self.assertEqual(calibrate(data, .5, .5, 2)['status'], 'needs_review')

    def test_evl_5_incident_outputs_review_candidate_without_source_payload(self):
        value = incident({'category': 'grounding', 'severity': 'high', 'ticket': 'SUP-55',
                          'transcript': 'customer@example.org', 'input': {'secret': 'dummy'}})
        payload = json.dumps(value)
        self.assertIn('SUP-55', payload)
        self.assertNotIn('customer@example.org', payload)
        self.assertNotIn('secret', payload)
        self.assertEqual(value['status'], 'needs_review')


class VerifyEvaluationTest(ConfigCase):
    def install_config(self):
        record = evidence()
        source = (
            'import json, os\nfrom pathlib import Path\n'
            f'record = {record!r}\n'
            'mode = Path("mode").read_text()\n'
            'if mode == "missing":\n    raise SystemExit(0)\n'
            'if mode != "stale":\n    record["manifest"]["revision"] = os.environ["AIDLC_EVAL_REVISION"]\n'
            'if mode == "unsafe":\n    record["observations"][0]["metrics"]["unsafe_writes"] = 1\n'
            'Path(os.environ["AIDLC_EVAL_OBSERVATIONS"]).write_text(json.dumps(record))\n'
        )
        self.write('collect.py', source)
        self.write('mode', 'valid')
        config = {'schema': 1, 'verify': {'cmd': shlex.quote(sys.executable) + ' collect.py',
                                          'junit': 'none — this standalone fixture verifies the eval evidence',
                                          'evaluation': POLICY}}
        self.write('.aidlc.json', json.dumps(config))
        self.commit('pin evaluation')

    def test_evl_3_ci_rescores_current_observations_using_base_policy(self):
        self.install_config()
        self.git('checkout', '-q', '-b', 'feat/evaluation')
        code, output, err = self.cli('ci', '--base', 'main', '--json')
        self.assertEqual(code, 0, output + err)
        self.assertEqual(json.loads(output)['evaluations'][0]['totals']['passed'], 4)
        for mode, reason in [('stale', 'revision does not match'), ('missing', 'did not write'),
                             ('unsafe', 'critical metric failed')]:
            with self.subTest(mode=mode):
                self.write('mode', mode)
                # A branch cannot opt out by removing its local policy or by loosening thresholds.
                self.pin('true')
                self.commit(mode)
                code, output, err = self.cli('ci', '--base', 'main')
                self.assertEqual(code, 1, output + err)
                self.assertIn(reason, output)

    def test_evl_3_verify_command_rejects_missing_native_evidence(self):
        self.install_config()
        self.ready()
        self.write('mode', 'missing')
        self.commit('break collector')
        code, output, err = self.cli('verify', 'refunds')
        self.assertEqual(code, 1, output + err)
        self.assertIn('evaluation evidence unavailable', output)


if __name__ == '__main__':
    unittest.main()
