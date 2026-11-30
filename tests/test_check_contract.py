import importlib.util
import json
import pathlib
import tempfile
import unittest

SCRIPT = pathlib.Path(__file__).resolve().parent.parent / 'plugins' / 'aegisops-harness' / 'scripts' / 'check-contract.py'
spec = importlib.util.spec_from_file_location('check_contract', SCRIPT)
cc = importlib.util.module_from_spec(spec)
spec.loader.exec_module(cc)

ERROR = {'content': {'application/json': {'schema': {'type': 'object', 'properties': {
    'error': {'type': 'object', 'properties': {'code': {'type': 'string'}, 'message': {'type': 'string'}}}}}}}}


def op(oid='getUser', ok=('200',), err=('404',), body=None, ok_props=None):
    responses = {code: {'description': 'ok', 'content': {'application/json': {'schema': {
        'type': 'object', 'properties': ok_props or {'id': {'type': 'string'}}}}}} for code in ok}
    responses.update({code: {'description': 'err', **ERROR} for code in err})
    out = {'operationId': oid, 'responses': responses}
    if body:
        out['requestBody'] = {'content': {'application/json': {'schema': body}}}
    return out


def full(paths):
    return {'openapi': '3.0.3', 'info': {'title': 'T', 'version': '1'}, 'paths': paths}


def postman(routes, tests=True):
    """A Postman v2.1 collection with one request per (method, path)."""
    items = []
    for method, route in routes:
        item = {'name': f'{method} {route}', 'request': {'method': method.upper(), 'url': {
            'raw': '{{baseUrl}}' + route, 'host': ['{{baseUrl}}'], 'path': [p for p in route.split('/') if p]}}}
        if tests:
            item['event'] = [{'listen': 'test', 'script': {'exec': ['pm.test("status", () => pm.response.to.have.status(200));']}}]
        items.append(item)
    return {'info': {'name': 'c', 'schema': 'https://schema.getpostman.com/json/collection/v2.1.0/collection.json'}, 'item': items}


def routes_of(doc):
    if isinstance(doc, dict):
        return [(m, p) for p, item in (doc.get('paths') or {}).items() for m in item]
    return [('get', '/u')] if 'paths:' in doc else []


class CheckContractTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = pathlib.Path(self.tmp.name)
        self.spec = self.root / 'docs' / 'specs' / 'feat'
        (self.spec / 'contracts').mkdir(parents=True)

    def tearDown(self):
        self.tmp.cleanup()

    def readme(self, **meta):
        if meta.get('contract') == 'external':
            meta.setdefault('contract_origin', 'confluence 123')
        lines = ['---'] + [f'{k}: {v}' for k, v in meta.items()] + ['---', '# feat']
        (self.spec / 'README.md').write_text('\n'.join(lines))

    def contract(self, doc, name='api.json', with_postman=True):
        (self.spec / 'contracts' / name).write_text(doc if isinstance(doc, str) else json.dumps(doc))
        if with_postman and routes_of(doc):
            (self.spec / 'contracts' / 'api.postman_collection.json').write_text(json.dumps(postman(routes_of(doc))))

    def base(self, doc):
        (self.root / 'api').mkdir(exist_ok=True)
        (self.root / 'api' / 'openapi.json').write_text(json.dumps(doc))

    def run_gate(self):
        return cc.run(self.spec, repo_arg=self.root)

    def failed(self, findings):
        return [m for level, m in findings if level == 'FAIL']

    def test_contract_none_passes(self):
        self.readme(contract='none')
        self.assertEqual(self.failed(self.run_gate()), [])

    def test_no_readme_and_no_contracts_is_none(self):
        (self.spec / 'contracts').rmdir()
        self.assertEqual(self.failed(self.run_gate()), [])

    def test_external_without_contract_files_fails(self):
        self.readme(contract='external')
        self.assertTrue(any('missing or empty' in m for m in self.failed(self.run_gate())))

    def test_valid_full_document_passes(self):
        self.readme(contract='external')
        self.contract(full({'/u': {'get': op()}}))
        self.assertEqual(self.failed(self.run_gate()), [])

    def test_structure_failures(self):
        self.readme(contract='external')
        cases = {
            'operationId is missing': {'/u': {'get': {k: v for k, v in op().items() if k != 'operationId'}}},
            'duplicates': {'/u': {'get': op('x')}, '/v': {'get': op('x')}},
            'no 2xx': {'/u': {'get': op(ok=())}},
            'error response': {'/u': {'get': op(err=())}},
        }
        for needle, paths in cases.items():
            self.contract(full(paths))
            self.assertTrue(any(needle in m for m in self.failed(self.run_gate())), needle)

    def test_unresolved_ref_fails(self):
        self.readme(contract='external')
        doc = full({'/u': {'get': op()}})
        doc['paths']['/u']['get']['parameters'] = [{'$ref': '#/components/parameters/Missing'}]
        self.contract(doc)
        self.assertTrue(any('unresolved $ref' in m for m in self.failed(self.run_gate())))

    def test_delta_without_info_passes(self):
        self.readme(contract='external')
        self.contract({'paths': {'/u': {'get': op()}}})
        self.assertEqual(self.failed(self.run_gate()), [])

    def test_unparsable_json_fails(self):
        self.readme(contract='external')
        self.contract('{not json')
        self.assertTrue(any('does not parse' in m for m in self.failed(self.run_gate())))

    def test_removed_response_property_is_breaking(self):
        self.readme(contract='external')
        self.base(full({'/u': {'get': op(ok_props={'id': {'type': 'string'}, 'name': {'type': 'string'}})}}))
        self.contract({'paths': {'/u': {'get': op(ok_props={'id': {'type': 'string'}})}}})
        self.assertTrue(any("'name' removed" in m for m in self.failed(self.run_gate())))

    def test_changed_type_is_breaking(self):
        self.readme(contract='external')
        self.base(full({'/u': {'get': op(ok_props={'id': {'type': 'string'}})}}))
        self.contract({'paths': {'/u': {'get': op(ok_props={'id': {'type': 'integer'}})}}})
        self.assertTrue(any('changed type' in m for m in self.failed(self.run_gate())))

    def test_new_required_request_property_is_breaking(self):
        self.readme(contract='external')
        old = {'type': 'object', 'properties': {'a': {'type': 'string'}}}
        new = {'type': 'object', 'required': ['b'], 'properties': {'a': {'type': 'string'}, 'b': {'type': 'string'}}}
        self.base(full({'/u': {'post': op('create', body=old)}}))
        self.contract({'paths': {'/u': {'post': op('create', body=new)}}})
        self.assertTrue(any('new required request property' in m for m in self.failed(self.run_gate())))

    def test_additive_change_is_compatible(self):
        self.readme(contract='external')
        self.base(full({'/u': {'get': op(ok_props={'id': {'type': 'string'}})}}))
        self.contract({'paths': {'/u': {'get': op(ok_props={'id': {'type': 'string'}, 'extra': {'type': 'string'}})}}})
        self.assertEqual(self.failed(self.run_gate()), [])

    def test_approved_breaking_change_downgrades_to_warning(self):
        self.readme(contract='external', breaking='approved')
        self.base(full({'/u': {'get': op(ok_props={'id': {'type': 'string'}, 'name': {'type': 'string'}})}}))
        self.contract({'paths': {'/u': {'get': op(ok_props={'id': {'type': 'string'}})}}})
        findings = self.run_gate()
        self.assertEqual(self.failed(findings), [])
        self.assertTrue(any(level == 'WARN' and 'approved' in m for level, m in findings))

    def test_yaml_without_any_parser_warns_and_does_not_claim_a_clean_pass(self):
        self.readme(contract='external')
        self.contract('openapi: 3.0.3\n', name='api.yaml')
        saved_yaml, saved_which = cc.yaml, cc.shutil.which
        cc.yaml, cc.shutil.which = None, lambda _name: None
        try:
            findings = self.run_gate()
        finally:
            cc.yaml, cc.shutil.which = saved_yaml, saved_which
        self.assertEqual(self.failed(findings), [])
        self.assertTrue(any(level == 'WARN' for level, _ in findings))
        self.assertTrue(any('WITH WARNINGS' in m for _, m in findings))

    @unittest.skipUnless(cc.shutil.which('ruby'), 'ruby not installed')
    def test_yaml_is_parsed_through_ruby_when_pyyaml_is_missing(self):
        self.readme(contract='external')
        good = ('openapi: 3.0.3\ninfo: {title: T, version: "1"}\npaths:\n  /u:\n    get:\n      operationId: getUser\n'
                '      responses:\n        "200": {description: ok}\n        "404":\n          description: err\n'
                '          content:\n            application/json:\n              schema:\n                type: object\n'
                '                properties:\n                  error:\n                    type: object\n'
                '                    properties: {code: {type: string}, message: {type: string}}\n')
        saved = cc.yaml
        cc.yaml = None
        try:
            self.contract(good, name='api.yaml')
            self.assertEqual(self.failed(self.run_gate()), [])
            self.contract(good.replace('      operationId: getUser\n', ''), name='api.yaml')
            self.assertTrue(any('operationId is missing' in m for m in self.failed(self.run_gate())))
            self.contract('openapi: 3.0.3\ndescription: Response carries a body: not allowed here\n', name='api.yaml')
            self.assertTrue(any('does not parse' in m for m in self.failed(self.run_gate())))
        finally:
            cc.yaml = saved

    def test_active_specs_cover_every_active_aidlc_stage(self):
        for status in ('proposed', 'accepted', 'planned', 'building', 'verified', 'reviewed', 'shipped'):
            self.readme(contract='external', status=status)
            self.assertEqual(cc.active_specs(self.root), [self.spec], status)
        for status in ('implemented', 'partially-implemented', 'superseded', 'abandoned'):
            self.readme(contract='external', status=status)
            self.assertEqual(cc.active_specs(self.root), [], status)

    def test_exit_codes(self):
        self.readme(contract='external')
        self.contract(full({'/u': {'get': op()}}))
        self.assertEqual(cc.main([str(self.spec), '--repo', str(self.root)]), 0)
        self.contract(full({'/u': {'get': op(ok=())}}))
        self.assertEqual(cc.main([str(self.spec), '--repo', str(self.root)]), 1)
        self.assertEqual(cc.main([str(self.root / 'nope')]), 2)


    def test_http_contract_without_postman_collection_fails(self):
        self.readme(contract='external')
        self.contract(full({'/u': {'get': op()}}), with_postman=False)
        self.assertTrue(any(l == 'FAIL' and 'Postman' in m for l, m in self.run_gate()))

    def test_postman_must_cover_every_operation_with_a_test(self):
        self.readme(contract='external')
        self.contract(full({'/u': {'get': op(), 'post': op('createUser')}}), with_postman=False)
        (self.spec / 'contracts' / 'api.postman_collection.json').write_text(json.dumps(postman([('get', '/u')], tests=False)))
        messages = [m for l, m in self.run_gate() if l == 'FAIL']
        self.assertTrue(any('no test script' in m for m in messages))
        self.assertTrue(any('POST /u' in m for m in messages))

    def test_postman_path_variables_match_openapi_parameters(self):
        self.readme(contract='external')
        self.contract(full({'/u/{id}': {'get': op()}}), with_postman=False)
        coll = postman([('get', '/u/:id')])
        (self.spec / 'contracts' / 'api.postman_collection.json').write_text(json.dumps(coll))
        self.assertFalse(any(l == 'FAIL' for l, _ in self.run_gate()))

    def test_asyncapi_message_needs_an_example(self):
        self.readme(contract='external')
        doc = {'asyncapi': '2.6.0', 'info': {'title': 'e', 'version': '1'}, 'channels': {'t': {'subscribe': {'message': {
            'payload': {'type': 'object'}}}}}}
        self.contract(doc, name='event.json')
        self.assertTrue(any(l == 'FAIL' and 'example' in m for l, m in self.run_gate()))
        doc['channels']['t']['subscribe']['message']['examples'] = [{'payload': {'id': '1'}}]
        self.contract(doc, name='event.json')
        self.assertFalse(any(l == 'FAIL' for l, _ in self.run_gate()))


    def test_generated_postman_is_deterministic_and_passes(self):
        import hashlib
        gen_spec = importlib.util.spec_from_file_location('gen_postman', SCRIPT.parent / 'gen-postman.py')
        gen = importlib.util.module_from_spec(gen_spec)
        gen_spec.loader.exec_module(gen)
        self.readme(contract='external')
        self.contract(full({'/u/{id}': {'get': op()}}), name='api.openapi.json', with_postman=False)
        out = self.spec / 'contracts' / 'api.postman_collection.json'
        self.assertEqual(gen.main([str(self.spec / 'contracts' / 'api.openapi.json')]), 0)
        first = out.read_text()
        gen.main([str(self.spec / 'contracts' / 'api.openapi.json')])
        self.assertEqual(first, out.read_text())
        self.assertEqual(self.failed(self.run_gate()), [])
        self.contract(full({'/u/{id}': {'get': op(), 'delete': op('del')}}), name='api.openapi.json', with_postman=False)
        self.assertTrue(any('stale' in m for m in self.failed(self.run_gate())))

    def test_spec_mentioning_events_needs_an_event_contract_with_examples(self):
        self.readme(contract='external')
        (self.spec / 'spec.md').write_text('Consume the result from the MSK topic.')
        self.contract(full({'/u': {'get': op()}}))
        self.assertTrue(any('no event contract' in m for m in self.failed(self.run_gate())))
        (self.spec / 'contracts' / 'e.schema.json').write_text(json.dumps({'type': 'object'}))
        self.assertTrue(any('no example' in m for m in self.failed(self.run_gate())))
        (self.spec / 'contracts' / 'e.schema.json').write_text(json.dumps({'type': 'object', 'examples': [{'id': '1'}]}))
        self.assertEqual(self.failed(self.run_gate()), [])


    def test_contract_without_a_source_fails_and_the_question_gate_lets_the_ask_through(self):
        self.readme(contract='external', contract_origin='assumed from the ticket')
        self.contract(full({'/u': {'get': op()}}))
        self.assertTrue(any('contract_origin' in m for m in self.failed(self.run_gate())))
        self.readme(contract='external')
        self.assertEqual(self.failed(self.run_gate()), [])


    def test_generator_skips_range_responses_and_declares_path_variables(self):
        gen_spec = importlib.util.spec_from_file_location('gen_postman2', SCRIPT.parent / 'gen-postman.py')
        gen = importlib.util.module_from_spec(gen_spec)
        gen_spec.loader.exec_module(gen)
        o = op()
        o['parameters'] = [{'name': 'id', 'in': 'path', 'required': True}]
        o['responses']['2XX'] = {'description': 'range'}
        (self.spec / 'contracts' / 'a.openapi.json').write_text(json.dumps(full({'/u/{id}': {'get': o}})))
        coll = gen.build(self.spec / 'contracts' / 'a.openapi.json')
        self.assertEqual([i['name'] for i in coll['item']], ['getUser -> 200', 'getUser -> 404'])
        self.assertIn('id', [v['key'] for v in coll['variable']])


    def test_generated_stamp_is_not_a_hex_secret(self):
        import re
        gen_spec = importlib.util.spec_from_file_location('gen_postman3', SCRIPT.parent / 'gen-postman.py')
        gen = importlib.util.module_from_spec(gen_spec)
        gen_spec.loader.exec_module(gen)
        (self.spec / 'contracts' / 'a.openapi.json').write_text(json.dumps(full({'/u': {'get': op()}})))
        coll = gen.build(self.spec / 'contracts' / 'a.openapi.json')
        self.assertNotRegex(coll['info']['description'], r'[0-9a-f]{32}')
        self.assertRegex(coll['info']['description'], r'digest [0-9a-f]{4}(-[0-9a-f]{4}){3}$')


    def test_a_ref_to_an_empty_schema_resolves_and_a_missing_one_does_not(self):
        self.readme(contract='external')
        doc = full({'/u': {'get': op()}})
        doc['paths']['/u']['get']['responses']['200']['content']['application/json']['schema'] = {
            '$ref': '#/components/schemas/Any'}
        doc['components'] = {'schemas': {'Any': {}}}
        self.contract(doc)
        self.assertEqual(self.failed(self.run_gate()), [])
        doc['components'] = {'schemas': {}}
        self.contract(doc)
        self.assertTrue(any('unresolved $ref' in m for m in self.failed(self.run_gate())))


if __name__ == '__main__':
    unittest.main()
