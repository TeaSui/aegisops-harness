"""hooks/integrate-gate.py: `gh pr merge` is blocked while the branch's active spec has not passed the `integrated` gate."""
import json
import os
import pathlib
import subprocess
import sys
import tempfile
import unittest

ROOT = pathlib.Path(__file__).resolve().parent.parent
PLUGIN = ROOT / 'plugins' / 'aegisops-harness'
HOOK = PLUGIN / 'hooks' / 'integrate-gate.py'
GIT_ENV = {'GIT_CONFIG_GLOBAL': os.devnull, 'GIT_CONFIG_NOSYSTEM': '1', 'GIT_AUTHOR_NAME': 't',
           'GIT_AUTHOR_EMAIL': 't@e', 'GIT_COMMITTER_NAME': 't', 'GIT_COMMITTER_EMAIL': 't@e'}


class ShipGateTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        base = pathlib.Path(self.tmp.name)
        self.home, self.repo = base / 'home', base / 'repo'
        self.home.mkdir()
        self.repo.mkdir()
        self.git('init', '-q', '-b', 'main')
        (self.repo / 'a.txt').write_text('x')
        self.git('add', '-A')
        self.git('commit', '-qm', 'base')
        self.git('checkout', '-qb', 'feat/refunds')
        # A fake gh: `gh pr view 42 …` prints the head branch; `gh pr checks` fails (no PR) so gates fall back.
        self.gh = base / 'gh'
        self.gh.write_text('#!/bin/sh\ncase "$*" in\n  *"pr view 42"*) echo feat/refunds ;;\n'
                           '  *"pr view 7"*) echo feat/other ;;\n  *) exit 1 ;;\nesac\n')
        self.gh.chmod(0o755)

    def tearDown(self):
        self.tmp.cleanup()

    def git(self, *args):
        subprocess.run(['git', *args], cwd=self.repo, check=True, capture_output=True, env={**os.environ, **GIT_ENV})

    def spec(self, status, branch='feat/refunds', slug='refunds'):
        folder = self.repo / 'docs' / 'specs' / slug
        folder.mkdir(parents=True, exist_ok=True)
        (folder / 'README.md').write_text(f'---\nstatus: {status}\nkey: RFD\nbranch: {branch}\n---\n# Refunds\n')
        return folder

    def run_hook(self, command, env=None):
        payload = {'session_id': 's1', 'cwd': str(self.repo), 'tool_name': 'Bash', 'tool_input': {'command': command}}
        clean = {k: v for k, v in os.environ.items() if not k.startswith('AEGISOPS_HARNESS_')}
        full_env = {**clean, **GIT_ENV, 'HOME': str(self.home), 'AIDLC_GH': str(self.gh), **(env or {})}
        return subprocess.run([sys.executable, str(HOOK)], input=json.dumps(payload), env=full_env,
                              capture_output=True, text=True, timeout=60)

    def run_tool(self, tool, tool_input):
        payload = {'session_id': 's1', 'cwd': str(self.repo), 'tool_name': tool, 'tool_input': tool_input}
        clean = {k: v for k, v in os.environ.items() if not k.startswith('AEGISOPS_HARNESS_')}
        return subprocess.run([sys.executable, str(HOOK)], input=json.dumps(payload), capture_output=True, text=True,
                              timeout=60, env={**clean, **GIT_ENV, 'HOME': str(self.home), 'AIDLC_GH': str(self.gh)})

    def test_eta_8_proof_e_the_api_form_is_gated_like_gh_pr_merge(self):
        self.spec('verified')
        for command in ('gh api -X PUT repos/o/r/pulls/42/merge',
                        'gh api --method PUT /repos/o/r/pulls/42/merge -f merge_method=squash',
                        'curl -X PUT https://api.github.com/repos/o/r/pulls/42/merge'):
            result = self.run_hook(command)
            self.assertEqual(result.returncode, 2, command)
            self.assertIn('integrated', result.stderr)
        self.assertEqual(self.run_hook('gh api repos/o/r/pulls/42/merge').returncode, 0)       # a read: "is it merged?"
        self.assertEqual(self.run_hook('gh api -X PUT repos/o/r/pulls/7/merge').returncode, 0)  # a branch with no spec

    def test_eta_8_a_mention_of_a_merge_is_not_a_merge(self):
        self.spec('verified')
        for command in ('echo "then gh pr merge --squash"', "grep -rn 'run gh pr merge' docs",
                        'git commit -m "docs: gh pr merge waits for the integrated gate"',
                        'cat > howto.md <<EOF\ngh pr merge 42 --squash\nEOF'):
            self.assertEqual(self.run_hook(command).returncode, 0, command)
        for command in ('if true; then gh pr merge 42 --squash; fi', 'chronic gh pr merge 42 --squash'):
            result = self.run_hook(command)
            self.assertEqual(result.returncode, 2, command)
            self.assertIn('integrated', result.stderr)

    def test_eta_8_two_merges_in_one_command_are_refused_not_half_checked(self):
        self.spec('verified')
        result = self.run_hook('gh pr merge 7 && gh pr merge 42')
        self.assertEqual(result.returncode, 2)
        self.assertIn('one merge per command', result.stderr)

    def test_eta_8_an_mcp_merge_is_gated(self):
        self.spec('verified')
        args = {'owner': 'o', 'repo': 'r', 'pullNumber': 42}
        for tool in ('mcp__github__merge_pull_request', 'mcp__plugin_engineering_github__merge_pull_request',
                     'mcp__github__enable_pr_auto_merge'):
            result = self.run_tool(tool, args)
            self.assertEqual(result.returncode, 2, tool)
            self.assertIn('integrated', result.stderr)
        self.assertEqual(self.run_tool('mcp__github__merge_pull_request', dict(args, pullNumber=7)).returncode, 0)
        self.assertEqual(self.run_tool('mcp__github__pull_request_read', args).returncode, 0)

    def test_eta_8_a_pr_that_cannot_be_resolved_is_judged_by_the_checked_out_branch(self):
        # No gh (a cloud session): the number cannot be turned into a branch. The session sits on the branch it merges.
        self.spec('verified')
        result = self.run_tool('mcp__github__merge_pull_request', {'owner': 'o', 'repo': 'r', 'pullNumber': 99})
        self.assertEqual(result.returncode, 2, result.stderr)
        self.assertIn('could not be resolved', result.stderr)
        self.assertEqual(self.run_hook('gh pr merge 99').returncode, 2)
        self.git('checkout', '-q', 'main')                             # a checkout with no spec bound to it
        self.assertEqual(self.run_tool('mcp__github__merge_pull_request', {'pullNumber': 99}).returncode, 0)

    def test_merge_of_a_branch_whose_spec_is_not_integrated_is_blocked(self):
        self.spec('verified')
        result = self.run_hook('gh pr merge --squash')
        self.assertEqual(result.returncode, 2, result.stderr)
        self.assertIn('docs/specs/refunds', result.stderr)
        self.assertIn('integrated', result.stderr)
        self.assertIn('integrate.md', result.stderr)

    def test_integrated_status_alone_is_not_enough(self):
        # The gate re-checks the evidence; a README that only claims `integrated` does not merge.
        self.spec('integrated')
        self.assertEqual(self.run_hook('gh pr merge --squash').returncode, 2)

    def test_pr_number_resolves_to_its_head_branch(self):
        self.spec('executing')
        self.assertEqual(self.run_hook('gh pr merge 42 --merge').returncode, 2)
        self.assertEqual(self.run_hook('gh pr merge 7 --merge').returncode, 0)

    def test_branch_without_a_spec_is_not_gated(self):
        self.spec('executing', branch='feat/elsewhere')
        self.assertEqual(self.run_hook('gh pr merge').returncode, 0)

    def test_other_commands_and_finished_specs_pass(self):
        self.spec('executing', slug='other')
        self.assertEqual(self.run_hook('gh pr view 42').returncode, 0)
        self.assertEqual(self.run_hook('git status').returncode, 0)

    def test_off_switch(self):
        self.spec('verified')
        self.assertEqual(self.run_hook('gh pr merge', {'AEGISOPS_HARNESS_INTEGRATE_GATE': 'off'}).returncode, 0)

    def test_bad_input_fails_open(self):
        result = subprocess.run([sys.executable, str(HOOK)], input='nope', capture_output=True, text=True,
                                env={**os.environ, 'HOME': str(self.home)})
        self.assertEqual(result.returncode, 0)



# End-to-end cases on a spec that really went through the lifecycle (builders from test_aidlc).
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from test_aidlc import Base as LifecycleBase  # noqa: E402


class ShipGateLifecycleTest(LifecycleBase):
    def merge(self, command='gh pr merge --squash', env=None):
        payload = {'tool_name': 'Bash', 'cwd': str(self.repo), 'tool_input': {'command': command}}
        return subprocess.run([sys.executable, str(HOOK)], input=json.dumps(payload), capture_output=True, text=True,
                              timeout=120, env={**os.environ, **(env or {})})

    def integrated(self):
        self.integrated_ready()
        self.git('add', '-A')
        self.git('commit', '-qm', 'refunds')
        code, out, err = self.cli('advance', 'refunds', 'integrated')
        self.assertEqual(code, 0, out + err)
        self.git('add', '-A')
        self.git('commit', '-qm', 'ship record')

    def test_integrated_spec_merges(self):
        self.integrated()
        result = self.merge()
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_an_integrated_spec_is_re_checked_at_merge_time(self):
        # A review reopened after shipping must not merge; code drift is `aidlc ci`'s job (it recomputes the proof).
        self.integrated()
        review = self.spec / 'review.md'
        review.write_text(review.read_text().replace('Verdict: APPROVE', 'Verdict: REQUEST_CHANGES'))
        self.git('commit', '-qam', 'review reopened')
        result = self.merge()
        self.assertEqual(result.returncode, 2)
        self.assertIn('docs/specs/refunds', result.stderr)

    def test_a_spec_left_in_a_removed_side_state_blocks_the_merge_of_its_branch(self):
        self.integrated_ready()
        readme = self.repo / 'docs' / 'specs' / 'refunds' / 'README.md'
        import re
        readme.write_text(re.sub(r'status: \w+', 'status: abandoned', readme.read_text(), count=1))  # a side state of 8.2.1
        self.git('commit', '-qam', 'abandon')
        result = self.merge()
        self.assertEqual(result.returncode, 2)
        self.assertIn('abandoned is not an AIDLC stage', result.stderr)

    def test_merging_another_branch_checks_that_branch(self):
        # H3: from main, `gh pr merge feat/refunds` must evaluate the spec on feat/refunds, not main's tree.
        self.tasks_done()
        self.git('add', '-A')
        self.git('commit', '--allow-empty', '-qm', 'refunds wip')
        self.git('checkout', '-q', 'main')
        result = self.merge('gh pr merge feat/refunds --squash')
        self.assertEqual(result.returncode, 2, result.stderr)
        self.assertIn('docs/specs/refunds', result.stderr)
        self.assertEqual(self.git('worktree', 'list').count('\n'), 0)  # the temporary worktree is gone

    def test_non_literal_target_is_blocked(self):
        self.integrated()
        result = self.merge('PR=42; gh pr merge "$PR" --squash')
        self.assertEqual(result.returncode, 2)
        self.assertIn('literal', result.stderr)


AIDLC = 'python3 "/plugins/aegisops-harness/scripts/aidlc.py"'


def typed(name, args=''):
    text = (f'<command-message>aegisops-harness:{name}</command-message>\n'
            f'<command-name>/aegisops-harness:{name}</command-name>\n<command-args>{args}</command-args>')
    return {'type': 'user', 'message': {'role': 'user', 'content': text}}


class ApproveGuardTest(ShipGateTest):
    """The model does not record a person's approval: `aidlc approve` passes only when the user typed it."""

    def approve(self, command, entries=None):
        payload = {'session_id': 's1', 'cwd': str(self.repo), 'tool_name': 'Bash', 'tool_input': {'command': command}}
        if entries is not None:
            transcript = self.repo.parent / 'transcript.jsonl'
            transcript.write_text('\n'.join(json.dumps(e) for e in entries) + '\n')
            payload['transcript_path'] = str(transcript)
        clean = {k: v for k, v in os.environ.items() if not k.startswith('AEGISOPS_HARNESS_')}
        return subprocess.run([sys.executable, str(HOOK)], input=json.dumps(payload), capture_output=True, text=True,
                              timeout=60, env={**clean, **GIT_ENV, 'HOME': str(self.home), 'AIDLC_GH': str(self.gh)})

    def test_the_model_cannot_record_an_approval_nobody_typed(self):
        entries = [typed('aidlc', 'Add refunds to the wallet.')]
        for text in (AIDLC + ' approve refunds', AIDLC + ' approve refunds --by Tea', AIDLC + ' approve refunds --plan',
                     'bash -c \'' + AIDLC + ' approve refunds\'', 'env X=1 ' + AIDLC + ' approve refunds',
                     'python3 /p/scripts/aidlc.py --repo . approve refunds'):
            self.assertEqual(self.approve(text, entries).returncode, 2, text)
        self.assertIn('/aegisops-harness:approve refunds', self.approve(AIDLC + ' approve refunds', entries).stderr)
        self.assertEqual(self.approve('echo "aidlc.py approve refunds"', entries).returncode, 0)
        self.assertEqual(self.approve(AIDLC + ' status', entries).returncode, 0)

    def test_the_model_cannot_invoke_the_approve_skill(self):
        """Skills are model-invocable, so the Skill tool must refuse `approve`: a person's sign-off is typed, never invoked."""
        def skill(name):
            payload = {'session_id': 's1', 'cwd': str(self.repo), 'tool_name': 'Skill', 'tool_input': {'skill': name}}
            clean = {k: v for k, v in os.environ.items() if not k.startswith('AEGISOPS_HARNESS_')}
            return subprocess.run([sys.executable, str(HOOK)], input=json.dumps(payload), capture_output=True, text=True,
                                  timeout=60, env={**clean, **GIT_ENV, 'HOME': str(self.home), 'AIDLC_GH': str(self.gh)})
        for name in ('aegisops-harness:approve', 'approve', 'aegisops-harness:Approve'):
            result = skill(name)
            self.assertEqual(result.returncode, 2, name)
            self.assertIn('/aegisops-harness:approve', result.stderr)
        for name in ('aegisops-harness:specify', 'aegisops-harness:execute', 'code-review'):
            self.assertEqual(skill(name).returncode, 0, name)

    def test_a_bare_approve_or_an_unknown_option_before_it_is_still_a_refused_approval(self):
        entries = [typed('aidlc', 'Add refunds.')]
        for text in (AIDLC + ' approve', AIDLC + ' approve --plan',
                     'python3 /p/scripts/aidlc.py --timeout 5 approve refunds',
                     'python3 /p/scripts/aidlc.py --json --repo . approve other'):
            self.assertEqual(self.approve(text, entries).returncode, 2, text)
        typed_bare = [typed('approve', '')]
        self.assertEqual(self.approve(AIDLC + ' approve', typed_bare).returncode, 2)  # no slug: nothing approved by name

    def test_the_users_own_command_authorises_it(self):
        entries = [typed('aidlc', 'Add refunds.'), typed('approve', 'refunds')]
        self.assertEqual(self.approve(AIDLC + ' approve refunds', entries).returncode, 0)
        self.assertEqual(self.approve(AIDLC + ' approve docs/specs/refunds --by Tea', entries).returncode, 0)
        self.assertEqual(self.approve(AIDLC + ' approve payouts', entries).returncode, 2)  # another spec than typed
        self.assertEqual(self.approve(AIDLC + ' approve refunds', entries + [typed('build', 'refunds')]).returncode, 2)

    @staticmethod
    def answered(question, answer, call='q1', tool='AskUserQuestion'):
        """The two transcript entries of one question: the model's call and the user's answer (the tool result)."""
        text = (f'Your questions have been answered: "{question}"="{answer}". '
                'You can now continue with these answers in mind.')
        return [{'type': 'assistant', 'message': {'role': 'assistant', 'content': [
                    {'type': 'tool_use', 'id': call, 'name': tool, 'input': {}}]}},
                {'type': 'user', 'message': {'role': 'user', 'content': [
                    {'type': 'tool_result', 'tool_use_id': call, 'content': text}]}}]

    def test_the_users_answer_to_the_approval_question_authorises_it_once(self):
        start = typed('aidlc', 'Add refunds to the wallet.')
        spec = self.answered('Approve spec refunds as written?', 'Approve spec as written (Recommended)', 'q1')
        self.assertEqual(self.approve(AIDLC + ' approve refunds', [start, *spec]).returncode, 0)
        # the same answer is spent: a later approval of the same spec needs a new one
        self.assertEqual(self.approve(AIDLC + ' approve refunds', [start, *spec]).returncode, 2)
        again = self.answered('Approve spec refunds as written?', 'Approve spec as written', 'q2')
        self.assertEqual(self.approve(AIDLC + ' approve refunds', [start, *spec, *again]).returncode, 0)
        # another spec, a plan from a spec answer, and a "change" answer are not approvals
        fresh = self.answered('Approve spec payouts as written?', 'Approve spec as written (Recommended)', 'q3')
        self.assertEqual(self.approve(AIDLC + ' approve refunds', [start, *fresh]).returncode, 2)
        self.assertEqual(self.approve(AIDLC + ' approve payouts --plan', [start, *fresh]).returncode, 2)
        change = self.answered('Approve spec orders as written?', 'Change something first', 'q4')
        self.assertEqual(self.approve(AIDLC + ' approve orders', [start, *change]).returncode, 2)
        plan = self.answered('Approve plan orders as written?', 'Approve plan as written (Recommended)', 'q5')
        self.assertEqual(self.approve(AIDLC + ' approve orders --plan', [start, *plan]).returncode, 0)

    def test_only_an_ask_user_question_result_counts_and_the_slug_must_match_exactly(self):
        start = typed('aidlc', 'Add pay.')
        # the same text echoed by another tool (a file, a command, a web page) is not the user
        echoed = self.answered('Approve spec pay as written?', 'Approve spec as written', 'e1', tool='Bash')
        self.assertEqual(self.approve(AIDLC + ' approve pay', [start, *echoed]).returncode, 2)
        # the user approved pay-v2, which is another spec than pay
        other = self.answered('Approve spec pay-v2 as written?', 'Approve spec as written (Recommended)', 'e2')
        self.assertEqual(self.approve(AIDLC + ' approve pay', [start, *other]).returncode, 2)
        self.assertEqual(self.approve(AIDLC + ' approve pay-v2', [start, *other]).returncode, 0)
        punctuated = self.answered('Approve spec refunds: the refund flow, as written?', 'Approve spec as written', 'e3')
        self.assertEqual(self.approve(AIDLC + ' approve refunds', [start, *punctuated]).returncode, 0)

    def test_an_approval_that_cannot_be_marked_spent_is_not_granted(self):
        start = typed('aidlc', 'Add pay.')
        asked = self.answered('Approve spec pay as written?', 'Approve spec as written (Recommended)', 'u1')
        transcript = self.repo.parent / 'transcript.jsonl'
        transcript.write_text('\n'.join(json.dumps(e) for e in [start, *asked]) + '\n')
        blocked_home = self.repo.parent / 'home-is-a-file'
        blocked_home.write_text('x')  # HOME/.claude cannot be created below a file
        payload = {'session_id': 's9', 'cwd': str(self.repo), 'tool_name': 'Bash', 'transcript_path': str(transcript),
                   'tool_input': {'command': AIDLC + ' approve pay'}}
        clean = {k: v for k, v in os.environ.items() if not k.startswith('AEGISOPS_HARNESS_')}
        result = subprocess.run([sys.executable, str(HOOK)], input=json.dumps(payload), capture_output=True, text=True,
                                timeout=60, env={**clean, **GIT_ENV, 'HOME': str(blocked_home), 'AIDLC_GH': str(self.gh)})
        self.assertEqual(result.returncode, 2)

    def test_a_plan_approval_is_its_own_typed_command(self):
        self.assertEqual(self.approve(AIDLC + ' approve refunds --plan', [typed('approve', 'refunds')]).returncode, 2)
        self.assertEqual(self.approve(AIDLC + ' approve refunds --plan', [typed('approve', 'refunds --plan')]).returncode, 0)

    def test_delegated_only_when_the_request_handed_the_decisions_over(self):
        result = self.approve(AIDLC + ' approve refunds --delegated', [typed('aidlc', 'Add refunds to the wallet.')])
        self.assertEqual(result.returncode, 2)
        self.assertIn('did not hand the decisions over', result.stderr)
        for request in ('Add refunds end to end, do not ask.', 'Add refunds without asking me anything.'):
            self.assertEqual(self.approve(AIDLC + ' approve refunds --delegated', [typed('aidlc', request)]).returncode, 0)
        status_line = self.approve(AIDLC + ' approve refunds --delegated', [typed('aidlc', 'Status: ready-for-agent\nAdd refunds')])
        self.assertEqual(status_line.returncode, 2)  # since 9.1.0 only words in the request hand the decisions over
        self.assertEqual(self.approve(AIDLC + ' approve refunds --delegated', []).returncode, 2)  # no request to read
        self.assertEqual(self.approve(AIDLC + ' approve refunds --delegated').returncode, 2)       # no transcript

    def test_it_can_be_switched_off(self):
        payload = {'tool_name': 'Bash', 'cwd': str(self.repo), 'tool_input': {'command': AIDLC + ' approve refunds'}}
        result = subprocess.run([sys.executable, str(HOOK)], input=json.dumps(payload), capture_output=True, text=True,
                                env={**os.environ, 'AEGISOPS_HARNESS_APPROVE_GUARD': 'off', 'HOME': str(self.home)})
        self.assertEqual(result.returncode, 0)


if __name__ == '__main__':
    unittest.main()
