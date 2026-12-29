"""Replay real A01 creative decisions. No CLI or credentials. Replays must fail live verification."""
import json
import shutil
import subprocess
import tempfile
import threading
import time
import unittest
from copy import deepcopy
from pathlib import Path
from urllib.request import urlopen

from producer.__main__ import OPTIONS, SAMPLES, server
from producer.astra import Blocked, NAME
from producer.astra_review import alignment, selection, review, patched
from producer.astra_story import replay
from producer.astra_verify import verify
from producer.boards import FIELDS, inspect
from producer.manager import Manager, plan_digest
from producer.trilogy import briefs


class Saved:
    provider = "delegated-replay"
    name = NAME

    def __init__(self, key):
        self.path = SAMPLES / "v6" / (key + ".json")

    def __call__(self):
        self.responses = iter(json.loads(self.path.read_text(encoding="utf8")))
        return self

    def __enter__(self):
        return self

    def __exit__(self, *args):
        pass

    def ask(self, question, data, schema):
        if "fix" in data:
            raise AssertionError(data["fix"])
        return next(self.responses)


class Director(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from unittest.mock import patch
        from producer import astra_story
        # Exercise V6 persistence using its original contract only in this fixture.
        for target, value in (("v7.drive",astra_story.drive),("v7.prepare",lambda ctx:ctx),("RULES7",astra_story.RULES)):
            cls.enterClassContext(patch("producer.astra_story."+target, value))
        cls.home = tempfile.TemporaryDirectory()
        cls.addClassCleanup(cls.home.cleanup)
        cls.cases = {}
        for key, brief in briefs():
            m = Manager(Path(cls.home.name) / key, Saved(key))
            s = m.command(dict(action="create", brief=brief))["current"]
            deadline = time.monotonic() + 10
            while s["status"] == "RUNNING" and time.monotonic() < deadline:
                time.sleep(.02)
                s = m.snapshot()["current"]
            if s["status"] != "WAITING_USER":
                raise AssertionError(s["events"][-1])
            cls.cases[key] = (m, m.read(s["id"]))

    def test_pipeline_and_saved_gallery(self):
        self.assertEqual(len(OPTIONS["delegated_examples"]), 3)
        for (_, s), gallery, count in zip(self.cases.values(), OPTIONS["delegated_examples"],
                                          [6, 6, 7], strict=True):
            i = s["info"]
            d = i["director"]
            result = replay(i)
            self.assertEqual([x["phase"] for x in i["inference"]],
                             ["discover", "compare", "direct", "critic", "refine", "critic"])
            self.assertEqual(s["digest"], plan_digest(s))
            self.assertEqual(len(d["boards"]), count)
            self.assertEqual(d["status"], "REVIEW")
            self.assertEqual([len(d["concepts"][k]) for k in ("candidates", "developed", "finalists")],
                             [20, 10, 5])
            self.assertEqual(d["concepts"]["selected"]["code"], result["choice"]["selected"])
            self.assertFalse(any(s[k] for k in ("approved", "handoff", "plan_approved", "exported")))
            self.assertFalse(any(x["dispatched"] for x in s["steps"]))
            self.assertEqual(len(d["axes"]), 18)
            self.assertTrue(result["rounds"][0]["changes"])
            self.assertFalse(result["rounds"][-1]["required"])
            for c, art, shot, track in zip(d["boards"], gallery["boards"], result["shots"],
                                           d["timeline"]["cuts"], strict=True):
                self.assertEqual(set(c), set(FIELDS))
                self.assertEqual(c["action"], art["action"])
                self.assertEqual(c["delivery"], shot["cue"])
                self.assertEqual(d["moments"][c["id"]], art["moments"])
                self.assertEqual(track["motion"], shot["camera"])
                self.assertEqual(c["clock"], [art["moments"][0]["from"], art["moments"][-1]["to"]])
            for sample in i["sample"]:
                self.assertEqual(sample["direction"], d["boards"][sample["board"]-1]["action"])
            with self.assertRaisesRegex(Blocked, "جلسة Codex"):
                verify(s)

    def test_ring_precedes_question_and_follows_pull(self):
        _, s = self.cases["sound"]
        d = s["info"]["director"]
        cues = d["timeline"]["lettering"]
        self.assertEqual(cues[0]["from"], 500)
        self.assertEqual(d["timeline"]["pace"]["pause_ms"], sum(
            m["to"] - m["from"] for row in d["moments"].values() for m in row if not m["text"]))
        self.assertEqual(d["timeline"]["audio"][0]["rate"], 128)
        self.assertIn("ذي", cues[0]["text"])
        self.assertIn("عصفور", d["boards"][4]["cast"])
        self.assertIn("الرن", d["moments"]["B005"][1]["visual"])
        self.assertEqual([(x["from"], x["text"]) for x in d["moments"]["B005"]][1:3],
                         [(13440, "يشدّه"), (14120, "عصفور")])
        self.assertTrue(all("عصفور" not in v["text"] for v in cues if v["from"] < 14120))
        self.assertTrue(any(v["from"] == 14120 and v["text"] == "عصفور" for v in cues))

    def test_price_and_verification_are_different_physical_actions(self):
        d = self.cases["promise"][1]["info"]["director"]
        self.assertIn("كف التاجر", d["moments"]["B005"][1]["visual"])
        self.assertIn("المنديل", d["moments"]["B005"][2]["visual"])
        d = self.cases["clue"][1]["info"]["director"]
        self.assertIn("مغلقة", d["moments"]["B004"][0]["visual"])
        self.assertFalse(d["boards"][4]["text"])
        self.assertIn("فأعادته", d["boards"][5]["text"])

    def test_wrong_visual_early_answer_and_wrong_sync(self):
        for _, s in self.cases.values():
            d = deepcopy(s["info"]["director"])
            d["boards"][d["reveal"]-1]["action"] = "لقطة للقفل وحده"
            self.assertEqual(inspect(s, d)["status"], "NEEDS_FIX")
        trace = self.cases["sound"][1]["info"]["creative"]
        for key, value in (("cast", "عصفور"), ("prop", "العصفور"), ("sync", "مفقود"),
                           ("visual", "يمر عصفور"), ("effect", "رفرفة عصفور")):
            shots = deepcopy(trace["result"]["shots"])
            shots[0][key] = value
            self.assertTrue(alignment(trace["context"], trace["result"]["choice"], shots), key)
        shots = deepcopy(trace["result"]["shots"])
        shots[4]["moments"][2]["visual"] = "صورة القفل فقط"
        self.assertTrue(alignment(trace["context"], trace["result"]["choice"], shots))

    def test_invalid_ranking_evidence_and_patch(self):
        ctx = self.cases["promise"][1]["info"]["creative"]
        r = ctx["result"]
        bad = deepcopy(r["choice"])
        bad["finalists"][0]["ratings"][0] = 6
        with self.assertRaises(Blocked):
            selection(bad, ctx["context"], r["read"])
        audit = deepcopy(r["rounds"][-1]["findings"][0])
        audit["reviews"][0]["evidence"] = "وصف غير موجود"
        with self.assertRaises(Blocked):
            review(audit, r["shots"])
        with self.assertRaises(Blocked):
            patched({"changes": [dict(index=1, board=r["shots"][0])]}, r["shots"], [1])

    def test_owner_edit_requires_fresh_critique(self):
        with tempfile.TemporaryDirectory() as home:
            m = Manager(Path(home), Saved("sound"))
            s = deepcopy(self.cases["sound"][1])
            m.save(s)
            updated = m.command(dict(action="board_edit", board="B005", action_text="قفل فقط",
                                     why="تحقق من بطلان النقد", id=s["id"], sequence=s["sequence"],
                                     digest=s["digest"]))["current"]
            self.assertEqual(updated["info"]["director"]["status"], "NEEDS_FIX")
            self.assertFalse(updated["info"]["director"]["model_pass"]["accepted"])
            self.assertFalse(updated["handoff"])

    @unittest.skipUnless(shutil.which("node"), "optional JavaScript preview regression")
    def test_preview_does_not_expose_future_focus_or_performance(self):
        payload = {key: s for key, (_, s) in self.cases.items()}
        subprocess.run(["node", str(Path(__file__).with_name("astra_preview.cjs"))],
                       input=json.dumps(payload, ensure_ascii=False), encoding="utf8", check=True, timeout=15)

    def test_server_export_preserves_digest(self):
        m, s = self.cases["sound"]
        with server(m) as httpd:
            thread = threading.Thread(target=httpd.serve_forever, daemon=True)
            thread.start()
            try:
                url = f"http://127.0.0.1:{httpd.server_port}/api/plans/{s['id']}/{s['version']}"
                with urlopen(url, timeout=5) as response:
                    saved = json.load(response)
                self.assertEqual(plan_digest(saved), s["digest"])
                replay(saved["info"])
            finally:
                httpd.shutdown()
                thread.join(timeout=5)
