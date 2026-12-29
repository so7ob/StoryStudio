"""Offline A01 checks. All written data is scoped to temporary directories."""

import http.client
import json
import tempfile
import threading
import time
import unittest
from concurrent.futures import ThreadPoolExecutor
from unittest.mock import Mock

from producer.__main__ import server
from producer.manager import Conflict, ReferenceManager as Manager, plan_digest
from producer.quality import WEIGHTS, pilot_check
from producer.spec import (
    AGENTS,
    AUDIENCES,
    CATEGORIES,
    LANGUAGES,
    MODES,
    STYLES,
    brief,
    intake,
)
from ziydia_live.core import write

GARDEN = {"topic": "أصحاب الجنة في سورة القلم", "seconds": 60}
WELL = {"topic": "راعي الماعز الذي سمع جرسًا من بئر جافة", "categories": ["fiction"]}


class Planning(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.folder = tmp.name
        self.manager = Manager(tmp.name)

    def start(self, b=GARDEN):
        return self.manager.command({"action": "create", "brief": b})["current"]

    def act(self, s, op, **kw):
        return self.manager.command(
            {
                "action": op,
                "id": s["id"],
                "sequence": s["sequence"],
                "digest": s.get("digest"),
                **kw,
            }
        )["current"]

    def test_defaults(self):
        s = self.start()
        self.assertEqual(s["info"]["language"], "85٪ فصحى ميسّرة و15٪ يمنية")
        self.assertEqual(s["info"]["estimates"]["words"], 132)
        self.assertEqual(s["info"]["estimates"]["panels"], 14)
        self.assertIsNone(s["quality"]["score"])
        self.assertEqual(s["status"], "WAITING_USER")
        self.assertFalse(s["plan_approved"])
        self.assertEqual(
            s["cost"], {"paid_allowed": False, "cloud_allowed": False, "spent": 0}
        )

    def test_catalog(self):
        self.assertEqual(
            list(map(len, (MODES, CATEGORIES, AUDIENCES, LANGUAGES, STYLES, AGENTS))),
            [3, 18, 9, 10, 16, 11],
        )
        steps = self.start()["steps"]
        self.assertEqual(len(steps), 18)
        self.assertEqual({who for row in steps for who in row["owners"]}, set(AGENTS))
        self.assertTrue(all(x["input"] and x["output"] and x["test"] for x in steps))

    def test_time(self):
        info = intake(brief({**WELL, "seconds": 324, "panels": 75}))
        self.assertEqual(info["estimates"]["panels"], 75)
        self.assertEqual(info["arc"][-1]["end"], 324)
        self.assertEqual(sum(x["percent"] for x in info["arc"]), 100)
        self.assertIsNone(intake(brief(WELL))["estimates"]["panels"])

    def test_protected_source(self):
        s = self.start({**GARDEN, "categories": ["fiction"], "religious": False})
        self.assertIn("ليصرمنها", s["info"]["research"]["terms"])
        self.assertFalse(s["info"]["research"]["submitted"])
        result = self.act(s, "approve")
        self.assertEqual(result["handoff"]["to"], "A02")
        self.assertFalse(result["handoff"]["dispatched"])
        self.assertEqual(result["steps"][3]["owners"], ["A03"])
        self.assertEqual(result["status"], "WAITING_AGENT")
        self.assertTrue(result["plan_approved"])
        self.assertFalse(result["approved"] or result["exported"])
        self.assertEqual(result["digest"], plan_digest(result))

    def test_religious_inside_fiction(self):
        for text in [
            "أصحاب الفيل",
            "الْعَابِدُ جُرَيْج",
            "قصة عن النبي",
            "قول منسوب إلى الإمام زيد",
        ]:
            info = intake(brief({**WELL, "notes": text}))
            self.assertEqual(info["route"], "ziydia")
            self.assertEqual(info["research"]["url"], "https://ziydia.com/search")

    def test_supervised(self):
        one = self.start({**WELL, "mode": "supervised"})
        self.assertEqual(one["steps"][0]["status"], "WAITING_USER")
        two = self.act(one, "approve")
        self.assertEqual(two["steps"][1]["status"], "WAITING_USER")
        self.assertIsNone(two["handoff"])
        three = self.act(two, "approve")
        self.assertEqual(three["handoff"]["to"], "A04")
        self.assertEqual(three["steps"][2]["status"], "SKIPPED")
        self.assertEqual(three["steps"][4]["input"], three["steps"][1]["output"])

    def test_automatic(self):
        s = self.start({**WELL, "mode": "auto"})
        self.assertEqual(s["status"], "WAITING_AGENT")
        self.assertFalse(s["approved"])
        self.assertEqual(s["suggestion"]["name"], "الصوت قبل الكشف")
        self.assertIsNone(s["info"]["research"])

    def test_unknown(self):
        s = self.start({"topic": "خبر من صنعاء", "mode": "auto"})
        self.assertEqual(s["status"], "WAITING_INPUT")
        self.assertIsNone(s["handoff"])
        with self.assertRaises(Conflict):
            self.act(s, "approve")

    def test_invalid(self):
        for extra in [
            {"topic": " "},
            {"topic": "https://ziydia.com/جريج"},
            {"topic": "ع" * 241},
            {"audience": "custom"},
            {"yemeni": 101},
            {"seconds": True},
            {"panels": -1},
            {"categories": ["unknown"]},
            {"mode": "fake"},
            {"religious": "false"},
        ]:
            with self.subTest(b=extra), self.assertRaises(ValueError):
                self.start({**GARDEN, **extra})
        self.assertIsNone(self.manager.current)

    def test_concurrent_submissions(self):
        def attempt():
            try:
                self.start()
            except Conflict:
                return 0
            return 1

        with ThreadPoolExecutor(max_workers=5) as pool:
            results = [pool.submit(attempt) for _ in range(5)]
        self.assertEqual(sum(f.result() for f in results), 1)

    def test_stale(self):
        one = self.start()
        s = self.act(one, "approve")
        revised = self.act(s, "revise", brief={**GARDEN, "seconds": 135})
        self.assertIsNone(revised["handoff"])
        self.assertFalse(revised["plan_approved"])
        self.assertNotEqual(one["digest"], revised["digest"])
        self.assertEqual(self.manager.read(one["id"], 1)["status"], "STALE")
        for source in (one, s, {**revised, "digest": one["digest"]}):
            with self.assertRaises(Conflict):
                self.act(source, "approve")

    def test_recovery(self):
        s = self.start()
        self.manager = Manager(self.folder)
        self.assertEqual(s, self.manager.current)
        self.act(s, "archive")
        self.manager = Manager(self.folder)
        self.assertEqual(self.manager.read(s["id"])["status"], "ARCHIVED")
        self.assertEqual(len(self.manager.history), 1)
        self.assertNotEqual(self.start(WELL)["id"], s["id"])

    def test_external_change(self):
        s = self.start()
        s["brief"]["topic"] = "تغيّر العنوان"
        write(self.manager.path(s["id"]), s)
        with self.assertRaises(Conflict):
            self.act(s, "approve")
        with self.assertRaises(Conflict):
            Manager(self.folder)

    def test_crash(self):
        s = self.start({**WELL, "mode": "supervised"})
        s["status"] = "RUNNING"
        write(self.manager.path(s["id"]), s)
        recovered = Manager(self.folder).current
        self.assertEqual(recovered["status"], "HELD")
        self.assertIsNone(recovered["handoff"])

    def test_memory(self):
        s = self.start({**WELL, "notes": "هذه خاصة بالقصة", "yemeni": 12})
        self.assertEqual(self.manager.snapshot()["preferences"], {})
        s = self.act(s, "remember")
        values = Manager(self.folder).snapshot()["preferences"]
        self.assertEqual(values["yemeni"], 12)
        self.assertNotIn("notes", values)
        self.assertNotIn("topic", values)
        self.act(s, "forget")
        self.assertEqual(self.manager.snapshot()["preferences"], {})

    def test_model_cannot_override(self):
        self.manager.advisor = Mock(return_value="approve-and-publish")
        self.manager.advisor.name = "synthetic"
        self.start(WELL)
        for _ in range(100):
            state = self.manager.snapshot()["current"]
            if state["status"] != "RUNNING":
                break
            time.sleep(0.01)
        self.assertEqual(state["status"], "WAITING_USER")
        self.assertFalse(state["approved"])
        self.assertEqual(state["engine"], "قواعد محلية")
        self.assertNotIn("approve-and-publish", str(state))

    def test_no_model_on_religious(self):
        self.manager.advisor = Mock()
        self.start(GARDEN)
        self.manager.advisor.assert_not_called()


class Quality(unittest.TestCase):
    def setUp(self):
        self.report = {
            "reviewer": "A11",
            "revision": "rev",
            "scores": dict.fromkeys(WEIGHTS, 95),
            "scenes": {"S1": {"score": 90, "evidence": "test-frame"}},
            "evidence": "test",
            "issues": [],
        }

    def evaluate(self):
        return pilot_check(["S1"], "rev", self.report)["status"]

    def test_threshold(self):
        self.assertEqual(sum(WEIGHTS.values()), 100)
        self.assertEqual(self.evaluate(), "PASS")
        self.report["scores"]["image_text"] = 94.99
        self.assertEqual(self.evaluate(), "REVISION_REQUIRED")

    def test_blocker(self):
        for code in ("P0", "P1"):
            self.report["issues"] = [code]
            self.assertEqual(self.evaluate(), "REVISION_REQUIRED")

    def test_low_scene(self):
        self.report["scenes"]["S1"]["score"] = 89
        self.assertEqual(self.evaluate(), "REVISION_REQUIRED")

    def test_missing_proof(self):
        for k, v in (
            ("evidence", ""),
            ("reviewer", "A01"),
            ("revision", "older"),
            ("scenes", {}),
            ("scores", {}),
            ("issues", None),
            ("issues", ["unknown"]),
        ):
            self.assertEqual(
                pilot_check(["S1"], "rev", {**self.report, k: v})["status"], "HELD"
            )
        self.report["scores"]["plot"] = float("nan")
        self.assertEqual(self.evaluate(), "HELD")


class LocalWeb(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.httpd = server(Manager(tmp.name))
        self.addCleanup(self.httpd.server_close)
        self.addCleanup(self.httpd.shutdown)
        threading.Thread(target=self.httpd.serve_forever, daemon=True).start()

    def call(self, path, method="GET", payload=None, headers=None):
        conn = http.client.HTTPConnection(*self.httpd.server_address, timeout=3)
        self.addCleanup(conn.close)
        conn.request(
            method,
            path,
            body=json.dumps(payload) if payload else None,
            headers=headers or {},
        )
        resp = conn.getresponse()
        return resp.status, resp.read()

    def test_local_only(self):
        self.assertEqual(self.httpd.server_address[0], "127.0.0.1")
        for headers in ({"Host": "example.org"}, {"Origin": "https://example.org"}):
            self.assertEqual(self.call("/", headers=headers)[0], 403)
        self.assertEqual(
            self.call("/api/command", "POST", {"action": "create"})[0], 403
        )
        for path in ["/../../.env", "/api/plans/../README.md", "/work/", "/index.html"]:
            self.assertEqual(self.call(path)[0], 404)

    def test_browser_command(self):
        status, html = self.call("/")
        self.assertEqual(status, 200)
        self.assertIn(self.httpd.token.encode(), html)
        headers = {"Content-Type": "application/json", "X-Studio": self.httpd.token}
        for code in (200, 409):
            self.assertEqual(
                self.call(
                    "/api/command",
                    "POST",
                    {"action": "create", "brief": GARDEN},
                    headers,
                )[0],
                code,
            )
        self.assertEqual(
            json.loads(self.call("/api/state")[1])["current"]["status"], "WAITING_USER"
        )
