"""8.2.0: skills are model-invocable, aidlc invokes the stages with the Skill tool, the session bootstrap is gone."""
import json
import pathlib
import re
import unittest

ROOT = pathlib.Path(__file__).resolve().parent.parent
PLUGIN = ROOT / 'plugins' / 'aegisops-harness'
STAGES = ('specify', 'plan', 'execute', 'verify', 'integrate', 'learn')  # the book's loop (ch. 6)
SKILLS = sorted((PLUGIN / 'skills').glob('*/SKILL.md'))
DOCS_COMMANDS = ('generate-service-docs', 'upgrade-service-docs')


def head(path):
    return re.match(r'\A---\n(.*?)\n---', path.read_text(), re.S).group(1)


def description(path):
    match = re.search(r'^description:\s*(.*)$', head(path), re.M)
    return match.group(1).strip().strip('"')


class DirectSkillsTest(unittest.TestCase):
    def test_no_skill_disables_model_invocation(self):
        self.assertTrue(SKILLS)
        for path in SKILLS:
            if path.parent.name not in DOCS_COMMANDS:
                self.assertNotIn('disable-model-invocation', head(path), path.parent.name)

    def test_the_docs_commands_stay_user_started(self):
        for name in DOCS_COMMANDS:
            self.assertIn('disable-model-invocation: true', head(PLUGIN / 'skills' / name / 'SKILL.md'), name)
        self.assertFalse((PLUGIN / 'commands').exists(), 'commands/ is the legacy format: user-started commands are skills')

    def test_aidlc_invokes_each_stage_with_the_skill_tool(self):
        text = (PLUGIN / 'skills' / 'aidlc' / 'SKILL.md').read_text()
        for stage in STAGES:
            self.assertIn(f'`aegisops-harness:{stage}`', text, stage)
        self.assertIn('Skill tool', text)
        self.assertNotIn('Read the stage', text)
        self.assertNotRegex(text, r'skills/\w[\w-]*/SKILL\.md')

    def test_no_skill_tells_the_model_to_read_another_skill_file(self):
        for path in SKILLS:
            self.assertNotRegex(path.read_text(), r'skills/[\w-]+/SKILL\.md', path.parent.name)
        for name in ('execute', 'fix'):
            self.assertIn('`aegisops-harness:test-driven-development`', (PLUGIN / 'skills' / name / 'SKILL.md').read_text())

    def test_8_3_0_the_agent_and_skill_the_book_does_not_teach_are_gone(self):
        self.assertEqual(sorted(p.name for p in (PLUGIN / 'agents').glob('*.md')), ['code-reviewer.md'])
        self.assertFalse((PLUGIN / 'skills' / 'systematic-debugging').exists())

    def test_the_session_bootstrap_is_gone(self):
        self.assertFalse((PLUGIN / 'skills' / 'session-bootstrap').exists())
        self.assertFalse((PLUGIN / 'hooks' / 'session-start').exists())
        # 8.8.0: the one SessionStart hook loads rules/ (a plugin has no rules component); it injects no snapshot or table
        session = json.loads((PLUGIN / 'hooks' / 'hooks.json').read_text())['hooks'].get('SessionStart', [])
        self.assertEqual([h['command'].split('/')[-1].rstrip('"') for e in session for h in e['hooks']], ['rules-loader.py'])
        for path in ROOT.rglob('*'):
            if (not path.is_file() or '.git' in path.parts or '__pycache__' in path.parts
                    or path.name in ('CHANGELOG.md', 'test_direct_skills.py')):
                continue
            text = path.read_text(errors='ignore')
            self.assertNotIn('session-bootstrap', text, str(path))
            self.assertNotIn('session-start', text, str(path))

    def test_the_evidence_rule_survives_in_review(self):
        self.assertIn('file:line', (PLUGIN / 'skills' / 'verify' / 'SKILL.md').read_text())

    def test_descriptions_are_one_line_of_about_thirty_words(self):
        for path in SKILLS:
            text = description(path)
            self.assertLessEqual(len(text.split()), 32, '%s: %s' % (path.parent.name, text))
            self.assertEqual(len(re.findall(r'^description:', head(path), re.M)), 1)

    def test_stage_descriptions_say_they_run_only_on_request(self):
        for stage in STAGES:
            text = description(PLUGIN / 'skills' / stage / 'SKILL.md')
            self.assertIn('only when', text, stage)
            self.assertIn('/aegisops-harness:aidlc', text, stage)

    def test_8_4_2_the_spec_is_not_written_before_the_questions_are_answered(self):
        text = (PLUGIN / 'skills' / 'specify' / 'SKILL.md').read_text()
        self.assertIn('draft no spec.md content until the rounds end', text)
        self.assertNotIn('draft with your recommended answer', text)

    def test_8_4_2_the_plan_reads_how_the_code_handles_the_concern_first(self):
        self.assertIn('how the existing code handles', (PLUGIN / 'skills' / 'plan' / 'SKILL.md').read_text())

    def test_8_4_2_build_keeps_spec_and_plan_and_records_surprises(self):
        text = (PLUGIN / 'skills' / 'execute' / 'SKILL.md').read_text()
        self.assertIn('Never edit spec.md or plan.md', text)
        self.assertIn('stop and report what you tried', text)
        self.assertIn('## Surprises', text)


    def test_8_4_2_the_skills_agree_on_where_the_spec_questions_are_asked(self):
        spec = (PLUGIN / 'skills' / 'specify' / 'SKILL.md').read_text()
        aidlc = (PLUGIN / 'skills' / 'aidlc' / 'SKILL.md').read_text()
        step6 = spec[spec.index('5. **Approval stop'):spec.index('Write PROGRESS.md')]
        self.assertNotIn('AskUserQuestion', step6.split('Then `Approve spec')[0])
        self.assertIn('`specify` steps 3 and 5', aidlc)
        self.assertNotIn('`specify` step 5,', aidlc)

    def test_8_4_2_pasted_and_delegated_specs_have_a_defined_path(self):
        step3 = (PLUGIN / 'skills' / 'specify' / 'SKILL.md').read_text().split('3. **Interview')[1].split('\n4. ')[0]
        self.assertIn('rounds only for the gaps', step3)
        self.assertIn('skips the rounds: every item below that is a no is recorded as `Assumption:`', step3)

    def test_8_4_2_the_docs_that_list_the_progress_headings_name_surprises(self):
        for doc in (PLUGIN / 'references' / 'documentation-layout.md', PLUGIN / 'skills' / 'specify' / 'SKILL.md',
                    ROOT / 'HOW-IT-WORKS.md'):
            self.assertIn('urprises', doc.read_text(), doc.name)


class EvidenceAndCourseCorrectionTest(unittest.TestCase):
    """8.6.0: zero findings still needs evidence; a spec that is wrong is amended through approval, not edited in place."""

    def text(self, *parts):
        return PLUGIN.joinpath(*parts).read_text()

    def test_reviewer_names_evidence_for_every_pass_and_a_clean_review(self):
        text = self.text('agents', 'code-reviewer.md')
        self.assertIn('A `pass` with no evidence is a rubber stamp', text)
        self.assertRegex(text, r'file:line or the test')

    def test_review_skill_sends_an_evidence_free_clean_review_back(self):
        text = self.text('skills', 'verify', 'SKILL.md')
        self.assertIn('goes back to the reviewer once', text)
        self.assertIn('names its evidence', text)

    def test_build_amends_a_wrong_spec_through_approval(self):
        text = self.text('skills', 'execute', 'SKILL.md')
        self.assertIn('advance <f> proposed --back --reason', text)
        self.assertIn('Never edit spec.md or plan.md in place', text)

    def test_plan_gets_a_readiness_review_before_the_approval_stop(self):
        plan = self.text('skills', 'plan', 'SKILL.md')
        self.assertIn('Readiness review', plan)
        self.assertLess(plan.index('Readiness review'), plan.index('**Approval stop'))
        self.assertIn('mode: readiness', plan)
        agent = self.text('agents', 'code-reviewer.md')
        self.assertIn('## Readiness mode', agent)
        for item in ('criteria', 'plan', 'tasks'):
            self.assertIn(f'- {item}:', agent.split('## Readiness mode')[1], item)
        self.assertIn('Verdict: READY', agent)
        self.assertIn('NOT_READY', agent)

    def test_readiness_mode_reads_no_diff_and_writes_no_review_md(self):
        mode = self.text('agents', 'code-reviewer.md').split('## Readiness mode')[1]
        self.assertIn('no diff', mode)
        self.assertIn('not review.md', mode)


if __name__ == '__main__':
    unittest.main()
