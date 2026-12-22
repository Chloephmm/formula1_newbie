"""GitHub Actions caller. Standard library only. No provider credentials."""

import http.client
import json
import os
import urllib.parse

from .signing import signed


def main():
    base = urllib.parse.urlsplit(os.environ["WA_SERVICE_URL"])
    key = os.environ["WA_SCHEDULER_KEY"]
    if base.scheme != "https" or not base.hostname or len(key) < 32:
        raise ValueError("Configure the scheduler URL and key")
    dry = os.environ.get("GITHUB_EVENT_NAME") != "schedule"
    body = json.dumps({"dry_run": dry}).encode()
    conn = http.client.HTTPSConnection(base.hostname, timeout=120)
    try:
        conn.request("POST", "/reconcile", body, signed(key, "/reconcile", body))
        response = conn.getresponse()
        if response.status != 200:
            raise RuntimeError("Reconciliation unavailable")
        receipt = json.loads(response.read())
        if (
            receipt.get("action") != "reconcile"
            or receipt.get("ok") is not True
            or (dry and not receipt.get("dry_run"))
        ):
            raise RuntimeError("Invalid reconciliation acknowledgement")
        print("Reconciliation acknowledged", "dry run" if dry else "scheduled")
    finally:
        conn.close()


if __name__ == "__main__":
    main()
