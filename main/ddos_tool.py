"""Web/Server load-test menu (safe mode).

The Garuda-DOS-Toolkit dependency is not bundled in this repository, so
this module intentionally does NOT execute any flood/Slowloris traffic.
It validates input and explains the missing dependency instead of
crashing the whole toolkit at import time (previous behaviour:
sys.exit(1) on import killed rata_lite.py before the menu appeared).
"""
import os
from urllib.parse import urlparse

RED = "\033[0;31m"
GREEN = "\033[0;32m"
YELLOW = "\033[1;33m"
NC = "\033[0m"

MAX_CONNECTIONS = 1000
MAX_DURATION = 3600


def garuda_available():
    path = os.path.abspath(os.path.join(
        os.path.dirname(__file__), "..", "tools", "Garuda-DOS-Toolkit"))
    return os.path.isdir(path)


def validate_target_url(url):
    """Return (ok, reason). Pure function, unit-tested."""
    if not url or not url.strip():
        return False, "Target URL cannot be empty."
    parsed = urlparse(url.strip())
    if parsed.scheme not in ("http", "https") or not parsed.netloc:
        return False, "Invalid URL format. Please include http:// or https://."
    return True, ""


def clamp_connections(value, default=100):
    try:
        n = int(value)
    except (TypeError, ValueError):
        return default
    return max(1, min(n, MAX_CONNECTIONS))


def clamp_duration(value, default=60):
    try:
        n = int(value)
    except (TypeError, ValueError):
        return default
    return max(0, min(n, MAX_DURATION))


class DDoSAttackTool:
    """Menu entry kept for compatibility; execution disabled when the
    Garuda dependency is absent (the case in this repository)."""

    def __init__(self, log_func=None):
        self._log = log_func or (lambda level, msg: None)

    def run(self):
        print(f"{YELLOW}=== Web/Server Load Test (safe mode) ==={NC}")
        if not garuda_available():
            print(f"{RED}Garuda-DOS-Toolkit is not bundled in this "
                  f"repository, so this module is disabled.{NC}")
            print("Use it only against systems you own or are "
                  "explicitly authorized to test, in an isolated lab.")
            self._log("WARNING", "DDoS module disabled: Garuda missing.")
            return False
        print(f"{YELLOW}Garuda found, but active flood execution is "
              f"disabled in safe mode.{NC}")
        self._log("WARNING", "DDoS execution disabled in safe mode.")
        return False
