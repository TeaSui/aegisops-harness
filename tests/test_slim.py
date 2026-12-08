"""9.0.0: what was removed stays removed, and an old config still reads. Run: python3 -m unittest tests.test_slim -v"""
import json
import pathlib
import sys
import unittest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from test_aidlc import aidlc  # noqa: E402

ROOT = pathlib.Path(__file__).resolve().parent.parent
PLUGIN = ROOT / 'plugins' / 'aegisops-harness'
GONE = ('scripts/check-contract.py', 'scripts/api-sync.py', 'scripts/gen-postman.py', 'hooks/contract-gate.py')


class RemovedStaysRemovedTest(unittest.TestCase):
    def test_the_contract_machinery_is_gone(self):
        for rel in GONE:
            self.assertFalse((PLUGIN / rel).exists(), rel)

    def test_nothing_still_names_it(self):
        words = ('check-contract', 'api-sync', 'gen-postman', 'contract-gate', 'contract: external', 'postman')
        for path in list(PLUGIN.rglob('*')) + [ROOT / 'README.md', ROOT / 'tools' / 'map.py', ROOT / 'HOW-IT-WORKS.md']:
            if not path.is_file() or '__pycache__' in path.parts or path.suffix not in ('.md', '.py', '.json'):
                continue
            text = path.read_text(errors='ignore').lower()
            for word in words:
                if word in text and path.name != 'parsers.py':  # parsers.py names api-sync in the warning for an old config
                    self.fail(f'{path.relative_to(ROOT)} still names {word}')

    def test_hooks_json_registers_no_contract_gate(self):
        self.assertNotIn('contract', (PLUGIN / 'hooks' / 'hooks.json').read_text().lower())

    def test_an_old_config_with_an_api_block_still_reads_and_says_to_delete_it(self):
        text = json.dumps({'schema': 1, 'verify': {'cmd': 'make test', 'junit': 'none — no reports yet'},
                           'api': {'openapi': '/v3/api-docs'}})
        config, findings = aidlc.parse_config(text, '.aidlc.json')
        self.assertTrue(config)
        self.assertEqual([m for lv, m in findings if lv == 'FAIL'], [])
        self.assertTrue(any('"api" block was removed in 9.0.0' in m for lv, m in findings if lv == 'WARN'))
        self.assertNotIn('api', config)

    def test_next_has_no_batches_and_the_skills_do_not_promise_them(self):
        self.assertNotIn('batch', (PLUGIN / 'skills' / 'execute' / 'SKILL.md').read_text().lower())
        self.assertNotIn('parallel batch', (PLUGIN / 'skills' / 'plan' / 'SKILL.md').read_text().lower())


class NoTaskStatusTest(unittest.TestCase):
    def test_no_skill_rule_or_doc_names_a_task_status_or_task_done(self):
        for path in list(PLUGIN.rglob('*')) + [ROOT / 'README.md', ROOT / 'HOW-IT-WORKS.md']:
            if path.is_file() and '__pycache__' not in path.parts and path.suffix in ('.md', '.py', '.json'):
                text = path.read_text(errors='ignore')
                for word in ('ready-for-agent', 'task-done', 'Status: done'):
                    self.assertNotIn(word, text, f'{path.relative_to(ROOT)} still names {word}')

    def test_the_repository_ignores_claude_worktrees(self):
        self.assertIn('/.claude/worktrees/', (ROOT / '.gitignore').read_text().splitlines())


if __name__ == '__main__':
    unittest.main()
