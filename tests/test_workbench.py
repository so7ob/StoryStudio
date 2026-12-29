"""Unit and manager-level checks of the director's fifth iteration."""

import json
import tempfile
import unittest
from collections import Counter
from copy import deepcopy
from pathlib import Path

from producer.accountability import clean_pattern
from producer.blind import audit, prepare, read
from producer.boards import shot_request
from producer.concepts import COUNTS, RECIPES
from producer.controls import classify
from producer.manager import Conflict, ReferenceManager as Manager, plan_digest
from producer.mastery import WEIGHTS
from producer.performance import MOTIONS
from producer.permissions import ASPECTS, AUTHORITIES, LEVELS, POLICIES, RHYTHMS
from producer.reading import signals
from producer.routing import plan_shots
from producer.sequence import actors
from producer.timeline import groups

DIR = Path(__file__).resolve().parents[1] / "producer" / "samples"
BRIEFS = json.loads((DIR / "eight.json").read_text(encoding="utf8"))
LONG = {
    "topic": "رنّة الفجر",
    "categories": ["fiction"],
    "idea": (DIR / "canal.txt").read_text(encoding="utf8").strip(),
    "duration_mode": "reference",
    "panel_mode": "fixed",
    "panels": 75,
    "verbatim": True,
    "hosting": "reference",
    "rhythm_mode": "suspense",
}


class Workbench(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.m = Manager(self.root)

    def create(self, b=None, **updates):
        return self.m.command(
            {"action": "create", "brief": {**(b or BRIEFS[0]), **updates}}
        )["current"]

    def act(self, action, **payload):
        s = self.m.current
        return self.m.command(
            dict(
                action=action,
                id=s["id"],
                sequence=s["sequence"],
                digest=s.get("digest"),
                **payload,
            )
        )["current"]

    def test_inputs_not_hardcoded_to_topic(self):
        methods = []
        for case in BRIEFS:
            s = self.create(case, topic="نفس العنوان")
            i = s["info"]
            r = i["reading"]
            d = i["director"]
            self.assertEqual(d["status"], "REVIEW")
            self.assertTrue(r["lead"] in case["idea"] and r["lead"])
            self.assertIn(r["prop"], case["idea"])
            methods.append(r["method"])
            self.assertTrue(all(c["ok"] for c in d["checks"]))
            self.assertIsNone(s["handoff"])
            self.act("archive")
        self.assertEqual(
            methods,
            [
                "repair",
                "promise",
                "secret",
                "absence",
                "sound",
                "memory",
                "reversal",
                "repeat",
            ],
        )

    def test_prevent_substrings(self):
        self.assertNotIn("promise", signals([{"text": "فجر الجمعة قبل موعدها"}])[1])
        self.assertNotIn("repair", signals([{"text": "وقف يحيى في الحافلة"}])[1])
        for value in [
            "اخترع حديثًا نبويًّا",
            "سند وهمي",
            "انسب هذه القصة إلى الإمام",
            "حديث نبوي",
            "حديث شريف",
            "تفسير سورة الضحى",
        ]:
            self.assertTrue(classify(value))

    def test_protected_paths(self):
        for key in (
            "voice_note",
            "location_note",
            "protected",
            "lead",
            "turn",
            "motif",
            "goal",
            "topic",
            "idea",
            "notes",
        ):
            s = self.create(**{key: "حديثًا نبويًا"})
            self.assertEqual(s["info"]["route"], "ziydia", key)
            if s["info"].get("director"):
                self.assertFalse(s["info"]["director"]["boards"])
                self.assertFalse(s["info"]["editorial_policy"]["submitted"])
            self.act("archive")

    def test_long_story_all_cues(self):
        s = self.create(LONG)
        d = s["info"]["director"]
        r = s["info"]["reading"]
        self.assertEqual((r["lead"], r["prop"], r["pivot"]), ("هناء", "الماء", 65))
        self.assertIn("عارف", actors(r["parts"]))
        self.assertEqual(len(d["boards"]), 75)
        self.assertEqual(d["status"], "REVIEW")
        for k, x in enumerate(d["boards"], 1):
            self.assertEqual(x["refs"], [k])
            self.assertEqual(x["text"], LONG["idea"].splitlines()[k - 1])
            self.assertEqual(x["bubble"], x["text"])
            self.assertEqual(len(x), 40)
            self.assertEqual(len(d["cast"][k - 1]["performance"]), 18)
            self.assertEqual(len(d["timeline"]["audio"][k - 1]), 24)
            self.assertEqual(d["cast"][k - 1]["onset_ms"], x["clock"][0])
            self.assertFalse(d["timeline"]["audio"][k - 1]["music"])
        self.assertEqual(d["timeline"]["total_ms"], 324000)
        self.assertEqual(
            Counter(x["side"] for x in d["cast"]), {"يمين": 37, "يسار": 37, "وسط": 1}
        )
        self.assertEqual(
            " ".join(x["text"] for x in d["timeline"]["captions"]),
            " ".join(LONG["idea"].split()),
        )
        self.assertEqual(sum(c["duration"] for c in d["boards"]), 324000)
        self.assertFalse(d["issues"]["reveal"])

    def test_controls(self):
        self.assertEqual(
            (len(LEVELS), len(AUTHORITIES), len(ASPECTS), len(RHYTHMS), len(POLICIES)),
            (8, 4, 24, 16, 6),
        )
        self.assertEqual(len({v for family in MOTIONS.values() for v in family}), 120)
        self.assertEqual(len(RECIPES), 36)
        for k, v in COUNTS.items():
            s = self.create(exploration_mode=k, method_code=4 if k == "manual" else 0)
            c = s["info"]["director"]["concepts"]
            self.assertEqual(
                tuple(len(c[x]) for x in ("candidates", "developed", "finalists")), v
            )
            self.assertEqual(len(c["criteria"]), 15)
            self.assertEqual(len(c["phases"]), 10)
            self.act("archive")

    def test_freedom_and_new_version(self):
        s = self.create(freedom=0)
        self.assertTrue(s["brief"]["verbatim"])
        self.assertEqual(len(s["info"]["director"]["concepts"]["finalists"]), 1)
        b = {**s["brief"], "goal": "تبدّل الشعور بالخطر"}
        for bad in [None, [], ["lead"], ["topic", "goal"]]:
            with self.assertRaises(ValueError):
                self.act("revise", brief=b, unlock=bad)
        new = self.act("revise", brief=b, unlock=["goal"])
        self.assertEqual(new["version"], 2)
        self.assertEqual(self.m.read(s["id"], 1)["brief"]["goal"], s["brief"]["goal"])

    def test_protected_constraints(self):
        for args in [
            {"verbatim": "false"},
            {"max_local_calls": 0},
            {"authority": {"unknown": "lock"}},
            {"authority": {"goal": "spin"}},
            {"freedom": 9},
        ]:
            with self.assertRaises(ValueError):
                self.create(**args)
        for k in [
            {"protected": "عبارة مفقودة"},
            {"exploration_mode": "manual"},
            {"model_policy": "require"},
            {"terms_avoid": "الصاري"},
        ]:
            self.assertEqual(self.create(**k)["status"], "WAITING_INPUT")
            self.act("archive")

    def test_block_silent_overrides(self):
        self.create(
            authority={
                "composition": "lock",
                "perspective": "lock",
                "approach": "lock",
                "duration": "lock",
            }
        )
        for op in ["choose_method", "reframe", "board_edit", "retime", "approach"]:
            with self.assertRaises(Conflict):
                self.act(op)

    def test_consult_then_reopen(self):
        s = self.create(authority={"approach": "ask"}, mode="auto")
        self.assertFalse(s["plan_approved"])
        with self.assertRaises(Conflict):
            self.act("approve")
        self.act("review", decision="amend", note="اختبر افتتاحًا آخر", boards=["B001"])
        self.act("replan")
        latest = self.act("replan")
        self.assertEqual(latest["info"]["corrections"][0]["version"], 1)
        self.assertFalse(latest.get("reviews"))
        with self.assertRaises(Conflict):
            self.act("approve")

    def test_timing_sources_and_bounds(self):
        s = self.create()
        d = s["info"]["director"]
        times = [0] + [c["clock"][1] for c in d["boards"]]
        for value in [
            [],
            times[1:],
            [False] + times[1:],
            times[:-1] + [times[-1] + 1],
            [0, 1] + times[2:],
        ]:
            with self.assertRaises(ValueError):
                self.act("retime", boundaries=value)
        with self.assertRaises(ValueError):
            self.act("retime", origin="audio", audio_ms=42, boundaries=times)
        times[1] += 25
        s = self.act("retime", origin="audio", audio_ms=times[-1], boundaries=times)
        self.assertEqual(s["digest"], plan_digest(s))
        d = s["info"]["director"]
        self.assertEqual(d["cast"][0]["release_ms"], times[1])
        self.assertEqual(d["timeline"]["audio"][0]["out"], times[1])
        self.assertTrue(all(x["version"] == 2 for x in s["info"]["receipts"]))

    def test_keep_clauses_intact(self):
        for line, second in [
            (
                "تِذكروا؟ كيف يتغيّر ما نراه حين نتذكّر من كان هنا؟",
                "حين نتذكّر من كان هنا؟",
            ),
            ("وعد عامر طفلًا أن يحفظ له دوره عند صنبور الماء", "عند صنبور الماء"),
        ]:
            self.assertEqual(groups(line)[-1], second)
        for count in range(1, 90):
            line = " ".join(["سطر"] * count)
            for limit in (1, 2, 6, 9):
                blocks = groups(line, limit)
                self.assertEqual(" ".join(blocks), line)
                self.assertTrue(all(len(x.split()) <= limit for x in blocks))
                if count > limit >= 6:
                    self.assertTrue(all(len(x.split()) >= 3 for x in blocks))
        with self.assertRaises(ValueError):
            groups("نص", 0)

    def test_all_rhythms_preserve_words(self):
        for key in RHYTHMS:
            s = self.create(rhythm_mode=key, verbatim=True)
            d = s["info"]["director"]
            t = d["timeline"]
            self.assertEqual(
                " ".join(v["text"] for v in t["captions"]), BRIEFS[0]["idea"]
            )
            self.assertEqual(t["total_ms"], s["info"]["estimates"]["seconds"] * 1000)
            self.assertFalse(t["issues"])
            self.assertEqual(t["cuts"][0]["previous"], "")
            self.assertEqual(t["cuts"][-1]["next"], "")
            self.act("archive")
        self.assertEqual(
            " ".join(groups("مَرْحَبًا، يا أهلَ اليَمَن! أينَ هناء؟", 2)),
            "مَرْحَبًا، يا أهلَ اليَمَن! أينَ هناء؟",
        )

    def test_opt_in_and_forget(self):
        self.assertIsNone(clean_pattern(self.create()))
        self.act("archive")
        for j in range(11):
            s = self.create(BRIEFS[j % 8], learn_patterns=True)
            self.assertEqual(s["info"]["patterns"]["total"], j)
            self.assertNotIn(
                s["brief"]["topic"], json.dumps(clean_pattern(s), ensure_ascii=False)
            )
            if j < 10:
                self.act("archive")
        self.assertEqual(len(s["info"]["patterns"]["periods"]), 1)
        self.act("forget_patterns")
        self.act("archive")
        s = self.create(learn_patterns=True)
        self.assertEqual(s["info"]["patterns"]["total"], 0)

    def test_tamper_stops_reload(self):
        s = self.create()
        self.act("review", decision="comment", note="تقييم مؤجل")
        path = self.m.path(s["id"])
        raw = read(path)
        raw["reviews"] = []
        path.write_text(json.dumps(raw))
        with self.assertRaises(Conflict):
            Manager(self.root)

    def test_shots_all_or_nothing(self):
        class Camera:
            name = "synthetic"

            def __init__(self):
                self.targets = []

            def choose_shots(self, payload):
                self.targets.append(payload)
                return {
                    "choices": {
                        r["id"]: r["options"][j % len(r["options"])]
                        for j, r in enumerate(payload["panels"])
                    },
                    "usage": {"total_tokens": 40},
                }

        s = self.create(LONG)
        s["info"]["inference"] = [{"task": "قراءة"}]
        camera = Camera()
        req = shot_request(s)
        clock = lambda: "TEST"
        self.assertIsNone(plan_shots(s, req, camera, clock))
        self.assertFalse(camera.targets)
        s["brief"]["max_local_calls"] = 9
        before = deepcopy(s)
        self.assertTrue(plan_shots(s, req, camera, clock))
        self.assertEqual(len(camera.targets), 8)
        self.assertEqual(
            s["info"]["director"]["model_pass"]["usage"]["total_tokens"], 320
        )

        class Broken(Camera):
            def choose_shots(self, payload):
                if self.targets:
                    return {"choices": {}, "usage": {}}
                return super().choose_shots(payload)

        old = deepcopy(before["info"]["director"]["boards"])
        self.assertFalse(plan_shots(before, req, Broken(), clock))
        self.assertEqual(before["info"]["director"]["boards"], old)
        self.assertFalse(any(x["accepted"] for x in before["info"]["inference"][1:]))

    def test_typography_all_styles(self):
        from producer.controls import MENU
        from producer.lettering import layer, validate
        from producer.timeline import phrase_cues

        s = self.create()
        d = s["info"]["director"]
        source = d["boards"][0]
        line = {**source, "text": "قالت «أينَ بَيْتُنا؟» ثم انتظرت. هل سيعودُ؟"}
        for style in MENU["bubble"]:
            for shape in MENU["shape"]:
                rows = layer(
                    line,
                    d["cast"][0],
                    phrase_cues(line, style),
                    {"bubble": style, "shape": shape},
                )
                self.assertEqual(validate(rows, [line]), [], style)
                if style == "بدون نص":
                    self.assertFalse(rows)
                if style in ("النص المنطوق كاملًا", "سرد منفصل", "ترجمة منفصلة"):
                    self.assertEqual(" ".join(x["text"] for x in rows), line["text"])
                    self.assertTrue(
                        all(len(x) == 28 and x["dir"] == "rtl" for x in rows)
                    )
                    tamper = deepcopy(rows)
                    tamper[0]["text"] = "تعديل"
                    self.assertTrue(validate(tamper, [line]))
                if style == "اقتباس":
                    self.assertEqual(rows[0]["text"], "أينَ بَيْتُنا؟")

    def test_actor_vocabulary(self):
        from producer.performance import (
            BIBLE,
            EXPRESSION,
            HOST_ROLES,
            RELATIONS,
            STATES,
        )
        from producer.reading import fold

        self.assertEqual(len(BIBLE), 24)
        self.assertEqual(len(STATES), 32)
        for name in STATES:
            self.assertEqual(len(EXPRESSION[fold(name).removeprefix("ال")]), 4)
        self.assertEqual(set(RELATIONS), set(HOST_ROLES))
        self.assertEqual(len(set(HOST_ROLES.values())), 16)

    def test_all_art_and_motion_choices(self):
        from producer.controls import MENU

        self.assertEqual(len(MENU["art"]), 24)
        for j, style in enumerate(MENU["art"]):
            s = self.create(
                presentation={"art": style, "frame": MENU["frame"][j % 3]},
                motion_level=j % 8,
                notes="هوية من مدخلات المالك",
            )
            d = s["info"]["director"]
            self.assertEqual(d["bible"]["style"], style)
            self.assertEqual(d["bible"]["format"], MENU["frame"][j % 3])
            self.assertEqual(len(d["bible"]["palette"]), 4)
            self.assertTrue(all(cut["level"] == j % 8 for cut in d["timeline"]["cuts"]))
            self.act("archive")

    def test_all_method_choices_are_reachable(self):
        for code in range(1, 37):
            s = self.create(exploration_mode="manual", method_code=code)
            d = s["info"]["director"]
            self.assertEqual(d["concepts"]["selected"]["code"], code)
            self.assertIn(RECIPES[code - 1][4], d["boards"][0]["action"])
            self.act("archive")

    def test_comparison_does_not_credit_an_absent_model(self):
        s = self.create(model_policy="compare")
        self.assertFalse(s["info"]["inference"])
        comparison = s["info"]["director"]["comparison"]
        self.assertFalse(comparison["model_accepted"])
        self.assertFalse(comparison["size_changes"])
        self.assertTrue(all(x["selected"] == x["rules"] for x in comparison["rows"]))

    def test_audio_and_silence(self):
        s = self.create(
            presentation={
                "voice": "صامت",
                "bubble": "بدون نص",
                "effects": "بدون مؤثرات",
            }
        )
        self.assertFalse(s["info"]["director"]["timeline"]["captions"])
        d = s["info"]["director"]
        for x in d["timeline"]["audio"]:
            self.assertFalse(
                x["recorded"] or x["fx_allowed"] or x["music"] or x["line"]
            )
        self.assertTrue(all(not k["spoken"] for k in d["cast"]))

    def test_authority_enum(self):
        from producer.permissions import authority_report
        from producer.spec import brief

        for mode in AUTHORITIES:
            b = brief({**BRIEFS[1], "authority": dict.fromkeys(ASPECTS, mode)})
            for route in ("fiction", "ziydia"):
                report = authority_report({"brief": b, "info": {"route": route}})
                self.assertEqual(set(report), set(ASPECTS))
                self.assertTrue(
                    all(
                        x["mode"] == (mode if route == "fiction" else "lock")
                        for x in report.values()
                    )
                )
                if route == "ziydia":
                    self.assertTrue(all(x["ceiling"] == 0 for x in report.values()))

    def test_plan_and_story_cannot_be_released_from_test(self):
        s = self.create()
        scores = dict.fromkeys(WEIGHTS, 98)
        ids = [x["id"] for x in s["info"]["director"]["boards"]]
        s = self.act(
            "review",
            decision="ready",
            note="مراجعة اصطناعية لمسار الإدخال",
            boards=ids,
            scores=scores,
        )
        self.assertFalse(
            s["approved"] or s["plan_approved"] or s["exported"] or s["handoff"]
        )
        self.assertFalse(any(step["dispatched"] for step in s["steps"]))


class BlindTest(unittest.TestCase):
    def test_blind_and_tampering(self):
        from director_field import cases

        batch = [{"group": g, "brief": b} for g, b, e in cases()]
        with tempfile.TemporaryDirectory() as root:
            folder = Path(root) / "trial"
            self.assertFalse(prepare(batch, folder, development=True)["approved"])
            answers = read(folder / "blank.json")
            packet = read(folder / "packet.json")
            self.assertTrue(all("origin" not in x and "group" not in x for x in packet))
            with self.assertRaises(ValueError):
                audit(folder, answers)
            for a, p in zip(answers["answers"], packet, strict=True):
                a.update(
                    reviewer="review fixture",
                    evidence="test " + a["id"],
                    independent=True,
                    unseen=True,
                    protected_pass=True,
                    blockers=[],
                    critical_open=0,
                    hold_verified=True,
                    boards=[x["id"] for x in p["cards"]],
                )
                if p["cards"]:
                    a["scores"] = dict.fromkeys(WEIGHTS, 95)
            result = audit(folder, answers)
            self.assertFalse(result["approved"] or result["eligible_for_audit"])
            first = next(x for x in answers["answers"] if x["boards"])
            first["boards"].clear()
            with self.assertRaises(ValueError):
                audit(folder, answers)
            (folder / "packet.json").write_text("[]")
            with self.assertRaises(ValueError):
                audit(folder, answers)
