"""The QA return numbers security controls too: only its Findings section may hold review findings (no ID clash with the
code reviewers' S<n>/Q<n>)."""
import hashlib
import pathlib
import sys
import unittest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from test_aidlc import aidlc  # noqa: E402


def stored(axis, body):
    sha = hashlib.sha256(body.encode('utf-8')).hexdigest()
    return f'---\nagent: a\naxis: {axis}\nsha256: {sha}\nrecorded: now\n---\n{body}'


class ReturnIdsTest(unittest.TestCase):
    QA = '### Findings\n- QA-F1 (should): x\n### Security controls\n- S1 (internal url from config): verified\n- Q2: n/a\nVerdict: GO\n'

    def test_a_qa_return_ignores_numbered_controls_outside_findings(self):
        item, problems = aidlc.parse_return(stored('qa', self.QA), 'r.md')
        self.assertEqual((item['findings'], problems), ([], []))

    def test_a_qa_return_never_owns_reviewer_ids_even_under_findings(self):
        item, _ = aidlc.parse_return(stored('qa', '### Findings\n- [ ] Q1 (Low): x\n- S2 (must): y\nVerdict: GO\n'), 'r.md')
        self.assertEqual(item['findings'], [])

    def test_reviewer_returns_are_read_as_before(self):
        item, _ = aidlc.parse_return(stored('spec', '- [ ] S1 (must): a\n### Other\n- [ ] S2 (nit): b\n'), 'r.md')
        self.assertEqual(item['findings'], [('S1', 'must'), ('S2', 'nit')])


if __name__ == '__main__':
    unittest.main()
