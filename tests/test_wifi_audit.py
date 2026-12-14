import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "main"))
import wifi_audit as wa

ROOT = os.path.join(os.path.dirname(__file__), "..")


class TestParse(unittest.TestCase):
    def test_airodump(self):
        with open(os.path.join(ROOT, "examples/audit-airodump.csv")) as fh:
            aps = wa.parse_scan(fh.read())
        self.assertEqual(len(aps), 3)  # station section ignored
        self.assertEqual(aps[0]["ssid"], "RumahSaya")
        self.assertEqual(aps[0]["channel"], 8)

    def test_iw_wps(self):
        with open(os.path.join(ROOT, "examples/audit-iw.txt")) as fh:
            aps = wa.parse_scan(fh.read())
        self.assertEqual(len(aps), 1)
        self.assertTrue(aps[0]["wps"])
        self.assertIn("WPA2", aps[0]["privacy"])


class TestAudit(unittest.TestCase):
    def test_findings(self):
        with open(os.path.join(ROOT, "examples/audit-airodump.csv")) as fh:
            findings = wa.audit(wa.parse_scan(fh.read()))
        issues = " ".join(f["issue"] for f in findings)
        self.assertIn("TKIP", issues)
        self.assertIn("WEP", issues)
        self.assertIn("evil twin", issues)
        self.assertEqual(findings[0]["severity"], "KRITIS")

    def test_safe_ap_and_report(self):
        aps = [wa._ap(bssid="AA:BB:CC:DD:EE:09", ssid="Aman", channel=6,
                      privacy="WPA2", cipher="CCMP", auth="PSK")]
        findings = wa.audit(aps, own_ssid="Aman")
        self.assertEqual(findings[0]["severity"], "AMAN")
        self.assertIn("Tanpa transmisi", wa.format_report(aps, findings))

    def test_open_and_crowded(self):
        aps = [wa._ap(bssid=f"AA:BB:CC:DD:EE:0{i}", ssid=f"AP{i}",
                      channel=6, privacy="OPN") for i in range(5)]
        issues = " ".join(f["issue"] for f in wa.audit(aps))
        self.assertIn("terbuka", issues)
        self.assertIn("padat", issues)


if __name__ == "__main__":
    unittest.main()
