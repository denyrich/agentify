#!/usr/bin/env python3
"""Agentify CLI — trust-check an agentic site, or run the demo server.

Usage:
  python3 cli.py check https://example.com            # score its manifest 0-100
  python3 cli.py check https://example.com --json     # machine-readable output
  python3 cli.py serve                                # demo server on :8000
  python3 cli.py serve --port 8080
"""
import argparse
import json
import sys

sys.path.insert(0, __file__.rsplit("/", 1)[0])
from server import check_trust  # noqa: E402


def main():
    ap = argparse.ArgumentParser(description="Agentify CLI")
    sub = ap.add_subparsers(dest="cmd", required=True)
    c = sub.add_parser("check", help="trust-check an agentic website by URL")
    c.add_argument("url")
    c.add_argument("--json", action="store_true", help="print raw JSON")
    s = sub.add_parser("serve", help="run the demo server")
    s.add_argument("--host", default="127.0.0.1")
    s.add_argument("--port", type=int, default=8000)
    args = ap.parse_args()

    if args.cmd == "check":
        result = check_trust(args.url)
        if args.json:
            print(json.dumps(result, indent=2))
            return 0
        print(f"{result.get('name') or args.url} — score {result['score']}/100, grade {result['grade']}")
        if result.get("manifest_url"):
            print(f"manifest: {result['manifest_url']}")
        for chk in result["checks"]:
            print(f"  {'PASS' if chk['pass'] else 'FAIL'}  {chk['name']}" +
                  (f" — {chk['detail']}" if chk.get("detail") else ""))
        if result.get("error"):
            print(f"error: {result['error']}")
        return 0 if result["score"] >= 60 else 1

    if args.cmd == "serve":
        sys.argv = ["server.py", "--host", args.host, "--port", str(args.port)]
        import server
        server.main()
        return 0
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
