"""Offline regressions for model discovery and interrupted V7 trials."""
import io
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from producer.astra import Astra, Blocked, CatalogMiss, EFFORT, MODEL
from producer.astra_verify import inspect_trial, trilogy
from producer.manager import Manager
from test_astra import Transcript


class AppProcess:
    """An isolated stdio stream, never a real account or external executable."""
    def __init__(self, responses):
        self.stdin = io.StringIO()
        self.stdout = io.StringIO("".join(json.dumps(dict(id=k, result=item))+"\n"
                                         for k,item in enumerate(responses,1)))
        self.requests = []
        self.stdin.close = self.save

    def save(self):
        self.requests = [json.loads(line) for line in self.stdin.getvalue().splitlines()]

    def wait(self, timeout):
        return 0

    def poll(self):
        return 0


ACCOUNT = {"account":{"type":"chatgpt"}}
ENTRY = dict(model=MODEL, hidden=False, supportedReasoningEfforts=[{"reasoningEffort": EFFORT}])
SESSION = dict(model=MODEL, reasoningEffort=EFFORT, modelProvider="openai",
               thread={"id":"probe", "ephemeral":True, "cliVersion":"fixture"})


class Discovery(unittest.TestCase):
    def open(self, processes):
        with patch("producer.astra.shutil.which",return_value="fixture"), \
             patch("producer.astra.subprocess.Popen", side_effect=processes), \
             patch("producer.astra.time.sleep") as sleep:
            with Astra() as engine:
                return engine.session, sleep.call_count

    def test_cold_start_then_exact_match_in_full_catalog(self):
        processes = [
            AppProcess([{},ACCOUNT,{"data":[]}]),
            AppProcess([{},ACCOUNT,{"data":[dict(ENTRY, model="other")]}]),
            AppProcess([{},ACCOUNT,{"data":[], "nextCursor":"p2"},
                        {"data":[dict(ENTRY, hidden=True)]},SESSION]),
        ]
        session, delays = self.open(processes)
        self.assertEqual(delays, 2)
        self.assertTrue(session["catalog"]["hidden"])
        self.assertEqual(session["catalog"]["pages"], 2)
        self.assertEqual(session["catalog"]["attempts"], 3)
        self.assertEqual(session["reasoning_effort"],"max")
        requests = [r for p in processes for r in p.requests]
        self.assertFalse(any(r["method"] == "turn/start" for r in requests))
        self.assertEqual(sum(r["method"]=="thread/start" for r in requests),1)
        lists = [r["params"] for r in requests if r["method"]=="model/list"]
        self.assertTrue(all(r["includeHidden"] and r["modelProvider"]=="openai" for r in lists))
        self.assertEqual(lists[-1]["cursor"],"p2")

    def test_missing_max_stops_after_three_catalog_checks(self):
        missing = dict(ENTRY, supportedReasoningEfforts=[{"reasoningEffort":"high"}])
        processes = [AppProcess([{},ACCOUNT,{"data":[missing]}]) for _ in range(3)]
        with self.assertRaisesRegex(Blocked, "دون خيار max"):
            self.open(processes)
        for p in processes:
            self.assertEqual([r["method"] for r in p.requests],
                             ["initialize","initialized","account/read","model/list"])

    def test_no_retry_on_session_downgrade_or_account_change(self):
        for account, session in [(ACCOUNT,dict(SESSION,reasoningEffort="high")),
                                 (ACCOUNT,dict(SESSION,model="other")),
                                 ({"account":{"type":"apiKey"}},SESSION)]:
            proc = AppProcess([{},account,{"data":[ENTRY]},session])
            with self.assertRaises(Blocked):
                self.open([proc])
            self.assertNotIn("turn/start",[r["method"] for r in proc.requests])

    def test_invalid_pagination_cannot_loop(self):
        a = Astra()
        with patch.object(a,"call",return_value={"data":[],"nextCursor":"again"}) as call:
            with self.assertRaisesRegex(Blocked, "مؤشّر"):
                a._catalog()
            self.assertEqual(call.call_count,2)

    def test_diagnostic_distinguishes_absence_from_empty_response(self):
        for rows,message in [([], "فارغة"),([dict(ENTRY,model="other")],"لم يظهر")]:
            with patch.object(Astra,"call",return_value={"data":rows}), self.assertRaisesRegex(CatalogMiss,message):
                Astra()._catalog()


class Recovery(unittest.TestCase):
    def setUp(self):
        self.work = Path(self.enterContext(tempfile.TemporaryDirectory()))

    def test_resume_pre_checkpoint_v7_directory_without_resending_first_story(self):
        calls = []
        class StopAtBread(Transcript):
            opens = 0
            def __enter__(self):
                type(self).opens += 1
                if self.opens == 6:
                    raise Blocked("لم يعرض حساب Codex هذا gpt-6.3-astra بجهد max. لم تُرسل القصة.")
                return super().__enter__()

            def respond(self, props, data):
                if "ideas" in props:
                    calls.append(data["brief"]["idea"])
                return super().respond(props,data)

        with patch("producer.astra.Astra",StopAtBread):
            with self.assertRaisesRegex(Blocked,"لم يعرض"):
                trilogy(self.work)
            root = next((self.work/"astra-trials").iterdir())
            progress = root/"progress.json"
            self.assertEqual(json.loads(progress.read_text())["pending"], ["promise","clue"])
            progress.unlink()  # A directory produced by 5689024 has no checkpoint.
            sound = next((root/"sound").glob("a01_*/producer/plan.json"))
            bread = next((root/"promise").glob("a01_*/producer/plan.json"))
            snapshot = sound.read_bytes()
            original = bread.read_bytes()
            state = inspect_trial(self.work,root.name)
            self.assertEqual(state["states"],dict(sound="WAITING_USER",promise="HELD",clue="MISSING"))
            self.assertEqual(state["verified"],["sound"])
            self.assertEqual(StopAtBread.opens,6)
            report = trilogy(self.work,root.name)
            self.assertEqual(report["result"],"PASS_TRILOGY")
            self.assertEqual(report["stories"]["promise"]["plan_version"],2)
            self.assertEqual(sound.read_bytes(),snapshot)
            self.assertEqual(bread.with_name("v1.json").read_bytes(),original)
            self.assertEqual(len(calls),3)
            self.assertEqual(len(set(calls)),3)
            self.assertEqual(StopAtBread.opens,16)
            self.assertEqual(inspect_trial(self.work,root.name)["pending"],[])
            self.assertEqual(trilogy(self.work,root.name),report)
            self.assertEqual(StopAtBread.opens,16)
            # A changed completed plan must stop a resume before any new call.
            plan = json.loads(snapshot)
            plan["info"]["director"]["boards"][0]["action"]="تعديل"
            sound.write_text(json.dumps(plan))
            with self.assertRaises(Blocked):
                trilogy(self.work,root.name)
            self.assertEqual(StopAtBread.opens,16)

    def test_bad_locations_and_swapped_stories_are_rejected(self):
        root = self.work/"astra-trials"/("a"*16)
        root.mkdir(parents=True)
        for key in ("../"+"a"*16,"","0"*16,root.name):
            with self.assertRaises(Blocked):
                trilogy(self.work,key)
        with patch("producer.astra.Astra",Transcript):
            from producer.trilogy import briefs
            _, raw = next(briefs())
            m = Manager(root/"promise")
            with patch.object(m, "suggest", return_value=None):
                m.command(dict(action="create",brief=raw))
        with self.assertRaisesRegex(Blocked,"الموجز"):
            trilogy(self.work,root.name)
