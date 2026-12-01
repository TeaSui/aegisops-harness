#!/usr/bin/env python3
"""Make the contract of a spec match the code that runs: fetch the OpenAPI document of the local service, generate the
Postman collection from it, and call every operation once.

Usage: python3 scripts/api-sync.py <spec folder|slug> | --out DIR   [--repo DIR] [--name NAME] [--read-only] [--no-smoke]
                                   [--startup-timeout SECONDS]
--out DIR is for a change with no spec (`fix`): the two files go to DIR, the README and the contract gate are not touched.
Exit 0 all good, 1 findings, 2 usage or input error.

`.aidlc.json` (read from the default branch, like the verify command) has an "api" block:
  {"api": {"start": "./gradlew bootRun",                        optional: starts the service; stopped afterwards
           "ready": "http://localhost:8080/actuator/health",    optional: any answer below 500 means it is up
           "openapi": "http://localhost:8080/v3/api-docs",      the document springdoc / swagger-core serves
           "base": "http://localhost:8080"}}                    optional: default is the origin of "openapi"
Every URL must be on localhost, 127.0.0.1 or ::1: nothing here ever calls another host.

Writes contracts/<name>.openapi.json and contracts/<name>.postman_collection.json in the spec folder and sets README
`contract: external` with a `contract_origin:` that names the running service. Smoke call per operation: path and
required query parameters get an example value, a JSON body gets the schema's example skeleton. A status the document
does not list, or any 5xx, fails. --read-only calls GET only. Stdlib only.
"""
import argparse
import importlib.util
import json
import os
import pathlib
import signal
import subprocess
import sys
import time
import urllib.error
import urllib.request

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from aidlc_lib.api import Repo, Spec, load_config, set_frontmatter  # noqa: E402


def _load(name, filename):
    spec = importlib.util.spec_from_file_location(name, HERE / filename)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


cc = _load('check_contract', 'check-contract.py')
gp = _load('gen_postman', 'gen-postman.py')
EXAMPLES = {'integer': 1, 'number': 1, 'boolean': True}


def get(url, timeout=10):
    """(status, body bytes) of a GET; a connection problem is (None, b'')."""
    try:
        with urllib.request.urlopen(url, timeout=timeout) as response:
            return response.status, response.read()
    except urllib.error.HTTPError as err:
        return err.code, err.read()
    except (OSError, ValueError):
        return None, b''


def answers(url):
    status, _ = get(url, timeout=3)
    return status is not None and status < 500


def wait_ready(url, timeout, process):
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        if answers(url):
            return True
        if process is not None and process.poll() is not None:
            return False
        time.sleep(0.5)
    return False


def stop(process):
    if process is None or process.poll() is not None:
        return
    try:
        os.killpg(process.pid, signal.SIGTERM)
        process.wait(timeout=15)
    except (OSError, subprocess.TimeoutExpired):
        try:
            os.killpg(process.pid, signal.SIGKILL)
        except OSError:
            pass


def param_value(doc, param):
    schema = cc.resolve(doc, param.get('schema') or {}) or {}
    if 'example' in param:
        return param['example']
    if 'example' in schema:
        return schema['example']
    if schema.get('enum'):
        return schema['enum'][0]
    if schema.get('format') == 'uuid':
        return '00000000-0000-0000-0000-000000000000'
    return EXAMPLES.get(schema.get('type'), 'string')


def build_request(doc, base, method, route, op):
    params = [cc.resolve(doc, p) or {} for p in op.get('parameters') or []]
    path = route
    query = []
    for param in params:
        if param.get('in') == 'path':
            path = path.replace('{%s}' % param.get('name'), urllib.request.quote(str(param_value(doc, param)), safe=''))
        elif param.get('in') == 'query' and param.get('required'):
            query.append('%s=%s' % (param.get('name'), urllib.request.quote(str(param_value(doc, param)), safe='')))
    url = base.rstrip('/') + path + ('?' + '&'.join(query) if query else '')
    body = ((op.get('requestBody') or {}).get('content') or {}).get('application/json')
    data = json.dumps(gp.skeleton(doc, (body or {}).get('schema') or {})).encode() if body else None
    headers = {'Accept': 'application/json'}
    if data is not None:
        headers['Content-Type'] = 'application/json'
    return urllib.request.Request(url, data=data, method=method.upper(), headers=headers)


def documented(op, status):
    codes = {str(c).upper() for c in (op.get('responses') or {})}
    return str(status) in codes or f'{str(status)[0]}XX' in codes or 'DEFAULT' in codes


def call(request):
    try:
        with urllib.request.urlopen(request, timeout=30) as response:
            return response.status
    except urllib.error.HTTPError as err:
        return err.code
    except (OSError, ValueError):
        return None


def smoke(doc, base, read_only):
    """(findings, lines): one call per operation."""
    findings, lines = [], []
    for (method, route), op in sorted(cc.operations(doc).items(), key=lambda kv: (kv[0][1], kv[0][0])):
        name = op.get('operationId') or f'{method.upper()} {route}'
        if read_only and method != 'get':
            lines.append(f'SKIPPED {name}: {method.upper()} {route} (--read-only)')
            continue
        status = call(build_request(doc, base, method, route, op))
        label = f'{name}: {method.upper()} {route} -> {status}'
        if status is None:
            findings.append(f'FAIL {label} (no answer)')
        elif status >= 500:
            findings.append(f'FAIL {label} (server error)')
        elif not documented(op, status):
            findings.append(f'FAIL {label} (status not documented in the OpenAPI document)')
        else:
            lines.append(f'OK {label}')
    return findings, lines


def run(args):
    repo = Repo(pathlib.Path(args.repo).resolve())
    spec = None
    if args.out:
        config = load_config(repo, [repo.root])
        out_dir = pathlib.Path(args.out)
        out_dir = out_dir if out_dir.is_absolute() else repo.root / out_dir
    elif args.spec:
        path = pathlib.Path(args.spec)
        if not path.is_dir():
            path = repo.root / args.spec
        if not path.is_dir():
            matches = [d for d in repo.spec_dirs() if d.name == args.spec]
            path = matches[0] if len(matches) == 1 else None
        if path is None:
            print(f'api-sync: no spec folder {args.spec}', file=sys.stderr)
            return 2
        spec = Spec(path.resolve(), repo)
        config = spec.config
        out_dir = spec.dir / 'contracts'
    else:
        print('api-sync: pass a spec folder or --out DIR', file=sys.stderr)
        return 2
    refused = [f for f in (config or {}).get('findings', []) if f[0] == 'FAIL']
    if not config or refused:
        print('api-sync: ' + ('; '.join(f[1] for f in refused) or 'no .aidlc.json: run `aidlc config init`'), file=sys.stderr)
        return 2
    api = config.get('api')
    if not api:
        print('api-sync: .aidlc.json has no "api" block; add {"api": {"start": "<command>", "ready": "<url>", '
              '"openapi": "http://localhost:<port>/v3/api-docs"}}', file=sys.stderr)
        return 2

    out = []
    process = None
    try:
        if not (api.get('ready') and answers(api['ready'])) and not answers(api['openapi']):
            if not api.get('start'):
                print('FAIL the service does not answer at %s and .aidlc.json has no "api.start" to run it'
                      % (api.get('ready') or api['openapi']))
                return 1
            process = subprocess.Popen(api['start'], shell=True, cwd=config['dir'], start_new_session=True,
                                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            if not wait_ready(api.get('ready') or api['openapi'], args.startup_timeout, process):
                print('FAIL the service did not answer at %s within %ss after `%s`'
                      % (api.get('ready') or api['openapi'], args.startup_timeout, api['start']))
                return 1
        status, body = get(api['openapi'], timeout=60)
        try:
            doc = json.loads(body) if status == 200 else None
        except ValueError:
            doc = None
        if not isinstance(doc, dict) or not str(doc.get('openapi', '')).startswith('3') or not doc.get('paths'):
            print(f'FAIL {api["openapi"]} did not return an OpenAPI 3 document with paths (status {status})')
            return 1

        name = args.name or (spec.service.name if spec else repo.root.name) or 'api'
        contracts = out_dir
        contracts.mkdir(parents=True, exist_ok=True)
        target = contracts / f'{name}.openapi.json'
        target.write_text(json.dumps(doc, indent=2, sort_keys=True) + '\n')
        collection = target.with_name(f'{name}.postman_collection.json')
        collection.write_text(json.dumps(gp.build(target), indent=2, sort_keys=True) + '\n')
        if spec:
            set_frontmatter(spec.dir / 'README.md', {'contract': 'external', 'contract_origin':
                                                      f'generated from the running service ({api["openapi"]})'})
        out.append(f'OK wrote {repo.rel(target)} and {repo.rel(collection)} ({len(cc.operations(doc))} operations)')

        failed = []
        if not args.no_smoke:
            failed, lines = smoke(doc, api['base'], args.read_only)
            out += lines + failed
        # The code is the truth here: a finding of the contract gate (an error envelope the service does not use) is
        # shown, not fatal; `aidlc advance` runs the gate again.
        if spec:
            out += [f'WARN contract gate: {m}' for lvl, m in cc.run(spec.dir, repo_arg=str(repo.root)) if lvl == 'FAIL']
        print('\n'.join(out))
        return 1 if failed else 0
    finally:
        stop(process)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    parser.add_argument('spec', nargs='?')
    parser.add_argument('--out')
    parser.add_argument('--repo', default='.')
    parser.add_argument('--name')
    parser.add_argument('--read-only', action='store_true')
    parser.add_argument('--no-smoke', action='store_true')
    parser.add_argument('--startup-timeout', type=float, default=300)
    try:
        args = parser.parse_args(argv)
    except SystemExit as exit_:
        return exit_.code if isinstance(exit_.code, int) else 2
    return run(args)


if __name__ == '__main__':
    sys.exit(main())
