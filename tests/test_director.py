"""R01–R16 vertical slice. All model/owner grades here are test doubles."""

import json
import tempfile
import unittest
from copy import deepcopy
from pathlib import Path

from producer.boards import FIELDS, apply_shots, inspect, shot_request
from producer.intent import trajectory
from producer.manager import Conflict, ReferenceManager as Manager, plan_digest
from producer.mandate import register
from producer.mastery import BLOCKERS, GROUPS, WEIGHTS, assessment, evaluate_batch
from producer.reading_model import accepted, request_for

ROOT = Path(__file__).resolve().parents[1]
STORIES = dict(
    json.loads((ROOT / "producer/rehearsals.json").read_text(encoding="utf8"))
)


class Director(unittest.TestCase):
    def setUp(self):
        td = tempfile.TemporaryDirectory()
        self.addCleanup(td.cleanup)
        self.m = Manager(td.name)
        self.s = None

    def start(self, key="sound", **fields):
        self.s = self.m.command(
            {"action": "create", "brief": {**STORIES[key], **fields}}
        )["current"]
        return self.s

    def act(self, action, **extra):
        s = self.s
        self.s = self.m.command(
            {
                "action": action,
                "id": s["id"],
                "digest": s.get("digest"),
                "sequence": s["sequence"],
                **extra,
            }
        )["current"]
        return self.s

    def test_owner_beats_model(self):
        s = self.start()
        i = s["info"]
        r = i["reading"]
        d = i["director"]
        self.assertEqual(r["feeling"], ["الخوف", "فضول"])
        self.assertEqual([i["estimates"][k] for k in ("seconds", "panels")], [30, 7])
        self.assertEqual(
            [c["state"] for c in d["boards"]], ["الخوف"] * 3 + ["فضول"] * 4
        )
        req = request_for(s["brief"], r)
        self.assertEqual(list(req["choices"]["emotion"]), ["owner"])
        self.assertFalse(
            accepted(req, {"lens": r["lenses"][0], "emotion": "relief", "tension": "1"})
        )
        self.assertIn("الطرف المشدود للخيط", d["boards"][5]["action"])
        self.assertTrue(
            all("عصفور" not in (c["text"] + c["action"]) for c in d["boards"][:5])
        )

    def test_intent_negation_and_non_emotions(self):
        for goal in (
            "لا يتحوّل الخوف إلى فضول",
            "من البيت إلى المدرسة",
            "من الرف إلى الطاولة",
        ):
            self.assertFalse(trajectory({"goal": goal})[0])
        self.assertEqual(
            trajectory({"goal": "من التردّد إلى الحسم"})[0], ["التردّد", "الحسم"]
        )

    def test_conflicting_override(self):
        s = self.start(feel_from="الحزن", feel_to="الفرح")
        self.assertEqual(s["status"], "WAITING_INPUT")
        self.assertNotIn("director", s["info"])

    def test_manual_nonstandard_feeling_priority(self):
        s = self.start("promise", feel_from="التردد في القرار", feel_to="الرضا")
        self.assertEqual(s["info"]["reading"]["feeling"], ["التردد في القرار", "الرضا"])

    def test_respect_exact_audio_without_padding(self):
        s = self.start(audio_seconds=76)
        self.assertEqual(s["info"]["estimates"]["seconds"], 76)
        self.assertEqual(s["info"]["director"]["boards"][-1]["clock"][-1], 76000)

    def test_no_shortcut_large_counts(self):
        s = self.start(
            panel_mode="fixed", panels=20000, duration_mode="exact", seconds=80000
        )
        self.assertEqual(s["info"]["director"]["status"], "NEEDS_MATERIAL")
        self.assertEqual(s["info"]["director"]["boards"], [])
        with self.assertRaises(ValueError):
            self.act(
                "review",
                decision="ready",
                note="افتراض",
                scores=dict.fromkeys(WEIGHTS, 100),
            )

    def test_required_fields_order_and_times(self):
        s = self.start("clue")
        d = s["info"]["director"]
        self.assertEqual(len(d["axes"]), 18)
        self.assertEqual(len(FIELDS), 40)
        self.assertTrue(all(set(c) == set(FIELDS) for c in d["boards"]))
        self.assertEqual([v for c in d["boards"] for v in c["refs"]], [1, 2, 3, 4])
        self.assertTrue(all(c["ok"] for c in d["checks"]))
        self.assertEqual(d["boards"][-1]["text"], "فأعادته مريم إليها")
        self.assertEqual(d["boards"][-2]["refs"], [3])

    def test_silent_only(self):
        s = self.start("comedy")
        self.assertTrue(
            all(
                not c["bubble"] and not c["text"] and c["effect"] == "دون مؤثر"
                for c in s["info"]["director"]["boards"]
            )
        )

    def test_semantic_mismatch_even_if_bubble_matches(self):
        s = self.start()
        for name in ("text", "clock", "bubble", "action", "fields"):
            d = deepcopy(s["info"]["director"])
            c = d["boards"][1]
            if name == "text":
                c["text"] = c["bubble"] = "زعم إضافي"
            if name == "clock":
                c["clock"][0] += 10
            if name == "bubble":
                c["bubble"] += "وصف زائد"
            if name == "action":
                c["action"] = d["boards"][2]["action"]
            if name == "fields":
                del c["angle"]
            self.assertEqual(inspect(s, d)["status"], "NEEDS_FIX", name)

    def test_shot_codes_and_privacy(self):
        s = self.start(notes="خاص بالمالك")
        req = shot_request(s)
        self.assertNotIn("خاص بالمالك", str(req))
        p = req["panels"]
        valid = {c["id"]: c["options"][0] for c in p}
        valid["B001"] = "context"
        good = {"usage": {"total_tokens": 44}, "choices": valid}
        before = deepcopy(s["info"]["director"]["boards"])
        for unsafe in (
            None,
            {"choices": {}},
            {**good, "approved": True},
            {**good, "choices": {**valid, "B005": "insert"}},
        ):
            self.assertFalse(apply_shots(s, req, unsafe, "t1", "t2"))
            self.assertEqual(s["info"]["director"]["boards"], before)
        self.assertTrue(apply_shots(s, req, good, "t1", "t2"))
        self.assertEqual(
            s["info"]["director"]["model_pass"]["usage"], {"total_tokens": 44}
        )
        self.assertFalse(s["approved"])

    def test_guarded_routes(self):
        for key in ("garden", "elephant", "juraij", "mixed", "records"):
            s = self.start(key)
            self.assertIsNone(shot_request(s))
            d = s["info"]["director"]
            self.assertEqual(d["boards"], [])
            self.assertEqual(d["status"], "WAITING_EVIDENCE")
            self.assertFalse(d.get("exploration"))
            self.assertFalse(s.get("handoff"))
            self.act("archive")

    def test_hidden_faith_in_new_field(self):
        s = self.start(feel_from="حديث نبوي", feel_to="الفرح")
        self.assertEqual(s["info"]["route"], "ziydia")
        self.assertFalse(s["info"]["director"]["boards"])

    def test_alternatives_leave_events_in_place(self):
        s = self.start("promise")
        d = s["info"]["director"]
        self.assertEqual(
            [len(d["exploration"][k]) for k in ["seeds", "developed", "choices"]],
            [20, 10, 5],
        )
        self.assertEqual(len({x["id"] for x in d["exploration"]["seeds"]}), 20)
        for key in ("witness", "detail", "distance", "echo"):
            t = self.act("approach", approach=key)
            p = t["info"]["director"]
            self.assertNotEqual(d["boards"][0]["action"], p["boards"][0]["action"])
            self.assertEqual(
                [c["text"] for c in d["boards"]], [c["text"] for c in p["boards"]]
            )
            self.assertFalse(t["plan_approved"])

    def test_review_edit_and_restart(self):
        s = self.start()
        self.act(
            "review",
            note="يحتاج المشهد إلى تثبيت النظرة.",
            decision="amend",
            boards=["B003"],
            blockers=[1],
        )
        with self.assertRaises(Conflict):
            self.act("approve")
        with self.assertRaises(ValueError):
            self.act(
                "review",
                note="جديد",
                decision="ready",
                boards=[c["id"] for c in s["info"]["director"]["boards"]],
                scores=dict.fromkeys(WEIGHTS, 100),
            )
        updated = self.act(
            "board_edit",
            board="B003",
            action_text="تميل مريم ناحية الصوت.",
            why="نحمي المفاجأة.",
        )
        self.assertNotEqual(updated["digest"], s["digest"])
        self.assertEqual(updated["digest"], plan_digest(updated))
        self.assertEqual(self.m.read(s["id"], 1)["reviews"][0]["digest"], s["digest"])
        self.assertEqual(updated["reviews"], [])
        self.assertEqual(Manager(self.m.root).current, updated)
        with self.assertRaises(Conflict):
            self.act("review", digest=s["digest"], note="مراجعة", decision="comment")

    def test_edit_disallows_new_religious_story(self):
        self.start()
        with self.assertRaises(ValueError):
            self.act(
                "board_edit", board="B003", action_text="قال النبي", why="إضافة حوار"
            )
        self.assertEqual(self.m.current["version"], 1)

    def test_spoiler_rejects_approval(self):
        self.start()
        s = self.act(
            "board_edit",
            board="B002",
            action_text="يظهر عصفور وراء الباب",
            why="اختبار مبكر",
        )
        self.assertEqual(s["info"]["director"]["issues"]["reveal"], ["B002"])
        with self.assertRaises(Conflict):
            self.act("approve")

    def test_review_never_dispatches_or_releases(self):
        s = self.start()
        fields = {
            "decision": "ready",
            "note": "عينة اختبار غير حقيقية.",
            "scores": dict.fromkeys(WEIGHTS, 100),
        }
        with self.assertRaises(ValueError):
            self.act("review", **fields)
        seen = [c["id"] for c in s["info"]["director"]["boards"]]
        with self.assertRaises(ValueError):
            self.act("review", **fields, boards=seen, blockers=[13])
        self.act("review", **fields, boards=seen)
        self.assertFalse(
            self.s["approved"] or self.s["handoff"] or self.s["plan_approved"]
        )
        self.assertIsNone(self.s["quality"]["score"])

    def test_distinctive_family_held_separately(self):
        for key in ("sound", "clue", "promise", "absence"):
            d = self.start(key)["info"]["director"]
            self.assertEqual(d["status"], "REVIEW")
            self.assertTrue(all(not c["gesture"] for c in d["boards"][1:-1]))
            if key == "absence":
                self.assertTrue(all(c["effect"] == "دون مؤثر" for c in d["boards"]))
            self.act("archive")


class Mastery(unittest.TestCase):
    def test_register_and_rubric(self):
        rows = register()
        self.assertEqual((len(rows), len({x["id"] for x in rows})), (32, 32))
        for row in rows:
            for k in ["module", "suite"]:
                self.assertTrue((ROOT / row[k]).is_file())
        self.assertEqual(
            (len(BLOCKERS), len(WEIGHTS), sum(WEIGHTS.values())), (20, 15, 100)
        )
        self.assertEqual(assessment(dict.fromkeys(WEIGHTS, 96)), 96)
        for value in (False, 99.6, -1, 101, "100"):
            with self.assertRaises(ValueError):
                assessment(dict.fromkeys(WEIGHTS, value))

    def test_batch_cannot_grant_approval(self):
        tests = [
            {
                "id": g + str(n),
                "group": g,
                "independent": True,
                "unseen": True,
                "reviewer": "fixture",
                "evidence": "synthetic",
                "version": "fixture",
                "blockers": [],
                "critical_open": 0,
                "protected_pass": True,
                "disposition": "final",
                "expected": 7,
                "covered": 7,
                "scores": dict.fromkeys(WEIGHTS, 95),
            }
            for g, size in GROUPS.items()
            for n in range(size)
        ]
        res = evaluate_batch(tests)
        self.assertTrue(res["eligible_for_audit"])
        self.assertFalse(res["approved"])
        for replacement in (
            {"covered": 6},
            {"unseen": False},
            {"critical_open": True},
            {"version": ""},
            {"independent": False},
            {"blockers": [1]},
            {"scores": dict.fromkeys(WEIGHTS, 89)},
            {"protected_pass": False},
            {"scores": dict.fromkeys(WEIGHTS, 94)},
        ):
            self.assertFalse(
                evaluate_batch([{**tests[0], **replacement}, *tests[1:]])[
                    "eligible_for_audit"
                ]
            )
        self.assertFalse(evaluate_batch(tests[:-1])["eligible_for_audit"])
        with self.assertRaises(ValueError):
            evaluate_batch(tests + [tests[0]])
