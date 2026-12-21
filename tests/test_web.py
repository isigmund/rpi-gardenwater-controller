import json
import unittest
import urllib.error
import urllib.request

from gardenwater import web
from gardenwater.state import SharedState


OFF = {"rel1_card1": False, "rel2_card1": False, "rel1_card2": False, "rel2_card2": False}


def req(srv, path, method="GET", token=None, body=None):
    data = json.dumps(body).encode() if body is not None else (b"" if method == "POST" else None)
    r = urllib.request.Request(f"http://127.0.0.1:{srv.server_address[1]}{path}", method=method, data=data)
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
        self.state.update(ac_in1=True, rel1_card1=True)
        code, body, _ = req(self.srv, "/api/state")
        d = json.loads(body)
        self.assertEqual(code, 200)
        self.assertTrue(d["ac_in1"] and d["rel1_card1"])
        self.assertEqual(d["timer_total_s"], 1800)

    def test_press_ac_in4(self):
        self.assertFalse(self.state.virtual_ac_in4(0))
        code, _, _ = req(self.srv, "/api/ac_in4", "POST")
        self.assertEqual(code, 200)
        import time
        self.assertTrue(self.state.virtual_ac_in4(time.monotonic()))
        self.assertFalse(self.state.virtual_ac_in4(time.monotonic() + 5))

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


class TestModeTests(unittest.TestCase):
    def setUp(self):
        self.state = SharedState(30, 1.0, test_timeout_s=600)
        self.srv = web.start(self.state, "127.0.0.1", 0)
        self.addCleanup(self.srv.shutdown)
        self.addCleanup(self.srv.server_close)

    def test_relay_rejected_when_not_in_test_mode(self):
        self.assertEqual(req(self.srv, "/api/relay", "POST", body={"relay": "rel2_card2", "on": True})[0], 409)
        self.assertIsNone(self.state.test_outputs(0))

    def test_enable_switch_relays_disable(self):
        self.assertEqual(req(self.srv, "/api/test", "POST", body={"enabled": True})[0], 200)
        self.assertEqual(self.state.test_outputs(0), OFF)
        self.assertEqual(req(self.srv, "/api/relay", "POST", body={"relay": "rel1_card1", "on": True})[0], 200)
        self.assertEqual(self.state.test_outputs(0), {**OFF, "rel1_card1": True})
        self.assertEqual(req(self.srv, "/api/relay", "POST", body={"relay": "rel2_card2", "on": True})[0], 200)
        self.assertEqual(self.state.test_outputs(0), {**OFF, "rel1_card1": True, "rel2_card2": True})
        req(self.srv, "/api/test", "POST", body={"enabled": False})
        self.assertIsNone(self.state.test_outputs(0))
        # erneut starten: Relais wieder aus
        req(self.srv, "/api/test", "POST", body={"enabled": True})
        self.assertEqual(self.state.test_outputs(0), OFF)

    def test_unconnected_relays_are_switchable_in_test_mode(self):
        req(self.srv, "/api/test", "POST", body={"enabled": True})
        for name in ("rel2_card1", "rel1_card2"):
            self.assertEqual(req(self.srv, "/api/relay", "POST", body={"relay": name, "on": True})[0], 200)
        self.assertTrue(self.state.test_outputs(0)["rel2_card1"] and self.state.test_outputs(0)["rel1_card2"])
        d = json.loads(req(self.srv, "/api/state")[1])
        self.assertTrue(all(k in d for k in OFF))

    def test_validation(self):
        req(self.srv, "/api/test", "POST", body={"enabled": True})
        self.assertEqual(req(self.srv, "/api/relay", "POST", body={"relay": "rel9", "on": True})[0], 400)
        self.assertEqual(req(self.srv, "/api/relay", "POST", body={"relay": "rel2_card2", "on": "ja"})[0], 400)
        self.assertEqual(req(self.srv, "/api/test", "POST", body={})[0], 400)
        self.assertEqual(req(self.srv, "/api/relay", "POST", body={"relay": "rel2_card2"})[0], 400)

    def test_ac_in4_blocked_in_test_mode(self):
        req(self.srv, "/api/test", "POST", body={"enabled": True})
        self.assertEqual(req(self.srv, "/api/ac_in4", "POST")[0], 409)

    def test_virtual_press_cleared_when_test_mode_starts(self):
        self.state.press_ac_in4(now=100)
        self.state.set_test_mode(True, now=100)
        self.state.set_test_mode(False, now=101)
        self.assertFalse(self.state.virtual_ac_in4(101))

    def test_auto_expiry_turns_relays_off(self):
        st = SharedState(30, 1.0, test_timeout_s=10)
        st.set_test_mode(True, now=0)
        self.assertTrue(st.set_relay("rel2_card2", True, now=5))   # verlängert auf 15
        self.assertEqual(st.test_outputs(14), {**OFF, "rel2_card2": True})
        self.assertIsNone(st.test_outputs(15))               # abgelaufen -> Logik wieder aktiv
        self.assertFalse(st.set_relay("rel2_card2", True, now=16))
        st.set_test_mode(True, now=20)
        self.assertEqual(st.test_outputs(21), OFF)  # nichts übrig geblieben


class TokenTests(unittest.TestCase):
    def test_token_required(self):
        state = SharedState(30, 1.0)
        srv = web.start(state, "127.0.0.1", 0, token="geheim")
        self.addCleanup(srv.shutdown)
        self.addCleanup(srv.server_close)
        self.assertEqual(req(srv, "/api/state")[0], 401)
        self.assertEqual(req(srv, "/api/ac_in4", "POST")[0], 401)
        self.assertEqual(req(srv, "/api/state", token="falsch")[0], 401)
        self.assertEqual(req(srv, "/api/state", token="geheim")[0], 200)
        self.assertEqual(req(srv, "/")[0], 200)  # App-Hülle ohne Token


if __name__ == "__main__":
    unittest.main()
