"""Tests for scripts/aidlc.py, the AIDLC lifecycle engine (the stage skills).

Every git call runs with GIT_CONFIG_GLOBAL=/dev/null and GIT_CONFIG_NOSYSTEM=1, HOME is a temp folder and
AIDLC_GH points at a missing or fake `gh`, so the real user config, state and GitHub are never touched.
Run: python3 -m unittest discover -s tests -v
"""
import contextlib
import importlib.util
import io
import json
import os
import pathlib
import re
import subprocess
import sys
import tempfile
import unittest
from unittest import mock

ROOT = pathlib.Path(__file__).resolve().parent.parent
PLUGIN = ROOT / 'plugins' / 'aegisops-harness'


def load(name, rel):
    spec = importlib.util.spec_from_file_location(name, PLUGIN / rel)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


aidlc = load('aidlc', 'scripts/aidlc.py')

SPEC = """# SPEC: Refunds

## Goal
Support staff refund a captured payment so that the customer is paid back.

## Context
- Payments are captured through the PSP; refunds go back through it.
- Assumption: one currency per payment (no source)

## Constraints
- A refund never exceeds the captured amount.

### Security
Refunds move money: authorization by role; amounts validated server side.

## Acceptance Criteria
- [ ] RFD-1: A support agent refunds a captured payment in full; test_refund_full shows the payer is paid back.
- [ ] RFD-2: Refunds are visible within 60 s (Verify: check — k6 run load/refund-visibility.js)

## Non-Goals
- Partial refunds.
"""
LEGACY_SPEC = """# Refunds

## Problem Statement
Support cannot refund captured payments.

## Solution
A refund endpoint that returns the money to the payer.

## User Stories
1. As support staff, I want to refund a captured payment, so that the customer is paid back.
2. As support staff, I want refunds visible within 60 s (Verify: check — k6 run load/refund-visibility.js)

## Implementation Decisions
### Security
Refunds move money: authorization by role; amounts validated server side.

## Testing Decisions
One unit test per story.

## Out of Scope
Partial refunds.
"""
TASKS = """# Plan

## T1: Refund model
Blocked by: none
Covers: RFD-1
Status: ready-for-agent
Test: true
Files: src/refunds/model.py (new)
- [x] a full refund returns the captured amount

## T2: Load test
Blocked by: T1
Covers: RFD-2
Status: ready-for-agent
Test: true
Files: load/refund-visibility.js (new)
- [x] p95 visibility <= 60 s
"""
PLAN = """# PLAN: Refunds

## Approach
One refund service behind the console; the PSP call is idempotent.

## Trade-offs
- Refund in the console vs a batch job: the console keeps a person in the loop; a batch job is faster to build but unsafe.

## Files Affected
- src/refunds/model.py (new)
- load/refund-visibility.js (new)

## Sequencing
Model first (T1), then the load test (T2).
"""
REVIEW = """---
round: 1
---
## Checklist
- acceptance: pass — RFD-1 walked against src/refunds/model.py, RFD-2 by the load test
- standards: pass — no violation
- tests: pass — the refund test asserts the returned amount
- security: n.a. — the diff touches no trust boundary

## Findings
- [x] R1 (blocker): src/refunds/model.py:3 — over-capture accepted — fixed: guard added in 4f2a1c
- [x] R2 (nit): src/refunds/model.py:9 — rename amt — cleared: matches the PSP field name

Verdict: APPROVE
"""
SHIP = """---
decision: GO
version: n/a — internal service
---
## Checks
- CI: green

## Rollback
Revert the merge commit.

## Post-release verification
Smoke test the refund endpoint.

## Learn
- Spec accurate? Yes.
- Plan missed trade-offs? No.
- Wrong done-checks? None.
- Rule, skill or test worth capturing? A concurrency test for refunds.
- What next? Partial refunds.
"""
ENV = {'GIT_CONFIG_GLOBAL': os.devnull, 'GIT_CONFIG_NOSYSTEM': '1',
       'GIT_AUTHOR_NAME': 't', 'GIT_AUTHOR_EMAIL': 't@example.com',
       'GIT_COMMITTER_NAME': 't', 'GIT_COMMITTER_EMAIL': 't@example.com'}


def doc_blocks():
    """{spec.md, plan.md, tasks.md, review.md, ship.md: the example block each stage skill carries}."""
    kinds = (('# SPEC', 'spec.md'), ('# PLAN', 'plan.md'), ('## T1', 'tasks.md'), ('---\nround', 'review.md'),
             ('---\ndecision', 'ship.md'))
    blocks = {}
    for stage in ('spec', 'plan', 'review', 'ship'):
        text = (PLUGIN / 'skills' / stage / 'SKILL.md').read_text()
        for block in re.findall(r'^```markdown\n(.*?)^```', text, re.M | re.S):
            for start, name in kinds:
                if block.startswith(start):
                    blocks.setdefault(name, block)
    return blocks


class Base(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.base = pathlib.Path(tmp.name).resolve()
        self.home, self.repo = self.base / 'home', self.base / 'repo'
        self.home.mkdir()
        self.repo.mkdir()
        patcher = mock.patch.dict(os.environ, {**ENV, 'HOME': str(self.home), 'AIDLC_GH': str(self.base / 'no-gh')})
        patcher.start()
        self.addCleanup(patcher.stop)
        cwd = os.getcwd()
        os.chdir(self.repo)
        self.addCleanup(os.chdir, cwd)
        self.git('init', '-q', '-b', 'main')
        self.write('.gitignore', 'ignored/\n*.log\n')
        self.write('src/app.py', 'x = 1\n')
        self.git('add', '-A')
        self.git('commit', '-qm', 'base')
        self.spec = self.repo / 'docs' / 'specs' / 'refunds'

    # helpers -------------------------------------------------------------------------------------------------
    def git(self, *args):
        return subprocess.run(['git', *args], cwd=self.repo, check=True, capture_output=True, text=True).stdout.strip()

    def commit(self, message='work'):
        self.git('add', '-A')
        self.git('commit', '-qm', message)

    def write(self, rel, text):
        path = self.repo / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text)
        return path

    def spec_file(self, name, text, spec=None):
        path = (spec or self.spec) / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text)
        return path

    def readme(self, spec=None, body='# refunds\n', **meta):
        fields = {'status': 'proposed', 'key': 'RFD', 'security': 'required', 'contract': 'none',
                  'approved_by': 'Tea (2026-11-19)', 'plan_approved_by': 'Tea (2026-11-19)', 'updated': '2026-11-19'}
        fields.update(meta)
        text = '---\n' + ''.join(f'{k}: {v}\n' for k, v in fields.items() if v is not None) + '---\n' + body
        return self.spec_file('README.md', text, spec)

    def cli(self, *argv):
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = aidlc.main([str(a) for a in argv])
        return code, out.getvalue(), err.getvalue()

    def cli_json(self, *argv):
        code, out, err = self.cli(*argv, '--json')
        try:
            return code, json.loads(out)
        except ValueError:
            self.fail(f'not JSON: {out!r} {err!r}')

    def pin(self, cmd='true', junit='none — the fixture runner writes no JUnit', revert_check=False, **top):
        """Write the repository config (.aidlc.json) in the working tree. With none on main this is onboarding mode,
        which the engine accepts with a warning; reading it from the default branch is tested in test_proof.py."""
        config = {'schema': 1, 'verify': {'cmd': cmd, 'junit': junit, 'revert_check': revert_check},
                  'ci': 'none — the fixture has no CI'}
        config.update(top)
        return self.write('.aidlc.json', json.dumps(config, indent=2) + '\n')

    def verify(self, cmd='true', junit=None, as_json=False, **config):
        """Pin `cmd` (and a JUnit glob) and run `aidlc verify`: the command is the config's, not an argument."""
        if junit:
            config['junit'] = junit
        self.pin(cmd, **config)
        return (self.cli_json if as_json else self.cli)('verify', 'refunds')

    def fails(self, findings):
        return [m for level, m in findings if level == 'FAIL']

    def assertFails(self, findings, needle):
        failures = self.fails(findings)
        self.assertTrue(any(needle in m for m in failures), f'{needle!r} not in {failures}')

    def assertPasses(self, findings):
        self.assertEqual(self.fails(findings), [])

    # stage builders ------------------------------------------------------------------------------------------
    def accepted_ready(self, **meta):
        if meta.get('contract') == 'external':
            meta.setdefault('contract_origin', 'confluence 123')
        self.readme(**meta)
        self.spec_file('spec.md', SPEC)

    def planned_ready(self):
        self.accepted_ready(status='accepted')
        self.spec_file('plan.md', PLAN)
        self.spec_file('tasks.md', TASKS)

    def building(self):
        self.planned_ready()
        self.readme(status='planned')
        self.git('checkout', '-q', '-b', 'feat/refunds')
        code, out, err = self.cli('advance', 'refunds', 'building')
        self.assertEqual(code, 0, out + err)

    def verified_ready(self):
        """Building, code written and committed, every ticket done; the pinned command is `true`."""
        self.building()
        self.write('src/refunds/model.py', 'def refund(amount):\n    return amount\n')
        self.write('tests/test_refunds.py', '# RFD-1: refund a captured payment\n')
        self.write('load/refund-visibility.js', 'export default function () {}\n')
        self.pin()
        self.commit('code')
        self.assertEqual(self.cli('task-done', 'refunds', 'T1')[0], 0)
        self.assertEqual(self.cli('task-done', 'refunds', 'T2')[0], 0)

    def reviewed_ready(self):
        self.verified_ready()
        code, out, err = self.cli('advance', 'refunds', 'verified')
        self.assertEqual(code, 0, out + err)
        self.spec_file('review.md', REVIEW)

    def shipped_ready(self):
        self.reviewed_ready()
        code, out, err = self.cli('advance', 'refunds', 'reviewed')
        self.assertEqual(code, 0, out + err)
        self.spec_file('ship.md', SHIP)

    def fake_gh(self, output, code=0):
        gh = self.base / 'fake-gh'
        gh.write_text('#!/bin/sh\necho "$@" >> "$AIDLC_FAKE_LOG"\nprintf \'%s\' "$AIDLC_FAKE_OUT"\nexit '
                      + str(code) + '\n')
        os.environ['AIDLC_FAKE_LOG'] = str(self.base / 'gh-calls.log')
        gh.chmod(0o755)
        os.environ['AIDLC_GH'] = str(gh)
        os.environ['AIDLC_FAKE_OUT'] = output


class DocContractTest(Base):
    def test_the_skill_examples_pass_their_own_parsers(self):
        blocks = doc_blocks()
        self.assertTrue({'spec.md', 'plan.md', 'tasks.md', 'review.md', 'ship.md'} <= set(blocks), set(blocks))
        stories, findings = aidlc.parse_spec(blocks['spec.md'], 'spec.md', 'RFD')
        self.assertEqual(self.fails(findings) + self.fails(aidlc.spec_findings(blocks['spec.md'], 'spec.md', stories)), [])
        self.assertTrue(stories)
        self.assertEqual(self.fails(aidlc.plan_doc_findings(blocks['plan.md'], 'plan.md')), [])
        tasks, findings = aidlc.parse_tasks(blocks['tasks.md'], 'tasks.md')
        self.assertEqual(findings, [])
        self.assertTrue(tasks)
        review, problems = aidlc.parse_review(blocks['review.md'], 'review.md')
        self.assertEqual(problems, [])
        self.assertEqual(self.fails(aidlc.review_findings(review, 'review.md')), [])
        ship, _ = aidlc.parse_ship(blocks['ship.md'], 'ship.md')
        self.assertEqual(aidlc.ship_findings(ship, 'ship.md'), [])

    def test_the_two_stops_ask_with_recommended_options_and_nothing_else(self):
        root = PLUGIN
        aidlc = (root / 'skills' / 'aidlc' / 'SKILL.md').read_text()
        self.assertIn('Two stops: the spec and the plan', aidlc)
        self.assertIn('no other question', aidlc)
        self.assertNotIn('99%', aidlc)  # the rounds and the checklist live in the stage skills only
        for stage in ('spec', 'plan'):  # run alone, each stage asks in rounds until 99% sure, with its own checklist
            text = (root / 'skills' / stage / 'SKILL.md').read_text()
            for needle in ('AskUserQuestion', '99% sure', 'Confidence', 'whether this stage runs alone'):
                self.assertIn(needle, text, stage)
        self.assertNotIn('ask the user to type', (root / 'skills' / 'spec' / 'SKILL.md').read_text())

    def test_the_run_is_visible_tasks_and_foreground_commands(self):
        root = PLUGIN
        for stage, needles in (('aidlc', ('TaskCreate', 'TaskUpdate', 'foreground')), ('build', ('TaskCreate', 'foreground')),
                               ('verify', ('foreground', 'Monitor'))):
            text = (root / 'skills' / stage / 'SKILL.md').read_text()
            for needle in needles:
                self.assertIn(needle, text, stage)

    def test_the_docs_commands_are_restored_and_speak_the_lean_lifecycle(self):
        root = PLUGIN
        for name in ('generate-service-docs', 'upgrade-service-docs'):
            text = (root / 'commands' / f'{name}.md').read_text()
            self.assertTrue(text.startswith('---\ndescription:'), name)
            self.assertIn('disable-model-invocation: true', text)
        upgrade = (root / 'commands' / 'upgrade-service-docs.md').read_text()
        layout = (root / 'references' / 'documentation-layout.md').read_text()
        for gone in ('aidlc.py" trace', 'advance <spec> implemented', 'tickets.md', 'ledger.md', 'partially-implemented'):
            self.assertNotIn(gone, upgrade)
            self.assertNotIn(gone, layout.replace('(Problem Statement, User Stories, `tickets.md`)', ''))
        self.assertIn('docs_promoted', upgrade)
        self.assertIn('upgrade-service-docs', (root / 'skills' / 'ship' / 'SKILL.md').read_text())

    def test_the_shared_reference_is_gone_and_each_stage_carries_its_own_format(self):
        self.assertFalse((PLUGIN / 'references' / 'aidlc.md').exists())
        for path in PLUGIN.rglob('*'):
            if path.is_file() and '__pycache__' not in path.parts:
                self.assertNotIn('references/aidlc.md', path.read_text(errors='ignore'), str(path))
        own = {'spec': '## Acceptance Criteria', 'plan': '## Trade-offs', 'review': 'Verdict: APPROVE',
               'ship': '## Learn', 'verify': '.aidlc.json'}
        for stage, needle in own.items():
            self.assertIn(needle, (PLUGIN / 'skills' / stage / 'SKILL.md').read_text(), stage)


class AcceptedGateTest(Base):
    def test_passes_with_complete_artifacts(self):
        self.accepted_ready()
        self.assertPasses(aidlc.check(self.spec, 'accepted'))
        self.assertEqual(aidlc.check(self.spec)[-1][0], 'OK')  # default target: the next stage

    def test_key_must_be_two_to_six_capitals(self):
        for key in ('', 'rfd', 'R', 'REFUNDS'):
            self.accepted_ready(key=key)
            self.assertFails(aidlc.check(self.spec, 'accepted'), 'key')

    def test_key_must_be_unique_across_specs(self):
        self.accepted_ready()
        self.readme(spec=self.repo / 'svc' / 'docs' / 'specs' / 'old', status='shipped')
        self.assertFails(aidlc.check(self.spec, 'accepted'), 'svc/docs/specs/old')

    def test_spec_problems(self):
        cases = {
            'no "## Goal"': SPEC.replace('## Goal\nSupport staff refund a captured payment so that the customer is paid back.\n', ''),
            '"## Non-Goals" is empty': SPEC.replace('- Partial refunds.\n', ''),
            'no acceptance criterion': re.sub(r'\n- \[ \] RFD-1.*\n- \[ \] RFD-2.*\n', '\n', SPEC),
            'is not test, check': SPEC.replace('(Verify: check — k6 run load/refund-visibility.js)', '(Verify: unit)'),
            'needs "— <command': SPEC.replace('(Verify: check — k6 run load/refund-visibility.js)', '(Verify: check)'),
            'must start with the key': SPEC.replace('RFD-2:', 'XYZ-2:'),
            'duplicate acceptance criterion': SPEC.replace('RFD-2:', 'RFD-1:'),
        }
        for needle, text in cases.items():
            self.accepted_ready()
            self.spec_file('spec.md', text)
            self.assertFails(aidlc.check(self.spec, 'accepted'), needle)

    def test_a_numbered_list_of_criteria_is_accepted(self):
        numbered = SPEC.replace('- [ ] RFD-1: ', '1. ').replace('- [ ] RFD-2: ', '2. ')
        self.accepted_ready()
        self.spec_file('spec.md', numbered)
        self.assertPasses(aidlc.check(self.spec, 'accepted'))
        criteria, _ = aidlc.parse_spec(numbered, 'spec.md', 'RFD')
        self.assertEqual([c['id'] for c in criteria], ['RFD-1', 'RFD-2'])
        self.assertEqual(criteria[1]['verify'], 'check')

    def test_the_old_template_is_still_accepted(self):
        """A spec written in the 8.0.0 template (stories, Out of Scope) keeps passing: stories are the criteria."""
        self.accepted_ready()
        self.spec_file('spec.md', LEGACY_SPEC)
        self.assertPasses(aidlc.check(self.spec, 'accepted'))
        criteria, _ = aidlc.parse_spec(LEGACY_SPEC, 'spec.md', 'RFD')
        self.assertEqual([c['id'] for c in criteria], ['RFD-1', 'RFD-2'])
        self.spec_file('spec.md', LEGACY_SPEC.replace('Partial refunds.\n', ''))
        self.assertFails(aidlc.check(self.spec, 'accepted'), '"## Out Of Scope" is empty')

    def test_an_external_contract_without_a_contracts_section_warns(self):
        self.accepted_ready(contract='external')
        warns = [m for level, m in aidlc.check(self.spec, 'accepted') if level == 'WARN']
        self.assertTrue(any('## Contracts' in m for m in warns), warns)

    def test_security_decisions_or_a_reasoned_waiver(self):
        no_security = SPEC.replace('### Security\n', '### Notes\n')
        legacy = LEGACY_SPEC
        self.accepted_ready()
        self.spec_file('spec.md', legacy)
        self.assertPasses(aidlc.check(self.spec, 'accepted'))  # the old template keeps its Implementation Decisions
        self.accepted_ready()
        self.spec_file('spec.md', no_security)
        self.assertFails(aidlc.check(self.spec, 'accepted'), 'security controls')
        self.accepted_ready(security='not-applicable — internal batch job, no trust boundary')
        self.spec_file('spec.md', no_security)
        self.assertPasses(aidlc.check(self.spec, 'accepted'))
        self.accepted_ready(security='not-applicable')
        self.spec_file('spec.md', no_security)
        self.assertFails(aidlc.check(self.spec, 'accepted'), 'reason')

    def test_approved_by_is_required(self):
        for value in (None, '', '<name> (<date>)'):
            self.accepted_ready(approved_by=value)
            self.assertFails(aidlc.check(self.spec, 'accepted'), 'approved_by')

    def test_external_contract_must_pass_the_contract_gate(self):
        self.accepted_ready(contract='external')
        self.assertFails(aidlc.check(self.spec, 'accepted'), 'contract')
        err = {'content': {'application/json': {'schema': {'type': 'object', 'properties': {'error': {
            'type': 'object', 'properties': {'code': {'type': 'string'}, 'message': {'type': 'string'}}}}}}}}
        good = {'paths': {'/r': {'post': {'operationId': 'refund',
                                          'responses': {'201': {'description': 'ok'}, '400': {'description': 'x', **err}}}}}}
        self.spec_file('contracts/api.json', json.dumps(good))
        self.assertFails(aidlc.check(self.spec, 'accepted'), 'Postman')
        coll = {'info': {'name': 'c', 'schema': 'https://schema.getpostman.com/json/collection/v2.1.0/collection.json'}, 'item': [
            {'name': 'refund', 'request': {'method': 'POST', 'url': {'path': ['r']}},
             'event': [{'listen': 'test', 'script': {'exec': ['pm.test("s", () => 1);']}}]}]}
        self.spec_file('contracts/api.postman_collection.json', json.dumps(coll))
        self.assertPasses(aidlc.check(self.spec, 'accepted'))


class PlannedGateTest(Base):
    def plan(self, text, **meta):
        self.accepted_ready(status='accepted', **meta)
        self.spec_file('plan.md', PLAN)
        self.spec_file('tasks.md', text)
        return aidlc.check(self.spec, 'planned')

    def ticket(self, tid, covers='RFD-1, RFD-2', depends='none', files=None, status='ready-for-agent'):
        lines = [f'## {tid}: task {tid}']
        for name, value in (('Blocked by', depends), ('Covers', covers), ('Status', status),
                            ('Files', files if files is not None else f'src/{tid.lower()}.py')):
            if value is not None:
                lines.append(f'{name}: {value}')
        return '\n'.join(lines) + '\n- [ ] done check\n\n'

    def test_passes(self):
        self.assertPasses(self.plan(TASKS))

    def test_plan_approval_is_required(self):
        """The planned gate needs plan_approved_by: a second human gate, after the spec's."""
        for value in (None, '', '<name> (<date>)'):
            self.assertFails(self.plan(TASKS, plan_approved_by=value), 'plan_approved_by')
        self.assertPasses(self.plan(TASKS, plan_approved_by='Tea (delegated in request)'))

    def test_the_spec_approval_alone_does_not_pass_planned(self):
        self.assertFails(self.plan(TASKS, plan_approved_by=None), 'aidlc approve refunds --plan')

    def test_plan_missing_or_empty(self):
        self.accepted_ready(status='accepted')
        self.spec_file('plan.md', PLAN)
        self.assertFails(aidlc.check(self.spec, 'planned'), 'tasks.md: missing')
        self.assertFails(self.plan('# Plan\nProse only.\n'), 'defines no task')

    def test_plan_md_needs_its_four_sections(self):
        self.accepted_ready(status='accepted')
        self.spec_file('tasks.md', TASKS)
        self.assertFails(aidlc.check(self.spec, 'planned'), 'plan.md: missing')
        for section in ('Approach', 'Trade-offs', 'Files Affected', 'Sequencing'):
            self.spec_file('plan.md', re.sub(rf'## {section}\n.*?\n(?=## |\Z)', f'## {section}\n\n', PLAN, flags=re.S))
            self.assertFails(aidlc.check(self.spec, 'planned'), f'"## {section}" is empty')
            self.spec_file('plan.md', PLAN.replace(f'## {section}', '## Other'))
            self.assertFails(aidlc.check(self.spec, 'planned'), f'no "## {section}" section')
        self.spec_file('plan.md', PLAN)
        self.assertPasses(aidlc.check(self.spec, 'planned'))

    def test_a_repository_with_tickets_md_still_plans_with_a_warning(self):
        self.accepted_ready(status='accepted')
        self.spec_file('tickets.md', TASKS)
        findings = aidlc.check(self.spec, 'planned')
        self.assertTrue(any(l == 'WARN' and 'rename' in m and 'tickets.md' in m for l, m in findings), findings)
        self.assertFalse([m for m in self.fails(findings) if 'tickets.md' in m or 'tasks.md' in m])
        self.spec_file('plan.md', PLAN)
        self.assertPasses(aidlc.check(self.spec, 'planned'))
        self.assertEqual(self.cli('task-done', 'refunds', 'T1')[0], 0)
        self.assertEqual((self.spec / 'tickets.md').read_text().count('Status: done'), 1)
        self.assertFalse((self.spec / 'tasks.md').exists())

    def test_a_test_that_is_the_full_suite_warns(self):
        self.pin('make test')
        text = self.ticket('T1', covers='RFD-1').replace('Files:', 'Test: make test\nFiles:') + \
            self.ticket('T2').replace('Files:', 'Test: make unit -k t2\nFiles:')
        findings = self.plan(text)
        self.assertPasses(findings)
        warns = [m for level, m in findings if level == 'WARN']
        self.assertTrue(any('T1' in m and 'runs the full suite' in m and 'unit command' in m for m in warns), warns)
        self.assertFalse(any('T2' in m and 'full suite' in m for m in warns), warns)

    def test_oversized_tasks_warn_but_do_not_fail(self):
        big = self.ticket('T1', covers='RFD-1', files='src/api/a.py, src/db/b.py, src/ui/c.py, tests/d.py')
        wordy = '## T2: add the model and the endpoint and the docs\nBlocked by: none\nCovers: RFD-2\nFiles: src/m.py\n- [ ] ok\n'
        findings = self.plan(big + wordy)
        self.assertPasses(findings)
        warns = [m for level, m in findings if level == 'WARN']
        self.assertTrue(any('T1' in m and 'split' in m and 'files' in m for m in warns), warns)
        self.assertTrue(any('T2' in m and '"and"' in m for m in warns), warns)
        calm = self.plan(self.ticket('T1', covers='RFD-1', files='src/a.py, src/b.py, src/c.py') + self.ticket('T2'))
        self.assertEqual([m for level, m in calm if level == 'WARN' and 'split' in m], [])

    def test_ticket_structure_failures(self):
        cases = {
            'duplicate task': self.ticket('T1') + self.ticket('T1', files='src/other.py'),
            'unknown T9': self.ticket('T1', depends='T9'),
            'covers nothing': self.ticket('T1', covers=None) + self.ticket('T2'),
            'needs a reason': self.ticket('T1', covers='none') + self.ticket('T2'),
            'unknown requirement RFD-7': self.ticket('T1', covers='RFD-1, RFD-2, RFD-7'),
            'RFD-2 is not covered': self.ticket('T1', covers='RFD-1'),
            'dependency cycle': self.ticket('T1', covers='RFD-1', depends='T2')
                                + self.ticket('T2', covers='RFD-2', depends='T1'),
            'may run at the same time': self.ticket('T1', covers='RFD-1', files='src/a.py')
                                        + self.ticket('T2', covers='RFD-2', files='src/**'),
        }
        for needle, text in cases.items():
            self.assertFails(self.plan(text), needle)


class NextTest(Base):
    def test_batches_respect_dependencies_and_files(self):
        self.planned_ready()
        code, payload = self.cli_json('next', 'refunds')
        self.assertEqual([[t['id'] for t in batch] for batch in payload['batches']], [['T1']])
        self.assertEqual(self.cli('task-done', 'refunds', 'T1')[0], 0)
        _, payload = self.cli_json('next', 'refunds')
        self.assertEqual([[t['id'] for t in batch] for batch in payload['batches']], [['T2']])


class BuildingGateTest(Base):
    def test_needs_a_feature_branch_and_binds_it(self):
        self.planned_ready()
        self.readme(status='planned')
        self.assertFails(aidlc.check(self.spec, 'building'), 'default branch')
        self.git('checkout', '-q', '-b', 'feat/refunds')
        self.assertEqual(self.cli('advance', 'refunds', 'building')[0], 0)
        self.assertIn('branch: feat/refunds', (self.spec / 'README.md').read_text())
        self.git('checkout', '-q', '-b', 'other')
        self.assertFails(aidlc.check(self.spec, 'building'), 'branch: feat/refunds but the current branch is other')


class TaskDoneTest(Base):
    def test_with_run_a_green_command_ticks_the_ticket_and_a_red_one_does_not(self):
        self.building()
        self.assertEqual(self.cli('task-done', 'refunds', 'T1', '--run', '--cmd', 'false')[0], 1)
        self.assertNotIn('Status: done', (self.spec / 'tasks.md').read_text())
        self.assertEqual(self.cli('task-done', 'refunds', 'T1', '--run')[0], 0)
        self.assertEqual((self.spec / 'tasks.md').read_text().count('Status: done'), 1)

    def test_task_done_runs_no_test_by_default(self):
        self.building()
        self.spec_file('tasks.md', TASKS.replace('Test: true\n', 'Test: touch ran.marker\n', 1))
        code, out, err = self.cli('task-done', 'refunds', 'T1')
        self.assertEqual(code, 0, out + err)
        self.assertFalse((self.repo / 'ran.marker').exists())
        self.assertEqual((self.spec / 'tasks.md').read_text().count('Status: done'), 1)
        self.assertNotIn('exited', out)

    def test_run_executes_the_test_field(self):
        self.building()
        self.spec_file('tasks.md', TASKS.replace('Test: true\n', 'Test: touch ran.marker\n', 1))
        self.assertEqual(self.cli('task-done', 'refunds', 'T1', '--run')[0], 0)
        self.assertTrue((self.repo / 'ran.marker').exists())

    def test_cmd_needs_run(self):
        self.building()
        self.assertEqual(self.cli('task-done', 'refunds', 'T1', '--cmd', 'false')[0], 2)
        self.assertNotIn('Status: done', (self.spec / 'tasks.md').read_text())

    def test_an_unticked_criterion_blocks_done(self):
        self.building()
        self.spec_file('tasks.md', TASKS.replace('- [x] a full', '- [ ] a full'))
        code, out, _ = self.cli('task-done', 'refunds', 'T1')
        self.assertEqual(code, 1)
        self.assertIn('acceptance criterion not ticked', out)

    def test_unknown_task_and_missing_command(self):
        self.building()
        self.assertEqual(self.cli('task-done', 'refunds', 'T9')[0], 2)
        self.spec_file('tasks.md', TASKS.replace('Test: true\n', ''))
        self.assertEqual(self.cli('task-done', 'refunds', 'T1', '--run')[0], 2)

    def test_tick_by_id_after_the_command_edited_the_plan(self):
        self.building()
        cmd = ("python3 -c \"p='docs/specs/refunds/tasks.md'; s=open(p).read(); "
               "open(p,'w').write('# Plan\\n\\nIntro added while T1 ran.\\n' + s)\"")
        self.assertEqual(self.cli('task-done', 'refunds', 'T1', '--run', '--cmd', cmd)[0], 0)
        text = (self.spec / 'tasks.md').read_text()
        self.assertIn('Intro added', text)
        self.assertEqual(text.count('Status: done'), 1)

    def test_parallel_task_done_keeps_every_tick(self):
        self.building()
        procs = [subprocess.Popen([sys.executable, str(PLUGIN / 'scripts' / 'aidlc.py'), 'task-done', 'refunds', t,
                                   '--run', '--cmd', 'sleep 0.2'], cwd=self.repo, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
                 for t in ('T1', 'T2')]
        self.assertEqual([proc.wait(30) for proc in procs], [0, 0])
        self.assertEqual((self.spec / 'tasks.md').read_text().count('Status: done'), 2)

    def test_crlf_files_keep_their_line_endings(self):
        self.building()
        for name in ('tasks.md', 'README.md'):
            path = self.spec / name
            path.write_bytes(path.read_bytes().replace(b'\r\n', b'\n').replace(b'\n', b'\r\n'))
        self.assertEqual(self.cli('task-done', 'refunds', 'T1')[0], 0)
        self.assertEqual(self.cli('advance', 'refunds', 'planned', '--back', '--reason', 'x')[0], 0)
        for name in ('tasks.md', 'README.md'):
            data = (self.spec / name).read_bytes()
            self.assertEqual(data.count(b'\n'), data.count(b'\r\n'), name)

    def test_timeout_without_killpg(self):
        self.building()
        saved = os.killpg
        del os.killpg
        try:
            code, out, _ = self.cli('task-done', 'refunds', 'T1', '--run', '--cmd', 'sleep 5', '--timeout', '1')
        finally:
            os.killpg = saved
        self.assertEqual(code, 1)
        self.assertIn('timed out', out)


class VerifiedGateTest(Base):
    def test_passes_when_every_ticket_is_done_and_every_story_has_a_test(self):
        self.verified_ready()
        self.assertPasses(aidlc.check(self.spec, 'verified'))

    def test_an_open_ticket_or_criterion_fails(self):
        self.verified_ready()
        self.spec_file('tasks.md', TASKS.replace('Status: ready-for-agent', 'Status: done', 1)
                       .replace('- [x] p95', '- [ ] p95'))
        failures = self.fails(aidlc.check(self.spec, 'verified'))
        self.assertTrue(any('T2 is not done' in m for m in failures), failures)
        self.assertTrue(any('T2 acceptance criterion not ticked' in m for m in failures), failures)

    def test_a_test_story_without_a_test_file_fails(self):
        self.verified_ready()
        (self.repo / 'tests' / 'test_refunds.py').unlink()
        self.assertFails(aidlc.check(self.spec, 'verified'), 'RFD-1 (Verify: test) is not referenced by any test file')

    def test_no_pinned_command_fails(self):
        self.verified_ready()
        (self.repo / '.aidlc.json').unlink()
        self.assertFails(aidlc.check(self.spec, 'verified'), 'no pinned verify command')


class StatelessVerifyTest(Base):
    """`advance verified` runs the pinned command itself; nothing stored is trusted."""

    def test_advance_runs_the_suite_and_moves_on_when_it_is_green(self):
        self.verified_ready()
        self.pin(f'{sys.executable} -c "open(\'ignored/ran.txt\', \'w\') if __import__(\'os\').makedirs(\'ignored\', '
                 f'exist_ok=True) is None else 0"')
        self.commit('config')
        code, out, err = self.cli('advance', 'refunds', 'verified')
        self.assertEqual(code, 0, out + err)
        self.assertTrue((self.repo / 'ignored' / 'ran.txt').exists())
        self.assertIn('status: verified', (self.spec / 'README.md').read_text())

    def test_advance_refuses_a_red_suite_whatever_was_run_before(self):
        self.verified_ready()
        self.assertEqual(self.verify()[0], 0)  # an earlier green run proves nothing now
        self.pin('false')
        code, out, _ = self.cli('advance', 'refunds', 'verified')
        self.assertEqual(code, 1, out)
        self.assertIn('exited 1', out)
        self.assertIn('status: building', (self.spec / 'README.md').read_text())

    def test_nothing_is_written_by_a_run(self):
        self.verified_ready()
        before = {p.name: p.read_bytes() for p in self.spec.iterdir()}
        self.assertEqual(self.cli('verify', 'refunds')[0], 0)
        self.assertEqual({p.name: p.read_bytes() for p in self.spec.iterdir()}, before)
        self.assertFalse((self.spec / 'ledger.md').exists())

    def test_the_static_gate_is_checked_before_the_suite_runs(self):
        self.verified_ready()
        self.spec_file('tasks.md', TASKS.replace('- [x] p95', '- [ ] p95'))
        self.pin(f'{sys.executable} -c "import os; os.makedirs(\'ignored\', exist_ok=True); '
                 f'open(\'ignored/ran.txt\', \'w\')"')
        self.assertEqual(self.cli('advance', 'refunds', 'verified')[0], 1)
        self.assertFalse((self.repo / 'ignored' / 'ran.txt').exists())

    def test_the_command_is_pinned(self):
        self.verified_ready()
        code, _, err = self.cli('verify', 'refunds', '--cmd', 'echo hi')
        self.assertEqual(code, 2)
        self.assertIn('pinned', err)


class ReviewedGateTest(Base):
    """One reviewer, one checklist: pass/fail/n.a., findings closed with fixed: or cleared:, a verdict."""

    def setUp(self):
        super().setUp()
        self.verified_ready()
        self.assertEqual(self.cli('advance', 'refunds', 'verified')[0], 0)

    def review(self, text):
        self.spec_file('review.md', text)
        return aidlc.check(self.spec, 'reviewed')

    def test_passes(self):
        self.assertPasses(self.review(REVIEW))

    def test_review_missing(self):
        self.assertFails(aidlc.check(self.spec, 'reviewed'), 'review.md: missing')

    def test_checklist_items_must_be_answered_and_must_not_fail(self):
        cases = {
            'checklist item "tests" is missing': REVIEW.replace('- tests: pass — the refund test asserts the returned amount\n', ''),
            'checklist item "standards" failed': REVIEW.replace('standards: pass — no violation', 'standards: fail — long method'),
            '"acceptance: n.a." is only for security': REVIEW.replace('acceptance: pass', 'acceptance: n.a.'),
            '"security: n.a." is only for security, and it says why': REVIEW.replace(
                'security: n.a. — the diff touches no trust boundary', 'security: n.a.'),
        }
        for needle, text in cases.items():
            self.assertFails(self.review(text), needle)

    def test_an_open_blocker_fails_and_an_open_nit_only_warns(self):
        self.assertFails(self.review(REVIEW.replace('- [x] R1 (blocker)', '- [ ] R1 (blocker)')), 'open blocker R1')
        findings = self.review(REVIEW.replace('- [x] R2 (nit)', '- [ ] R2 (nit)'))
        self.assertFalse([m for m in self.fails(findings) if 'R2' in m])
        self.assertTrue(any(level == 'WARN' and 'R2' in m for level, m in findings))

    def test_a_closed_finding_says_how(self):
        self.assertFails(self.review(REVIEW.replace('fixed: guard added in 4f2a1c', 'done')),
                         'none of "fixed:", "cleared:" or "deferred:"')

    def test_a_deferred_finding_closes_but_warns_that_the_owner_decides(self):
        text = REVIEW.replace('fixed: guard added in 4f2a1c', 'deferred: the ticket asks for X, the code does Y; the owner decides')
        findings = self.review(text)
        self.assertPasses(findings)
        self.assertTrue(any(level == 'WARN' and 'owner decision' in m and 'R1' in m for level, m in findings))

    def test_a_blocker_cleared_by_the_specs_own_assumption_or_non_goal_warns(self):
        text = REVIEW.replace('fixed: guard added in 4f2a1c', 'cleared: the spec Non-Goals say a new message is out of scope')
        self.assertTrue(any(level == 'WARN' and 'deferred:' in m for level, m in self.review(text)))
        text = REVIEW.replace('fixed: guard added in 4f2a1c', 'cleared: the test DigitalProfileRestRetryTest asserts it')
        self.assertFalse(any('deferred:' in m for level, m in self.review(text)))

    def test_a_finding_that_is_not_a_checkbox_is_an_open_finding(self):
        self.assertFails(self.review(REVIEW.replace('- [x] R2 (nit)', '- R2 (nit)')), 'R2 is a finding but not a checkbox')

    def test_the_verdict_must_be_approve(self):
        self.assertFails(self.review(REVIEW.replace('Verdict: APPROVE', 'Verdict: REQUEST_CHANGES')), 'REQUEST_CHANGES')
        self.assertFails(self.review(REVIEW.replace('Verdict: APPROVE\n', '')), 'no "Verdict')

    def test_at_most_two_rounds(self):
        self.assertFails(self.review(REVIEW.replace('round: 1', 'round: 3')), 'at most 2 rounds')
        self.assertPasses(self.review(REVIEW.replace('round: 1', 'round: 2')))

    def test_reviewed_includes_the_earlier_gates(self):
        self.spec_file('review.md', REVIEW)
        self.readme(status='verified', plan_approved_by=None)
        self.assertFails(aidlc.check(self.spec, 'reviewed'), 'plan_approved_by')


class ShippedGateTest(Base):
    def test_passes(self):
        self.shipped_ready()
        self.assertPasses(aidlc.check(self.spec, 'shipped'))

    def test_needs_stage_reviewed(self):
        self.shipped_ready()
        self.readme(status='verified')
        self.assertFails(aidlc.check(self.spec, 'shipped'), 'stage is verified')

    def test_an_unresolved_deferred_finding_blocks_shipping(self):
        self.shipped_ready()
        deferred = REVIEW.replace('fixed: guard added in 4f2a1c', 'deferred: the owner decides the notification text')
        self.spec_file('review.md', deferred)
        self.assertFails(aidlc.check(self.spec, 'shipped'), 'owner decision')
        self.spec_file('review.md', deferred + 'resolved: owner chose the text on 2026-11-30')
        self.assertFails(aidlc.check(self.spec, 'shipped'), 'owner decision')
        self.spec_file('review.md', REVIEW.replace(
            'fixed: guard added in 4f2a1c', 'deferred: the owner decides the notification text — resolved: owner chose it'))
        self.assertPasses(aidlc.check(self.spec, 'shipped'))

    def test_ship_md_structure(self):
        self.shipped_ready()
        cases = {
            'decision is NO': SHIP.replace('decision: GO', 'decision: NO'),
            '"## Rollback" is missing': SHIP.replace('## Rollback\nRevert the merge commit.\n', ''),
            '"## Post-release verification" is missing': SHIP.replace(
                '## Post-release verification\nSmoke test the refund endpoint.\n', ''),
        }
        for needle, text in cases.items():
            self.spec_file('ship.md', text)
            self.assertFails(aidlc.check(self.spec, 'shipped'), needle)

    def test_the_learn_step_is_written_into_ship_md(self):
        self.shipped_ready()
        self.spec_file('ship.md', SHIP.split('## Learn')[0])
        self.assertFails(aidlc.check(self.spec, 'shipped'), '"## Learn" is missing or empty')
        self.spec_file('ship.md', SHIP.split('- Spec accurate')[0])
        self.assertFails(aidlc.check(self.spec, 'shipped'), '"## Learn" is missing or empty')

    def test_ci_comes_from_the_provider_not_from_the_sentence(self):
        self.shipped_ready()
        self.pin(ci='required')
        self.assertFails(aidlc.check(self.spec, 'shipped'), 'no CI result')
        self.fake_gh('build\tfail\t1m\nlint\tpass\t10s\n')
        self.assertFails(aidlc.check(self.spec, 'shipped'), 'CI is not green')
        self.fake_gh('build\tpass\t1m\nlint\tpass\t10s\n')
        self.assertPasses(aidlc.check(self.spec, 'shipped'))

    def test_a_waived_ci_takes_the_sentence_at_its_word(self):
        self.shipped_ready()
        self.spec_file('ship.md', SHIP.replace('CI: green', 'CI: red'))
        self.assertFails(aidlc.check(self.spec, 'shipped'), 'CI is not green')

    def test_changelog_must_mention_the_version(self):
        self.shipped_ready()
        self.write('CHANGELOG.md', '# Changelog\n## 1.0.0\n')
        self.spec_file('ship.md', SHIP.replace('n/a — internal service', '1.2.0'))
        self.assertFails(aidlc.check(self.spec, 'shipped'), 'does not mention version 1.2.0')
        self.write('CHANGELOG.md', '# Changelog\n## 1.2.0\n')
        self.assertPasses(aidlc.check(self.spec, 'shipped'))


class AdvanceTest(Base):
    def test_one_stage_at_a_time(self):
        self.accepted_ready()
        self.assertEqual(self.cli('advance', 'refunds', 'planned')[0], 2)
        code, out, _ = self.cli('advance', 'refunds', 'accepted')
        self.assertEqual(code, 0, out)
        self.assertIn('status: accepted', (self.spec / 'README.md').read_text())

    def test_the_full_lifecycle(self):
        self.shipped_ready()
        code, out, err = self.cli('advance', 'refunds', 'shipped')
        self.assertEqual(code, 0, out + err)
        self.assertIn('status: shipped', (self.spec / 'README.md').read_text())
        self.assertEqual(self.cli('advance', 'refunds', 'implemented')[0], 2)  # no such stage any more

    def test_a_failing_gate_does_not_move_the_stage(self):
        self.accepted_ready(approved_by=None)
        code, out, _ = self.cli('advance', 'refunds', 'accepted')
        self.assertEqual(code, 1)
        self.assertIn('approved_by', out)
        self.assertIn('status: proposed', (self.spec / 'README.md').read_text())

    def test_back_needs_a_reason_and_voids_the_approvals(self):
        self.planned_ready()
        self.readme(status='planned')
        self.assertEqual(self.cli('advance', 'refunds', 'accepted', '--back')[0], 2)
        self.assertEqual(self.cli('advance', 'refunds', 'accepted', '--back', '--reason', 'plan rework')[0], 0)
        text = (self.spec / 'README.md').read_text()
        self.assertNotIn('plan_approved_by: Tea', text)
        self.assertIn('\napproved_by: Tea', text)
        self.assertEqual(self.cli('advance', 'refunds', 'proposed', '--back', '--reason', 'spec rework')[0], 0)
        self.assertNotIn('approved_by: Tea', (self.spec / 'README.md').read_text())
        self.assertEqual(self.cli('advance', 'refunds', 'accepted')[0], 1)  # it needs a new approval

    def test_abandoned_and_superseded(self):
        self.accepted_ready()
        self.assertEqual(self.cli('advance', 'refunds', 'abandoned')[0], 2)
        self.assertEqual(self.cli('advance', 'refunds', 'superseded')[0], 1)
        self.assertEqual(self.cli('advance', 'refunds', 'abandoned', '--reason', 'dropped')[0], 0)
        self.assertEqual(self.cli('advance', 'refunds', 'abandoned', '--reason', 'again')[0], 2)


class ApproveTest(Base):
    def test_approve_records_the_spec_approval(self):
        self.readme(approved_by='')
        self.spec_file('spec.md', SPEC)
        code, out, _ = self.cli('approve', 'refunds', '--by', 'Tea')
        self.assertEqual(code, 0, out)
        text = (self.spec / 'README.md').read_text()
        self.assertRegex(text, r'\napproved_by: Tea \(\d{4}-\d\d-\d\d\)')
        self.assertIn('plan_approved_by: Tea (2026-11-19)', text)  # the plan's is untouched

    def test_approve_plan_records_the_plan_approval(self):
        self.readme(plan_approved_by='')
        self.spec_file('spec.md', SPEC)
        self.spec_file('tasks.md', TASKS)
        self.assertEqual(self.cli('approve', 'refunds', '--plan', '--by', 'Tea')[0], 2)  # no plan.md yet
        self.spec_file('plan.md', PLAN)
        self.assertEqual(self.cli('approve', 'refunds', '--plan', '--by', 'Tea')[0], 0)
        self.assertRegex((self.spec / 'README.md').read_text(), r'plan_approved_by: Tea \(\d{4}-\d\d-\d\d\)')

    def test_a_delegated_approval_says_nobody_read_it(self):
        self.readme(approved_by='')
        self.spec_file('spec.md', SPEC)
        self.assertEqual(self.cli('approve', 'refunds', '--by', 'Tea', '--delegated')[0], 0)
        self.assertIn('\napproved_by: Tea (delegated in request)', (self.spec / 'README.md').read_text())

    def test_there_must_be_something_to_approve(self):
        self.readme()
        self.assertEqual(self.cli('approve', 'refunds', '--by', 'Tea')[0], 2)
        self.assertEqual(self.cli('approve', 'refunds', '--plan', '--by', 'Tea')[0], 2)


class InitTest(Base):
    def test_init_writes_the_skeletons_with_a_progress_file(self):
        code, out, _ = self.cli('init', 'payouts', '--key', 'PAY')
        self.assertEqual(code, 0, out)
        folder = self.repo / 'docs' / 'specs' / 'payouts'
        self.assertEqual(sorted(p.name for p in folder.iterdir()), ['PROGRESS.md', 'README.md', 'plan.md', 'spec.md', 'tasks.md'])
        progress = (folder / 'PROGRESS.md').read_text()
        for heading in ('## Decided', '## Done', '## Next'):
            self.assertIn(heading, progress)
        for heading, name in (('## Goal', 'spec.md'), ('## Acceptance Criteria', 'spec.md'), ('## Non-Goals', 'spec.md'),
                              ('## Trade-offs', 'plan.md')):
            self.assertIn(heading, (folder / name).read_text())
        self.assertNotIn('Problem Statement', (folder / 'spec.md').read_text())
        readme = (folder / 'README.md').read_text()
        self.assertIn('approved_by:', readme)
        self.assertIn('plan_approved_by:', readme)
        self.assertNotIn('ledger', readme)

    def test_init_refuses_bad_keys_slugs_and_duplicates(self):
        self.assertEqual(self.cli('init', 'payouts', '--key', 'pay')[0], 2)
        self.assertEqual(self.cli('init', 'Bad Slug', '--key', 'PAY')[0], 2)
        self.assertEqual(self.cli('init', 'payouts', '--key', 'PAY')[0], 0)
        self.assertEqual(self.cli('init', 'payouts', '--key', 'PAY')[0], 2)
        self.assertEqual(self.cli('init', 'other', '--key', 'PAY')[0], 2)


class StatusAndResolutionTest(Base):
    def setUp(self):
        super().setUp()
        self.accepted_ready()
        self.payouts = self.repo / 'svc' / 'docs' / 'specs' / 'payouts'
        self.readme(spec=self.payouts, key='PAY', status='accepted')
        self.old = self.repo / 'docs' / 'specs' / 'old-thing'
        self.readme(spec=self.old, key='OLD', status='shipped')

    def test_status_over_several_specs(self):
        items = {i['slug']: i for i in aidlc.status(self.repo)}
        self.assertEqual(set(items), {'refunds', 'payouts', 'old-thing'})
        self.assertEqual(items['refunds']['path'], 'docs/specs/refunds')
        self.assertEqual((items['refunds']['stage'], items['refunds']['next'], items['refunds']['passes']),
                         ('proposed', 'accepted', True))
        self.assertEqual(items['payouts']['path'], 'svc/docs/specs/payouts')
        self.assertFalse(items['payouts']['passes'])
        self.assertTrue(any('tasks.md' in b for b in items['payouts']['blockers']))
        self.assertEqual((items['old-thing']['next'], items['old-thing']['passes']), (None, None))
        code, payload = self.cli_json('status')
        self.assertEqual((code, len(payload['specs'])), (0, 3))

    def test_active_specs(self):
        self.assertEqual(aidlc.active_specs(self.repo), [self.old, self.spec, self.payouts])

    def test_slug_and_path_resolution(self):
        self.assertEqual(aidlc.find_spec(self.repo, 'refunds'), self.spec)
        self.assertEqual(aidlc.find_spec(self.repo, 'docs/specs/refunds'), self.spec)
        self.assertIsNone(aidlc.find_spec(self.repo, 'nope'))
        self.readme(spec=self.repo / 'other' / 'docs' / 'specs' / 'refunds', key='RFX')
        self.assertIsNone(aidlc.find_spec(self.repo, 'refunds'))
        code, _, err = self.cli('check', 'refunds')
        self.assertEqual(code, 2)
        self.assertIn('ambiguous', err)

    def test_check_exit_codes(self):
        self.assertEqual(self.cli('check', 'refunds')[0], 0)
        self.assertEqual(self.cli('check', 'payouts')[0], 1)
        self.assertEqual(self.cli('check', 'refunds', '--to', 'nonsense')[0], 2)

    def test_load_spec(self):
        data = aidlc.load_spec(self.spec)
        self.assertEqual(data['slug'], 'refunds')
        self.assertEqual([r['id'] for r in data['requirements']], ['RFD-1', 'RFD-2'])
        self.assertIsNone(data['tasks'])
        self.assertEqual(data['errors'], [])

    def test_specs_at_any_depth_untracked_included_ignored_excluded(self):
        deep = self.repo / 'platform' / 'svc' / 'docs' / 'specs' / 'deep-one'
        self.readme(spec=deep, key='DEP')
        self.readme(spec=self.repo / 'ignored' / 'docs' / 'specs' / 'hidden', key='HID')
        self.assertEqual(aidlc.find_spec(self.repo, 'deep-one'), deep)
        self.assertIsNone(aidlc.find_spec(self.repo, 'hidden'))
        self.readme(spec=deep, key='RFD')
        self.assertFails(aidlc.check(self.spec, 'accepted'), 'platform/svc/docs/specs/deep-one')

    def test_specs_for_branch_returns_any_status(self):
        self.readme(status='shipped', branch='feat/refunds')
        self.assertEqual(aidlc.specs_for_branch(self.repo, 'feat/refunds'), [self.spec])

    def test_repo_option_is_normalized_to_the_top_level(self):
        code, payload = self.cli_json('status', '--repo', self.repo / 'src')
        self.assertEqual(code, 0)
        self.assertEqual(self.cli('check', 'refunds', '--repo', self.repo / 'src')[0], 0)

    def test_filesystem_fallback_outside_git(self):
        folder = self.base / 'plain'
        self.readme(spec=folder / 'a' / 'b' / 'docs' / 'specs' / 'x', key='XX')
        self.readme(spec=folder / 'node_modules' / 'p' / 'docs' / 'specs' / 'y', key='YY')
        self.assertEqual([i['slug'] for i in aidlc.status(folder)], ['x'])

    def test_fast_status_runs_no_contract_gate(self):
        self.readme(contract='external')
        item = [i for i in aidlc.status(self.repo, fast=True) if i['slug'] == 'refunds'][0]
        self.assertTrue(item['passes'], item)


class RobustnessTest(Base):
    def test_malformed_files_are_findings_not_tracebacks(self):
        self.verified_ready()
        (self.spec / 'spec.md').write_bytes(b'# x\n\xff\xfe broken\n')
        self.assertFails(aidlc.check(self.spec, 'verified'), 'docs/specs/refunds/spec.md')

    def test_readme_without_frontmatter(self):
        self.spec_file('README.md', '# refunds\n')
        self.assertFails(aidlc.check(self.spec, 'accepted'), 'README.md:1: no frontmatter')
        self.readme(status='drafting')
        self.assertFails(aidlc.check(self.spec), 'not an AIDLC stage')

    def test_findings_use_repo_relative_paths(self):
        self.accepted_ready(approved_by='')
        for _, message in aidlc.check(self.spec, 'accepted'):
            self.assertNotIn(str(self.base), message)

    def test_every_command_prints_json(self):
        self.verified_ready()
        commands = [('status',), ('check', 'refunds'), ('next', 'refunds'), ('task-done', 'refunds', 'T1'),
                    ('verify', 'refunds'), ('advance', 'refunds', 'verified'), ('init', 'payouts', '--key', 'PAY'),
                    ('approve', 'refunds', '--by', 'Tea'), ('check', 'nope')]
        for argv in commands:
            code, payload = self.cli_json(*argv)
            self.assertIn(code, (0, 1, 2), argv)
            self.assertEqual((payload['command'], payload['exit']), (argv[0], code), argv)
        self.assertIn('error', self.cli_json('check', 'nope')[1])

    def test_the_removed_commands_are_gone(self):
        for name in ('ruling', 'stamp', 'attest', 'trace', 'lint'):
            self.assertEqual(self.cli(name, 'refunds')[0], 2, name)


if __name__ == '__main__':
    unittest.main()
