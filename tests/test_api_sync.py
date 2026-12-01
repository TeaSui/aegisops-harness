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
            '        body = DOC.encode() if self.path == "/v3/api-docs" else b"{}"\n'
            '        self.send_response(200); self.send_header("Content-Type", "application/json"); self.end_headers()\n'
            '        self.wfile.write(body)\n'
            '    def do_POST(self):\n'
            '        self.send_response(201); self.send_header("Content-Type", "application/json"); self.end_headers()\n'
            '        self.wfile.write(b"{}")\n'
            f'HTTPServer(("127.0.0.1", {port}), H).serve_forever()\n')
        base = f'http://127.0.0.1:{port}'
        self.config({'start': f'{sys.executable} serve.py', 'ready': f'{base}/ready', 'openapi': f'{base}/v3/api-docs',
                     'base': base})
        code, out = self.run_sync('--startup-timeout', '20')
        self.assertEqual(code, 0, out)
        with self.assertRaises(OSError):
            socket.create_connection(('127.0.0.1', port), timeout=1).close()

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

    def test_a_local_block_is_read(self):
        config, findings = self.parse({'start': './gradlew bootRun', 'ready': 'http://localhost:8080/actuator/health',
                                       'openapi': 'http://localhost:8080/v3/api-docs'})
        self.assertFalse([f for f in findings if f[0] == 'FAIL'], findings)
        self.assertEqual(config['api']['base'], 'http://localhost:8080')
        self.assertEqual(config['api']['start'], './gradlew bootRun')


class SkillsTest(unittest.TestCase):
    def test_verify_and_fix_run_it_and_aidlc_config_documents_it(self):
        for name in ('verify', 'fix'):
            text = (PLUGIN / 'skills' / name / 'SKILL.md').read_text()
            self.assertIn('api-sync.py', text, name)


if __name__ == '__main__':
    unittest.main()
