"""End-to-end tests: a real server on a free port, called over HTTP."""

import http.client
import json
import tempfile
import threading
import unittest
from pathlib import Path

from cedar_keys import __version__
from cedar_keys.cli import DEFAULT_PASSAGES, create_server


class ServerTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.server = create_server("127.0.0.1", 0, DEFAULT_PASSAGES, Path(cls.tmp.name))
        cls.port = cls.server.server_address[1]
        cls.thread = threading.Thread(target=cls.server.serve_forever, daemon=True)
        cls.thread.start()

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        cls.server.server_close()
        cls.tmp.cleanup()

    def setUp(self):
        self.server.store.clear()

    def request(self, method, path, body=None, headers=None):
        conn = http.client.HTTPConnection("127.0.0.1", self.port, timeout=5)
        payload = body if isinstance(body, (bytes, type(None))) else json.dumps(body).encode()
        hdrs = dict(headers or {})
        if payload is not None and "Content-Type" not in hdrs:
            hdrs["Content-Type"] = "application/json"
        conn.request(method, path, body=payload, headers=hdrs)
        response = conn.getresponse()
        raw = response.read()
        conn.close()
        return response, raw

    def json(self, method, path, body=None, headers=None):
        response, raw = self.request(method, path, body, headers)
        return response.status, json.loads(raw)

    # -------------------------------------------------------------- pages

    def test_index_page(self):
        response, raw = self.request("GET", "/")
        self.assertEqual(response.status, 200)
        self.assertIn("text/html", response.getheader("Content-Type"))
        self.assertIn(b"Cedar Keys", raw)
        self.assertIn("default-src 'self'", response.getheader("Content-Security-Policy"))
        self.assertEqual(response.getheader("X-Content-Type-Options"), "nosniff")

    def test_static_files(self):
        for path, kind in [
            ("/static/app.js", "javascript"),
            ("/static/style.css", "css"),
            ("/static/favicon.svg", "svg"),
            ("/static/fonts/reem-kufi-latin.woff2", "woff2"),
            ("/favicon.ico", "svg"),
        ]:
            with self.subTest(path=path):
                response, _ = self.request("GET", path)
                self.assertEqual(response.status, 200)
                self.assertIn(kind, response.getheader("Content-Type"))

    def test_static_cannot_escape_its_folder(self):
        for path in [
            "/static/../server.py",
            "/static/%2e%2e/server.py",
            "/static/../../pyproject.toml",
            "/static/fonts/OFL-ReemKufi.txt",
            "/static/missing.js",
        ]:
            with self.subTest(path=path):
                response, _ = self.request("GET", path)
                self.assertEqual(response.status, 404)

    def test_unknown_routes(self):
        self.assertEqual(self.json("GET", "/nope")[0], 404)
        self.assertEqual(self.json("POST", "/nope", {})[0], 404)
        self.assertEqual(self.json("DELETE", "/nope")[0], 404)

    def test_health(self):
        self.assertEqual(self.json("GET", "/healthz"), (200, {"status": "ok", "version": __version__}))

    # -------------------------------------------------------------- levels and passages

    def test_levels(self):
        status, data = self.json("GET", "/api/levels")
        self.assertEqual(status, 200)
        self.assertEqual([lvl["key"] for lvl in data["levels"]], ["beginner", "easy", "medium", "hard", "expert"])
        self.assertTrue(all(lvl["passages"] == 20 for lvl in data["levels"]))

    def test_passage_for_each_level(self):
        for level in ["beginner", "easy", "medium", "hard", "expert"]:
            with self.subTest(level=level):
                status, data = self.json("GET", f"/api/passage?level={level}")
                self.assertEqual(status, 200)
                self.assertEqual(data["level"], level)
                self.assertEqual(data["words"], len(data["text"].split(" ")))

    def test_passage_skips_the_ones_already_played(self):
        played = []
        for _ in range(20):
            exclude = ",".join(map(str, played))
            _, data = self.json("GET", f"/api/passage?level=easy&exclude={exclude}")
            self.assertNotIn(data["id"], played)
            played.append(data["id"])
        self.assertEqual(len(set(played)), 20)
        # Once all 20 are played, the server still returns a passage.
        status, data = self.json("GET", "/api/passage?level=easy&exclude=" + ",".join(map(str, played)))
        self.assertEqual(status, 200)
        self.assertIn(data["id"], played)

    def test_passage_ignores_a_malformed_exclude_list(self):
        status, data = self.json("GET", "/api/passage?level=hard&exclude=abc,,%20")
        self.assertEqual(status, 200)
        self.assertEqual(data["level"], "hard")

    def test_unknown_level(self):
        status, data = self.json("GET", "/api/passage?level=impossible")
        self.assertEqual(status, 400)
        self.assertIn("Unknown level", data["error"])

    # -------------------------------------------------------------- results and history

    def test_result_is_scored_saved_and_ranked(self):
        _, passage = self.json("GET", "/api/passage?level=medium")
        seconds = len(passage["text"]) / 5 / 60 * 60  # exactly 60 WPM
        status, data = self.json(
            "POST", "/api/results", {"passage_id": passage["id"], "seconds": seconds, "mistakes": 3}
        )
        self.assertEqual(status, 201)
        self.assertEqual(data["wpm"], 60)
        self.assertEqual(data["level"], "medium")
        self.assertEqual(data["rank"]["title"], "Dabke Master")
        self.assertTrue(data["personal_best"])
        self.assertEqual(data["previous_best"], 0)

        status, history = self.json("GET", "/api/scores")
        self.assertEqual(status, 200)
        self.assertEqual(history["stats"]["races"], 1)
        self.assertEqual(history["recent"][0]["wpm"], 60)

    def test_personal_best_only_when_faster(self):
        _, passage = self.json("GET", "/api/passage?level=hard")
        chars = len(passage["text"])
        fast = {"passage_id": passage["id"], "seconds": chars / 5 / 50 * 60, "mistakes": 0}
        slow = {"passage_id": passage["id"], "seconds": chars / 5 / 30 * 60, "mistakes": 0}
        self.assertTrue(self.json("POST", "/api/results", fast)[1]["personal_best"])
        second = self.json("POST", "/api/results", slow)[1]
        self.assertFalse(second["personal_best"])
        self.assertEqual(second["previous_best"], 50)

    def test_result_validation(self):
        cases = [
            ({"passage_id": 0, "seconds": 10}, 400),  # missing mistakes
            ({"passage_id": "x", "seconds": 10, "mistakes": 0}, 400),  # bad type
            ({"passage_id": 99999, "seconds": 10, "mistakes": 0}, 400),  # unknown passage
            ({"passage_id": 0, "seconds": 0.1, "mistakes": 0}, 422),  # too short
            ({"passage_id": 0, "seconds": 10, "mistakes": -5}, 422),  # negative mistakes
            ({"passage_id": 99, "seconds": 1.5, "mistakes": 0}, 422),  # superhuman speed
        ]
        for body, expected in cases:
            with self.subTest(body=body):
                self.assertEqual(self.json("POST", "/api/results", body)[0], expected)
        self.assertEqual(self.server.store.all(), [])

    def test_result_requires_json(self):
        status, data = self.json(
            "POST", "/api/results", b"passage_id=0", {"Content-Type": "application/x-www-form-urlencoded"}
        )
        self.assertEqual(status, 415)
        self.assertEqual(self.json("POST", "/api/results", b"{not json")[0], 400)
        self.assertEqual(self.json("POST", "/api/results", b"[1, 2]")[0], 400)
        self.assertEqual(self.json("POST", "/api/results", b"x" * 5000)[0], 413)

    def test_scores_limit_and_clear(self):
        _, passage = self.json("GET", "/api/passage?level=expert")
        body = {"passage_id": passage["id"], "seconds": 120, "mistakes": 1}
        for _ in range(3):
            self.json("POST", "/api/results", body)
        self.assertEqual(len(self.json("GET", "/api/scores?limit=2")[1]["recent"]), 2)
        self.assertEqual(self.json("DELETE", "/api/scores"), (200, {"cleared": True}))
        self.assertEqual(self.json("GET", "/api/scores")[1]["stats"]["races"], 0)


if __name__ == "__main__":
    unittest.main()
