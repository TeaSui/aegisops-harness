"""8.2.0: skills are model-invocable, aidlc invokes the stages with the Skill tool, the session bootstrap is gone."""
import json
import pathlib
import re
import unittest

ROOT = pathlib.Path(__file__).resolve().parent.parent
PLUGIN = ROOT / 'plugins' / 'aegisops-harness'
STAGES = ('spec', 'plan', 'build', 'verify', 'review', 'ship')
SKILLS = sorted((PLUGIN / 'skills').glob('*/SKILL.md'))


def head(path):
    return re.match(r'\A---\n(.*?)\n---', path.read_text(), re.S).group(1)


def description(path):
    match = re.search(r'^description:\s*(.*)$', head(path), re.M)
    return match.group(1).strip().strip('"')


class DirectSkillsTest(unittest.TestCase):
    def test_no_skill_disables_model_invocation(self):
        self.assertTrue(SKILLS)
        for path in SKILLS:
            self.assertNotIn('disable-model-invocation', head(path), path.parent.name)

    def test_the_docs_commands_stay_user_started(self):
        for name in ('generate-service-docs', 'upgrade-service-docs'):
            self.assertIn('disable-model-invocation: true', head(PLUGIN / 'commands' / f'{name}.md'), name)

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
        for name in ('build', 'fix'):
            self.assertIn('`aegisops-harness:test-driven-development`', (PLUGIN / 'skills' / name / 'SKILL.md').read_text())

    def test_8_3_0_the_agent_and_skill_the_book_does_not_teach_are_gone(self):
        self.assertEqual(sorted(p.name for p in (PLUGIN / 'agents').glob('*.md')), ['code-reviewer.md'])
        self.assertFalse((PLUGIN / 'skills' / 'systematic-debugging').exists())

    def test_the_session_bootstrap_is_gone(self):
        self.assertFalse((PLUGIN / 'skills' / 'session-bootstrap').exists())
        self.assertFalse((PLUGIN / 'hooks' / 'session-start').exists())
        self.assertNotIn('SessionStart', json.loads((PLUGIN / 'hooks' / 'hooks.json').read_text())['hooks'])
        for path in ROOT.rglob('*'):
            if (not path.is_file() or '.git' in path.parts or '__pycache__' in path.parts
                    or path.name in ('CHANGELOG.md', 'test_direct_skills.py')):
                continue
            text = path.read_text(errors='ignore')
            self.assertNotIn('session-bootstrap', text, str(path))
            self.assertNotIn('session-start', text, str(path))

    def test_the_evidence_rule_survives_in_review(self):
        self.assertIn('file:line', (PLUGIN / 'skills' / 'review' / 'SKILL.md').read_text())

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
        text = (PLUGIN / 'skills' / 'spec' / 'SKILL.md').read_text()
        self.assertIn('write no spec.md until the rounds end', text)
        self.assertNotIn('draft with your recommended answer', text)

    def test_8_4_2_the_plan_reads_how_the_code_handles_the_concern_first(self):
        self.assertIn('how the existing code handles', (PLUGIN / 'skills' / 'plan' / 'SKILL.md').read_text())

    def test_8_4_2_build_keeps_spec_and_plan_and_records_surprises(self):
        text = (PLUGIN / 'skills' / 'build' / 'SKILL.md').read_text()
        self.assertIn('Do not edit spec.md or plan.md', text)
        self.assertIn('stop and report what you tried', text)
        self.assertIn('## Surprises', text)


if __name__ == '__main__':
    unittest.main()
