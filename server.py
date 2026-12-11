#!/usr/bin/env python3
"""Agentify demo server — zero dependencies (Python 3 stdlib only).

Serves the open agentic website in site/ plus a tiny JSON API so other
agents can call it:

  GET  /agent-network.json        conforming agent-network manifest
  GET  /.well-known/agent.json    discovery manifest
  GET  /llms.txt                  agent-readable site summary
  GET  /runtime.js                browser runtime (also served statically)
  GET  /api/actions               list of callable actions
  POST /api/invoke                {"action": ..., "input": {...}}
  GET  /api/trust?url=<url>       trust-check another agentic site (0-100)

Demo only: orders live in memory, no payment, no personal data stored.

Usage:
  python3 server.py            # http://localhost:8000
  python3 server.py --port 8080
  python3 server.py --host 0.0.0.0 --port 8000
"""
import argparse
import json
import os
import re
import urllib.request
import urllib.error
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlparse, parse_qs

SITE_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "site")

# Demo catalogue — keep in sync with site/runtime.js PRODUCTS.
PRODUCTS = [
    {"id": "kopi-tubruk", "name": "Kopi Tubruk", "price_idr": 15000,
     "desc": "Robusta Palembang, gula aren, diseduh tubruk."},
    {"id": "es-kopi-susu", "name": "Es Kopi Susu Gula Aren", "price_idr": 18000,
     "desc": "Espresso, susu segar, gula aren."},
    {"id": "kopi-v60", "name": "Kopi V60 Arabika", "price_idr": 25000,
     "desc": "Arabika Gayo, pour-over V60."},
    {"id": "matcha-latte", "name": "Matcha Latte", "price_idr": 22000,
     "desc": "Matcha, susu segar, sedikit manis."},
    {"id": "roti-bakar", "name": "Roti Bakar Coklat Keju", "price_idr": 12000,
     "desc": "Roti bakar coklat-keju, teman kopi."},
    {"id": "pisang-goreng", "name": "Pisang Goreng", "price_idr": 10000,
     "desc": "Pisang goreng gula aren."},
]
STORE = {"name": "Kopi Kita (demo)", "hours": "07:00-22:00 WIB setiap hari",
         "location": "Jl. Demo No. 1, Palembang (demo)",
         "delivery": "Demo only — no real delivery.",
         "payment": "No payment — demo orders only."}
ORDERS = []

# Trust weights — keep in sync with site/runtime.js scoreManifest().
TRUST_WEIGHTS = {"reachable": 10, "valid_json": 10, "has_name_and_description": 10,
                 "has_version": 5, "has_agents": 15, "actions_documented": 10,
                 "uses_https_or_local": 10, "has_owner_or_contact": 10,
                 "has_runtime": 10, "has_discovery_files": 10}


def score_trust(doc, base_url):
    """Score a fetched agent manifest 0-100. Same checks as runtime.js."""
    if not isinstance(doc, dict):
        doc = {}
    checks = []

    def add(name, ok, detail=""):
        checks.append({"name": name, "pass": bool(ok), "detail": str(detail)})

    net = doc.get("network") if isinstance(doc.get("network"), dict) else doc
    add("reachable", True, "manifest fetched")
    add("valid_json", isinstance(doc, dict), "parsed as JSON object")
    add("has_name_and_description", bool(net.get("name") and net.get("description")),
        net.get("name", ""))
    add("has_version", bool(net.get("version") or doc.get("version")),
        net.get("version") or doc.get("version", ""))
    agents = doc.get("agents") or net.get("agents") or []
    add("has_agents", isinstance(agents, list) and len(agents) > 0, f"{len(agents)} agent(s)")
    actions = doc.get("actions") or []
    add("actions_documented",
        isinstance(actions, list) and len(actions) > 0
        and all(a.get("name") and a.get("description") for a in actions),
        f"{len(actions)} action(s)")
    add("uses_https_or_local",
        base_url.startswith("https://") or base_url.startswith("http://localhost")
        or base_url.startswith("http://127.0.0.1"), base_url)
    add("has_owner_or_contact", bool(net.get("owner") or doc.get("owner")))
    add("has_runtime", bool(net.get("runtime") or doc.get("runtime")),
        net.get("runtime") or doc.get("runtime", ""))
    add("has_discovery_files", bool(net.get("discovery") or doc.get("discovery")
                                     or doc.get("network")))
    score = sum(TRUST_WEIGHTS[c["name"]] for c in checks if c["pass"])
    grade = "A" if score >= 90 else "B" if score >= 75 else "C" if score >= 60 \
        else "D" if score >= 40 else "F"
    return {"score": score, "grade": grade, "checks": checks,
            "name": net.get("name", ""), "version": net.get("version") or doc.get("version", ""),
            "agents": len(agents), "actions": len(actions)}


def fetch_manifest(url, timeout=8):
    req = urllib.request.Request(url, headers={"Accept": "application/json",
                                              "User-Agent": "Agentify-TrustChecker/1.0"})
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        raw = resp.read(1_000_000)
    return json.loads(raw.decode("utf-8"))


def check_trust(site_url):
    """Fetch a site's manifest and score it. Returns a result dict."""
    base = site_url.rstrip("/")
    tried = []
    last_err = None
    for path in ("/agent-network.json", "/.well-known/agent.json"):
        url = base + path
        tried.append(url)
        try:
            doc = fetch_manifest(url)
            result = score_trust(doc, base)
            result["url"] = site_url
            result["manifest_url"] = url
            return result
        except Exception as exc:  # noqa: BLE001 — report, don't crash
            last_err = exc
    return {"score": 0, "grade": "F", "url": site_url, "tried": tried,
            "error": str(last_err),
            "checks": [{"name": "reachable", "pass": False,
                        "detail": "no manifest found (tried " + ", ".join(tried) + ")"}]}


def invoke(action, inp):
    """Execute one demo action. Raises ValueError on bad input."""
    inp = inp or {}
    if action == "search_products":
        q = str(inp.get("query", "")).lower()
        return [p for p in PRODUCTS
                if not q or q in (p["name"] + " " + p["desc"]).lower()]
    if action == "get_product":
        p = next((x for x in PRODUCTS if x["id"] == inp.get("id")), None)
        if not p:
            raise ValueError(f"unknown product id: {inp.get('id')}")
        return p
    if action == "get_store_info":
        return STORE
    if action == "create_order":
        items = inp.get("items") or []
        if not items:
            raise ValueError("create_order needs at least one item")
        total, lines = 0, []
        for it in items:
            p = next((x for x in PRODUCTS if x["id"] == it.get("id")), None)
            if not p:
                raise ValueError(f"unknown product id: {it.get('id')}")
            qty = int(it.get("qty", 1))
            total += p["price_idr"] * qty
            lines.append({"id": p["id"], "name": p["name"], "qty": qty,
                          "price_idr": p["price_idr"]})
        order = {"order_id": f"DEMO-{1000 + len(ORDERS)}", "items": lines,
                 "total_idr": total, "status": "demo — no payment, no fulfilment"}
        ORDERS.append(order)
        return order
    if action == "check_trust":
        if not inp.get("url"):
            raise ValueError("check_trust needs a url")
        return check_trust(inp["url"])
    raise ValueError(f"unknown action: {action}")


def load_manifest():
    with open(os.path.join(SITE_DIR, "agent-network.json"), encoding="utf-8") as fh:
        return json.load(fh)


CONTENT_TYPES = {".html": "text/html; charset=utf-8", ".js": "text/javascript; charset=utf-8",
                 ".css": "text/css; charset=utf-8", ".json": "application/json",
                 ".txt": "text/plain; charset=utf-8"}


class Handler(BaseHTTPRequestHandler):
    def log_message(self, fmt, *args):  # quieter logs
        print(f"{self.client_address[0]} {fmt % args}")

    def _send_json(self, obj, status=200):
        body = json.dumps(obj, indent=2).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def _send_file(self, rel_path):
        path = os.path.normpath(os.path.join(SITE_DIR, rel_path))
        if not path.startswith(SITE_DIR) or not os.path.isfile(path):
            return self._send_json({"error": "not found"}, 404)
        ext = os.path.splitext(path)[1]
        with open(path, "rb") as fh:
            body = fh.read()
        self.send_response(200)
        self.send_header("Content-Type", CONTENT_TYPES.get(ext, "application/octet-stream"))
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):  # noqa: N802
        parsed = urlparse(self.path)
        path, qs = parsed.path, parse_qs(parsed.query)
        if path == "/":
            return self._send_file("index.html")
        if path == "/api/actions":
            return self._send_json({"actions": load_manifest()["actions"]})
        if path == "/api/trust":
            url = (qs.get("url") or [None])[0]
            if not url or not re.match(r"^https?://", url):
                return self._send_json({"error": "pass ?url=https://..."}, 400)
            return self._send_json(check_trust(url))
        if path == "/api/orders":
            return self._send_json({"orders": ORDERS})
        rel = path.lstrip("/")
        return self._send_file(rel)

    def do_POST(self):  # noqa: N802
        if urlparse(self.path).path != "/api/invoke":
            return self._send_json({"error": "not found"}, 404)
        try:
            length = int(self.headers.get("Content-Length") or 0)
            payload = json.loads(self.rfile.read(length) or b"{}")
            result = invoke(payload.get("action"), payload.get("input") or {})
        except ValueError as exc:
            return self._send_json({"error": str(exc)}, 400)
        except Exception as exc:  # noqa: BLE001
            return self._send_json({"error": f"bad request: {exc}"}, 400)
        return self._send_json({"action": payload.get("action"), "result": result})

    def do_OPTIONS(self):  # noqa: N802 — allow browser agents on other origins
        self.send_response(204)
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Allow-Methods", "GET, POST, OPTIONS")
        self.send_header("Access-Control-Allow-Headers", "Content-Type")
        self.end_headers()


def main():
    ap = argparse.ArgumentParser(description="Agentify demo server (stdlib only)")
    ap.add_argument("--host", default="127.0.0.1")
    ap.add_argument("--port", type=int, default=8000)
    args = ap.parse_args()
    print(f"Agentify demo at http://{args.host}:{args.port}/  (Ctrl-C to stop)")
    print("  manifest: /agent-network.json   actions: /api/actions   trust: /api/trust?url=...")
    ThreadingHTTPServer((args.host, args.port), Handler).serve_forever()


if __name__ == "__main__":
    main()
