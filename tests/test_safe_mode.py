import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "main"))

import ddos_tool
import rata_lite


class TestDdosSafeMode(unittest.TestCase):
    def test_import_does_not_exit(self):
        self.assertFalse(ddos_tool.garuda_available())

    def test_validate_url(self):
        self.assertTrue(ddos_tool.validate_target_url("https://example.com")[0])
        self.assertFalse(ddos_tool.validate_target_url("")[0])
        self.assertFalse(ddos_tool.validate_target_url("example.com")[0])
        self.assertFalse(ddos_tool.validate_target_url("ftp://example.com")[0])

    def test_clamps(self):
        self.assertEqual(ddos_tool.clamp_connections("99999"), 1000)
        self.assertEqual(ddos_tool.clamp_connections("x"), 100)
        self.assertEqual(ddos_tool.clamp_duration("-5"), 0)
        self.assertEqual(ddos_tool.clamp_duration("99999"), 3600)

    def test_run_disabled_without_garuda(self):
        self.assertFalse(ddos_tool.DDoSAttackTool().run())


class TestMenu(unittest.TestCase):
    def test_actions(self):
        self.assertEqual(rata_lite.menu_action("11"), "seeker")
        self.assertEqual(rata_lite.menu_action("12"), "ddos")
        self.assertEqual(rata_lite.menu_action("15"), "exit")
        self.assertEqual(rata_lite.menu_action("99"), "invalid")
        self.assertEqual(rata_lite.menu_action(""), "invalid")

    def test_dry_run(self):
        self.assertEqual(rata_lite.main(["--dry-run"]), 0)

    def test_check(self):
        checks = rata_lite.check_environment()
        self.assertIn("root", checks)
        self.assertIn("wireless_interfaces", checks)


if __name__ == "__main__":
    unittest.main()
