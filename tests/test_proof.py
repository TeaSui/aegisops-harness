"""The proof: the pinned command, JUnit per story, the revert check and `aidlc ci`.

The session that is gated does not choose the command that gates it, a green result is the one just computed (nothing
stored is trusted), and a test that proves nothing about the change fails. Same isolation as test_aidlc.py.
Run: python3 -m unittest tests.test_proof -v
"""
import json
import os
import pathlib
import subprocess
import sys
import tempfile
import unittest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from test_aidlc import Base, aidlc, REVIEW, SHIP, PLAN, SPEC, TASKS  # noqa: E402  (Base carries no test of its own)

ROOT = pathlib.Path(__file__).resolve().parent.parent


def _case_insensitive():
    with tempfile.TemporaryDirectory() as folder:
        (pathlib.Path(folder) / 'A').write_text('x')
        return (pathlib.Path(folder) / 'a').exists()


CASE_INSENSITIVE = _case_insensitive()
RED = sys.executable + ' -c "import sys; sys.exit(1)"'
QUIET = 'PYTHONDONTWRITEBYTECODE=1 '
UNITTEST = QUIET + sys.executable + ' -m unittest discover -s tests -q'
JUNIT_RUN = QUIET + '%s %s -s tests -o ignored/junit.xml' % (sys.executable, ROOT / 'tests' / 'junit_runner.py')
# A stand-in test runner: runs nothing, writes the JUnit report it is told to.
REPORT = sys.executable + ' -c "import pathlib,sys; pathlib.Path(sys.argv[1]).parent.mkdir(parents=True, exist_ok=True); ' \
                          'pathlib.Path(sys.argv[1]).write_text(sys.argv[2])" ignored/junit.xml '
MODEL = 'def refund(amount):\n    return amount\n'
REAL_TEST = '''import sys
import unittest

sys.path.insert(0, 'src')
from refunds.model import refund  # noqa: E402


class RefundTest(unittest.TestCase):
    def test_rfd_1_refund_returns_the_amount(self):
        self.assertEqual(refund(5), 5)
'''
VACUOUS_TEST = '''import unittest


class RefundTest(unittest.TestCase):
    def test_rfd_1_refund_returns_the_amount(self):
        self.assertTrue(True)  # carries the story ID, exercises nothing
'''
EXISTING_TEST = '''import sys
import unittest

sys.path.insert(0, 'src')
import app  # noqa: E402


class ExistingTest(unittest.TestCase):
    def test_rfd_3_existing_value_is_kept(self):
        self.assertEqual(app.x, 1)
'''
THREE_STORIES = SPEC.replace('## Non-Goals', '- [ ] RFD-3: Existing settings keep their value.\n\n## Non-Goals')
THREE_TASKS = TASKS.replace('Covers: RFD-1\n', 'Covers: RFD-1, RFD-3\n')


def junit(*cases):
    """A JUnit report; each case is (name, 'pass' | 'fail' | 'skip')."""
    body = ''
    for name, state in cases:
        inner = {'pass': '', 'fail': '<failure message="x"/>', 'skip': '<skipped/>'}[state]
        body += '<testcase classname="t" name="%s">%s</testcase>' % (name, inner)
    return "'<testsuite>%s</testsuite>'" % body


class ConfigCase(Base):
    """A repository whose default branch (main) already carries the config: the onboarded state."""

    def config_on_main(self, cmd='true', junit='none — fixture has no JUnit writer', **top):
        """Commit .aidlc.json on main. Call before building() leaves main."""
        self.assertEqual(self.git('rev-parse', '--abbrev-ref', 'HEAD'), 'main')
        self.pin(cmd, junit, **top)
        self.commit('config')

    def ready(self, test_text=REAL_TEST, commit=True, spec=None, tasks=None):
        """A branch at `building` with production code and a test, every ticket done (the config is main's)."""
        self.accepted_ready(status='planned')
        self.spec_file('spec.md', spec or SPEC)
        self.spec_file('plan.md', PLAN)
        self.spec_file('tasks.md', tasks or TASKS)
        self.git('checkout', '-q', '-b', 'feat/refunds')
        self.assertEqual(self.cli('advance', 'refunds', 'building')[0], 0)
        self.write('src/refunds/model.py', MODEL)
        self.write('tests/test_refunds.py', test_text)
        if commit:
            self.commit('code')
        for task in ('T1', 'T2'):
            self.assertEqual(self.cli('task-done', 'refunds', task)[0], 0)

    def warns(self, findings):
        return [m for level, m in findings if level == 'WARN']

    def code_status(self):
        return self.git('status', '--porcelain', '--', 'src', 'tests', '.aidlc.json')


class PinnedVerifyTest(ConfigCase):
    """The session that is gated does not choose the command that gates it."""

    def test_verify_without_a_config_is_refused(self):
        self.ready()
        code, out, err = self.cli('verify', 'refunds')
        self.assertEqual(code, 2, out + err)
        self.assertIn('.aidlc.json', err)
        self.assertIn('config init', err)

    def test_a_true_is_not_a_test_run(self):
        self.config_on_main(RED)
        self.ready()
        code, out, err = self.cli('verify', 'refunds', '--cmd', 'true')
        self.assertEqual(code, 2, out + err)
        self.assertIn('pinned', err)
        self.assertEqual(self.cli('verify', 'refunds')[0], 1)        # the pinned command runs, and it is red
        code, out, _ = self.cli('advance', 'refunds', 'verified')
        self.assertEqual(code, 1, out)
        self.assertIn('exited 1', out)

    def test_the_pinned_command_may_be_named(self):
        self.config_on_main('true')
        self.ready()
        self.assertEqual(self.cli('verify', 'refunds', '--cmd', 'true')[0], 0)

    def test_a_branch_cannot_rewrite_the_config(self):
        self.config_on_main(RED)
        self.ready()
        self.pin('true')                                              # the feature branch swaps the exam ...
        self.commit('swap the test command')
        code, out, _ = self.cli('verify', 'refunds')
        self.assertEqual(code, 1, out)                                # ... and still sits main's
        self.assertIn('differs', out)

    def test_a_branch_cannot_delete_the_config(self):
        self.config_on_main(RED)
        self.ready()
        (self.repo / '.aidlc.json').unlink()
        self.commit('drop the config')
        self.assertEqual(self.cli('verify', 'refunds')[0], 1)

    def test_first_config_on_a_branch_is_onboarding_and_says_so(self):
        self.ready()
        self.pin('true')
        code, out, _ = self.cli('verify', 'refunds')
        self.assertEqual(code, 0, out)
        self.assertIn('onboarding', out)
        self.assertTrue(any('onboarding' in w for w in self.warns(aidlc.check(self.spec, 'verified'))))

    def test_the_remote_default_branch_wins_over_the_local_one(self):
        # A session can commit to its local main; it cannot move origin/main without pushing.
        self.config_on_main(RED)
        origin = self.base / 'origin.git'
        subprocess.run(['git', 'init', '-q', '--bare', '-b', 'main', str(origin)], check=True)
        self.git('remote', 'add', 'origin', str(origin))
        self.git('push', '-q', '-u', 'origin', 'main')
        self.pin('true')
        self.commit('local main says true')
        self.ready()
        self.assertEqual(self.cli('verify', 'refunds')[0], 1)

    def test_a_service_config_only_on_the_branch_does_not_replace_the_pin_on_main(self):
        self.config_on_main(RED, revert_check=False)
        self.git('checkout', '-q', '-b', 'feat/pay')
        spec = self.repo / 'services' / 'pay' / 'docs' / 'specs' / 'payouts'
        self.assertEqual(self.cli('init', str(spec), '--key', 'PAY')[0], 0)
        self.write('services/pay/.aidlc.json', json.dumps({'schema': 1, 'verify': {
            'cmd': 'true', 'junit': 'none — fixture', 'revert_check': False}}))
        code, out, err = self.cli('verify', str(spec))
        self.assertEqual(code, 1, out + err)                      # main's command (red) ran, not the branch's `true`
        self.assertIn('pinned command exited 1', out)
        self.assertIn('services/pay/.aidlc.json', out)            # and the ignored file is named

    def test_a_tag_named_like_the_remote_branch_does_not_move_the_trusted_ref(self):
        self.config_on_main(RED, revert_check=False)
        origin = self.base / 'origin.git'
        subprocess.run(['git', 'init', '-q', '--bare', '-b', 'main', str(origin)], check=True)
        self.git('remote', 'add', 'origin', str(origin))
        self.git('push', '-q', '-u', 'origin', 'main')
        self.ready()
        self.pin('true', revert_check=False)
        self.commit('the branch pins true')
        self.git('tag', 'origin/main', 'HEAD')  # git resolves a short `origin/main` to this tag before the remote branch
        self.assertEqual(self.cli('verify', 'refunds')[0], 1)

    def test_a_remote_without_a_resolvable_default_branch_fails_closed(self):
        self.git('branch', '-m', 'trunk')
        origin = self.base / 'origin.git'
        subprocess.run(['git', 'init', '-q', '--bare', '-b', 'trunk', str(origin)], check=True)
        self.git('remote', 'add', 'origin', str(origin))
        self.git('push', '-q', '-u', 'origin', 'trunk')
        self.git('remote', 'set-head', 'origin', '--delete')
        self.git('config', 'init.defaultBranch', 'nothing-like-it')
        self.git('branch', '-m', 'feat/refunds')
        self.git('push', '-q', 'origin', 'feat/refunds')            # the remote has trunk and the branch; no HEAD, no main
        self.git('branch', '-m', 'trunk')
        self.ready()
        self.pin('true')
        code, out, err = self.cli('verify', 'refunds')
        self.assertEqual(code, 1, out + err)
        self.assertIn('default branch', out)
        self.assertIn('set-head', out)

    def test_config_problems_are_findings(self):
        self.ready()
        cases = (('{not json', 'not valid JSON'),
                 (json.dumps({'schema': 1, 'verify': {'junit': 'none — x'}}), 'verify.cmd'),
                 (json.dumps({'schema': 1, 'verify': {'cmd': 'true'}}), 'verify.junit'),
                 (json.dumps({'schema': 1, 'verify': {'cmd': 'true', 'junit': 'none'}}), 'needs a reason'),
                 (json.dumps({'verify': {'cmd': 'true', 'junit': 'none — x'}}), 'schema'),
                 (json.dumps({'schema': 2, 'verify': {'cmd': 'true', 'junit': 'none — x'}}), 'newer'),
                 (json.dumps({'schema': 1, 'verify': {'cmd': 'true', 'junit': 'none — x'}, 'ci': 'off'}), '"ci"'))
        for text, needle in cases:
            self.write('.aidlc.json', text)
            code, out, err = self.cli('verify', 'refunds')
            self.assertEqual(code, 1, (text, out, err))
            self.assertIn(needle, out, text)

    def test_a_service_config_is_used_in_its_own_folder(self):
        service = self.repo / 'services' / 'pay'
        spec = service / 'docs' / 'specs' / 'payouts'
        self.assertEqual(self.cli('init', str(spec), '--key', 'PAY')[0], 0)
        self.write('services/pay/.aidlc.json', json.dumps({'schema': 1, 'verify': {
            'cmd': 'pwd > ignored/where.log', 'junit': 'none — fixture', 'revert_check': False}}))
        (service / 'ignored').mkdir()
        self.write('.aidlc.json', json.dumps({'schema': 1, 'verify': {'cmd': RED, 'junit': 'none — fixture'}}))
        code, out, err = self.cli('verify', str(spec))
        self.assertEqual(code, 0, out + err)
        self.assertEqual((service / 'ignored' / 'where.log').read_text().strip(), str(service))

    def test_config_init_writes_a_valid_file_once(self):
        code, out, err = self.cli('config', 'init', '--cmd', 'npm test', '--junit', 'reports/*.xml')
        self.assertEqual(code, 0, out + err)
        data = json.loads((self.repo / '.aidlc.json').read_text())
        self.assertEqual((data['schema'], data['verify']['cmd'], data['verify']['junit']), (1, 'npm test', 'reports/*.xml'))
        self.assertEqual(self.cli('config', 'init', '--cmd', 'true', '--junit', 'none — x')[0], 2)
        code, out, _ = self.cli('config', 'show')
        self.assertEqual(code, 0, out)
        self.assertIn('npm test', out)
        self.assertIn('onboarding', out)


class JunitPerStoryTest(ConfigCase):
    """A story is traced by a test that ran and passed, not by its ID appearing in a file."""

    def run_report(self, report, **kw):
        self.config_on_main(REPORT + report, junit='ignored/*.xml')
        self.ready(**kw)
        return self.cli('verify', 'refunds')

    def test_an_id_in_a_comment_is_not_traceability(self):
        code, out, _ = self.run_report(junit(('refund works', 'pass')), test_text='# RFD-1: refund a captured payment\n')
        self.assertEqual(code, 1, out)
        self.assertIn('RFD-1 has no passing test in the JUnit results', out)

    def test_a_passing_test_that_names_the_story_traces_it(self):
        code, out, err = self.run_report(junit(('RFD-1 refunds a captured payment', 'pass')),
                                         test_text='# RFD-1: refund a captured payment\n')
        self.assertEqual(code, 0, out + err)

    def test_a_skipped_story_test_does_not_trace_it(self):
        code, out, _ = self.run_report(junit(('RFD-1 refunds', 'skip')), test_text='# RFD-1\n')
        self.assertEqual(code, 1, out)
        self.assertIn('RFD-1 has no passing test', out)

    def test_a_failed_story_test_fails_even_when_the_command_exits_zero(self):
        code, out, _ = self.run_report(junit(('RFD-1 refunds', 'fail')), test_text='# RFD-1\n')
        self.assertEqual(code, 1, out)
        self.assertIn('requirement tests failed: RFD-1', out)

    def test_a_failed_unrelated_test_fails_a_runner_that_ignores_failures(self):
        code, out, _ = self.run_report(junit(('RFD-1 refunds', 'pass'), ('unrelated checkout test', 'fail')),
                                       test_text='# RFD-1\n')
        self.assertEqual(code, 1, out)
        self.assertIn('1 failed test', out)

    def test_a_run_without_its_report_fails(self):
        self.config_on_main('true', junit='ignored/*.xml')            # the runner writes nothing
        self.ready()
        code, out, _ = self.cli('verify', 'refunds')
        self.assertEqual(code, 1, out)
        self.assertIn('matches no report', out)

    def test_the_waiver_is_visible_and_needs_no_report(self):
        self.config_on_main('true', junit='none — the runner cannot write JUnit')
        self.ready()
        code, out, err = self.cli('verify', 'refunds')
        self.assertEqual(code, 0, out + err)
        self.assertIn('the runner cannot write JUnit', out)


class ThreeRunsTest(ConfigCase):
    """The revert check is opt-in: by default one suite run, the pinned command."""

    def bare_config(self, **verify):
        data = {'schema': 1, 'verify': dict({'cmd': UNITTEST, 'junit': 'none — plain unittest writes no JUnit'}, **verify),
                'ci': 'none — the fixture has no CI'}
        self.write('.aidlc.json', json.dumps(data))
        self.commit('config')

    def test_the_revert_check_is_off_unless_the_config_asks(self):
        self.bare_config()
        self.ready(VACUOUS_TEST)
        code, out, err = self.cli('verify', 'refunds')
        self.assertEqual(code, 0, out + err)
        self.assertNotIn('without the production change', out)
        code, out, _ = self.cli('config', 'show')
        self.assertIn('verify.revert_check: False', out)

    def test_an_explicit_true_keeps_the_revert_check(self):
        self.bare_config(revert_check=True)
        self.ready(VACUOUS_TEST)
        code, out, _ = self.cli('verify', 'refunds')
        self.assertEqual(code, 1, out)
        self.assertIn('still passes without the production change', out)

    def test_ci_runs_the_revert_check_only_when_the_base_config_enables_it(self):
        self.bare_config()
        self.ready(VACUOUS_TEST)
        code, out, err = self.cli('ci', '--base', 'main', '--branch', 'feat/refunds', '--require', 'none')
        self.assertEqual(code, 0, out + err)
        self.assertNotIn('without the production change', out)

    def test_config_init_takes_the_unit_command_and_show_prints_it(self):
        code, out, err = self.cli('config', 'init', '--cmd', './gradlew test', '--unit', './gradlew unitTest',
                                  '--junit', 'build/test-results/**/*.xml')
        self.assertEqual(code, 0, out + err)
        data = json.loads((self.repo / '.aidlc.json').read_text())
        self.assertEqual(data['verify']['unit'], './gradlew unitTest')
        self.assertFalse(data['verify']['revert_check'])
        code, out, _ = self.cli('config', 'show')
        self.assertIn('verify.unit: ./gradlew unitTest', out)

    def test_a_blank_unit_command_is_a_config_failure(self):
        self.bare_config(unit='  ')
        code, out, _ = self.cli('config', 'show')
        self.assertEqual(code, 1, out)
        self.assertIn('verify.unit', out)


class RevertCheckTest(ConfigCase):
    """The suite goes red when the production change is taken out, or the tests prove nothing about it."""

    def revert_on_main(self, cmd=UNITTEST, junit='none — plain unittest writes no JUnit'):
        self.config_on_main(cmd, junit, revert_check=True)

    def test_a_real_test_goes_red_without_the_change_and_the_tree_is_restored(self):
        self.revert_on_main()
        self.ready()
        code, out, err = self.cli('verify', 'refunds')
        self.assertEqual(code, 0, out + err)
        self.assertIn('goes red without the production change', out)
        self.assertEqual((self.repo / 'src' / 'refunds' / 'model.py').read_text(), MODEL)
        self.assertEqual(self.code_status(), '')
        self.assertFalse((pathlib.Path(self.git('rev-parse', '--absolute-git-dir')) / 'aidlc-revert-check.json').exists())
        code, out, err = self.cli('advance', 'refunds', 'verified')
        self.assertEqual(code, 0, out + err)

    def test_a_vacuous_test_fails_the_revert_check(self):
        # A test that names the story and exercises nothing is green with or without the change.
        self.revert_on_main()
        self.ready(VACUOUS_TEST)
        code, out, _ = self.cli('verify', 'refunds')
        self.assertEqual(code, 1, out)
        self.assertIn('still passes without the production change', out)
        self.assertEqual(self.code_status(), '')
        code, out, _ = self.cli('advance', 'refunds', 'verified')
        self.assertEqual(code, 1, out)
        self.assertIn('status: building', (self.spec / 'README.md').read_text())

    def test_modified_deleted_and_added_files_are_put_back_as_they_were(self):
        self.write('src/legacy.py', 'old = True\n')
        self.revert_on_main()
        self.accepted_ready(status='planned')
        self.spec_file('plan.md', PLAN)
        self.spec_file('tasks.md', TASKS)
        self.git('checkout', '-q', '-b', 'feat/refunds')
        self.assertEqual(self.cli('advance', 'refunds', 'building')[0], 0)
        self.write('src/app.py', 'x = 2\n')                          # modified
        (self.repo / 'src' / 'legacy.py').unlink()                   # deleted
        self.write('src/refunds/model.py', MODEL)                    # added
        self.write('tests/test_refunds.py', REAL_TEST + '\n\nclass AppTest(unittest.TestCase):\n'
                   '    def test_app_value(self):\n        import app\n        self.assertEqual(app.x, 2)\n')
        self.commit('code')
        code, out, err = self.cli('verify', 'refunds')
        self.assertEqual(code, 0, out + err)
        self.assertIn('3 production file(s)', out)
        self.assertEqual((self.repo / 'src' / 'app.py').read_text(), 'x = 2\n')
        self.assertFalse((self.repo / 'src' / 'legacy.py').exists())
        self.assertEqual((self.repo / 'src' / 'refunds' / 'model.py').read_text(), MODEL)
        self.assertEqual(self.code_status(), '')

    def test_uncommitted_code_is_refused_before_anything_runs(self):
        self.revert_on_main()
        self.ready(commit=False)
        code, out, _ = self.cli('verify', 'refunds')
        self.assertEqual(code, 1, out)
        self.assertIn('commit', out)
        self.assertEqual((self.repo / 'src' / 'refunds' / 'model.py').read_text(), MODEL)

    def test_a_change_without_production_source_is_skipped_with_its_reason(self):
        self.revert_on_main()
        self.ready(commit=False)
        (self.repo / 'src' / 'refunds' / 'model.py').unlink()
        self.write('tests/test_refunds.py', EXISTING_TEST.replace('rfd_3', 'rfd_1'))
        self.commit('a test for existing behaviour')
        code, out, err = self.cli('verify', 'refunds')
        self.assertEqual(code, 0, out + err)
        self.assertIn('no production source', out)

    def test_stories_whose_tests_pass_without_the_change_are_listed(self):
        self.config_on_main(JUNIT_RUN, 'ignored/*.xml', revert_check=True)
        self.ready(spec=THREE_STORIES, tasks=THREE_TASKS, test_text=REAL_TEST)
        self.write('tests/test_existing.py', EXISTING_TEST)
        self.commit('existing behaviour test')
        code, out, err = self.cli('verify', 'refunds')
        self.assertEqual(code, 0, out + err)
        self.assertIn('RFD-3', out)
        self.assertIn('pass without the production change', out)

    def test_a_red_suite_does_not_count_when_no_story_test_depends_on_the_change(self):
        # The suite goes red for another reason (an unrelated test needs the reverted file); the story's own test
        # is vacuous. With JUnit the check is per story, so this does not pass.
        self.config_on_main(JUNIT_RUN, 'ignored/*.xml', revert_check=True)
        self.ready(VACUOUS_TEST, commit=False)
        self.write('tests/test_other.py', REAL_TEST.replace('test_rfd_1_refund_returns_the_amount', 'test_unrelated'))
        self.commit('code')
        code, out, _ = self.cli('verify', 'refunds')
        self.assertEqual(code, 1, out)
        self.assertIn('every criterion test of this spec still passes', out)

    def test_an_interrupted_check_is_healed_by_the_next_command(self):
        self.revert_on_main()
        self.ready()
        git_dir = pathlib.Path(self.git('rev-parse', '--absolute-git-dir'))
        (self.repo / 'src' / 'refunds' / 'model.py').unlink()        # as a killed revert check leaves the tree
        (git_dir / 'aidlc-revert-check.json').write_text(json.dumps({'changes': [['A', 'src/refunds/model.py']]}))
        code, out, err = self.cli('status')
        self.assertEqual(code, 0, out + err)
        self.assertIn('restored', err)
        self.assertEqual((self.repo / 'src' / 'refunds' / 'model.py').read_text(), MODEL)
        self.assertFalse((git_dir / 'aidlc-revert-check.json').exists())

    def test_uncommitted_work_in_a_file_the_check_rewrites_is_refused_not_lost(self):
        # docs/ and names like license_*.py are not code to `code_dirty`: it cannot see an edit there.
        self.write('src/license_check.py', 'rules = 1\n')
        self.revert_on_main()
        self.ready(commit=False)
        self.write('src/license_check.py', 'rules = 2\n')
        self.commit('code')
        self.write('src/license_check.py', 'rules = 3  # unsaved work\n')
        code, out, err = self.cli('verify', 'refunds')
        self.assertEqual(code, 1, out + err)
        self.assertIn('uncommitted', out)
        self.assertIn('src/license_check.py', out)
        self.assertEqual((self.repo / 'src' / 'license_check.py').read_text(), 'rules = 3  # unsaved work\n')

    def test_a_file_the_branch_made_a_symlink_is_never_written_through(self):
        self.write('src/link.py', 'v = 1\n')
        self.write('data/keep.txt', 'keep\n')
        self.revert_on_main()
        self.ready(commit=False)
        (self.repo / 'src' / 'link.py').unlink()
        os.symlink('../data/keep.txt', self.repo / 'src' / 'link.py')
        self.commit('code')
        code, out, err = self.cli('verify', 'refunds')
        self.assertEqual(code, 1, out + err)
        self.assertIn('symbolic link', out)
        self.assertEqual((self.repo / 'data' / 'keep.txt').read_text(), 'keep\n')

    def test_a_killed_check_is_healed_only_for_the_commit_it_ran_on(self):
        self.revert_on_main()
        self.ready()
        git_dir = pathlib.Path(self.git('rev-parse', '--absolute-git-dir'))
        model = self.repo / 'src' / 'refunds' / 'model.py'
        marker = git_dir / 'aidlc-revert-check.json'
        model.write_text('# edited after the interruption, on another commit\n')
        marker.write_text(json.dumps({'head': '0' * 40, 'changes': [['M', 'src/refunds/model.py']]}))
        code, out, err = self.cli('status')
        self.assertEqual(code, 0, out + err)
        self.assertEqual(model.read_text(), '# edited after the interruption, on another commit\n')
        self.assertIn('not touched', err)
        self.assertFalse(marker.exists())
        model.write_text('# base version left by a killed run\n')
        marker.write_text(json.dumps({'head': self.git('rev-parse', 'HEAD'), 'changes': [['M', 'src/refunds/model.py']]}))
        self.assertIn('restored', self.cli('status')[2])
        self.assertEqual(model.read_text(), MODEL)

    def test_a_terminated_check_puts_the_tree_back_and_stops_the_suite(self):
        import signal
        import time
        slow = 'sh -c \'while [ ! -f "$PWD/go.flag" ]; do sleep 0.1; done; sleep 30\''
        self.revert_on_main(slow, 'none — slow fixture writes no JUnit')
        self.ready()
        script = str(pathlib.Path(aidlc.__file__).resolve())
        proc = subprocess.Popen([sys.executable, script, 'verify', 'refunds', '--repo', str(self.repo)],
                                cwd=self.repo, env=dict(os.environ), stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
        model = self.repo / 'src' / 'refunds' / 'model.py'
        for _ in range(100):  # the revert check removes the added file while the suite waits
            if not model.exists():
                break
            time.sleep(0.1)
        self.assertFalse(model.exists(), 'the revert check never started')
        proc.send_signal(signal.SIGTERM)
        proc.communicate(timeout=60)
        self.assertEqual(model.read_text(), MODEL)
        self.assertEqual(self.git('status', '--porcelain', '--', 'src', 'tests'), '')

    @unittest.skipUnless(CASE_INSENSITIVE, 'needs a case-insensitive filesystem (the macOS default)')
    def test_a_case_only_rename_is_restored_not_deleted(self):
        self.write('src/Casey.py', 'v = 1\n')
        self.revert_on_main()
        self.ready(commit=False)
        self.git('mv', 'src/Casey.py', 'src/casey_tmp.py')
        self.git('mv', 'src/casey_tmp.py', 'src/casey.py')
        self.write('src/casey.py', 'v = 2\n')
        self.write('tests/test_refunds.py', REAL_TEST + '\n\nclass CaseyTest(unittest.TestCase):\n'
                   '    def test_casey_value(self):\n        import casey\n        self.assertEqual(casey.v, 2)\n')
        self.commit('code')
        code, out, err = self.cli('verify', 'refunds')
        self.assertEqual(code, 0, out + err)
        self.assertEqual((self.repo / 'src' / 'casey.py').read_text(), 'v = 2\n')

    def test_put_back_removes_deleted_files_before_it_restores_others(self):
        seen = []
        outer = self

        class Repo:
            root = outer.repo

            def git(self, *args):
                seen.append((args, (outer.repo / 'old.py').exists()))
                return subprocess.CompletedProcess(args, 0, '', '')

        (self.repo / 'old.py').write_text('x')
        aidlc._put_back(Repo(), [('A', 'new.py'), ('D', 'old.py')])
        self.assertEqual([exists for _, exists in seen], [False])

    def test_the_reverted_run_does_not_write_bytecode(self):
        cmd = "sh -c 'test -z \"$PYTHONDONTWRITEBYTECODE\"'"            # green only when the variable is unset
        self.revert_on_main(cmd, 'none — shell fixture')
        self.ready()
        code, out, err = self.cli('verify', 'refunds')
        self.assertEqual(code, 0, out + err)                           # red (variable set) then green (unset)


class CiCommandTest(ConfigCase):
    """`aidlc ci` recomputes the proof on the head with the base's config; it never reads a stored log and never
    writes to the spec folder."""

    def reviewed(self, test_text=REAL_TEST):
        """A branch taken to `reviewed` the honest way, everything committed."""
        self.config_on_main(UNITTEST, 'none — plain unittest writes no JUnit', revert_check=True)
        self.ready(test_text)
        code, out, err = self.cli('advance', 'refunds', 'verified')
        self.assertEqual(code, 0, out + err)
        self.spec_file('review.md', REVIEW)
        code, out, err = self.cli('advance', 'refunds', 'reviewed')
        self.assertEqual(code, 0, out + err)
        self.commit('spec files')

    def ci(self, *extra):
        return self.cli('ci', '--base', 'main', '--branch', 'feat/refunds', *extra)

    def snapshot(self):
        files = {p.relative_to(self.repo).as_posix(): p.read_bytes() for p in sorted(self.spec.rglob('*')) if p.is_file()}
        return files, self.git('status', '--porcelain')

    def test_an_honest_branch_passes_and_nothing_is_written(self):
        self.reviewed()
        before = self.snapshot()
        code, out, err = self.ci()
        self.assertEqual(code, 0, out + err)
        self.assertEqual(self.snapshot(), before)
        self.assertIn('gate reviewed passes', out)

    def test_a_typed_review_over_red_tests_fails(self):
        # Everything the files say is green and approved; the suite is red. CI runs the suite.
        self.reviewed()
        self.write('src/refunds/model.py', 'def refund(amount):\n    return 0\n')
        self.commit('break the refund')
        code, out, _ = self.ci()
        self.assertEqual(code, 1, out)
        self.assertIn('the pinned command exited 1', out)

    def test_the_base_config_is_used_not_the_heads(self):
        self.reviewed()
        self.write('src/refunds/model.py', 'def refund(amount):\n    return 0\n')
        self.pin('true')                                              # the head swaps the exam
        self.commit('swap the test command and break the refund')
        code, out, _ = self.ci()
        self.assertEqual(code, 1, out)
        self.assertIn('the pinned command exited 1', out)

    def test_a_vacuous_test_fails_ci_too(self):
        self.config_on_main(UNITTEST, 'none — plain unittest writes no JUnit', revert_check=True)
        self.ready(VACUOUS_TEST)
        code, out, _ = self.ci('--require', 'none')
        self.assertEqual(code, 1, out)
        self.assertIn('still passes without the production change', out)

    def test_four_typed_files_do_not_pass_the_ci_command(self):
        self.config_on_main(UNITTEST, 'none — plain unittest writes no JUnit', revert_check=True)
        self.ready()
        folder = self.repo / 'docs' / 'specs' / 'x'
        folder.mkdir()
        (folder / 'README.md').write_text('---\nstatus: reviewed\nkey: ZZ\nbranch: feat/refunds\n---\n# x\n')
        (folder / 'ship.md').write_text(SHIP)
        (folder / 'review.md').write_text(REVIEW)
        self.commit('typed files')
        code, out, _ = self.ci('--require', 'none')
        self.assertEqual(code, 1, out)
        self.assertIn('docs/specs/x', out)

    def test_no_merge_base_is_a_failure_in_ci_not_a_skip(self):
        # A shallow checkout cannot show what the branch changed; a job that cannot run the revert check
        # must not pass the tests it could not question.
        self.reviewed()
        empty = self.git('hash-object', '-t', 'tree', '/dev/null')
        unrelated = self.git('commit-tree', empty, '-m', 'unrelated history')
        self.git('branch', 'unrelated', unrelated)
        code, out, _ = self.cli('ci', '--base', 'unrelated', '--branch', 'feat/refunds')
        self.assertEqual(code, 1, out)
        self.assertIn('no merge base', out)
        self.assertIn('fetch-depth: 0', out)

    def test_the_summary_says_which_checks_this_job_ran(self):
        self.config_on_main(UNITTEST, 'none — plain unittest writes no JUnit', revert_check=True)
        self.ready()
        summary = self.base / 'summary.md'
        self.ci('--require', 'none', '--summary', str(summary))
        self.assertIn('The suite and the revert check were run', summary.read_text())
        self.cli('ci', '--base', 'main', '--branch', 'chore/other', '--summary', str(summary))  # no spec bound
        tail = summary.read_text().split('## Lifecycle gate')[-1]
        self.assertIn('Only the pinned suite was run', tail)

    def test_a_spec_below_the_required_stage_fails(self):
        self.config_on_main(UNITTEST, 'none — plain unittest writes no JUnit', revert_check=True)
        self.ready()                                                  # stage: building, suite green
        code, out, _ = self.ci()
        self.assertEqual(code, 1, out)
        self.assertIn('needs it at reviewed', out)
        code, out, err = self.ci('--require', 'none')
        self.assertEqual(code, 0, out + err)

    def test_the_base_must_be_a_commit_here(self):
        self.reviewed()
        code, out, err = self.cli('ci', '--base', 'origin/nope', '--branch', 'feat/refunds')
        self.assertEqual(code, 2, out + err)
        self.assertIn('fetch', err)

    def test_a_detached_checkout_works_with_the_branch_named(self):
        self.reviewed()
        self.git('checkout', '-q', '--detach')
        code, out, err = self.ci()
        self.assertEqual(code, 0, out + err)

    def test_a_branch_without_a_spec_still_runs_the_pinned_suite(self):
        self.config_on_main(UNITTEST, 'none — plain unittest writes no JUnit', revert_check=True)
        self.git('checkout', '-q', '-b', 'chore/tidy')
        self.write('tests/test_app.py', EXISTING_TEST)
        self.commit('a test')
        code, out, err = self.cli('ci', '--base', 'main', '--branch', 'chore/tidy')
        self.assertEqual(code, 0, out + err)
        self.assertIn('no spec is bound to chore/tidy', out)
        self.write('tests/test_app.py', EXISTING_TEST.replace('app.x, 1', 'app.x, 2'))
        self.commit('a red test')
        self.assertEqual(self.cli('ci', '--base', 'main', '--branch', 'chore/tidy')[0], 1)

    def test_no_config_anywhere_fails(self):
        self.git('checkout', '-q', '-b', 'chore/tidy')
        code, out, _ = self.cli('ci', '--base', 'main', '--branch', 'chore/tidy')
        self.assertEqual(code, 1, out)
        self.assertIn('.aidlc.json', out)

    def test_the_summary_lists_what_ci_cannot_check(self):
        self.reviewed()
        summary = self.base / 'summary.md'
        self.assertEqual(self.ci('--summary', str(summary))[0], 0)
        text = summary.read_text()
        for needle in ('Lifecycle gate', 'PASS', 'feat/refunds', 'approved_by: Tea (', 'plan_approved_by: Tea (',
                       'review verdict: APPROVE'):
            self.assertIn(needle, text)

    def test_onboarding_is_said_out_loud(self):
        self.accepted_ready(status='planned')                         # main has no config
        self.spec_file('plan.md', PLAN)
        self.spec_file('tasks.md', TASKS)
        self.git('checkout', '-q', '-b', 'feat/refunds')
        self.assertEqual(self.cli('advance', 'refunds', 'building')[0], 0)
        self.pin(UNITTEST, revert_check=True)
        self.write('src/refunds/model.py', MODEL)
        self.write('tests/test_refunds.py', REAL_TEST)
        self.commit('code and the first config')
        summary = self.base / 'summary.md'
        code, out, err = self.ci('--require', 'none', '--summary', str(summary))
        self.assertEqual(code, 0, out + err)
        self.assertIn('ONBOARDING', summary.read_text())


class CiPackagingTest(Base):
    def test_the_action_runs_the_ci_command(self):
        action = (ROOT / '.github' / 'actions' / 'aidlc-gate' / 'action.yml').read_text()
        self.assertIn('using: composite', action)
        self.assertIn('scripts/aidlc.py" ci', action)
        self.assertIn('GITHUB_STEP_SUMMARY', action)

    def test_this_repository_runs_its_own_gate_on_pull_requests(self):
        workflow = (ROOT / '.github' / 'workflows' / 'ci.yml').read_text()
        self.assertIn('uses: ./.github/actions/aidlc-gate', workflow)
        self.assertIn('fetch-depth: 0', workflow)
        self.assertIn('github.event.pull_request.head.sha', workflow)
        config = json.loads((ROOT / '.aidlc.json').read_text())
        self.assertEqual(config['schema'], 1)
        self.assertIn('junit_runner.py', config['verify']['cmd'])
        self.assertNotIn('none', config['verify']['junit'])           # this repository does not waive its own rule
        self.assertNotIn('ci', config)


if __name__ == '__main__':
    unittest.main()
