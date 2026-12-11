"""Tests for Agentify — run with: python3 -m unittest discover -s tests -v"""
import json
import os
import sys
import threading
import unittest
import urllib.request
import urllib.error

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from server import (  # noqa: E402
    PRODUCTS, STORE, check_trust, invoke, load_manifest, score_trust,
    Handler, ThreadingHTTPServer,
)


class TestManifest(unittest.TestCase):
    def test_manifest_is_valid_and_complete(self):
        m = load_manifest()
        self.assertEqual(m["spec_version"], "0.1.0")
        self.assertTrue(m["network"]["name"] and m["network"]["description"])
        self.assertTrue(m["network"]["runtime"])
        self.assertGreaterEqual(len(m["agents"]), 1)
        self.assertGreaterEqual(len(m["actions"]), 1)
        for a in m["actions"]:
            self.assertTrue(a["name"] and a["description"] and "input" in a)

    def test_manifest_scores_high(self):
        result = score_trust(load_manifest(), "https://example.invalid")
        self.assertGreaterEqual(result["score"], 90, result)

    def test_empty_manifest_scores_low(self):
        result = score_trust({}, "http://example.invalid")
        self.assertLess(result["score"], 40)


class TestActions(unittest.TestCase):
    def test_search(self):
        res = invoke("search_products", {"query": "kopi"})
        self.assertGreaterEqual(len(res), 2)
        self.assertTrue(all("kopi" in (p["name"] + p["desc"]).lower() for p in res))

    def test_get_product_and_unknown(self):
        self.assertEqual(invoke("get_product", {"id": "kopi-tubruk"})["price_idr"], 15000)
        with self.assertRaises(ValueError):
            invoke("get_product", {"id": "nope"})

    def test_store_info(self):
        self.assertIn("WIB", invoke("get_store_info", {})["hours"])

    def test_create_order_demo_only(self):
        order = invoke("create_order", {"items": [{"id": "kopi-tubruk", "qty": 2}]})
        self.assertEqual(order["total_idr"], 30000)
        self.assertTrue(order["order_id"].startswith("DEMO-"))

    def test_unknown_action(self):
        with self.assertRaises(ValueError):
            invoke("refund", {})


class TestServer(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.httpd = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        cls.port = cls.httpd.server_address[1]
        cls.thread = threading.Thread(target=cls.httpd.serve_forever, daemon=True)
        cls.thread.start()

    @classmethod
    def tearDownClass(cls):
        cls.httpd.shutdown()

    def _get(self, path):
        with urllib.request.urlopen(f"http://127.0.0.1:{self.port}{path}") as r:
            return r.status, r.read()

    def test_homepage_and_manifest(self):
        status, body = self._get("/")
        self.assertEqual(status, 200)
        self.assertIn(b"Kopi Kita", body)
        status, body = self._get("/agent-network.json")
        self.assertEqual(json.loads(body)["network"]["id"], "kopi-kita-demo")

    def test_discovery_files(self):
        for path in ("/.well-known/agent.json", "/llms.txt", "/runtime.js"):
            status, _ = self._get(path)
            self.assertEqual(status, 200, path)

    def test_invoke_api(self):
        req = urllib.request.Request(
            f"http://127.0.0.1:{self.port}/api/invoke",
            data=json.dumps({"action": "search_products", "input": {"query": "matcha"}}).encode(),
            headers={"Content-Type": "application/json"}, method="POST")
        with urllib.request.urlopen(req) as r:
            data = json.load(r)
        self.assertEqual(len(data["result"]), 1)
        self.assertEqual(data["result"][0]["id"], "matcha-latte")

    def test_trust_api_checks_itself(self):
        status, body = self._get(f"/api/trust?url=http://127.0.0.1:{self.port}")
        data = json.loads(body)
        self.assertGreaterEqual(data["score"], 90, data)

    def test_trust_api_rejects_bad_url(self):
        with self.assertRaises(urllib.error.HTTPError) as ctx:
            self._get("/api/trust?url=not-a-url")
        self.assertEqual(ctx.exception.code, 400)


if __name__ == "__main__":
    unittest.main()
