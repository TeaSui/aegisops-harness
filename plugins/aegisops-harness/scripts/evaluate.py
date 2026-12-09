#!/usr/bin/env python3
"""Score, compare and calibrate evaluation data, or prepare an incident regression candidate."""
import argparse
import json
import sys
from pathlib import Path

from aidlc_lib.app_metrics import MEASURES
from aidlc_lib.collect import collect
from aidlc_lib.evaluation import EvalError, calibrate, compare, incident, load, score


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest='command', required=True)
    for action, inputs in (('score', ('policy', 'evidence')), ('compare', ('policy', 'baseline', 'candidate')),
                           ('calibrate', ('labels',)), ('incident', ('metadata',))):
        command = sub.add_parser(action)
        for path in inputs:
            command.add_argument(path)
        command.add_argument('--output', type=Path)
        if action == 'compare':
            command.add_argument('--maximum-drop', type=float, default=0)
            command.add_argument('--isolate-variant', action='store_true')
        if action == 'calibrate':
            command.add_argument('--min-precision', type=float, required=True)
            command.add_argument('--min-recall', type=float, required=True)
            command.add_argument('--min-samples', type=int, required=True)
    measure = sub.add_parser('measure')
    measure.add_argument('kind', choices=sorted(MEASURES))
    measure.add_argument('labels')
    measure.add_argument('--output', type=Path)
    runner = sub.add_parser('collect')
    runner.add_argument('policy')
    runner.add_argument('inputs')
    runner.add_argument('manifest')
    runner.add_argument('--timeout', type=float, default=90)
    runner.add_argument('--output', type=Path)
    runner.add_argument('--adapter', required=True, help='trusted executable or interpreter')
    runner.add_argument('--adapter-arg', action='append', default=[], help='one argv element; paths should be absolute')
    args = parser.parse_args()
    try:
        if args.command == 'score':
            report = score(load(args.policy), load(args.evidence))
        elif args.command == 'compare':
            report = compare(load(args.policy), load(args.baseline), load(args.candidate), args.maximum_drop,
                             args.isolate_variant)
        elif args.command == 'calibrate':
            report = calibrate(load(args.labels), args.min_precision, args.min_recall, args.min_samples)
        elif args.command == 'incident':
            report = incident(load(args.metadata))
        elif args.command == 'measure':
            report = {'status': 'measured', 'metrics': MEASURES[args.kind](load(args.labels))}
        else:
            policy = load(args.policy)
            observations = collect(policy, load(args.inputs), load(args.manifest),
                                   [args.adapter, *args.adapter_arg], args.timeout)
            report = score(policy, observations)
        payload = json.dumps(observations if args.command == 'collect' else report, indent=2, allow_nan=False) + '\n'
        if args.output:
            with args.output.open('x', encoding='utf-8') as output:
                output.write(payload)
            print(f"{report['status']}: {args.output}")
        else:
            print(payload, end='')
    except (OSError, ValueError) as error:
        print(f"evaluate: {error}", file=sys.stderr)
        return 2
    if args.command in ('incident', 'measure'):
        return 0
    return {'pass': 0, 'fail': 1, 'needs_review': 3}[report['status']]


if __name__ == '__main__':
    sys.exit(main())
