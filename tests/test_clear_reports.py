"""`aidlc verify` deletes the old JUnit reports first, so a build tool that skips an up-to-date test task cannot leave the
run without a fresh report."""
import pathlib
import sys
import unittest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from test_aidlc import Base, aidlc  # noqa: E402


class ClearReportsTest(Base):
    def test_old_reports_matching_the_pin_are_removed_and_nothing_else(self):
        self.write('.gitignore', 'ignored/\n*.log\nout/\n')
        old = self.write('out/reports/a.xml', '<x/>')
        keep = self.write('out/other/b.xml', '<x/>')
        aidlc._clear_reports({'junit': 'out/reports/*.xml', 'dir': self.repo})
        self.assertFalse(old.exists())
        self.assertTrue(keep.exists())

    def test_a_tracked_report_stays(self):
        tracked = self.write('reports/t.xml', '<x/>')
        self.commit()
        aidlc._clear_reports({'junit': 'reports/*.xml', 'dir': self.repo})
        self.assertTrue(tracked.exists())

    def test_a_waived_pin_removes_nothing(self):
        keep = self.write('out/reports/a.xml', '<x/>')
        aidlc._clear_reports({'junit': None, 'dir': self.repo})
        self.assertTrue(keep.exists())


if __name__ == '__main__':
    unittest.main()
