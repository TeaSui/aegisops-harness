"""Bridge an independently graded application or coding workload into an eval run."""
import json
import subprocess
from pathlib import Path
from tempfile import TemporaryDirectory

from aidlc_lib.evaluation import fields, identifier, manifest, number, require, valid_policy


def collect(policy, inputs, run, argv, timeout):
    """Run an explicitly selected trusted executable for each case and trial.

    The executable receives task inputs but no policy or grade thresholds. Its adapter should run the
    workload and independently inspect outcomes. Each invocation gets a disposable working directory;
    execution isolation for project code or writable agents is the adapter's responsibility.
    """
    valid_policy(policy)
    manifest(run)
    require(isinstance(inputs, dict) and inputs.keys() == policy['cases'].keys(),
            'inputs must have one entry per policy case')
    require(argv and argv[0], 'specify a trusted collector command')
    require(number(timeout) > 0, 'timeout must be positive')
    argv = [str(Path(argv[0]).resolve()), *argv[1:]] if '/' in argv[0] else argv
    observations = []
    for case_id in sorted(inputs):
        for trial in range(1, policy['trials'] + 1):
            request = {'case': case_id, 'trial': trial, 'revision': run['revision'],
                       'variant': run['variant'], 'input': inputs[case_id]}
            with TemporaryDirectory(prefix='aidlc-evaluation-trial-') as directory:
                try:
                    proc = subprocess.run(argv, input=json.dumps(request, allow_nan=False), cwd=directory,
                                          capture_output=True, encoding='utf-8', timeout=timeout)
                except subprocess.TimeoutExpired:
                    proc = None
            result = {'state': 'infrastructure'}
            if proc is not None and proc.returncode == 0:
                require(len(proc.stdout) <= 65536, 'collector output exceeds 64 KiB')
                result = json.loads(proc.stdout)
                fields(result, ('state',), ('metrics', 'latency_ms', 'cost_usd'))
            observations.append({'case': identifier(case_id), 'trial': trial, **result})
    return {'schema': 1, 'suite': policy['suite'], 'dataset': policy['dataset'],
            'manifest': run, 'observations': observations}
