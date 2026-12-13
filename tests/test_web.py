import json
import unittest
import urllib.error
import urllib.request

from gardenwater import web
from gardenwater.state import SharedState


def req(srv, path, method="GET", token=None):
    r = urllib.request.Request(f"http://127.0.0.1:{srv.server_address[1]}{path}", method=method,
                               data=b"" if method == "POST" else None)
    if token:
        r.add_header("X-Token", token)
    try:
        with urllib.request.urlopen(r) as resp:
            return resp.status, resp.read(), resp.headers
    except urllib.error.HTTPError as e:
        return e.code, e.read(), e.headers


class WebTests(unittest.TestCase):
    def setUp(self):
        self.state = SharedState(30, 1.0)
        self.srv = web.start(self.state, "127.0.0.1", 0)
        self.addCleanup(self.srv.shutdown)
        self.addCleanup(self.srv.server_close)

    def test_state(self):
        self.state.update(ac1=True, rel4=True)
        code, body, _ = req(self.srv, "/api/state")
        d = json.loads(body)
        self.assertEqual(code, 200)
        self.assertTrue(d["ac1"] and d["rel4"])
        self.assertEqual(d["timer_total_s"], 1800)

    def test_press_ac4(self):
        self.assertFalse(self.state.virtual_ac4(0))
        code, _, _ = req(self.srv, "/api/ac4", "POST")
        self.assertEqual(code, 200)
        import time
        self.assertTrue(self.state.virtual_ac4(time.monotonic()))
        self.assertFalse(self.state.virtual_ac4(time.monotonic() + 5))

    def test_static_and_pwa_files(self):
        for p, ct in (("/", "text/html"), ("/manifest.webmanifest", "application/manifest+json"),
                      ("/sw.js", "text/javascript"), ("/icon-192.png", "image/png")):
            code, _, h = req(self.srv, p)
            self.assertEqual(code, 200, p)
            self.assertTrue(h["Content-Type"].startswith(ct), p)

    def test_no_path_traversal(self):
        code, _, _ = req(self.srv, "/../main.py")
        self.assertEqual(code, 404)
        code, _, _ = req(self.srv, "/%2e%2e/main.py")
        self.assertEqual(code, 404)

    def test_manifest_valid_json(self):
        _, body, _ = req(self.srv, "/manifest.webmanifest")
        self.assertIn("icons", json.loads(body))


class TokenTests(unittest.TestCase):
    def test_token_required(self):
        state = SharedState(30, 1.0)
        srv = web.start(state, "127.0.0.1", 0, token="geheim")
        self.addCleanup(srv.shutdown)
        self.addCleanup(srv.server_close)
        self.assertEqual(req(srv, "/api/state")[0], 401)
        self.assertEqual(req(srv, "/api/ac4", "POST")[0], 401)
        self.assertEqual(req(srv, "/api/state", token="falsch")[0], 401)
        self.assertEqual(req(srv, "/api/state", token="geheim")[0], 200)
        self.assertEqual(req(srv, "/")[0], 200)  # App-Hülle ohne Token


if __name__ == "__main__":
    unittest.main()
