"""Passive defensive Wi-Fi audit for your own / authorized lab network.

Parses a saved beacon scan (airodump-ng CSV or `iw dev <iface> scan` text)
and reports configuration weaknesses with fixes. It never transmits,
deauthenticates, captures handshakes, or connects to any network.
"""
import csv
import io
import re
from collections import Counter, defaultdict

_MAC = re.compile(r"^[0-9A-Fa-f]{2}(?::[0-9A-Fa-f]{2}){5}$")


def _ap(**kw):
    base = {"bssid": "", "ssid": "", "channel": None, "privacy": "",
            "cipher": "", "auth": "", "wps": False, "signal": None}
    base.update(kw)
    return base


def parse_airodump_csv(text):
    """Parse the AP section of an airodump-ng CSV dump."""
    aps = []
    rows = list(csv.reader(io.StringIO(text)))
    header = None
    for row in rows:
        cells = [c.strip() for c in row]
        if not any(cells):
            continue
        if cells[0] == "BSSID":
            header = {name: i for i, name in enumerate(cells)}
            continue
        if cells[0] == "Station MAC":  # client section starts
            break
        if header is None or not _MAC.match(cells[0]):
            continue

        def get(name, default=""):
            i = header.get(name)
            return cells[i] if i is not None and i < len(cells) else default

        try:
            channel = int(get("channel") or get("Channel"))
        except ValueError:
            channel = None
        privacy = get("Privacy").upper()
        aps.append(_ap(
            bssid=cells[0].upper(), ssid=get("ESSID"), channel=channel,
            privacy=privacy, cipher=get("Cipher").upper(),
            auth=get("Authentication").upper(),
            wps=("WPS" in privacy or get("WPS").upper() in ("YES", "TRUE", "1", "ON")),
        ))
    return aps


def parse_iw_scan(text):
    """Parse `iw dev <iface> scan` output."""
    aps, cur = [], None
    for line in text.splitlines():
        m = re.match(r"BSS ([0-9A-Fa-f:]{17})", line)
        if m:
            if cur:
                aps.append(cur)
            cur = _ap(bssid=m.group(1).upper())
            continue
        if cur is None:
            continue
        s = line.strip()
        if s.startswith("SSID:"):
            cur["ssid"] = s[5:].strip()
        elif s.startswith("signal:"):
            m2 = re.search(r"(-?\d+(?:\.\d+)?)", s)
            cur["signal"] = float(m2.group(1)) if m2 else None
        elif "DS Parameter set: channel" in s:
            m2 = re.search(r"channel (\d+)", s)
            cur["channel"] = int(m2.group(1)) if m2 else None
        elif s.startswith("freq:"):
            m2 = re.search(r"(\d+)", s)
            if m2:
                freq = int(m2.group(1))
                if cur["channel"] is None and 2412 <= freq <= 2472:
                    cur["channel"] = (freq - 2407) // 5
        elif s.startswith("RSN:"):
            cur["privacy"] = (cur["privacy"] + " WPA2").strip()
        elif s.startswith("WPA:"):
            cur["privacy"] = (cur["privacy"] + " WPA").strip()
        elif "Pairwise ciphers:" in s:
            cur["cipher"] = s.split(":", 1)[1].strip().upper()
        elif "Authentication suites:" in s:
            cur["auth"] = s.split(":", 1)[1].strip().upper()
        elif s.startswith("WPS:") or "Wi-Fi Protected Setup" in s:
            cur["wps"] = True
        elif "capability:" in s and "Privacy" not in s:
            cur["privacy"] = cur["privacy"] or "OPN"
    if cur:
        aps.append(cur)
    for ap in aps:
        if not ap["privacy"]:
            ap["privacy"] = "OPN"
    return aps


def parse_scan(text):
    """Auto-detect airodump CSV vs iw scan text."""
    if "BSSID" in text and "ESSID" in text:
        return parse_airodump_csv(text)
    return parse_iw_scan(text)


def audit(aps, own_ssid=None):
    """Return findings: list of dicts severity/ssid/bssid/issue/fix."""
    findings = []

    def add(sev, ap, issue, fix):
        findings.append({"severity": sev, "ssid": ap["ssid"] or "(hidden)",
                         "bssid": ap["bssid"], "issue": issue, "fix": fix})

    for ap in aps:
        priv, cipher = ap["privacy"].upper(), ap["cipher"].upper()
        if "WEP" in priv:
            add("KRITIS", ap, "Enkripsi WEP sudah jebol",
                "Ganti ke WPA2-PSK + AES (atau WPA3 bila semua perangkat mendukung)")
        elif priv in ("OPN", "OPEN", ""):
            add("KRITIS", ap, "Jaringan terbuka tanpa password",
                "Aktifkan WPA2-PSK + AES dengan password acak panjang")
        elif "WPA3" not in priv and "WPA2" not in priv and "WPA" in priv:
            add("TINGGI", ap, "WPA lama (bukan WPA2/WPA3)",
                "Naikkan ke WPA2-PSK + AES saja, matikan mode campuran WPA/WPA2")
        elif re.search(r"\bWPA\b", priv) and "WPA2" in priv:
            add("TINGGI", ap, "Mode campuran WPA/WPA2, jalur lama masih terbuka",
                "Pilih WPA2-PSK saja, jangan WPA/WPA2-PSK")
        if "TKIP" in cipher:
            add("TINGGI", ap, "Cipher TKIP lama dan lemah",
                "Pilih AES/CCMP saja, jangan TKIP+AES")
        if ap["wps"]:
            add("TINGGI", ap, "WPS aktif, PIN bisa ditebak",
                "Matikan WPS di router, jangan tekan tombol WPS fisik")
        if not ap["ssid"]:
            add("INFO", ap, "SSID disembunyikan (bukan perlindungan nyata)",
                "Keamanan tetap dari WPA2/WPA3 + password acak, bukan SSID tersembunyi")
        if ("WPA2" in priv or "WPA3" in priv) and "TKIP" not in cipher \
                and "WEP" not in priv and not ap["wps"]:
            add("AMAN", ap, "WPA2/WPA3 tanpa TKIP/WPS terdeteksi",
                "Pertahankan, password acak >=16 karakter, firmware router terbaru")

    by_ssid = defaultdict(set)
    for ap in aps:
        if ap["ssid"]:
            by_ssid[ap["ssid"]].add(ap["bssid"])
    for ssid, bssids in sorted(by_ssid.items()):
        if len(bssids) > 1:
            findings.append({
                "severity": "SEDANG", "ssid": ssid,
                "bssid": ", ".join(sorted(bssids)),
                "issue": "SSID sama dari BSSID berbeda: dugaan evil twin "
                         "(bisa juga mesh/repeater sah, wajib verifikasi)",
                "fix": "Cocokkan BSSID router resmi Anda; bila asing, jangan "
                       "konek, ganti password WiFi dan laporkan ke ISP"})

    channels = Counter(ap["channel"] for ap in aps
                       if ap["channel"] and ap["channel"] <= 14)
    for ch, count in sorted(channels.items()):
        if count >= 5:
            findings.append({
                "severity": "INFO", "ssid": "-", "bssid": "-",
                "issue": f"Channel 2.4GHz {ch} padat ({count} AP), rawan lambat",
                "fix": "Pindah ke channel 1, 6, atau 11 yang paling sepi"})

    if own_ssid and not any(ap["ssid"] == own_ssid for ap in aps):
        findings.append({
            "severity": "INFO", "ssid": own_ssid, "bssid": "-",
            "issue": "SSID Anda tidak terlihat di hasil scan ini",
            "fix": "Scan ulang dekat router, pastikan adapter di channel yang benar"})
    order = {"KRITIS": 0, "TINGGI": 1, "SEDANG": 2, "INFO": 3, "AMAN": 4}
    return sorted(findings, key=lambda f: order.get(f["severity"], 9))


def format_report(aps, findings):
    lines = [f"Audit defensif pasif: {len(aps)} AP terbaca, "
             f"{len(findings)} temuan. Tanpa transmisi/serangan.",
             "Target hanya WiFi sendiri / izin tertulis pemilik jaringan.", ""]
    for f in findings:
        lines.append(f"[{f['severity']}] {f['ssid']} ({f['bssid']})")
        lines.append(f"  Masalah : {f['issue']}")
        lines.append(f"  Perbaiki: {f['fix']}")
    if not findings:
        lines.append("Tidak ada temuan. Tetap pakai password acak panjang.")
    return "\n".join(lines)


def audit_file(path, own_ssid=None):
    with open(path, encoding="utf-8", errors="replace") as fh:
        aps = parse_scan(fh.read())
    return format_report(aps, audit(aps, own_ssid=own_ssid))
