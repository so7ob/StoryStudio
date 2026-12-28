"""Synthetic, offline tests for the live path. No downloaded books or site snapshots."""

import io
import shutil
import subprocess
import sys
import tempfile
import unittest
from contextlib import redirect_stdout
from datetime import datetime, timedelta, timezone
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from ziydia_live.__main__ import read, search
from ziydia_live.core import (
    Access,
    Failure,
    classify,
    link,
    parse_page,
    phrases,
    records,
    retry_time,
)
from ziydia_live.ui import check_network

URL = "https://ziydia.com/book/9961/page/8327/7"
BODY = "الجزء ٧ · صفحة ١٨\nهذا مثال مصطنع لا يحكي واقعة ولا يستمد من كتاب."


class FakeBrowser:
    def __init__(self, gate, log, show):
        self.log = log

    def __enter__(self):
        return self

    def __exit__(self, *args):
        pass

    def search(self, *args):
        self.log.update(site_open=True, submitted=True)
        return "RESULTS", [URL]

    def read(self, url, near):
        raise Failure("EMPTY_BODY")


class Live(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.base = Path(tmp.name)
        self.args = SimpleNamespace(
            topic="عنوان مصطنع",
            case="trial",
            term=None,
            category="تجريبي",
            book=None,
            rank=1,
            retry=False,
            show_text=False,
            search_id=None,
            role="source_reader",
            near=None,
        )

    def call(self, cmd=search):
        with redirect_stdout(io.StringIO()):
            return cmd(self.args, self.base, FakeBrowser)

    def test_terms(self):
        self.assertEqual(phrases("أصحاب الجنة في سورة القلم")[0], "ليصرمنها")
        self.assertEqual(phrases("أَصْحَاب الفِيل")[0], "أصحاب الفيل")
        self.assertEqual(phrases("قصة عنوان آخر في سورة ما")[0], "عنوان آخر")

    def test_results_require_completion(self):
        self.assertEqual(classify([URL], "", False), "INCOMPLETE")
        self.assertEqual(
            classify([], "لا يوجد محتوى متاح لهذه الصفحة", True), "INCOMPLETE"
        )
        self.assertEqual(classify([], self.args.topic, True), "INCOMPLETE")
        self.assertEqual(classify([URL], "", True), "RESULTS")

    def test_explicit_empty(self):
        self.assertEqual(classify([], "لم يتم العثور على نتائج", True), "EMPTY")
        self.assertEqual(classify([], "لا توجد نتائج", False), "INCOMPLETE")

        def empty(browser, *unused):
            browser.log.update(site_open=True, submitted=True)
            return "EMPTY", []

        with patch.object(FakeBrowser, "search", empty):
            self.assertEqual(self.call()["status"], "EMPTY")
        with self.assertRaises(ValueError):
            self.call(read)

    def test_cannot_claim_results_before_submission(self):
        for answer in [("EMPTY", []), ("RESULTS", [URL])]:
            with (
                patch.object(FakeBrowser, "search", return_value=answer),
                patch("time.sleep"),
            ):
                self.assertEqual(self.call()["status"], "INCOMPLETE")

    def test_external_or_nonpage(self):
        for bad in [
            "//evil.example/book/9961/page/8327/7",
            URL.replace("https:", "http:"),
            URL.replace(".com", ".com.evil"),
            URL.replace(".com", ".com@evil.net"),
            "https://ziydia.com/search",
            "https://ziydia.com/book/9961",
            "file:///tmp/book",
        ]:
            self.assertIsNone(link(bad))
            self.assertNotEqual(classify([bad], "", True), "RESULTS")

    def test_reader_uses_heading_not_link_number(self):
        info, _ = parse_page(URL, BODY)
        self.assertEqual((info["volume"], info["page"]), (7, 18))
        with self.assertRaisesRegex(Failure, "HEADING_MISMATCH"):
            parse_page(URL.replace("/7", "/6"), BODY)

    def test_empty_page(self):
        for body in [
            "",
            "نص تجريبي بلا رأس",
            "الجزء 7 · صفحة 18",
            "الجزء 7 · صفحة 18\nجاري التحميل...\nبعض عناوين القوائم في أسفل الموقع",
            "الجزء 7 · صفحة 18\nلا يوجد محتوى متاح لهذه الصفحة حتى الآن",
        ]:
            with self.assertRaises(Failure):
                parse_page(URL, body)

    def test_no_book_files(self):
        self.assertEqual(list(self.base.iterdir()), [])
        row = self.call()
        self.assertEqual(row["selected"], [URL])
        self.assertEqual(row["status"], "RESULTS")
        self.assertNotIn("location", row)
        # Copy code alone, without references.py, the registry or examples.
        shutil.copytree(
            Path(__file__).resolve().parents[1] / "ziydia_live",
            self.base / "ziydia_live",
            ignore=shutil.ignore_patterns("__pycache__"),
        )
        subprocess.run(
            [
                sys.executable,
                "-c",
                "from ziydia_live.__main__ import search;from ziydia_live.core import phrases;"
                "assert phrases('موضوع مستقل')==['موضوع مستقل']",
            ],
            cwd=self.base,
            check=True,
        )
        self.assertFalse(list(self.base.rglob("*.html")))

    def test_unreadable_result(self):
        self.call()
        e = self.call(read)
        self.assertEqual(e["read_status"], "RESULT_UNREADABLE")
        self.assertEqual(e["status"], "EMPTY_BODY")

    def test_offline(self):
        with patch.object(FakeBrowser, "__enter__", side_effect=ConnectionError):
            e = self.call()
        self.assertEqual(e["status"], "NETWORK_ERROR")
        self.assertFalse(e["submitted"] or e["results_visible"] or e["selected"])
        with self.assertRaises(ValueError):
            self.call(read)

    def test_timeout_bounded(self):
        self.args.retry = True
        with (
            patch.object(FakeBrowser, "search", side_effect=TimeoutError) as request,
            patch("time.sleep") as wait,
        ):
            result = self.call()
        self.assertEqual(request.call_count, 2)
        self.assertEqual(result["status"], "TIMEOUT")
        self.assertTrue(any(c.args[0] >= 20 for c in wait.call_args_list))
        self.assertEqual(len(records(self.base / "trial" / "search.jsonl")), 2)

    def test_retry_after_formats(self):
        at = datetime(2030, 1, 1, tzinfo=timezone.utc)
        self.assertEqual(retry_time("81", at) - at, timedelta(seconds=81))
        self.assertEqual(
            retry_time("Tue, 01 Jan 2030 00:02:00 GMT", at) - at, timedelta(minutes=2)
        )
        self.assertGreaterEqual(retry_time(None, at) - at, timedelta(minutes=1))

    def test_429_stops_other_case(self):
        self.args.retry = True
        with patch.object(
            FakeBrowser, "search", side_effect=Failure("RATE_LIMITED", 429, "73")
        ) as request:
            first = self.call()
            self.args.case = "two"
            second = self.call()
        self.assertEqual(first["status"], "RATE_LIMITED")
        self.assertEqual(first["retry_after"], "73")
        self.assertEqual(second["status"], "COOLDOWN")
        self.assertFalse(second["site_open"])
        self.assertEqual(request.call_count, 1)

    def test_bidi_rate_limit(self):
        with self.assertRaisesRegex(Failure, "RATE_LIMITED") as err:
            check_network(
                SimpleNamespace(
                    failed=False,
                    items=[
                        ("GET", "/search", 503, None),
                        ("POST", "/dynamic", 429, "100"),
                    ],
                )
            )
        self.assertEqual(err.exception.retry, "100")

    def test_transient_server_wait_is_shared(self):
        self.args.retry = True
        with patch.object(
            FakeBrowser, "search", side_effect=Failure("TRANSIENT", 503, "123")
        ) as request:
            first = self.call()
            self.args.case = "two"
            second = self.call()
        self.assertEqual(first["status"], "TRANSIENT")
        self.assertEqual(second["status"], "COOLDOWN")
        self.assertEqual(request.call_count, 1)

    def test_no_open_link_as_input(self):
        with self.assertRaises(ValueError):
            self.call(read)
        self.args.topic = URL
        with self.assertRaises(ValueError):
            self.call()

    def test_guard_across_agents(self):
        with Access(self.base).lock(), self.assertRaisesRegex(Failure, "BUSY"):
            with Access(self.base).lock():
                self.fail()


if __name__ == "__main__":
    unittest.main(verbosity=2)
