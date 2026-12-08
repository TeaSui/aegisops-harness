"""9.0.0: the lifecycle is the book's loop (ch. 6): Specify, Plan, Execute, Verify, Integrate, Learn.
Run: python3 -m unittest tests.test_six_phases -v"""
import pathlib
import re
import sys
import unittest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from test_aidlc import aidlc  # noqa: E402

ROOT = pathlib.Path(__file__).resolve().parent.parent
PLUGIN = ROOT / 'plugins' / 'aegisops-harness'
PHASES = ('specify', 'plan', 'execute', 'verify', 'integrate', 'learn')


class SixPhasesTest(unittest.TestCase):
    def test_the_statuses_are_where_each_phase_leaves_the_spec(self):
        self.assertEqual(tuple(aidlc.STAGES), ('proposed', 'specified', 'planned', 'executing', 'verified', 'integrated', 'learned'))
        self.assertEqual(sorted(aidlc.GATES), sorted(aidlc.STAGES[1:]))

    def test_there_is_one_skill_per_phase_numbered_in_order_and_no_other_stage(self):
        names = {p.parent.name for p in (PLUGIN / 'skills').glob('*/SKILL.md')}
        self.assertTrue(set(PHASES) <= names, names)
        for old in ('spec', 'build', 'review', 'ship'):
            self.assertNotIn(old, names)
        for number, phase in enumerate(PHASES, 1):
            text = (PLUGIN / 'skills' / phase / 'SKILL.md').read_text()
            self.assertRegex(text, rf'(?m)^description: "Stage {number}: ', phase)
            self.assertIn(f'# Stage {number}: {phase}', text)

    def test_verify_holds_both_layers_and_no_separate_review_stage_exists(self):
        text = (PLUGIN / 'skills' / 'verify' / 'SKILL.md').read_text()
        self.assertIn('Layer 1', text)
        self.assertIn('Layer 2', text)
        self.assertIn('aegisops-harness:code-reviewer', text)
        self.assertIn('review.md', text)

    def test_learn_comes_after_the_merge_and_has_its_own_file(self):
        text = (PLUGIN / 'skills' / 'learn' / 'SKILL.md').read_text()
        self.assertIn('learn.md', text)
        self.assertIn('merged', text)
        for label in ('Spec:', 'Plan:', 'Checks:', 'Rules:', 'Next:'):
            self.assertIn(label, text)
        self.assertNotIn('## Learn', (PLUGIN / 'skills' / 'integrate' / 'SKILL.md').read_text())

    def test_the_aidlc_skill_runs_the_six_in_order(self):
        text = (PLUGIN / 'skills' / 'aidlc' / 'SKILL.md').read_text()
        positions = [text.index(f'`aegisops-harness:{phase}`') for phase in PHASES]
        self.assertEqual(positions, sorted(positions))

    def test_the_readme_maps_the_book_phases_to_the_stages(self):
        readme = (ROOT / 'README.md').read_text()
        for needle in ('Specify', 'Execute', 'Integrate', 'Learn', 'Layer 1', 'Layer 2', '`learn.md`', '`integrate.md`'):
            self.assertIn(needle, readme)

    def test_nothing_still_names_a_removed_stage(self):
        old = re.compile(r'aegisops-harness:(spec|build|review|ship)\b|ship-gate|\bship\.md\b|`reviewed`|`shipped`')
        for path in list(PLUGIN.rglob('*')) + [ROOT / 'README.md', ROOT / 'HOW-IT-WORKS.md', ROOT / 'tools' / 'map.py']:
            if path.is_file() and '__pycache__' not in path.parts and path.suffix in ('.md', '.py', '.json'):
                self.assertIsNone(old.search(path.read_text(errors='ignore')), str(path.relative_to(ROOT)))


class OldStatusTest(unittest.TestCase):
    """A README written before 9.0.0 says accepted, building, reviewed or shipped: say what to set, never pass silently."""

    def repo_with(self, status):
        import os
        import subprocess
        import tempfile
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        root = pathlib.Path(tmp.name).resolve()
        for cmd in (['git', 'init', '-q', '-b', 'main'], ['git', 'config', 'user.email', 'a@b.c'], ['git', 'config', 'user.name', 't']):
            subprocess.run(cmd, cwd=root, check=True)
        folder = root / 'docs' / 'specs' / 'refunds'
        folder.mkdir(parents=True)
        (folder / 'README.md').write_text(f'---\nstatus: {status}\nkey: RFD\nbranch: feat/x\n---\n# r\n')
        (root / '.aidlc.json').write_text('{"schema": 1, "verify": {"cmd": "true", "junit": "none — fixture"}}')
        subprocess.run(['git', 'add', '-A'], cwd=root, check=True)
        subprocess.run(['git', 'commit', '-qm', 'base'], cwd=root, check=True)
        subprocess.run(['git', 'checkout', '-q', '-b', 'feat/x'], cwd=root, check=True)
        return root, os

    def cli(self, root, *argv):
        import contextlib
        import io
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = aidlc.main([*map(str, argv), '--repo', str(root)])
        return code, out.getvalue() + err.getvalue()

    def test_status_advance_back_and_ci_name_the_new_status(self):
        for old, new in (('accepted', 'specified'), ('building', 'executing'), ('reviewed', 'verified'), ('shipped', 'integrated')):
            root, _ = self.repo_with(old)
            code, out = self.cli(root, 'status')
            self.assertIn(f'{old} is not an AIDLC stage', out, old)
            self.assertIn(f'{old}→{new}', out, old)
            code, out = self.cli(root, 'advance', 'refunds', 'planned')
            self.assertEqual(code, 2, old)
            self.assertIn(f'{old}→{new}', out, old)
            code, out = self.cli(root, 'advance', 'refunds', 'proposed', '--back', '--reason', 'x')
            self.assertEqual(code, 2, old)
            self.assertIn('set `status:`', out, old)
            code, out = self.cli(root, 'ci', '--base', 'main', '--branch', 'feat/x')
            self.assertEqual(code, 1, (old, out))
            self.assertIn(f'{old}→{new}', out, old)


if __name__ == '__main__':
    unittest.main()
