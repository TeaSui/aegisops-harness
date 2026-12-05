"""Tests for scripts/api-sync.py: the OpenAPI document of the running service becomes the contract, the Postman
collection is generated from it, and every operation is called once against the local service."""
import contextlib
import importlib.util
import io
import json
import os
import pathlib
import socket
import subprocess
import sys
import tempfile
import threading
import time
import unittest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from unittest import mock

ROOT = pathlib.Path(__file__).resolve().parent.parent
PLUGIN = ROOT / 'plugins' / 'aegisops-harness'
ENV = {'GIT_CONFIG_GLOBAL': '/dev/null', 'GIT_CONFIG_NOSYSTEM': '1', 'GIT_AUTHOR_NAME': 't', 'GIT_AUTHOR_EMAIL': 't@t',
       'GIT_COMMITTER_NAME': 't', 'GIT_COMMITTER_EMAIL': 't@t'}


def load(name, rel):
    spec = importlib.util.spec_from_file_location(name, PLUGIN / rel)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


sync = load('api_sync', 'scripts/api-sync.py')
check_contract = load('check_contract', 'scripts/check-contract.py')
gen_postman = load('gen_postman', 'scripts/gen-postman.py')

DOC = {
    'openapi': '3.0.1', 'info': {'title': 'users', 'version': '1'},
    'paths': {
        '/users/{id}': {'get': {'operationId': 'getUser', 'parameters': [
            {'name': 'id', 'in': 'path', 'required': True, 'schema': {'type': 'string'}}],
            'responses': {'200': {'description': 'ok', 'content': {'application/json': {'schema': {
                'type': 'object', 'required': ['id'], 'properties': {'id': {'type': 'string'}}}}}},
                '404': {'description': 'missing', 'content': {'application/json': {'schema': {'type': 'object', 'properties': {
                    'error': {'type': 'object', 'properties': {'code': {'type': 'string'}, 'message': {'type': 'string'}}}}}}}}}}},
        '/users': {'post': {'operationId': 'createUser', 'requestBody': {'content': {'application/json': {'schema': {
            'type': 'object', 'properties': {'name': {'type': 'string', 'example': 'Tea'}}}}}},
            'responses': {'201': {'description': 'created'}, '400': {'description': 'bad', 'content': {'application/json': {'schema': {'type': 'object', 'properties': {
    'error': {'type': 'object', 'properties': {'code': {'type': 'string'}, 'message': {'type': 'string'}}}}}}}}}}},
    },
}


def free_port():
    with socket.socket() as s:
        s.bind(('127.0.0.1', 0))
        return s.getsockname()[1]


class Service:
    """A local service: serves the OpenAPI document and answers each operation with `answers[(method, path)]`."""

    def __init__(self, answers=None, doc=None):
        self.calls = []
        self.auth = []
        self.answers = answers or {}
        outer = self

        class Handler(BaseHTTPRequestHandler):
            def log_message(self, *a):
                pass

            def reply(self, code, body=b'{"id": "x"}'):
                self.send_response(code)
                self.send_header('Content-Type', 'application/json')
                self.end_headers()
                self.wfile.write(body)

            def handle_any(self):
                length = int(self.headers.get('Content-Length') or 0)
                self.rfile.read(length)
                if self.path == '/ready':
                    return self.reply(200)
                if self.path == '/v3/api-docs':
                    return self.reply(200, json.dumps(doc or DOC).encode())
                outer.calls.append((self.command, self.path))
                outer.auth.append(self.headers.get('Authorization'))
                shape = '/users/{id}' if self.path.startswith('/users/') else self.path
                self.reply(outer.answers.get((self.command, shape), 201 if self.command == 'POST' else 200))

            do_GET = do_POST = do_PUT = do_DELETE = handle_any

        self.server = ThreadingHTTPServer(('127.0.0.1', 0), Handler)
        self.port = self.server.server_address[1]
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)
        self.thread.start()

    def stop(self):
        self.server.shutdown()
        self.server.server_close()


class Base(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.repo = pathlib.Path(tmp.name).resolve() / 'repo'
        self.repo.mkdir()
        patcher = mock.patch.dict(os.environ, {**ENV, 'HOME': tmp.name})
        patcher.start()
        self.addCleanup(patcher.stop)
        self.git('init', '-q', '-b', 'main')
        self.spec = self.repo / 'docs' / 'specs' / 'users'
        self.spec.mkdir(parents=True)
        (self.spec / 'README.md').write_text('---\nstatus: building\nkey: USR\ncontract: none\n---\n# users\n')

    def git(self, *args):
        subprocess.run(['git', *args], cwd=self.repo, check=True, capture_output=True)

    def serve(self, **kw):
        service = Service(**kw)
        self.addCleanup(service.stop)
        return service

    def config(self, api):
        (self.repo / '.aidlc.json').write_text(json.dumps({
            'schema': 1, 'verify': {'cmd': 'true', 'junit': 'none — test'}, **({'api': api} if api is not None else {})}))
        self.git('add', '-A')
        self.git('commit', '-qm', 'base')

    def run_sync(self, *argv):
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = sync.main([str(self.spec), '--repo', str(self.repo), *argv])
        return code, out.getvalue() + err.getvalue()

    def api(self, service, **extra):
        base = f'http://127.0.0.1:{service.port}'
        return {'ready': f'{base}/ready', 'openapi': f'{base}/v3/api-docs', 'base': base, **extra}


class SyncTest(Base):
    def test_the_document_of_the_running_service_becomes_contract_and_postman(self):
        service = self.serve()
        self.config(self.api(service))
        code, out = self.run_sync('--name', 'users')
        self.assertEqual(code, 0, out)
        contracts = self.spec / 'contracts'
        doc = json.loads((contracts / 'users.openapi.json').read_text())
        self.assertIn('/users/{id}', doc['paths'])
        self.assertTrue((contracts / 'users.postman_collection.json').is_file())
        self.assertFalse([f for f in check_contract.run(self.spec, repo_arg=str(self.repo)) if f[0] == 'FAIL'])
        self.assertIn('contract: external', (self.spec / 'README.md').read_text())

    def test_every_operation_is_called_once_with_a_value_for_each_parameter(self):
        service = self.serve()
        self.config(self.api(service))
        code, out = self.run_sync()
        self.assertEqual(code, 0, out)
        self.assertEqual(sorted(service.calls), [('GET', '/users/string'), ('POST', '/users')])
        self.assertIn('getUser', out)
        self.assertIn('createUser', out)

    def test_a_status_the_document_does_not_list_fails(self):
        service = self.serve(answers={('GET', '/users/{id}'): 418})
        self.config(self.api(service))
        code, out = self.run_sync()
        self.assertEqual(code, 1)
        self.assertIn('418', out)
        self.assertIn('not documented', out)

    def test_a_collection_run_without_the_required_property_fails(self):
        service = self.serve()
        service.answers = {}
        original = service.server.RequestHandlerClass.reply
        service.server.RequestHandlerClass.reply = lambda self, code, body=b'{}': original(self, code, body)
        self.config(self.api(service))
        code, out = self.run_sync()
        self.assertEqual(code, 1, out)
        self.assertIn('without id', out)

    def test_token_env_is_sent_as_bearer_and_never_written_to_a_file(self):
        service = self.serve()
        self.config(self.api(service, token_env='KYC_LOCAL_TOKEN'))
        with mock.patch.dict(os.environ, {'KYC_LOCAL_TOKEN': 'secret-abc'}):
            code, out = self.run_sync('--name', 'users')
        self.assertEqual(code, 0, out)
        self.assertEqual(set(service.auth), {'Bearer secret-abc'})
        for path in (self.spec / 'contracts').iterdir():
            self.assertNotIn('secret-abc', path.read_text(), path.name)
        self.assertNotIn('secret-abc', out)

    def test_without_token_env_no_authorization_is_sent(self):
        service = self.serve()
        self.config(self.api(service))
        self.assertEqual(self.run_sync()[0], 0)
        self.assertEqual(set(service.auth), {None})

    def test_token_env_that_is_not_set_fails_and_names_the_variable(self):
        service = self.serve()
        self.config(self.api(service, token_env='KYC_LOCAL_TOKEN'))
        with mock.patch.dict(os.environ):
            os.environ.pop('KYC_LOCAL_TOKEN', None)
            code, out = self.run_sync()
        self.assertEqual(code, 1)
        self.assertIn('KYC_LOCAL_TOKEN', out)
        self.assertEqual(service.calls, [])

    def test_a_redirect_is_not_followed_and_fails(self):
        elsewhere = self.serve()
        service = self.serve(answers={('GET', '/users/{id}'): 302})
        original = service.server.RequestHandlerClass.reply

        def redirect(handler, code, body=b'{}'):
            if code == 302:
                handler.send_response(302)
                handler.send_header('Location', f'http://127.0.0.1:{elsewhere.port}/leak')
                handler.end_headers()
            else:
                original(handler, code, body)
        service.server.RequestHandlerClass.reply = redirect
        self.config(self.api(service, token_env='KYC_LOCAL_TOKEN'))
        with mock.patch.dict(os.environ, {'KYC_LOCAL_TOKEN': 'secret-abc'}):
            code, out = self.run_sync()
        self.assertEqual(code, 1)
        self.assertEqual(elsewhere.calls, [])
        self.assertNotIn('secret-abc', out)

    def test_a_start_command_that_backgrounds_the_service_still_stops_it(self):
        port = free_port()
        (self.repo / 'serve.py').write_text(
            'from http.server import BaseHTTPRequestHandler, HTTPServer\nimport json\n'
            f'DOC = {json.dumps(DOC)!r}\n'
            'class H(BaseHTTPRequestHandler):\n'
            '    def log_message(self, *a): pass\n'
            '    def do_GET(self):\n'
            '        body = DOC.encode() if self.path == "/v3/api-docs" else b\'{"id": "x"}\'\n'
            '        self.send_response(200); self.send_header("Content-Type", "application/json"); self.end_headers()\n'
            '        self.wfile.write(body)\n'
            '    def do_POST(self):\n'
            '        self.rfile.read(int(self.headers.get("Content-Length") or 0))\n'
            '        self.send_response(201); self.send_header("Content-Type", "application/json"); self.end_headers()\n'
            '        self.wfile.write(b"{}")\n'
            f'HTTPServer(("127.0.0.1", {port}), H).serve_forever()\n')
        base = f'http://127.0.0.1:{port}'
        self.config({'start': f'{sys.executable} serve.py &', 'ready': f'{base}/ready', 'openapi': f'{base}/v3/api-docs',
                     'base': base})
        code, out = self.run_sync('--startup-timeout', '20')
        self.assertEqual(code, 0, out)
        for _ in range(50):
            try:
                socket.create_connection(('127.0.0.1', port), timeout=0.2).close()
            except OSError:
                break
            time.sleep(0.2)
        with self.assertRaises(OSError):
            socket.create_connection(('127.0.0.1', port), timeout=1).close()

    def test_a_config_only_on_this_branch_does_not_start_a_command(self):
        (self.repo / '.aidlc.json').write_text(json.dumps({
            'schema': 1, 'verify': {'cmd': 'true', 'junit': 'none — test'},
            'api': {'start': 'touch started', 'ready': 'http://127.0.0.1:1/ready', 'openapi': 'http://127.0.0.1:1/x'}}))
        (self.repo / 'seed').write_text('x')
        self.git('add', 'seed')
        self.git('commit', '-qm', 'seed')
        code, out = self.run_sync('--startup-timeout', '1')
        self.assertEqual(code, 1, out)
        self.assertIn('onboarding', out)
        self.assertFalse((self.repo / 'started').exists())

    def test_a_reused_service_is_said_so(self):
        service = self.serve()
        self.config(self.api(service))
        self.assertIn('reusing', self.run_sync()[1])

    def test_a_path_value_is_percent_encoded(self):
        doc = json.loads(json.dumps(DOC))
        doc['paths']['/users/{id}']['get']['parameters'][0]['example'] = 'a b?c'
        service = self.serve(doc=doc)
        self.config(self.api(service))
        code, out = self.run_sync()
        self.assertEqual(code, 0, out)
        self.assertIn(('GET', '/users/a%20b%3Fc'), service.calls)

    def test_a_name_cannot_leave_the_contracts_folder(self):
        service = self.serve()
        self.config(self.api(service))
        code, out = self.run_sync('--name', '../evil')
        self.assertEqual(code, 2)
        self.assertFalse((self.spec / 'evil.openapi.json').exists())

    def test_a_server_error_on_an_operation_missing_from_the_document_still_fails(self):
        service = self.serve(answers={('GET', '/users/{id}'): 503})
        base = f'http://127.0.0.1:{service.port}'
        with tempfile.TemporaryDirectory() as tmp:
            path = pathlib.Path(tmp) / 'x.openapi.json'
            path.write_text(json.dumps(DOC))
            collection = gen_postman.build(path, base)
        failures, lines = sync.run_collection(collection, {'openapi': '3.0.1', 'paths': {}}, base, True)
        self.assertEqual(len(failures), 1, (failures, lines))
        self.assertIn('503', failures[0])

    def test_a_server_error_fails_even_when_documented(self):
        doc = json.loads(json.dumps(DOC))
        doc['paths']['/users/{id}']['get']['responses']['500'] = {'description': 'boom'}
        service = self.serve(answers={('GET', '/users/{id}'): 500}, doc=doc)
        self.config(self.api(service))
        code, out = self.run_sync()
        self.assertEqual(code, 1)
        self.assertIn('500', out)

    def test_read_only_calls_only_get(self):
        service = self.serve()
        self.config(self.api(service))
        code, out = self.run_sync('--read-only')
        self.assertEqual(code, 0, out)
        self.assertEqual(service.calls, [('GET', '/users/string')])
        self.assertIn('SKIPPED', out)

    def test_contract_gate_findings_about_the_envelope_are_reported_not_fatal(self):
        doc = json.loads(json.dumps(DOC))
        doc['paths']['/users/{id}']['get']['responses'].pop('404')
        doc['paths']['/users']['post']['responses'].pop('400')
        service = self.serve(doc=doc)
        self.config(self.api(service))
        code, out = self.run_sync()
        self.assertEqual(code, 0, out)
        self.assertIn('WARN', out)
        self.assertIn('envelope', out)

    def test_the_collection_runs_as_imported_against_the_real_host(self):
        service = self.serve()
        self.config(self.api(service))
        self.assertEqual(self.run_sync('--name', 'users', '--no-smoke')[0], 0)
        collection = json.loads((self.spec / 'contracts' / 'users.postman_collection.json').read_text())
        variables = {v['key']: v['value'] for v in collection['variable']}
        self.assertEqual(variables['baseUrl'], f'http://127.0.0.1:{service.port}')
        self.assertEqual(variables['id'], 'string')

    def test_a_documented_error_for_example_data_is_a_warning_not_a_failure(self):
        service = self.serve(answers={('GET', '/users/{id}'): 404})
        self.config(self.api(service))
        code, out = self.run_sync()
        self.assertEqual(code, 0, out)
        self.assertIn('WARN getUser', out)
        self.assertIn('404', out)

    def test_a_relative_url_and_PORT_make_the_host_the_one_the_service_runs_on(self):
        port = free_port()
        (self.repo / 'serve.py').write_text(
            'import os\nfrom http.server import BaseHTTPRequestHandler, HTTPServer\n'
            f'DOC = {json.dumps(DOC)!r}\n'
            'class H(BaseHTTPRequestHandler):\n'
            '    def log_message(self, *a): pass\n'
            '    def do_GET(self):\n'
            '        body = DOC.encode() if self.path == "/v3/api-docs" else b\'{"id": "x"}\'\n'
            '        self.send_response(200); self.send_header("Content-Type", "application/json"); self.end_headers()\n'
            '        self.wfile.write(body)\n'
            '    def do_POST(self):\n'
            '        self.rfile.read(int(self.headers.get("Content-Length") or 0))\n'
            '        self.send_response(201); self.send_header("Content-Type", "application/json"); self.end_headers()\n'
            '        self.wfile.write(b"{}")\n'
            'HTTPServer(("127.0.0.1", int(os.environ["SERVER_PORT"])), H).serve_forever()\n')
        self.config({'start': f'{sys.executable} serve.py --port=${{PORT}}', 'ready': '/ready',
                     'openapi': '/v3/api-docs', 'port': port})
        code, out = self.run_sync('--name', 'users', '--startup-timeout', '20')
        self.assertEqual(code, 0, out)
        collection = json.loads((self.spec / 'contracts' / 'users.postman_collection.json').read_text())
        self.assertEqual({v['key']: v['value'] for v in collection['variable']}['baseUrl'], f'http://127.0.0.1:{port}')

    def test_no_smoke_writes_the_files_and_calls_nothing(self):
        service = self.serve()
        self.config(self.api(service))
        code, out = self.run_sync('--no-smoke')
        self.assertEqual(code, 0, out)
        self.assertEqual(service.calls, [])
        self.assertTrue((self.spec / 'contracts').is_dir())

    def test_the_start_command_runs_the_service_and_is_stopped_after(self):
        port = free_port()
        script = self.repo / 'serve.py'
        script.write_text(
            'import json, sys\nfrom http.server import BaseHTTPRequestHandler, HTTPServer\n'
            f'DOC = {json.dumps(DOC)!r}\n'
            'class H(BaseHTTPRequestHandler):\n'
            '    def log_message(self, *a): pass\n'
            '    def do_GET(self):\n'
            '        body = DOC.encode() if self.path == "/v3/api-docs" else b\'{"id": "x"}\'\n'
            '        self.send_response(200); self.send_header("Content-Type", "application/json"); self.end_headers()\n'
            '        self.wfile.write(body)\n'
            '    def do_POST(self):\n'
            '        self.rfile.read(int(self.headers.get("Content-Length") or 0))\n'
            '        self.send_response(201); self.send_header("Content-Type", "application/json"); self.end_headers()\n'
            '        self.wfile.write(b"{}")\n'
            f'HTTPServer(("127.0.0.1", {port}), H).serve_forever()\n')
        base = f'http://127.0.0.1:{port}'
        self.config({'start': f'{sys.executable} serve.py', 'ready': f'{base}/ready', 'openapi': f'{base}/v3/api-docs',
                     'base': base})
        code, out = self.run_sync('--startup-timeout', '20')
        self.assertEqual(code, 0, out)
        for _ in range(50):  # the service may take a moment to release the port after it is stopped
            try:
                socket.create_connection(('127.0.0.1', port), timeout=1).close()
            except OSError:
                break
            time.sleep(0.1)
        else:
            self.fail('the service is still listening after api-sync finished')

    def test_a_service_that_never_answers_fails_with_the_command_named(self):
        port = free_port()
        base = f'http://127.0.0.1:{port}'
        self.config({'start': f'{sys.executable} -c "import time; time.sleep(30)"', 'ready': f'{base}/ready',
                     'openapi': f'{base}/v3/api-docs', 'base': base})
        code, out = self.run_sync('--startup-timeout', '2')
        self.assertEqual(code, 1)
        self.assertIn('did not answer', out)

    def test_out_dir_serves_a_change_with_no_spec(self):
        service = self.serve()
        self.config(self.api(service))
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = sync.main(['--out', 'docs/api/bugfix', '--repo', str(self.repo), '--name', 'users'])
        self.assertEqual(code, 0, out.getvalue() + err.getvalue())
        self.assertTrue((self.repo / 'docs/api/bugfix/users.openapi.json').is_file())
        self.assertTrue((self.repo / 'docs/api/bugfix/users.postman_collection.json').is_file())
        self.assertNotIn('contract: external', (self.spec / 'README.md').read_text())

    def test_no_api_block_is_a_usage_error_that_says_what_to_add(self):
        self.config(None)
        code, out = self.run_sync()
        self.assertEqual(code, 2)
        self.assertIn('"api"', out)

    def test_a_document_that_is_not_openapi_fails_and_writes_nothing(self):
        service = self.serve(doc={'hello': 'world'})
        self.config(self.api(service))
        code, out = self.run_sync()
        self.assertEqual(code, 1)
        self.assertFalse((self.spec / 'contracts').exists())


class ConfigTest(unittest.TestCase):
    def parse(self, api):
        parsers = load('parsers_probe', 'scripts/aidlc.py')
        text = json.dumps({'schema': 1, 'verify': {'cmd': 'x', 'junit': 'none — t'}, 'api': api})
        return parsers.parse_config(text, '.aidlc.json')

    def test_a_non_loopback_url_is_refused(self):
        for key in ('openapi', 'ready', 'base'):
            api = {'openapi': 'http://localhost:8080/v3/api-docs', key: 'https://staging.example.com/x'}
            config, findings = self.parse(api)
            self.assertTrue([f for f in findings if f[0] == 'FAIL' and 'loopback' in f[1]], (key, findings))

    def test_token_env_must_be_a_variable_name_not_a_token(self):
        config, findings = self.parse({'openapi': '/v3/api-docs', 'token_env': 'eyJhbGciOi.secret value'})
        self.assertTrue([f for f in findings if f[0] == 'FAIL' and 'token_env' in f[1]], findings)
        config, findings = self.parse({'openapi': '/v3/api-docs', 'token_env': 'KYC_TOKEN'})
        self.assertEqual(config['api']['token_env'], 'KYC_TOKEN')

    def test_a_local_block_is_read(self):
        config, findings = self.parse({'start': './gradlew bootRun', 'ready': 'http://localhost:8080/actuator/health',
                                       'openapi': 'http://localhost:8080/v3/api-docs'})
        self.assertFalse([f for f in findings if f[0] == 'FAIL'], findings)
        self.assertEqual(config['api']['base'], 'http://localhost:8080')
        self.assertEqual(config['api']['start'], './gradlew bootRun')


class PortTest(unittest.TestCase):
    def detect(self, name, text):
        with tempfile.TemporaryDirectory() as tmp:
            folder = pathlib.Path(tmp)
            (folder / 'src/main/resources').mkdir(parents=True)
            (folder / 'src/main/resources' / name).write_text(text)
            return gen_postman.detect_port(folder)

    def test_spring_configuration_names_the_port(self):
        self.assertEqual(self.detect('application.properties', 'a=1\nserver.port=9091\n'), 9091)
        self.assertEqual(self.detect('application.yml', 'spring:\n  x: 1\nserver:\n  servlet:\n    a: b\n  port: 9092\n'), 9092)
        self.assertEqual(self.detect('application.yml', 'server:\n  port: ${PORT:9093}\n'), 9093)

    def test_a_nested_port_is_not_the_server_port(self):
        self.assertEqual(self.detect('application.yml', 'server:\n  ssl:\n    port: 8443\n  port: 9094\n'), 9094)
        self.assertIsNone(self.detect('application.yml', 'server:\n  ssl:\n    port: 8443\n'))

    def test_nothing_configured_gives_none(self):
        self.assertIsNone(self.detect('application.yml', 'spring:\n  x: 1\n'))


class GenPostmanTest(unittest.TestCase):
    def build(self, doc, base=None):
        with tempfile.TemporaryDirectory() as tmp:
            path = pathlib.Path(tmp) / 'x.openapi.json'
            path.write_text(json.dumps(doc))
            return gen_postman.build(path, base)

    def variables(self, collection):
        return {v['key']: v['value'] for v in collection['variable']}

    def test_the_base_url_is_the_argument_then_the_documents_server_then_the_default(self):
        self.assertEqual(self.variables(self.build(DOC, 'http://localhost:9000/'))['baseUrl'], 'http://localhost:9000')
        with_server = dict(DOC, servers=[{'url': 'http://kyc.local:7001'}])
        self.assertEqual(self.variables(self.build(with_server))['baseUrl'], 'http://kyc.local:7001')
        self.assertEqual(self.variables(self.build(DOC))['baseUrl'], 'http://localhost:8080')

    def test_without_a_server_the_port_is_the_one_the_repository_configures(self):
        with tempfile.TemporaryDirectory() as tmp:
            repo = pathlib.Path(tmp)
            (repo / '.git').mkdir()
            (repo / 'src/main/resources').mkdir(parents=True)
            (repo / 'src/main/resources/application.yml').write_text('server:\n  port: 9091\n')
            contracts = repo / 'docs/specs/kyc/contracts'
            contracts.mkdir(parents=True)
            path = contracts / 'kyc.openapi.json'
            path.write_text(json.dumps(DOC))
            self.assertEqual(self.variables(gen_postman.build(path))['baseUrl'], 'http://localhost:9091')
            self.assertEqual(self.variables(gen_postman.build(path, 'http://localhost:7000'))['baseUrl'], 'http://localhost:7000')

    def test_no_repository_means_no_search(self):
        with tempfile.TemporaryDirectory() as tmp:
            outer = pathlib.Path(tmp)
            if any((d / '.git').exists() for d in [outer, *outer.parents]):
                self.skipTest('the temporary directory lies inside a git repository')
            (outer / 'src/main/resources').mkdir(parents=True)
            (outer / 'src/main/resources/application.properties').write_text('server.port=9999\n')
            path = outer / 'sub' / 'x.openapi.json'
            path.parent.mkdir()
            path.write_text(json.dumps(DOC))
            self.assertEqual(self.variables(gen_postman.build(path))['baseUrl'], 'http://localhost:8080')

    def test_a_configuration_that_is_not_text_is_skipped(self):
        with tempfile.TemporaryDirectory() as tmp:
            (pathlib.Path(tmp) / 'src/main/resources').mkdir(parents=True)
            (pathlib.Path(tmp) / 'src/main/resources/application.properties').write_bytes(b'\xff\xfe\x00')
            self.assertIsNone(gen_postman.detect_port(tmp))

    def test_the_search_for_the_port_stops_at_the_repository_root(self):
        with tempfile.TemporaryDirectory() as tmp:
            outer = pathlib.Path(tmp)
            (outer / 'src/main/resources').mkdir(parents=True)
            (outer / 'src/main/resources/application.properties').write_text('server.port=9999\n')
            repo = outer / 'repo'
            (repo / '.git').mkdir(parents=True)
            path = repo / 'x.openapi.json'
            path.write_text(json.dumps(DOC))
            self.assertEqual(self.variables(gen_postman.build(path))['baseUrl'], 'http://localhost:8080')

    def test_a_path_variable_holds_the_examples_so_the_request_runs_as_imported(self):
        doc = json.loads(json.dumps(DOC))
        doc['paths']['/users/{id}']['get']['parameters'][0]['schema'] = {'type': 'integer'}
        self.assertEqual(self.variables(self.build(doc))['id'], '1')
        doc['paths']['/users/{id}']['get']['parameters'][0]['example'] = 'u-42'
        self.assertEqual(self.variables(self.build(doc))['id'], 'u-42')


class SkillsTest(unittest.TestCase):
    def test_verify_and_fix_run_it_and_aidlc_config_documents_it(self):
        for name in ('verify', 'fix', 'build'):
            text = (PLUGIN / 'skills' / name / 'SKILL.md').read_text()
            self.assertIn('api-sync.py', text, name)


if __name__ == '__main__':
    unittest.main()
