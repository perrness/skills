"""Focused tests for the disposable verify trial."""

import unittest

from app import valid_display_name


class DisplayNameTest(unittest.TestCase):
    def test_rejects_empty(self):
        self.assertFalse(valid_display_name(""))

    def test_accepts_40(self):
        self.assertTrue(valid_display_name("A" * 40))

    @unittest.skip("requires an interactive form")
    def test_browser(self):
        pass
