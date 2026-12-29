"""Behavioral tests for A01. These never supply generated work to another agent."""

import json
import tempfile
import time
import unittest
from copy import deepcopy
from pathlib import Path
from unittest.mock import Mock

from producer.creative import check_grounding
from producer.manager import Conflict, ReferenceManager as Manager, plan_digest
from producer.planning import inspect_plan
from producer.reading import fold
from producer.reading_model import accepted, request_for
from ziydia_live.core import write

ROOT = Path(__file__).resolve().parents[1]
STORIES = dict(
    json.loads((ROOT / "producer/rehearsals.json").read_text(encoding="utf-8"))
)
PROBES = json.loads((ROOT / "tests/a01_order.json").read_text(encoding="utf-8"))


class Readings(unittest.TestCase):
    def plan(self, cid, model=None, **args):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.manager = Manager(tmp.name, model)
        s = self.manager.command(
            {"action": "create", "brief": {**STORIES[cid], **args}}
        )["current"]
        for _ in range(200):
            if s["status"] != "RUNNING":
                return s
            time.sleep(0.01)
            s = self.manager.snapshot()["current"]
        self.fail("Local test double timed out")

    def test_every_case_stays_in_a01(self):
        self.assertEqual(len(STORIES), 18)
        for key in STORIES:
            with self.subTest(case=key):
                s = self.plan(key)
                self.assertEqual(
                    s["status"],
                    "WAITING_INPUT" if key == "ambiguous" else "WAITING_USER",
                )
                self.assertFalse(
                    s["handoff"] or s["approved"] or s["plan_approved"] or s["exported"]
                )
                self.assertTrue(all(not x["dispatched"] for x in s["steps"]))
                self.assertIsNone(s["quality"]["score"])
                if key != "ambiguous":
                    self.assertEqual(s["digest"], plan_digest(s))
                    self.assertTrue(all(c["status"] == "PASS" for c in inspect_plan(s)))
                    self.assertEqual(len(s["info"]["reading"]["arc"]), 7)
                    for c in s["info"]["sample"]:
                        self.assertEqual(list(c["sheet"]), s["info"]["scene_contract"])
                        self.assertFalse(c["sheet"]["الإحالات"] or c["refs"])
                    self.assertEqual(sum(a["percent"] for a in s["info"]["arc"]), 100)
                    self.assertTrue(check_grounding(s))

    def test_matched_titles_actually_differ(self):
        seen = set()
        rhythms = set()
        for k, kind, noun, late in [
            ("sound", "sound", "الجرس", "عصفور"),
            ("promise", "promise", "الرغيف", "المنديل"),
            ("clue", "clue", "المفتاح", "شق"),
        ]:
            s = self.plan(k)
            i = s["info"]
            r = i["reading"]
            self.assertEqual(s["brief"]["topic"], "باب الدكان")
            self.assertEqual(r["method"], kind)
            self.assertEqual(r["lead"], "مريم")
            self.assertIn(noun, i["question"])
            seen.add(r["opening"])
            rhythms.add(tuple(r["rhythm"]))
            for c in i["sample"][:2]:
                self.assertNotIn(late, fold(c["direction"] + " " + (c["line"] or "")))
            self.assertTrue(r["turn"])
        self.assertEqual(len(seen), 3)
        self.assertEqual(len(rhythms), 3)

    def test_goal_is_not_an_event(self):
        s = self.plan(
            "clue", goal="جرس وصوت ورنين ونداء وضجيج ليست إلا استعارات في الرسالة"
        )
        self.assertEqual(s["info"]["reading"]["method"], "clue")
        self.assertNotIn("الجرس", s["info"]["question"])

    def test_offscreen_sound_does_not_demand_the_prop_in_frame(self):
        for perspective in ("primary", "alternate"):
            for key in ("sound", "echo", "absence"):
                with self.subTest(perspective=perspective, key=key):
                    s = self.plan(key, perspective=perspective)
                    r = s["info"]["reading"]
                    first = s["info"]["sample"][0]
                    self.assertEqual(first["focus"], r["lead"])
                    self.assertNotIn("داخل الكادر", first["direction"])
                    if key == "sound":
                        self.assertIn("باب الدكان", first["direction"])
                        self.assertNotIn("جرس", first["direction"])
                        self.assertNotIn("عصفور", first["direction"])
                    first["focus"] = r["prop"]
                    self.assertFalse(check_grounding(s))

    def test_negated_sound(self):
        s = self.plan("absence")
        self.assertEqual(s["info"]["reading"]["method"], "absence")
        self.assertNotIn("مصدر الصوت", s["info"]["question"])
        self.assertIn("أي رنين", s["info"]["reading"]["pressure"])

    def test_same_device_new_physics(self):
        for a, b in [("clue", "clock"), ("sound", "echo")]:
            one, two = [self.plan(x)["info"] for x in (a, b)]
            self.assertEqual(one["reading"]["method"], two["reading"]["method"])
            self.assertNotEqual(
                one["sample"][1]["direction"], two["sample"][1]["direction"]
            )
            self.assertNotEqual(one["question"], two["question"])
        self.assertEqual(self.plan("ink")["info"]["reading"]["method"], "repair")
        self.assertEqual(self.plan("shore")["info"]["reading"]["method"], "race")

    def test_owner_output_replaces_guess(self):
        s = self.plan(
            "sound",
            lead="مريم الصغيرة",
            motif="جرس الباب",
            turn="تظهر قطة تمسّ طرف الحبل.",
        )
        r = s["info"]["reading"]
        self.assertEqual(r["lead"], "مريم الصغيرة")
        self.assertEqual(r["prop"], "جرس الباب")
        self.assertEqual(r["turn"], "تظهر قطة تمسّ طرف الحبل")
        self.assertNotIn("قطة", r["opening"])

    def test_invalid_early_hint_stays_in_intake(self):
        s = self.plan("sound", motif="عصفور", mode="auto")
        self.assertEqual(s["status"], "WAITING_INPUT")
        self.assertFalse(s["handoff"])

    def test_hidden_answer_cannot_appear_early(self):
        s = self.plan("clue")
        s["info"]["sample"][0]["direction"] = s["info"]["reading"]["turn"]
        self.assertFalse(check_grounding(s))
        s = self.plan("promise")
        s["info"]["reading"]["pressure"] = "اختلق المدير عقبة"
        self.assertFalse(check_grounding(s))

    def test_ambiguity_requests_an_event(self):
        s = self.plan("ambiguous", mode="auto")
        self.assertEqual(s["status"], "WAITING_INPUT")
        self.assertIn("الحدث", s["info"]["issues"][0])
        self.assertNotIn("sample", s["info"])
        result = self.manager.command(
            {
                "action": "revise",
                "brief": {
                    **s["brief"],
                    "mode": "joint",
                    "idea": "تريد نهى أن تصلح طائرة ورقية. انقطع الخيط. ثم عثرت على بكرة.",
                },
                "id": s["id"],
                "sequence": s["sequence"],
            }
        )
        self.assertEqual(result["current"]["status"], "WAITING_USER")

    def test_guarded_and_mixed(self):
        advisor = Mock()
        for k in ("garden", "juraij", "elephant", "mixed", "records"):
            s = self.plan(k, advisor)
            self.assertIsNone(s["suggestion"])
            self.assertEqual(
                s["info"]["route"], "documentary" if k == "records" else "ziydia"
            )
            self.assertTrue(
                all(not c["line"] and not c["excerpt"] for c in s["info"]["sample"])
            )
            self.assertFalse(s["info"]["reading"]["turn"])
            if k != "records":
                self.assertFalse(s["info"]["research"]["submitted"])
                self.assertFalse(s["info"]["research"]["confirmed_claims"])
            if k == "mixed":
                self.assertIn("النبي سليمان", s["info"]["research"]["terms"])
        advisor.read_story.assert_not_called()
        advisor.frame.assert_not_called()
        self.assertEqual(
            self.plan("promise", turn="ثم استشهدت بآية من القرآن")["info"]["route"],
            "ziydia",
        )
        self.assertEqual(
            self.plan("promise", idea="تحاول فتاة أن تصلح لعبة لأقرانها.")["info"][
                "route"
            ],
            "fiction",
        )

    def test_silence_and_no_host(self):
        s = self.plan("comedy")
        for c in s["info"]["sample"]:
            self.assertFalse(c["line"])
            self.assertEqual(c["gesture"], "خارج الكادر")
            self.assertEqual(c["bubble"], "دون كتابة")
        self.assertEqual(s["info"]["reading"]["method"], "repeat")

    def test_language_limits(self):
        self.assertNotIn(
            "قولوا لي",
            self.plan("promise", language="formal")["info"]["reading"]["preview"],
        )
        self.assertFalse(
            self.plan("promise", terms_avoid="الرغيف")["info"]["reading"]["preview"]
        )
        self.assertEqual(
            self.plan("promise", yemeni=0)["info"]["reading"]["preview"],
            self.plan("promise")["info"]["question"],
        )

    def test_swapping_treatment_with_same_material(self):
        s = self.plan("sound")
        op = {
            "id": s["id"],
            "sequence": s["sequence"],
            "action": "reframe",
            "digest": s["digest"],
        }
        r = self.manager.command(op)["current"]
        self.assertEqual(r["version"], 2)
        self.assertFalse(r["handoff"] or r["plan_approved"])
        self.assertEqual(s["info"]["reading"]["parts"], r["info"]["reading"]["parts"])
        self.assertNotEqual(
            s["info"]["reading"]["opening"], r["info"]["reading"]["opening"]
        )
        self.assertNotEqual(
            s["info"]["reading"]["rhythm"], r["info"]["reading"]["rhythm"]
        )
        self.assertEqual(
            r["info"]["comparison"]["treatment"]["opening"],
            s["info"]["reading"]["opening"],
        )
        with self.assertRaises(Conflict):
            self.manager.command(op)

    def test_v2_must_be_recomputed(self):
        s = self.plan("promise")
        s["info"].pop("reading")
        s["info"]["planning_revision"] = 2
        s["digest"] = plan_digest(s)
        write(self.manager.path(s["id"]), s)
        m = Manager(self.manager.root)
        with self.assertRaises(Conflict):
            m.command(
                {
                    "action": "approve",
                    "sequence": s["sequence"],
                    "id": s["id"],
                    "digest": s["digest"],
                }
            )
        new = m.command({"action": "replan", "sequence": s["sequence"], "id": s["id"]})[
            "current"
        ]
        self.assertEqual(new["info"]["planning_revision"], 3)
        self.assertTrue(new["info"]["comparison"]["same_input"])

    def test_adviser_is_not_an_authority(self):
        model = Mock()
        model.name = "test"
        model.read_story.return_value = {
            "tension": "200",
            "lens": "hand",
            "emotion": "warm",
            "approved": True,
        }
        s = self.plan("promise", model, notes="هذه ملاحظات شخصية")
        self.assertNotIn("ملاحظات شخصية", str(model.read_story.call_args))
        self.assertEqual(s["engine"], "قواعد محلية")
        self.assertFalse(s["info"]["reading"]["advice"] or s["approved"])
        model.reset_mock()
        self.plan("promise", model, fiction_reader="rules")
        model.read_story.assert_not_called()

    def test_sentence_position_and_constrained_answers(self):
        for name, idea, expected in PROBES:
            with self.subTest(case=name):
                b = {"topic": "على المحك", "idea": idea, "goal": ""}
                s = self.plan("promise", **b)
                r = s["info"]["reading"]
                target = r["parts"][expected - 1]["text"]
                self.assertEqual(r["pressure"], target)
                self.assertNotIn("عند الطريق", r["question"])
                payload = request_for(s["brief"], r)
                answer = {
                    k: next(iter(choices)) for k, choices in payload["choices"].items()
                }
                answer["tension"] = str(expected)
                self.assertTrue(accepted(payload, answer))
                model = Mock()
                model.name = "test"
                model.read_story.return_value = answer
                tested = self.plan("promise", model, **b)
                result = deepcopy(tested["info"]["reading"])
                self.assertEqual(result["pressure"], target)
                self.assertEqual(result["advice"], answer)
                self.assertEqual(tested["status"], "WAITING_USER")
