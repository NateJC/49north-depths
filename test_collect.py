import unittest
from datetime import datetime

from collect import PACIFIC, SOURCE, day, parse, update


class ArchiveTests(unittest.TestCase):
    now = datetime(2026, 12, 31, 9, tzinfo=PACIFIC)
    page = ('Last updated: 12/30/26 at 11:50pm <h3>New Snow</h3> Base 24 Hours 1" '
            'Snow Depth 34&quot; Summit 24 Hours 6" Snow Depth 57" Weather Conditions')

    def test_report_day_and_late_revision(self):
        archive = {"source": SOURCE, "units": "in", "reports": []}
        late = parse(self.page, self.now)
        early = parse(self.page.replace("11:50pm", "6:18am").replace("34", "30"), self.now)
        for row in (early, late, late, early):
            update(archive, row, self.now)
        self.assertEqual(day(late), "2026-12-30")
        self.assertEqual(archive["lastCheckedDay"], "2026-12-31")
        self.assertEqual(archive["reports"], [late])
        self.assertEqual((late["base"], late["summit"]), (34, 57))

    def test_invalid_reports(self):
        for value in ('N/A', '34 cm', '-1"', '0.5"', '601"'):
            with self.assertRaises(ValueError):
                parse(self.page.replace("34&quot;", value), self.now)
        with self.assertRaises(ValueError):
            parse(self.page.replace("12/30/26", "12/30/27"), self.now)
        with self.assertRaises(ValueError):
            parse(self.page.replace("Summit", "Base"), self.now)

    def test_summer_and_zero(self):
        row = parse(self.page.replace("12/30/26", "7/4/26").replace("34", "0"), self.now)
        self.assertEqual(day(row), "2026-07-04")
        self.assertEqual(row["base"], 0)
