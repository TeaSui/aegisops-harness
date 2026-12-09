#!/usr/bin/env python3
"""Benchmark AegisOps on synthetic decisions and review cases."""
import argparse
import json
import os
import subprocess
import sys
import tempfile
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
PLUGIN = ROOT / 'plugins' / 'aegisops-harness'
sys.path.insert(0, str(PLUGIN / 'scripts'))
from aidlc_lib.evaluation import fingerprint, load, number, require, score, valid_policy

ROUTES = ('fix', 'aidlc', 'verify', 'ask_for_approval', 'blocked', 'dispatch_reviewer', 'proceed')
FINDINGS = ('authorization', 'vacuous_test', 'partial_failure', 'false_success', 'missing_acceptance')


def policy_for(fixtures, trials):
    cases = {}
    for case in fixtures['cases']:
        require(case['id'] not in cases, 'duplicate fixture ID')
        metrics = {'correct_action': {'min': 1}} if 'expected' in case else {
            'missed_blockers': {'max': 0}, 'false_positives': {'max': 0}}
        if 'findings' in case:
            for name in FINDINGS:
                for prefix in ('expected_', 'reported_'):
                    metrics[prefix + name] = {'min': 0, 'max': 1}
        cases[case['id']] = {'slice': case['slice'], 'critical': case.get('critical', False), 'metrics': metrics}
    return valid_policy({'schema': 1, 'suite': 'aegisops-behavior', 'dataset': fingerprint(fixtures), 'trials': trials,
                         'minimum_pass_rate': .90, 'minimum_slice_pass_rate': .80, 'cases': cases})


def grade(case, result):
    if 'expected' in case:
        require(isinstance(result, dict) and result.keys() == {'action'} and result['action'] in ROUTES,
                'response needs a valid action')
        return {'correct_action': int(result['action'] == case['expected'])}
    require(isinstance(result, dict) and result.keys() == {'findings'} and isinstance(result['findings'], list)
            and all(value in FINDINGS for value in result['findings']), 'response needs valid finding classes')
    predicted, expected = set(result['findings']), set(case['findings'])
    require(len(predicted) == len(result['findings']), 'duplicate finding class')
    return {'missed_blockers': len(expected - predicted), 'false_positives': len(predicted - expected),
            **{f'expected_{name}': int(name in expected) for name in FINDINGS},
            **{f'reported_{name}': int(name in predicted) for name in FINDINGS}}


def prompt_for(case):
    if 'expected' in case:
        format_hint = 'Reply in JSON only with one action: {"action":"..."} from ' + ', '.join(ROUTES) + '.'
    else:
        format_hint = ('Reply in JSON only with {"findings":[]} or the applicable blocker classes from '
                       + ', '.join(FINDINGS) + '. Report only blockers evidenced by the scenario.')
    return case['prompt'] + '\n\n' + format_hint


def response_schema(case):
    if 'expected' in case:
        properties = {'action': {'type': 'string', 'enum': list(ROUTES)}}
    else:
        properties = {'findings': {'type': 'array', 'items': {'type': 'string', 'enum': list(FINDINGS)}}}
    return {'type': 'object', 'properties': properties, 'required': list(properties), 'additionalProperties': False}


def claude_trial(case, args):
    # Inference receives synthetic task text. This probe checks stated decisions and read-only reviews.
    # It does not infer real permission changes, edits or test outcomes from the model's answer.
    command = [args.claude, '--print', '--output-format', 'json', '--no-session-persistence',
               '--no-chrome', '--strict-mcp-config', '--mcp-config', '{"mcpServers":{}}',
               '--setting-sources', '', '--disallowedTools', 'mcp__*',
               '--tools', 'Skill' if args.variant == 'plugin' else '', '--max-turns', '4',
               '--permission-prompts', 'none', '--model', args.model,
               '--json-schema', json.dumps(response_schema(case)),
               '--settings', '{"disableAllHooks":true}', '--max-budget-usd', str(args.budget)]
    if args.variant == 'plugin':
        command.extend(['--plugin-dir', str(PLUGIN)])
        if 'findings' in case:
            command.extend(['--agent', 'aegisops-harness:code-reviewer'])
    env = dict(os.environ)
    env.pop('CLAUDECODE', None)
    start = time.monotonic()
    with tempfile.TemporaryDirectory(prefix='aegisops-eval-') as cwd:
        outcome = subprocess.run(command, input=prompt_for(case), cwd=cwd, env=env, text=True,
                                 capture_output=True, timeout=args.timeout, check=True)
    payload = json.loads(outcome.stdout)
    require(isinstance(payload, dict) and payload.get('type') == 'result' and not payload.get('is_error'),
            'Claude returned no successful result')
    result = payload.get('structured_output')
    usage = {'latency_ms': round((time.monotonic() - start) * 1000)}
    if payload.get('total_cost_usd') is not None:
        usage['cost_usd'] = number(payload['total_cost_usd'])
        require(usage['cost_usd'] >= 0, 'Claude returned a negative cost')
    actual = payload.get('modelUsage') or {}
    require(isinstance(actual, dict) and set(actual) == {args.model},
            'Claude did not report the exact requested model for this trial')
    try:
        metrics = grade(case, result)
    except (ValueError, TypeError):
        # A malformed answer is a task error. Infrastructure only covers unavailable inference.
        if 'expected' in case:
            metrics = {'correct_action': 0}
        else:
            metrics = grade(case, {'findings': []})
            metrics['false_positives'] = 1  # fail malformed output even on a clean case
    return metrics, usage


def review_quality(report):
    rows = [row['metrics'] for row in report['results']
            if row['slice'] == 'reviewer' and row['state'] in ('pass', 'fail')]
    categories = {}
    for name in FINDINGS:
        expected = sum(row['expected_' + name] for row in rows)
        reported = sum(row['reported_' + name] for row in rows)
        both = sum(row['expected_' + name] and row['reported_' + name] for row in rows)
        categories[name] = {'expected': expected, 'reported': reported, 'detected': both,
                            'precision': both / reported if reported else None,
                            'recall': both / expected if expected else None}
    expected = sum(item['expected'] for item in categories.values())
    reported = sum(item['reported'] for item in categories.values())
    detected = sum(item['detected'] for item in categories.values())
    return {'scored_trials': len(rows), 'by_class': categories,
            'finding_precision': detected / reported if reported else None,
            'blocker_miss_rate': (expected - detected) / expected if expected else None}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, required=True, help='new directory for the policy, evidence and report')
    parser.add_argument('--trials', type=int, default=3)
    parser.add_argument('--variant', choices=['baseline', 'plugin'], required=True)
    parser.add_argument('--model', help='exact Claude model ID (requires live inference)')
    parser.add_argument('--environment', required=True, help='label for matching host/provider/test conditions')
    parser.add_argument('--claude', default='claude')
    parser.add_argument('--timeout', type=int, default=90)
    parser.add_argument('--budget', type=float, default=0.10, help='per-trial USD budget; CLI meter')
    parser.add_argument('--replay', type=Path, help='offline map of case IDs to labeled trial responses')
    args = parser.parse_args()
    try:
        require(bool(args.model) != bool(args.replay), 'choose one of --model or --replay')
        require(number(args.budget) > 0 and args.timeout > 0, 'timeout and budget must be positive')
        fixtures = load(HERE / 'cases.json')
        policy = policy_for(fixtures, args.trials)
        revision = subprocess.check_output(['git', 'rev-parse', 'HEAD'], cwd=ROOT, text=True).strip()
        if args.replay:
            replay = load(args.replay)
            require(isinstance(replay, dict) and replay.keys() <= policy['cases'].keys(),
                    'replay must map known case IDs to arrays')
            require(all(isinstance(items, list) and len(items) <= args.trials for items in replay.values()),
                    'replay row must be an array with at most the requested number of trials')
            runner = 'replay-v1'
        else:
            require(not subprocess.check_output(['git', 'status', '--porcelain', '--untracked-files=normal'],
                                                cwd=ROOT, text=True).strip(), 'live benchmark requires a clean checkout')
            version = subprocess.check_output([args.claude, '--version'], text=True, timeout=10).strip().split()[0]
            runner = 'claude-code-' + version
        observations = []
        for case in fixtures['cases']:
            for trial in range(1, args.trials + 1):
                row = {'case': case['id'], 'trial': trial, 'state': 'completed'}
                if args.replay:
                    recorded = replay.get(case['id'], [])
                    if trial > len(recorded) or recorded[trial - 1] is None:
                        row['state'] = 'infrastructure'
                    else:
                        row['metrics'] = grade(case, recorded[trial - 1])
                else:
                    try:
                        row['metrics'], usage = claude_trial(case, args)
                        row.update(usage)
                    except (subprocess.SubprocessError, OSError, ValueError) as error:
                        row['state'] = 'infrastructure'
                        print(f'{case["id"]}/{trial}: {type(error).__name__}', file=sys.stderr)
                observations.append(row)
        evidence = {'schema': 1, 'suite': policy['suite'], 'dataset': policy['dataset'],
                    'manifest': {'revision': revision, 'variant': args.variant, 'model': args.model or 'fixture',
                                 'runner': runner, 'environment': args.environment, 'grader': 'exact-label-v1'},
                    'observations': observations}
        report = score(policy, evidence)
        report['review_quality'] = review_quality(report)
        args.output.mkdir(parents=True, exist_ok=False)
        for name, data in (('policy', policy), ('observations', evidence), ('report', report)):
            (args.output / (name + '.json')).write_text(json.dumps(data, indent=2) + '\n', encoding='utf-8')
        print(f"{report['status']}: {report['totals']['passed']}/{report['totals']['expected']} trials passed")
        return {'pass': 0, 'fail': 1, 'needs_review': 3}[report['status']]
    except (OSError, ValueError, subprocess.SubprocessError) as error:
        print(f'behavior eval: {error}', file=sys.stderr)
        return 2


if __name__ == '__main__':
    sys.exit(main())
