#!/usr/bin/env python3
"""End-to-end smoke script hitting every SupplyGuard frontend and API endpoint."""
from __future__ import annotations

import argparse
import json
import urllib.error
import urllib.request


def _request(url: str, method: str = "GET", body: dict | None = None) -> tuple[int, str, str]:
    data = json.dumps(body).encode("utf-8") if body is not None else None
    headers = {"Content-Type": "application/json"} if body is not None else {}
    req = urllib.request.Request(url, data=data, headers=headers, method=method)
    with urllib.request.urlopen(req, timeout=10) as resp:
        return resp.status, resp.headers.get("Content-Type", ""), resp.read().decode("utf-8", errors="replace")


def main() -> int:
    parser = argparse.ArgumentParser(description="Smoke-test all SupplyGuard endpoints.")
    parser.add_argument("--base-url", default="http://localhost:3000", help="Frontend/proxy base URL")
    parser.add_argument("--backend-url", default="http://127.0.0.1:8000", help="Direct backend URL")
    args = parser.parse_args()

    base = args.base_url.rstrip("/")
    backend = args.backend_url.rstrip("/")

    checks: list[tuple[str, str, str, dict | None]] = [
        ("Frontend /", "GET", f"{base}/", None),
        ("Frontend /dashboard", "GET", f"{base}/dashboard", None),
        ("Frontend /suppliers", "GET", f"{base}/suppliers", None),
        ("Frontend /alerts", "GET", f"{base}/alerts", None),
        ("Backend /", "GET", f"{backend}/", None),
        ("Backend /docs", "GET", f"{backend}/docs", None),
        ("API /api/status", "GET", f"{base}/api/status", None),
        ("API /api/news", "GET", f"{base}/api/news?limit=10", None),
        ("API /api/risk", "GET", f"{base}/api/risk?limit=10", None),
        ("API /api/trend", "GET", f"{base}/api/trend?days=7", None),
        ("API /api/changes", "GET", f"{base}/api/changes", None),
        ("API /api/feedback", "GET", f"{base}/api/feedback", None),
        ("API /api/suppliers", "GET", f"{base}/api/suppliers", None),
        ("API /api/routes", "GET", f"{base}/api/routes", None),
        ("API /api/exposure", "GET", f"{base}/api/exposure", None),
        ("API /api/alerts/rules", "GET", f"{base}/api/alerts/rules", None),
        ("API /api/alerts/history", "GET", f"{base}/api/alerts/history", None),
        ("API /api/stream", "GET", f"{base}/api/stream?once=1", None),
        ("API /api/chat", "POST", f"{base}/api/chat", {"message": "What is the biggest risk today?", "history": []}),
    ]

    failures = 0
    for label, method, url, payload in checks:
        try:
            status, ctype, text = _request(url, method=method, body=payload)
            if status != 200:
                print(f"FAIL {label}: HTTP {status}")
                failures += 1
                continue
            if "/api/" in url and "/api/stream" not in url:
                json.loads(text)
            elif "/api/stream" in url and "event: connected" not in text:
                print(f"FAIL {label}: missing SSE connected event")
                failures += 1
                continue
            print(f"OK   {label} ({status}, {ctype.split(';')[0]})")
        except (urllib.error.URLError, json.JSONDecodeError, Exception) as exc:
            print(f"FAIL {label}: {exc}")
            failures += 1

    if failures:
        print(f"\nSmoke check failed: {failures} endpoint(s) failed.")
        return 1
    print(f"\nAll {len(checks)} smoke checks passed.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
