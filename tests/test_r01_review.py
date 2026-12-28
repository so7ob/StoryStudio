"""Synthetic decisions and invented site addresses. Never accesses the network."""

import html
import json
import re
import sys
import tempfile
import tomllib
import unittest
from copy import deepcopy
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import assemble
import references
import studio
from ziydia_live import review
from ziydia_live.core import append, write


class Decisions(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.folder = Path(tmp.name) / "mock"
        self.url = "https://ziydia.com/book/9908/page/10003/2"
        self.book = dict(
            title="كتاب مصطنع",
            author="مؤلف مصطنع",
            edition="اختبار",
            school="zaydi",
            book_url="https://ziydia.com/book/9908",
            author_url="https://ziydia.com/authors/9876",
            pages={"2.44": self.url},
        )
        self.books = {"9908": self.book}
        e = dict(
            book_id="9908",
            page=44,
            volume=2,
            url=self.url,
            note="خلاصة تجريبية",
            type="comment",
        )
        src = {
            f"C{i}": dict(
                ref="مرجع اختبار", claim="ادعاء مصطنع " + str(i), evidence=[deepcopy(e)]
            )
            for i in (1, 2)
        }
        scenes = [
            dict(
                id=f"S{i}",
                kind="paraphrase",
                seconds=6,
                pose="ask",
                side="L",
                refs=[f"C{i}"],
                bg=f"b{i}",
                art="رسم أول",
                bubble="فكرة أولى",
                cue="وقفة",
                narration="مثال تجريبي غير حقيقي",
            )
            for i in (1, 2)
        ]
        scenes[1]["parts"] = [
            dict(kind="paraphrase", refs=["C2"], text="مثال تجريبي غير حقيقي")
        ]
        self.d = dict(
            id="mock",
            category="religious",
            r01_case="mock",
            title="اختبار",
            host="أ",
            style="ب",
            voice="ج",
            sources=src,
            scenes=scenes,
            target_seconds=12,
        )
        self.p = review.packet(self.d, self.books)
        for action in self.p["claims"].values():
            action.update(
                decision="PASS", reason="قرار اختباري", date="2030-01-01T09:00:03Z"
            )
            action["evidence"][0].update(
                decision="PASS",
                reason="قراءة مصطنعة",
                speaker="الكاتب",
                date="2030-01-01T09:00:03Z",
                source_read="read1",
                review_read="read2",
            )
        self.search = dict(
            action="search",
            case="mock",
            id="search",
            status="RESULTS",
            phrase="مثال",
            topic="مثال",
            scope="نصوص الكتب",
            submitted=True,
            site_open=True,
            role="source_reader",
            results_visible=True,
            selected=[self.url],
            ended="2030-01-01T09:00:00Z",
        )
        self.read = dict(
            action="read",
            case="mock",
            search_id="search",
            read_status="OPENED",
            displayed=True,
            location={k: e[k] for k in ("book_id", "volume", "page", "url")},
            selected=[self.url],
            status="OPENED",
            author_url=self.book["author_url"],
            book_url=self.book["book_url"],
        )

    def evidence(self):
        append(self.folder / "search.jsonl", self.search)
        for i, role in enumerate(("source_reader", "evidence_reviewer"), 1):
            append(
                self.folder / "read.jsonl",
                dict(
                    self.read,
                    id="read" + str(i),
                    role=role,
                    ended=f"2030-01-01T09:00:0{i}Z",
                ),
            )

    def states(self):
        return review.evaluate(self.d, self.books, self.p, self.folder)

    def test_hash_without_live_proof_cannot_pass(self):
        self.assertEqual(self.states()["C1"], "UNVERIFIED")
        self.search["submitted"] = False
        self.evidence()
        self.assertEqual(self.states()["C1"], "UNVERIFIED")

    def test_same_result_needs_independent_read(self):
        self.evidence()
        self.assertEqual(self.states(), {"C1": "PASS", "C2": "PASS"})
        self.p["claims"]["C1"]["evidence"][0]["review_read"] = "read1"
        self.assertEqual(self.states(), {"C1": "UNVERIFIED", "C2": "PASS"})

    def test_headless_metadata_alone_is_insufficient(self):
        self.read["displayed"] = False
        self.evidence()
        self.assertEqual(self.states()["C1"], "UNVERIFIED")

    def test_review_export_after_both_reads(self):
        self.evidence()
        story = self.folder / "input.json"
        write(story, self.d)
        write(self.folder / "review.json", self.p)
        root = self.folder.parent
        with (
            patch.object(references, "BOOKS", self.books),
            patch.object(review, "ROOT", root),
            patch.object(review, "case_dir", return_value=self.folder),
            patch.object(
                sys, "argv", ["review", "export", str(story), "--case", "mock"]
            ),
        ):
            review.main()
        out = root / "out" / "r01" / "mock"
        for name in ("sources.md", "credits.txt"):
            self.assertIn(self.url, (out / name).read_text(encoding="utf-8"))
        self.assertIs(review.load(out / "report.json")["approved"], False)

    def test_claim_changes_without_changing_url(self):
        self.evidence()
        self.d["sources"]["C1"]["claim"] = "خبر مختلف"
        self.assertEqual(self.states(), {"C1": "STALE", "C2": "PASS"})
        self.assertEqual(self.d["sources"]["C1"]["evidence"][0]["url"], self.url)

    def test_every_semantic_field(self):
        self.evidence()
        for field in [
            "bubble",
            "narration",
            "art",
            "side",
            "pose",
            "cue",
            "kind",
            "bg",
            "parts",
        ]:
            with (
                self.subTest(field=field),
                patch.dict(self.d["scenes"][0], {field: "تغيّر"}),
            ):
                self.assertEqual(self.states(), {"C1": "STALE", "C2": "PASS"})
        for field in ["ref", "claim", "evidence"]:
            with (
                self.subTest(field=field),
                patch.dict(
                    self.d["sources"]["C1"],
                    {field: [] if field == "evidence" else "تغيّر"},
                ),
            ):
                self.assertEqual(self.states()["C1"], "STALE")
        self.book["edition"] = "أخرى"
        self.assertEqual(self.states(), {"C1": "STALE", "C2": "STALE"})

    def test_no_speaker_no_decision(self):
        self.evidence()
        self.p["claims"]["C1"]["evidence"][0]["speaker"] = ""
        self.assertEqual(self.states()["C1"], "UNVERIFIED")

    def test_hold_in_plan_and_combination(self):
        self.evidence()
        gate = review.check_project

        def local(d):
            gate(d, base=self.folder.parent, books=self.books)

        with (
            patch.object(references, "BOOKS", self.books),
            patch.object(review, "check_project", local),
        ):
            with self.assertRaisesRegex(ValueError, "PENDING"):
                studio.validate(self.d)
            write(self.folder / "review.json", self.p)
            studio.validate(self.d)
            combined, _ = assemble.assemble([self.d] * 2, "testpair", "مثال")
            studio.validate(combined)
            self.assertEqual(combined["scenes"][3]["parts"][0]["refs"], ["F02_C2"])
            self.assertEqual(self.d["scenes"][1]["parts"][0]["refs"], ["C2"])
            with patch.dict(combined["scenes"][3]["parts"][0], {"refs": ["F01_C2"]}):
                with self.assertRaisesRegex(ValueError, "Cross-chapter"):
                    studio.validate(combined)
            combined["scenes"][2]["bubble"] = "فكرة جديدة"
            with self.assertRaisesRegex(ValueError, "STALE"):
                studio.validate(combined)
            self.d["scenes"][0]["art"] = "تغيّر"
            with self.assertRaisesRegex(ValueError, "STALE"):
                studio.validate(self.d)

    def test_field_list_cannot_be_dropped(self):
        self.evidence()
        self.p.pop("fields")
        self.assertEqual(self.states()["C1"], "PENDING")

    def test_changed_witness_on_same_page(self):
        self.evidence()
        self.d["sources"]["C2"]["evidence"][0]["note"] = "دلالة مغايرة"
        self.assertEqual(self.states(), {"C1": "PASS", "C2": "STALE"})

    def test_new_book_proposed_for_review(self):
        books = review.proposed_books({}, self.books)
        review.validate_story(self.d, books)
        with self.assertRaises(ValueError):
            review.validate_story(self.d, {})
        self.evidence()
        self.assertEqual(
            review.evaluate(self.d, books, self.p, self.folder)["C1"], "PASS"
        )

    def test_reject_general_bypass(self):
        self.d["category"] = "general"
        for src in self.d["sources"].values():
            src["url"] = self.url
        with self.assertRaises(ValueError):
            references.check_sources(self.d, books=self.books)

    def test_proposals_do_not_mutate_registry(self):
        bad = {"9908": {"pages": {"2.44": self.url + "0"}}}
        with self.assertRaises(ValueError):
            review.proposed_books(self.books, bad)
        self.assertEqual(self.book["pages"]["2.44"], self.url)

    def test_hadith_and_scope(self):
        e = self.d["sources"]["C1"]["evidence"][0]
        e.update(type="hadith", locator="باب افتراضي")
        with self.assertRaisesRegex(ValueError, "hadith"):
            review.validate_story(self.d, self.books)
        e["assessment"] = "لم أجد حكمًا في الموضع"
        review.validate_story(self.d, self.books)
        self.evidence()
        self.assertEqual(self.states()["C1"], "STALE")

    def test_matrix_renders_blocked(self):
        data = review.matrix(self.d, self.books, {}, self.folder)
        self.assertFalse(data["approved"])
        self.assertEqual(data["states"], {"C1": "PENDING", "C2": "PENDING"})
        self.assertEqual(data["rows"][0]["scene_ids"], ["S1"])

    def test_guide_generated_policy(self):
        guide = (ROOT / "Guide.html").read_text()
        start = (ROOT / "START.txt").read_text().strip()
        script = guide.split("const el=id=>")[-1]
        full = json.JSONDecoder().raw_decode(script.split(",full=", 1)[1])[0]
        self.assertTrue(start.endswith(full))
        self.assertIn("ziydia_live search", full)
        self.assertIn("full.replace", script)
        self.assertEqual(
            html.unescape(
                re.search('<textarea id="result".*?>(.*?)</textarea>', guide, re.S)[1]
            ),
            start,
        )
        for p in (ROOT / ".codex/agents").glob("*.toml"):
            x = tomllib.loads(p.read_text())["developer_instructions"]
            self.assertIn("R01", x)
            self.assertIn(x, html.unescape(guide))


if __name__ == "__main__":
    unittest.main(verbosity=2)
