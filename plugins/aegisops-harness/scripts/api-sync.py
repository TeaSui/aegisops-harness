#!/usr/bin/env python3
"""Make the contract of a spec match the code that runs: fetch the OpenAPI document of the local service, generate the
Postman collection from it, and call every operation once.

Usage: python3 scripts/api-sync.py <spec folder|slug> | --out DIR   [--repo DIR] [--name NAME] [--read-only] [--no-smoke]
                                   [--startup-timeout SECONDS]
--out DIR is for a change with no spec (`fix`): the two files go to DIR, the README and the contract gate are not touched.
Exit 0 all good, 1 findings, 2 usage or input error. POSIX only (it stops the service's process group).

`.aidlc.json` (read from the default branch, like the verify command) has an "api" block:
  {"api": {"start": "./gradlew bootRun",       optional: starts the service (stopped afterwards); ${PORT} in it, and the
                                                environment variables PORT and SERVER_PORT, carry the port it must use
           "ready": "/actuator/health",        optional: any answer below 500 means it is up
           "openapi": "/v3/api-docs",          what springdoc / swagger-core serves
           "port": 8081,                       optional; else `server.port` of src/main/resources/application.*, else free
           "token_env": "KYC_LOCAL_TOKEN"}}    optional: NAME of the environment variable with a bearer token; sent to the
                                               service, never written to a file or printed
"ready" and "openapi" are a path (the host is the one the service runs on) or a URL on localhost, 127.0.0.1 or ::1:
nothing here ever calls another host. A service that already answers is used as it is.

Writes contracts/<name>.openapi.json and contracts/<name>.postman_collection.json in the spec folder (baseUrl = the host
the service ran on, path variables = the examples) and sets README `contract: external` with a `contract_origin:`. Then it
RUNS THE COLLECTION FILE: each operation's 2xx request exactly as Postman would send it. Fails: no answer, any 5xx, a status
the document does not list, a 2xx without the required properties. A documented error the example data produces (a 404 for
the example id) is a WARN: put a real id in the collection variable. --read-only sends GET only. Stdlib only.
"""
import argparse
import importlib.util
import json
import os
import pathlib
import re
import signal
import socket
import subprocess
import sys
import time
import urllib.error
import urllib.parse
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


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    """A redirect is an answer, not an instruction: it could lead off this machine, with the bearer token."""

    def redirect_request(self, *args, **kwargs):
        return None


# No proxy (the loopback traffic and the token must not go through one) and no redirect.
OPENER = urllib.request.build_opener(urllib.request.ProxyHandler({}), _NoRedirect)


def get(url, timeout=10, token=None):
    """(status, body bytes) of a GET; a connection problem is (None, b'')."""
    request = urllib.request.Request(url, headers={'Authorization': f'Bearer {token}'} if token else {})
    try:
        with OPENER.open(request, timeout=timeout) as response:
            return response.status, response.read()
    except urllib.error.HTTPError as err:
        return err.code, err.read()
    except (OSError, ValueError):
        return None, b''


def answers(url):
    status, _ = get(url, timeout=3)
    return status is not None and status < 500


def wait_ready(url, timeout, process):
    """True once `url` answers. A start command that exits with 0 (it daemonised the service) is waited on as well."""
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        if answers(url):
            return True
        if process is not None and process.poll() not in (None, 0):
            return False
        time.sleep(0.5)
    return False


def stop(process):
    """Stop the whole process group the start command made, also what it left running after its shell exited."""
    if process is None:
        return
    for sig, grace in ((signal.SIGTERM, 10), (signal.SIGKILL, 5)):
        try:
            os.killpg(process.pid, sig)
        except OSError:
            break
        deadline = time.monotonic() + grace
        while time.monotonic() < deadline:
            process.poll()  # reaps the shell, so a zombie leader does not keep the group "alive"
            try:
                os.killpg(process.pid, 0)
            except OSError:
                return
            time.sleep(0.2)
    process.poll()


def detect_port(folder):
    """`server.port` of the Spring configuration under `folder` (application.properties|yml|yaml), or None."""
    resources = pathlib.Path(folder) / 'src' / 'main' / 'resources'
    for name in ('application.properties', 'application.yml', 'application.yaml'):
        try:
            text = (resources / name).read_text()
        except OSError:
            continue
        if name.endswith('.properties'):
            found = re.search(r'^\s*server\.port\s*[=:]\s*(?:\$\{[^:}]*:)?(\d+)', text, re.M)
            if found:
                return int(found.group(1))
            continue
        lines = text.splitlines()
        for i, line in enumerate(lines):
            if line.rstrip() == 'server:':
                indent = None
                for inner in lines[i + 1:]:
                    if not inner.strip() or inner.lstrip().startswith('#'):
                        continue
                    here = len(inner) - len(inner.lstrip())
                    if here == 0:
                        break
                    indent = here if indent is None else indent
                    found = re.match(r'\s*port:\s*(?:\$\{[^:}]*:)?(\d+)', inner) if here == indent else None
                    if found:
                        return int(found.group(1))
    return None


def free_port():
    with socket.socket() as sock:
        sock.bind(('127.0.0.1', 0))
        return sock.getsockname()[1]


def variables(collection, base):
    values = {v['key']: v.get('value', '') for v in collection.get('variable') or []}
    values['baseUrl'] = base
    return values


def fill(text, values, quote=False):
    """Replace {{name}}; with quote=True a value (not baseUrl) is percent-encoded, as it sits inside a URL path."""
    def value(match):
        found = values.get(match.group(1), match.group(0))
        return urllib.parse.quote(str(found), safe='') if quote and match.group(1) != 'baseUrl' and found != match.group(0) \
            else str(found)
    return re.sub(r'\{\{(\w+)\}\}', value, text)


def run_collection(collection, doc, base, read_only, token=None):
    """(failures, lines): the 2xx request of every operation in the Postman collection, as Postman sends it."""
    values = variables(collection, base)
    if token:
        values['authToken'] = token
    operations = cc.operations(doc)
    failures, lines, seen = [], [], set()
    for item in collection.get('item') or []:
        script = ' '.join(((item.get('event') or [{}])[0].get('script') or {}).get('exec') or [])
        expected = re.search(r'have\.status\((\d+)\)', script)
        request = item.get('request') or {}
        name = item.get('name', '?')
        if not expected or not expected.group(1).startswith('2'):
            continue
        method = request.get('method', 'GET')
        url = fill((request.get('url') or {}).get('raw', ''), values, quote=True)
        if (method, url) in seen:
            continue
        seen.add((method, url))
        label = f'{name}: {method} {url}'
        if read_only and method != 'GET':
            lines.append(f'SKIPPED {label} (--read-only)')
            continue
        if re.search(r'\{\{\w+\}\}', url):
            failures.append(f'FAIL {label}: a variable of the collection has no value')
            continue
        body = request.get('body', {}).get('raw') if request.get('body') else None
        headers = {h['key']: fill(h['value'], values) for h in request.get('header') or []
                   if h.get('key') and not (h['key'] == 'Authorization' and not values.get('authToken'))}
        status, payload = send(url, method, fill(body, values).encode() if body else None, headers)
        required = re.findall(r'have\.property\("([^"]+)"\)', script)
        route = (request.get('url') or {}).get('path') or []
        op = next((o for (m, r), o in operations.items() if m == method.lower() and
                   [('{{%s}}' % seg[1:-1]) if seg.startswith('{') else seg for seg in r.split('/') if seg] == route), {})
        if status is None:
            failures.append(f'FAIL {label} -> no answer')
        elif not op:
            lines.append(f'WARN {label} -> {status}: this operation was not found in the OpenAPI document, so the status '
                         'could not be checked against it')
        elif status >= 500:
            failures.append(f'FAIL {label} -> {status} (server error)')
        elif not documented(op, status):
            failures.append(f'FAIL {label} -> {status} (status not documented in the OpenAPI document)')
        elif str(status) != expected.group(1):
            lines.append(f'WARN {label} -> {status}, documented, but the example data does not give {expected.group(1)}: '
                         'put a real value in the collection variables')
        else:
            try:
                parsed = json.loads(payload) if required else {}
            except ValueError:
                parsed = None
            missing = [p for p in required if not isinstance(parsed, dict) or p not in parsed]
            if missing:
                failures.append(f'FAIL {label} -> {status} without {", ".join(missing)}')
            else:
                lines.append(f'OK {label} -> {status}')
    return failures, lines


def send(url, method, data, headers):
    request = urllib.request.Request(url, data=data, method=method, headers=headers)
    try:
        with OPENER.open(request, timeout=30) as response:
            return response.status, response.read()
    except urllib.error.HTTPError as err:
        return err.code, err.read()
    except (OSError, ValueError):
        return None, b''


def documented(op, status):
    codes = {str(c).upper() for c in (op.get('responses') or {})}
    return str(status) in codes or f'{str(status)[0]}XX' in codes or 'DEFAULT' in codes


def run(args):
    repo = Repo(pathlib.Path(args.repo).resolve())
    spec = None
    if args.name is not None and not re.fullmatch(r'[\w][\w.-]*', args.name or '') or '..' in (args.name or ''):
        print('api-sync: --name is a file name (letters, digits, "_", "-", "."), not a path', file=sys.stderr)
        return 2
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
              '"openapi": "/v3/api-docs"}}', file=sys.stderr)
        return 2

    if api['openapi'].startswith('/'):  # the host is the one the service runs on
        port = api['port'] or detect_port(config['dir']) or free_port()
        base = f'http://127.0.0.1:{port}'
    else:
        base = api['base']
        port = urllib.parse.urlsplit(base).port
    ready = (base + api['ready']) if (api['ready'] or '').startswith('/') else api['ready']
    openapi = (base + api['openapi']) if api['openapi'].startswith('/') else api['openapi']
    probe = ready or openapi

    token = None
    if api['token_env']:
        token = os.environ.get(api['token_env'])
        if not token:
            print(f'FAIL the environment variable {api["token_env"]} ("api.token_env" in .aidlc.json) is not set: export '
                  'a bearer token for the local service, then run again')
            return 1

    out = [f'WARN {m}' for lvl, m in config.get('findings', []) if lvl == 'WARN']
    process = None
    try:
        if answers(probe):
            out.append(f'OK reusing the service already answering at {probe}')
        else:
            if config.get('source') == 'onboarding' and not args.trust_onboarding:
                print('FAIL "api.start" would run a command from an .aidlc.json that exists only on this branch '
                      '(onboarding): a person reads it and merges it first, or passes --trust-onboarding')
                return 1
            if not api['start']:
                print(f'FAIL the service does not answer at {probe} and .aidlc.json has no "api.start" to run it')
                return 1
            env = dict(os.environ, PORT=str(port or ''), SERVER_PORT=str(port or ''))
            process = subprocess.Popen(api['start'].replace('${PORT}', str(port or '')), shell=True, cwd=config['dir'],
                                       start_new_session=True, env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            if not wait_ready(probe, args.startup_timeout, process):
                print(f'FAIL the service did not answer at {probe} within {args.startup_timeout:g}s after `{api["start"]}`')
                return 1
        status, body = get(openapi, timeout=60, token=token)
        try:
            doc = json.loads(body) if status == 200 else None
        except ValueError:
            doc = None
        if not isinstance(doc, dict) or not str(doc.get('openapi', '')).startswith('3') or not doc.get('paths'):
            print(f'FAIL {openapi} did not return an OpenAPI 3 document with paths (status {status})')
            return 1
        doc.pop('servers', None)  # the host of this run is not part of the contract; the collection's baseUrl holds it

        name = args.name or (spec.service.name if spec else repo.root.name) or 'api'
        out_dir.mkdir(parents=True, exist_ok=True)
        target = out_dir / f'{name}.openapi.json'
        target.write_text(json.dumps(doc, indent=2, sort_keys=True) + '\n')
        collection_file = target.with_name(f'{name}.postman_collection.json')
        collection = gp.build(target, base)
        collection_file.write_text(json.dumps(collection, indent=2, sort_keys=True) + '\n')
        if spec:
            set_frontmatter(spec.dir / 'README.md', {'contract': 'external', 'contract_origin':
                                                      f'generated from the running service ({api["openapi"]})'})
        out.append(f'OK wrote {repo.rel(target)} and {repo.rel(collection_file)} ({len(cc.operations(doc))} operations, '
                   f'baseUrl {base})')

        failed = []
        if not args.no_smoke:
            # What the user will do after importing: run the file. So the file is read back and run, not the document.
            failed, lines = run_collection(json.loads(collection_file.read_text()), doc, base, args.read_only, token)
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
    parser.add_argument('--trust-onboarding', action='store_true',
                        help='run api.start from an .aidlc.json that exists only on this branch')
    parser.add_argument('--startup-timeout', type=float, default=300)
    try:
        args = parser.parse_args(argv)
    except SystemExit as exit_:
        return exit_.code if isinstance(exit_.code, int) else 2
    return run(args)


if __name__ == '__main__':
    sys.exit(main())
