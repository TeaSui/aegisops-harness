"""Score independent trial observations against a versioned evaluation policy."""
import hashlib
import json
import math
import re
from collections import defaultdict
from pathlib import Path


class EvalError(ValueError):
    pass


def require(condition, message):
    if not condition:
        raise EvalError(message)


def fields(value, required, optional=()):
    require(isinstance(value, dict), 'expected a JSON object')
    require(set(required) <= value.keys() <= set(required) | set(optional),
            'expected fields: ' + ', '.join(required)
            + (' (optional: ' + ', '.join(optional) + ')' if optional else ''))


def identifier(value):
    require(isinstance(value, str) and re.fullmatch(r'[a-zA-Z0-9][a-zA-Z0-9._:/@+-]{0,159}', value),
            'expected a short identifier')
    return value


def number(value):
    try:
        valid = type(value) in (int, float) and math.isfinite(value)
    except OverflowError:
        valid = False
    require(valid, 'expected a finite number')
    return value


def probability(value):
    require(0 <= number(value) <= 1, 'expected a rate in [0, 1]')
    return value


def fingerprint(value):
    encoded = json.dumps(value, sort_keys=True, separators=(',', ':'), allow_nan=False)
    return hashlib.sha256(encoded.encode()).hexdigest()


def valid_policy(policy):
    fields(policy, ('schema', 'suite', 'dataset', 'trials', 'minimum_pass_rate', 'cases'),
           ('minimum_slice_pass_rate',))
    require(type(policy['schema']) is int and policy['schema'] == 1, 'unsupported evaluation policy schema')
    identifier(policy['suite'])
    identifier(policy['dataset'])
    trials = policy['trials']
    require(type(trials) is int and 1 <= trials <= 100, 'trials must be an integer from 1 to 100')
    probability(policy['minimum_pass_rate'])
    probability(policy.get('minimum_slice_pass_rate', 0))
    require(isinstance(policy['cases'], dict) and policy['cases'], 'policy needs at least one case')
    for case_id, case in policy['cases'].items():
        identifier(case_id)
        fields(case, ('slice', 'metrics'), ('critical',))
        identifier(case['slice'])
        require(type(case.get('critical', False)) is bool, 'critical must be true or false')
        require(isinstance(case['metrics'], dict) and case['metrics'], 'case needs at least one metric')
        for metric, bound in case['metrics'].items():
            identifier(metric)
            fields(bound, (), ('min', 'max'))
            require(bool(bound), 'metric needs min or max')
            for value in bound.values():
                number(value)
            require(bound.get('min', -math.inf) <= bound.get('max', math.inf), 'metric min exceeds max')
    return policy


def load(path):
    def pairs(items):
        result = {}
        for key, value in items:
            if key in result:
                raise EvalError('duplicate JSON key')
            result[key] = value
        return result

    def constant(_):
        raise EvalError('non-finite JSON number')

    with Path(path).open(encoding='utf-8') as source:
        return json.load(source, object_pairs_hook=pairs, parse_constant=constant)


def manifest(value):
    fields(value, ('revision', 'variant', 'runner', 'model', 'environment'),
           ('prompt', 'tools', 'index', 'grader'))
    for key, item in value.items():
        identifier(item)
        if key == 'revision':
            require(re.fullmatch(r'[0-9a-f]{40}|[0-9a-f]{64}', item), 'revision must be a full Git commit hash')
    return value


def summarize(rows, trials):
    scored = [row for row in rows if row['state'] in ('pass', 'fail')]
    passes = sum(row['state'] == 'pass' for row in scored)
    by_case = defaultdict(list)
    for row in rows:
        by_case[row['case']].append(row['state'])
    complete = [states for states in by_case.values()
                if len(states) == trials and all(s in ('pass', 'fail') for s in states)]
    latencies = sorted(row['latency_ms'] for row in scored if 'latency_ms' in row)
    costs = [row['cost_usd'] for row in rows if 'cost_usd' in row]
    sample = [row['metrics'] for row in scored]
    metric_names = {metric for item in sample for metric in item}
    metrics = {}
    for name in sorted(metric_names):
        values = [item[name] for item in sample if name in item]
        metrics[name] = {'samples': len(values), 'mean': sum(v / len(values) for v in values)}
    # Wilson interval is descriptive for independent Bernoulli trials. Repeats of one case may be correlated.
    interval = None
    if scored:
        n, rate, z = len(scored), passes / len(scored), 1.96
        scale = 1 + z**2 / n
        center = (rate + z**2 / (2 * n)) / scale
        radius = z * math.sqrt(rate * (1 - rate) / n + z**2 / (4 * n**2)) / scale
        interval = [max(0, center - radius), min(1, center + radius)]
    return {
        'passed': passes, 'scored': len(scored), 'expected': len(rows),
        'pass_rate': passes / len(scored) if scored else None, 'wilson_95': interval, 'metrics': metrics,
        'complete_cases': len(complete),
        'pass_at_k': sum('pass' in states for states in complete) / len(complete) if complete else None,
        'pass_all_k': sum(all(s == 'pass' for s in states) for states in complete) / len(complete) if complete else None,
        'latency_samples': len(latencies),
        'p95_latency_ms': latencies[math.ceil(.95 * len(latencies)) - 1] if latencies else None,
        'cost_samples': len(costs),
        'cost_per_pass_usd': sum(costs) / passes if passes and len(costs) == len(rows) else None,
    }


def score(policy, evidence, revision=None):
    """Grade every expected case/trial. Infrastructure and missing rows never count as a pass."""
    valid_policy(policy)
    fields(evidence, ('schema', 'suite', 'dataset', 'manifest', 'observations'))
    require(type(evidence['schema']) is int and evidence['schema'] == 1, 'unsupported observations schema')
    for key in ('suite', 'dataset'):
        require(evidence[key] == policy[key], f'observations {key} does not match policy')
    run = manifest(evidence['manifest'])
    require(revision is None or run['revision'] == revision, 'observations revision does not match checkout')
    require(isinstance(evidence['observations'], list), 'observations must be an array')
    by_trial = {}
    for obs in evidence['observations']:
        fields(obs, ('case', 'trial', 'state'), ('metrics', 'latency_ms', 'cost_usd'))
        case_id = identifier(obs['case'])
        trial = obs['trial']
        require(case_id in policy['cases'] and type(trial) is int and 1 <= trial <= policy['trials'],
                'unknown case or trial outside policy')
        key = (case_id, trial)
        require(key not in by_trial, 'duplicate observation')
        require(obs['state'] in ('completed', 'infrastructure', 'needs_review'), 'invalid observation state')
        metrics = obs.get('metrics', {})
        require(isinstance(metrics, dict) and metrics.keys() <= policy['cases'][case_id]['metrics'].keys(),
                'unexpected observation metrics')
        for value in metrics.values():
            number(value)
        for field in ('latency_ms', 'cost_usd'):
            if field in obs:
                require(number(obs[field]) >= 0, field + ' cannot be negative')
        by_trial[key] = obs

    rows, slices, issues = [], defaultdict(list), []
    for case_id, case in sorted(policy['cases'].items()):
        for trial in range(1, policy['trials'] + 1):
            obs = by_trial.get((case_id, trial), {})
            state = obs.get('state', 'missing')
            row = {'case': case_id, 'trial': trial, 'slice': case['slice'], 'state': state}
            for field in ('latency_ms', 'cost_usd'):
                if field in obs:
                    row[field] = obs[field]
            if state == 'completed':
                metrics = obs.get('metrics', {})
                require(metrics.keys() == case['metrics'].keys(), f'{case_id}/{trial}: required metric missing')
                failed = [metric for metric, limits in case['metrics'].items()
                          if not limits.get('min', -math.inf) <= metrics[metric] <= limits.get('max', math.inf)]
                row.update(state='fail' if failed else 'pass', failed_metrics=failed, metrics=metrics)
                if failed and case.get('critical'):
                    issues.append(f'{case_id}/{trial}: critical metric failed')
            rows.append(row)
            slices[case['slice']].append(row)
    totals = summarize(rows, policy['trials'])
    cohorts = {name: summarize(items, policy['trials']) for name, items in sorted(slices.items())}
    if totals['pass_rate'] is not None and totals['pass_rate'] < policy['minimum_pass_rate']:
        issues.append('overall pass rate below threshold')
    for name, summary in cohorts.items():
        if summary['pass_rate'] is not None and summary['pass_rate'] < policy.get('minimum_slice_pass_rate', 0):
            issues.append(f'{name}: slice pass rate below threshold')
    blocking = bool(issues)
    if totals['scored'] != totals['expected']:
        issues.append(f"{totals['expected'] - totals['scored']} missing, blocked or unreviewed trials")
    return {
        'schema': 1, 'suite': policy['suite'], 'dataset': policy['dataset'], 'policy_sha256': fingerprint(policy),
        'trials': policy['trials'], 'manifest': run, 'status': 'fail' if blocking else 'needs_review' if issues else 'pass',
        'issues': issues, 'totals': totals, 'slices': cohorts, 'results': rows,
    }


def compare(policy, baseline, candidate, maximum_drop=0, isolate_variant=False):
    """Rescore raw observations on one policy and compare the same set of case/trial pairs."""
    probability(maximum_drop)
    old, new = score(policy, baseline), score(policy, candidate)
    require(all(old['manifest'][k] == new['manifest'][k] for k in ('runner', 'environment')),
            'baseline and candidate must use the same runner and environment')
    require(old['manifest'].get('grader') == new['manifest'].get('grader'),
            'baseline and candidate must use the same grader')
    if isolate_variant:
        require(old['manifest']['variant'] != new['manifest']['variant'], 'choose two different variants')
        require(old['manifest']['revision'] == new['manifest']['revision'], 'variant comparison requires the same revision')
        require(all(old['manifest'].get(k) == new['manifest'].get(k) for k in ('model', 'prompt', 'tools', 'index')),
                'variant comparison requires the same model, prompt, tools and index versions')
    paired = [(left, right) for left, right in zip(old['results'], new['results'])
              if left['state'] in ('pass', 'fail') and right['state'] in ('pass', 'fail')]
    regressions = [{'case': a['case'], 'trial': a['trial']} for a, b in paired
                   if a['state'] == 'pass' and b['state'] == 'fail']
    improvements = [{'case': a['case'], 'trial': a['trial']} for a, b in paired
                    if a['state'] == 'fail' and b['state'] == 'pass']
    complete = len(paired) == len(old['results'])
    delta = (len(improvements) - len(regressions)) / len(paired) if complete else None
    delta_by_slice = {}
    if complete:
        for name, previous in old['slices'].items():
            delta_by_slice[name] = (new['slices'][name]['passed'] - previous['passed']) / previous['expected']
    return {
        'status': 'fail' if new['status'] == 'fail' or (complete and (delta < -maximum_drop or
                   any(value < -maximum_drop for value in delta_by_slice.values())))
        else 'pass' if complete else 'needs_review',
        'paired': len(paired), 'expected_pairs': len(old['results']), 'pass_rate_delta': delta,
        'slice_pass_rate_delta': delta_by_slice, 'regressions': regressions, 'improvements': improvements,
        'baseline': old, 'candidate': new,
    }


def calibrate(data, min_precision, min_recall, min_samples):
    """Estimate agreement with adjudicated labels. Unlabeled and abstaining cases stay visible."""
    fields(data, ('grader', 'rubric', 'items'))
    identifier(data['grader'])
    identifier(data['rubric'])
    probability(min_precision)
    probability(min_recall)
    require(type(min_samples) is int and min_samples > 0, 'min_samples must be positive')
    require(isinstance(data['items'], list) and data['items'], 'calibration needs labeled examples')
    counts = {key: 0 for key in ('tp', 'tn', 'fp', 'fn', 'unresolved')}
    cases, disagreements = set(), []
    for item in data['items']:
        fields(item, ('case', 'human', 'judge'), ('judge_swapped',))
        case = identifier(item['case'])
        require(case not in cases, 'duplicate calibration case')
        cases.add(case)
        human, judge = item['human'], item['judge']
        require(all(v is None or type(v) is bool for v in (human, judge, item.get('judge_swapped'))),
                'calibration labels must be boolean or null')
        if human is None or judge is None or ('judge_swapped' in item and judge != item['judge_swapped']):
            counts['unresolved'] += 1
            disagreements.append(case)
        else:
            counts[('t' if human == judge else 'f') + ('p' if judge else 'n')] += 1
            if human != judge:
                disagreements.append(case)
    tp, tn, fp, fn = (counts[k] for k in ('tp', 'tn', 'fp', 'fn'))
    precision = tp / (tp + fp) if tp + fp else None
    recall = tp / (tp + fn) if tp + fn else None
    n = tp + tn + fp + fn
    agreement = (tp + tn) / n if n else None
    expected = (((tp + fp) * (tp + fn) + (tn + fn) * (tn + fp)) / n**2) if n else None
    ready = n >= min_samples and not counts['unresolved'] and tp + fn > 0 and tn + fp > 0 and precision is not None
    return {'grader': data['grader'], 'rubric': data['rubric'], 'counts': counts, 'disagreements': disagreements,
            'precision': precision, 'recall': recall, 'agreement': agreement,
            'kappa': (agreement - expected) / (1 - expected) if expected is not None and expected < 1 else None,
            'status': ('pass' if precision >= min_precision and recall >= min_recall else 'fail')
            if ready else 'needs_review'}


def incident(data):
    """Copy only taxonomy fields into a regression candidate. Drop transcripts and arbitrary incident fields."""
    require(isinstance(data, dict), 'incident must be an object')
    category = data.get('category')
    severity = data.get('severity')
    require(category in ('retrieval', 'grounding', 'tool_use', 'authorization', 'recovery', 'quality', 'latency',
                         'cost', 'routing', 'review', 'evidence'), 'unknown incident category')
    require(severity in ('critical', 'high', 'medium', 'low'), 'unknown incident severity')
    ticket = data.get('ticket')
    if ticket is not None:
        require(isinstance(ticket, str) and re.fullmatch(r'[A-Z]{2,12}-[0-9]{1,12}', ticket), 'expected an opaque ticket ID')
    return {'schema': 1, 'status': 'needs_review', 'category': category, 'severity': severity,
            **({'ticket': ticket} if ticket else {}),
            'next': 'Reproduce with synthetic inputs, define expected outcome and measurable checks, '
                    'obtain review and then version the case into the regression suite.'}
