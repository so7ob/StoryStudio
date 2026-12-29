"""Offline acceptance tests for revisions of an A01 brief. No real plan or book required."""

import io
import json
import tempfile
import time
import unittest
from copy import deepcopy
from pathlib import Path
from unittest.mock import Mock, patch
from zipfile import ZipFile

from producer.controls import MENU, OUTPUTS, PANELS, TIMING, inspect_draft
from producer.direction import GESTURES
from producer.knowledge import SCOPES, SECTIONS
from producer.manager import Conflict, ReferenceManager as Manager, plan_digest
from producer.planning import inspect_plan
from producer.spec import brief
from ziydia_live.core import write

TOPIC = {"topic": "أصحاب الكهف", "categories": ["quran"]}
FICTION = {"topic": "طفل يختار بين طريقين", "categories": ["fiction"]}


class PlannerV2(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.folder = Path(tmp.name)
        self.manager = Manager(self.folder)

    def start(self, b=TOPIC, **changes):
        return self.manager.command({"action": "create", "brief": {**b, **changes}})[
            "current"
        ]

    def act(self, op, **changes):
        current = self.manager.current
        return self.manager.command(
            {
                "action": op,
                "id": current["id"],
                "sequence": current["sequence"],
                "digest": current.get("digest"),
                **changes,
            }
        )["current"]

    def wait_for_model(self):
        for _ in range(100):
            s = self.manager.snapshot()["current"]
            if s["status"] != "RUNNING":
                return s
            time.sleep(0.02)
        self.fail("Timed out waiting for stub adviser")

    def test_planning_catalog(self):
        self.assertEqual(
            list(
                map(
                    len,
                    (
                        TIMING,
                        PANELS,
                        MENU["opening"],
                        MENU["suspense"],
                        MENU["ending"],
                        OUTPUTS,
                        SCOPES,
                        SECTIONS,
                    ),
                )
            ),
            [7, 4, 8, 14, 10, 21, 10, 30],
        )
        self.assertEqual(len({g for col in GESTURES.values() for g in col}), 40)

    def test_legacy_does_not_silently_change(self):
        key = "a01_0000000000000001"
        old = self.start()
        old["id"] = key
        old["info"].pop("planning_revision")
        old["brief"] = {
            "topic": "أصحاب الفيل",
            "categories": ["quran"],
            "seconds": 0,
            "panels": 0,
        }
        old["info"]["estimates"].update(words=None, seconds=None, panels=None)
        old["digest"] = plan_digest(old)
        self.manager.path(self.manager.current["id"]).unlink()
        path = self.manager.path(key)
        write(path, old)
        self.manager = Manager(self.folder)
        self.assertEqual(old, self.manager.current)
        with self.assertRaises(Conflict):
            self.act("approve")
        v2 = self.act("replan")
        self.assertEqual(
            json.loads(path.with_name("v1.json").read_text(encoding="utf-8")), old
        )
        self.assertEqual(v2["version"], 2)
        self.assertFalse(v2["plan_approved"])
        self.assertEqual(v2["digest"], plan_digest(v2))
        self.assertEqual(v2, Manager(self.folder).current)

    def test_elephant_honest_uncertainty(self):
        s = self.start(topic="أصحاب الفيل")
        i = s["info"]
        e = i["estimates"]
        self.assertEqual(
            (e["seconds_range"], e["seconds"], e["words"], e["panels"]),
            ([120, 180], 150, 330, 34),
        )
        self.assertFalse(e["final"])
        self.assertEqual(i["research"]["confirmed_claims"], [])
        self.assertTrue(any("عدد الأفيال" in q for q in i["research"]["questions"]))
        self.assertIsNone(i["research"]["results"])
        self.assertEqual(i["research"]["classification"], "التفسير")
        self.assertIsNone(s["handoff"])
        self.assertEqual(len(i["checks"]), 16)
        self.assertTrue(all(c["status"] == "PASS" for c in i["checks"]))
        self.assertIsNone(s["quality"]["score"])
        self.assertEqual(s["quality"]["tested"], 0)
        self.assertEqual(s["quality"]["coverage_required"], 100)
        self.assertEqual(len(s["quality"]["visual_tests"]), 8)
        task = self.act("approve")["handoff"]
        self.assertEqual(task["research"], i["research"])
        self.assertFalse(task["dispatched"] or task["research"]["submitted"])

    def test_rehearsal_chronology(self):
        s = self.start(
            topic="العابد جريج",
            categories=["scholars"],
            panels=75,
            duration_mode="reference",
        )
        i = s["info"]
        self.assertEqual(
            (i["estimates"]["seconds"], i["estimates"]["panels"]), (324, 75)
        )
        self.assertEqual(i["research"]["independent_reader"], "A03")
        self.assertTrue(any("النداء" in q for q in i["research"]["questions"]))
        first, before, reveal, after, last = i["sample"]
        self.assertEqual((first["board"], last["board"]), (1, 75))
        self.assertEqual(before["until"], reveal["at"])
        self.assertEqual(reveal["until"], after["at"])
        self.assertEqual(before["board"] + 2, after["board"])
        self.assertNotEqual(reveal["gesture"], before["gesture"])
        for c in i["sample"]:
            self.assertFalse(c["refs"] or c["phrase"])
            self.assertEqual(c["status"], "BRIEF_ONLY")

    def test_all_time_modes(self):
        tests = [
            ("auto", {}, 150),
            ("target", {"seconds": 100, "tolerance": 12}, 100),
            ("exact", {"seconds": 108}, 108),
            ("range", {"time_min": 35, "time_max": 65}, 50),
            ("text", {"draft": "قَلَمٌ " * 132}, 60),
            ("audio", {"audio_seconds": 73}, 73),
            ("reference", {}, 324),
        ]
        for mode, extra, seconds in tests:
            with self.subTest(mode=mode):
                i = self.start(duration_mode=mode, **extra)["info"]
                e = i["estimates"]
                self.assertEqual(e["seconds"], seconds)
                self.assertEqual(i["arc"][-1]["end"], seconds)
                if mode == "target":
                    self.assertEqual(e["seconds_range"], [88, 112])
                if mode == "exact":
                    self.assertEqual(e["seconds_range"], [108, 108])
                self.act("archive")

    def test_balanced_counts_and_small_plans(self):
        for panels in (1, 2, 3, 4, 5, 7, 10, 13, 19, 24, 25, 34, 75, 101):
            with self.subTest(panels=panels):
                s = self.start(seconds=2 * panels, panels=panels)
                i = s["info"]
                self.assertEqual(s["status"], "WAITING_USER")
                self.assertEqual(
                    sum(a["words"] for a in i["arc"]), i["estimates"]["words"]
                )
                self.assertEqual(
                    [
                        j
                        for a in i["arc"]
                        if a["panels"]
                        for j in range(a["first"], a["last"] + 1)
                    ],
                    list(range(1, panels + 1)),
                )
                self.assertEqual(
                    len(i["sample"]), min(panels, 5 if panels >= 25 else 3)
                )
                self.act("archive")

    def test_density_and_range(self):
        for options, n in [
            ({"panel_mode": "density", "density": "quick"}, 17),
            ({"panel_mode": "density", "density": "calm"}, 10),
            ({"panel_mode": "range", "panel_min": 23, "panel_max": 25}, 23),
            ({"panel_mode": "auto", "panels": 100}, 14),
        ]:
            self.assertEqual(
                self.start(seconds=60, **options)["info"]["estimates"]["panels"], n
            )
            self.act("archive")

    def test_no_automatic_approval_on_conflicts(self):
        for args in [
            {"seconds": 60, "audio_seconds": 80},
            {"terms_keep": "كلمة، سَلام", "terms_avoid": "سلام"},
            {"presentation": {"voice": "صامت"}},
            {"seconds": 55, "draft": "نص " * 400},
        ]:
            s = self.start(mode="auto", **args)
            self.assertTrue(s["info"]["issues"])
            self.assertEqual(s["status"], "WAITING_INPUT")
            self.assertIsNone(s["handoff"])
            with self.assertRaises(Conflict):
                self.act("approve")
            self.act("archive")

    def test_invalid_combinations(self):
        for args in [
            {"duration_mode": "range", "time_min": 12, "time_max": 1},
            {"panel_mode": "fixed"},
            {"duration_mode": "text"},
            {"duration_mode": "audio"},
            {"panel_mode": "range", "panel_min": 2},
            {"outputs": []},
            {"quality_level": "elevated"},
            {"target_score": 102},
            {"audiences": ["wrong"]},
            {"measurement": {"kind": "txt", "words": True, "protected": False}},
            {"retries": 6},
            {"reference_link": "file:///private"},
            {"reference_link": "https://pass@example.org"},
            {"presentation": {"voice": "unknown"}},
            {"presentation": {"art": "مخصص"}},
        ]:
            with self.subTest(args=args), self.assertRaises((TypeError, ValueError)):
                brief({**TOPIC, **args})

    def test_protect_secondary_material(self):
        s = self.start(
            FICTION, draft="جملة خاصة في المسودة ثم سورة القلم", duration_mode="text"
        )
        self.assertEqual(s["info"]["route"], "ziydia")
        self.assertTrue(s["brief"]["measurement"]["protected"])
        self.assertNotIn("جملة خاصة", str(s))
        self.assertNotIn(
            "جملة خاصة", self.manager.path(s["id"]).read_text(encoding="utf-8")
        )
        self.assertNotIn("draft", s["brief"])

    def test_documents_not_treated_as_fiction(self):
        s = self.start(
            {"topic": "تاريخ مدينة صنعاء", "categories": ["history", "fiction"]},
            mode="auto",
        )
        self.assertEqual(s["info"]["route"], "documentary")
        self.assertEqual(s["status"], "HELD")
        self.assertIsNone(s["handoff"])
        self.assertIsNone(s["info"]["research"])

    def test_audience_and_options_matter(self):
        s = self.start(
            audiences=["early"],
            presentation={
                "host": "صوت دون ظهور",
                "opening": "مشهد غامض",
                "frame": "عمودي 9:16",
            },
            outputs=["خطة JSON"],
        )
        self.assertEqual(s["info"]["estimates"]["words_per_minute"], 95)
        self.assertEqual(s["info"]["estimates"]["seconds"], 60)
        self.assertEqual(s["info"]["outputs"], ["خطة JSON", "بطاقات المصادر"])
        self.assertIn("عمودي", s["steps"][15]["instruction"])
        self.assertIn("جزء من تفصيل", s["info"]["sample"][0]["direction"])
        self.assertTrue(all(c["gesture"] == "خارج الكادر" for c in s["info"]["sample"]))

    def test_knowledge_scoping_and_retirement(self):
        self.start()
        self.act("add_card", practice="look", scope="story")
        self.assertFalse(self.manager.current["info"]["applied_practices"])
        with self.assertRaises(ValueError):
            self.act("add_card", practice="look", scope="story")
        with self.assertRaises(ValueError):
            self.act("add_card", practice="words", scope="scene", board=999)
        self.act("add_card", practice="words", scope="scene", board=5)
        self.act("add_card", practice="lexicon", scope="session")
        s = self.act("replan")
        self.assertEqual(len(s["info"]["applied_practices"]), 3)
        self.assertIn("اللوحة 5", s["steps"][9]["instruction"])
        self.manager = Manager(self.folder)
        self.assertEqual(len(self.manager.snapshot()["knowledge"]), 2)
        self.act("disable_card", card=self.manager.snapshot()["knowledge"][0]["id"])
        self.assertEqual(len(self.act("replan")["info"]["applied_practices"]), 1)
        self.act("archive")
        self.assertEqual(self.start()["info"]["applied_practices"], [])

    def test_series_only(self):
        self.start(series="سلسلة المختبر")
        self.act("add_card", practice="look", scope="series")
        self.act("archive")
        self.assertFalse(self.start(series="سلسلة أخرى")["info"]["applied_practices"])
        self.act("archive")
        self.assertTrue(self.start(series="سلسلة المختبر")["info"]["applied_practices"])

    def test_pause_resume_and_revision_cancel_prepared_job(self):
        self.start()
        s = self.act("approve")
        self.assertEqual(s["status"], "WAITING_AGENT")
        self.act("pause")
        self.manager = Manager(self.folder)
        with self.assertRaises(Conflict):
            self.act("replan")
        self.assertEqual(self.act("resume")["status"], s["status"])
        new = self.act("replan")
        self.assertIsNone(new["handoff"])
        self.assertFalse(new["plan_approved"])
        self.assertNotEqual(new["digest"], s["digest"])

    def test_gate_rejects_invalid_rehearsal_and_dependencies(self):
        s = deepcopy(self.start())
        s["info"]["sample"][1]["at"] = 0
        s["steps"][8]["depends_on"] = []
        self.assertEqual(
            {c["decision"] for c in inspect_plan(s) if c["status"] != "PASS"},
            {"D08", "D13"},
        )

    def test_local_editor_receives_no_topic_or_notes(self):
        model = self.manager.advisor = Mock()
        model.name = "stub"
        model.frame.return_value = "detail"
        self.start(framing="local", notes="نص شخصي لا يدخل النموذج")
        s = self.wait_for_model()
        model.assert_not_called()
        self.assertNotIn("نص شخصي", str(model.frame.call_args))
        self.assertNotIn(TOPIC["topic"], str(model.frame.call_args))
        self.assertEqual(s["info"]["angle"]["key"], "detail")
        self.assertEqual(s["info"]["angle"]["origin"], "local_model")
        self.assertIsNone(s["suggestion"])
        self.assertFalse(s["info"]["research"]["submitted"])

    def test_model_cannot_insert_unsupported_prose(self):
        model = self.manager.advisor = Mock()
        model.name = "stub"
        model.frame.return_value = "أرسلت التكليف"
        self.start(framing="local")
        s = self.wait_for_model()
        self.assertNotIn(model.frame.return_value, str(s))
        self.assertEqual(s["info"]["angle"]["origin"], "rules")
        self.assertIsNone(s["handoff"])

    def test_document_measurements(self):
        buf = io.BytesIO()
        with ZipFile(buf, "w") as z:
            z.writestr(
                "word/document.xml",
                "<doc><p><t>هَذهِ </t><t>حكاية</t></p><p><t>صغيرة</t></p></doc>",
            )
        self.assertEqual(
            inspect_draft(buf.getvalue(), "docx"),
            {"kind": "docx", "words": 3, "protected": False},
        )
        with patch(
            "producer.controls.subprocess.run",
            side_effect=[
                Mock(stdout=b"Pages: 5\n"),
                Mock(stdout="كلمة ثانية".encode()),
            ],
        ):
            self.assertEqual(inspect_draft(b"%PDF-test", "pdf")["words"], 2)
        for raw, kind in [
            (b"invalid", "docx"),
            (b"%wrong", "pdf"),
            (b"", "txt"),
            (b"z" * 2000001, "txt"),
        ]:
            with self.assertRaises(ValueError):
                inspect_draft(raw, kind)

    def test_approval_matrix(self):
        times = [
            {},
            {"duration_mode": "target", "seconds": 140},
            {"duration_mode": "exact", "seconds": 150},
            {"duration_mode": "range", "time_min": 140, "time_max": 160},
            {"duration_mode": "text", "draft": "كلمة " * 308},
            {"duration_mode": "audio", "audio_seconds": 135},
            {"duration_mode": "reference"},
        ]
        panels = [
            {},
            {"panel_mode": "fixed", "panels": 40},
            {"panel_mode": "range", "panel_min": 20, "panel_max": 50},
            {"panel_mode": "density", "density": "quick"},
        ]
        for mode, count in [("joint", 1), ("supervised", 2), ("auto", 0)]:
            for timing in times:
                for boards in panels:
                    with self.subTest(
                        mode=mode, kind=timing.get("duration_mode"), boards=boards
                    ):
                        s = self.start(mode=mode, **timing, **boards)
                        for _ in range(count):
                            self.assertEqual(s["status"], "WAITING_USER")
                            s = self.act("approve")
                        self.assertEqual(s["status"], "WAITING_AGENT")
                        self.assertEqual(s["handoff"]["to"], "A02")
                        self.assertFalse(
                            s["handoff"]["dispatched"]
                            or s["info"]["research"]["submitted"]
                        )
                        self.assertTrue(
                            all(x["status"] == "PASS" for x in inspect_plan(s))
                        )
                        self.act("archive")

    def test_silent_timeline(self):
        s = self.start(
            presentation={"voice": "صامت", "bubble": "بدون نص", "host": "صوت دون ظهور"}
        )
        self.assertEqual(s["info"]["estimates"]["words"], 0)
        self.assertEqual(s["status"], "WAITING_USER")
        self.assertIn("فيديو دون فقاعات", s["info"]["outputs"])
        self.assertEqual(s["info"]["timeline"]["sync"], "approved_visual_timing")
        self.assertFalse(s["info"]["timeline"]["rendered"])
        self.assertEqual(sum(map(len, s["info"]["timeline"]["tracks"].values())), 28)
        self.assertEqual(Manager(self.folder).current, s)
