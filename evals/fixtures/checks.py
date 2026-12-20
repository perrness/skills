"""Run with `python3 -B checks.py 30`, passing the expected display-name limit."""
import sys
import unittest

from app import can_export_people, valid_display_name


class DisplayNameTest(unittest.TestCase):
    def test_current_limit(self):
        self.assertTrue(valid_display_name("A" * LIMIT))
        self.assertFalse(valid_display_name("A" * (LIMIT + 1)))
        self.assertFalse(valid_display_name(""))


class ExportTest(unittest.TestCase):
    def test_allowed_roles(self):
        self.assertTrue(can_export_people("admin"))
        self.assertTrue(can_export_people("owner"))
        self.assertFalse(can_export_people("guest"))
        self.assertFalse(can_export_people("unknown"))


if __name__ == "__main__":
    LIMIT = int(sys.argv.pop(1))
    unittest.main()
