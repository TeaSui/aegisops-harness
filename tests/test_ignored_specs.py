"""A spec folder that git ignores (a global `docs/*`) is still found, and every gate fails it with the fix."""
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from test_aidlc import Base, aidlc  # noqa: E402


class IgnoredSpecTest(Base):
    def setUp(self):
        super().setUp()
        self.write('.git/info/exclude', 'docs/*\n')
        self.readme(status='building')

    def test_an_ignored_spec_is_listed_by_status_and_branch(self):
        self.readme(status='building', branch='feat/x')
        self.assertEqual([i['slug'] for i in aidlc.status(self.repo)], ['refunds'])
        self.assertEqual([p.name for p in aidlc.specs_for_branch(str(self.repo), 'feat/x')], ['refunds'])

    def test_every_gate_fails_it_with_the_git_add_f_fix(self):
        findings = aidlc.check(self.spec, 'verified')
        self.assertTrue(any(level == 'FAIL' and 'git add -f docs/specs/refunds' in msg for level, msg in findings), findings)

    def test_once_added_with_force_it_is_an_ordinary_spec(self):
        self.git('add', '-f', 'docs/specs/refunds')
        findings = aidlc.check(self.spec, 'verified')
        self.assertFalse(any('git ignores' in msg for _, msg in findings), findings)


if __name__ == '__main__':
    import unittest
    unittest.main()
