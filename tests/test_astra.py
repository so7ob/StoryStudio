"""No network, account credentials or inference. Protocol fixtures exercise the real A01 code."""
import json
import tempfile
import time
import unittest
from copy import deepcopy
from pathlib import Path
from unittest.mock import patch

from producer.astra import Astra, Blocked, MODEL, EFFORT, NAME
from producer.astra_verify import verify
from producer.manager import Manager, plan_digest, Conflict
from producer.__main__ import OPTIONS

SHORT = OPTIONS["rehearsals"][0][1]
LONG = OPTIONS["trials"][-1][1]


class Transcript(Astra):
    """Delivers only synthetic RPC messages. Does not execute Codex."""

    def __enter__(self):
        self.thread = "test-thread"
        self.session = dict(thread_id=self.thread, model=MODEL, reasoning_effort=EFFORT,
                            provider="openai", auth="chatgpt", cli="fixture")
        return self

    def __exit__(self, *args):
        pass

    def call(self, method, params, timeout=55):
        if method == "account/read":
            return {"account": {"type": "chatgpt"}}
        if method != "turn/start" or params["model"] != MODEL or params["effort"] != EFFORT:
            raise AssertionError("wrong request")
        self.idx += 1
        key = "test-turn-" + str(self.idx)
        props = params["outputSchema"]["properties"]
        if "title" in props:
            answer = {k: p["enum"][0] if "enum" in p else "قيمة اختبار" for k, p in props.items()}
        else:
            answer = {
                k: dict(visual=f"تتبع حركة اليد في هذه اللوحة رقم {k}", cue="أداء هادئ",
                        shot=p["properties"]["shot"]["enum"][0])
                for k, p in props.items()
            }
        turn = {"id": key, "status": "completed", "error": None}
        self.inbox.put(dict(method="item/completed", params=dict(
            threadId=self.thread, turnId=key,
            item=dict(type="agentMessage", text=json.dumps(answer)),
        )))
        self.inbox.put(dict(method="thread/tokenUsage/updated", params=dict(
            threadId=self.thread, turnId=key, tokenUsage={"last": {"totalTokens": 12}},
        )))
        self.inbox.put(dict(method="turn/completed", params=dict(threadId=self.thread, turn=turn)))
        return {"turn": {"id": key, "status": "inProgress"}}


class Tests(unittest.TestCase):
    def setUp(self):
        self.home = tempfile.TemporaryDirectory()
        self.addCleanup(self.home.cleanup)

    def run_case(self, brief, client=Transcript):
        self.m = Manager(Path(self.home.name), client)
        s = self.m.command({"action": "create", "brief": brief})["current"]
        deadline = time.monotonic() + 10
        while s["status"] == "RUNNING":
            self.assertLess(time.monotonic(), deadline)
            time.sleep(.02)
            s = self.m.snapshot()["current"]
        self.assertFalse(any(s[k] for k in ("approved", "plan_approved", "handoff", "exported")))
        self.assertFalse(any(x["dispatched"] for x in s["steps"]))
        return s

    def test_strict_default_auth_and_no_handoff(self):
        s = self.run_case(dict(SHORT, model_policy="rules", fiction_reader="rules", mode="auto"))
        self.assertEqual(s["status"], "WAITING_USER")
        self.assertEqual(s["engine"], NAME)
        self.assertEqual(len(verify(s)["calls"]), 2)
        self.assertTrue(all(x["usage"]["totalTokens"] == 12 for x in verify(s)["calls"]))
        self.assertEqual(s["digest"], plan_digest(s))
        with self.assertRaises(Conflict):
            self.m.command(dict(action="approve", **{k: s[k] for k in ("id", "sequence", "digest")}))
        with self.assertRaises(Conflict):
            self.m.command(dict(action="create", brief=SHORT))

    def test_full_75_segments(self):
        s = self.run_case(LONG)
        self.assertEqual(len(s["info"]["inference"][0]["segments"]), 75)
        self.assertEqual(verify(s)["board_count"], 75)
        self.assertEqual(len(verify(s)["calls"]), 9)

    def test_reject_incomplete_evidence_even_when_rehashed(self):
        s = self.run_case(SHORT)
        for k, v in [("turn_id", "test-turn-1"), ("model", "other"),
                     ("reasoning_effort", "high"), ("rerouted", True), ("status", "failed"),
                     ("thread_id", "test-other"), ("requested_effort", "medium")]:
            altered = deepcopy(s)
            altered["info"]["inference"][-1]["receipt"][k] = v
            altered["digest"] = plan_digest(altered)
            with self.assertRaises(Blocked, msg=k):
                verify(altered)
        with self.assertRaises(Blocked):
            verify(dict(s, demo=True))
        with self.assertRaises(Blocked):
            verify(dict(s, digest="different"))

    def test_unavailable_binary_stops(self):
        with patch("producer.astra.shutil.which", return_value=None):
            s = self.run_case(SHORT, Astra)
        self.assertEqual(s["status"], "HELD")
        self.assertFalse(s["info"]["inference"])
        self.assertNotIn("director", s["info"])

    def test_religious_hold_without_request(self):
        s = self.run_case(dict(topic="أصحاب الفيل", categories=["quran"]))
        self.assertEqual(s["status"], "HELD")
        self.assertEqual(s["info"]["inference"], [])

    def test_stop_on_incomplete_batch(self):
        class Lost(Transcript):
            def ask(self, *args):
                if self.idx == 2:
                    raise Blocked("انقطاع متعمّد للاختبار")
                return super().ask(*args)
        s = self.run_case(LONG, Lost)
        self.assertEqual(s["status"], "HELD")
        self.assertNotIn("director", s["info"])
        self.assertEqual([x["accepted"] for x in s["info"]["inference"]], [True, True, False])

    def test_early_and_late_reroutes(self):
        for method, p in [
            ("model/rerouted", {"toModel": "other"}),
            ("thread/settings/updated", {"threadSettings": {"model": "other"}}),
            ("thread/settings/updated", {"threadSettings": {"effort": "low"}}),
            ("account/updated", {"authMode": "apikey"}),
            ("item/completed", {"threadId": "different", "item": {"type": "agentMessage"}}),
        ]:
            with self.assertRaises(Blocked):
                Transcript()._notify(method, p)
        class Reroute(Transcript):
            def _account(self):
                self._notify("model/rerouted", {"toModel": "other"})
        s = self.run_case(SHORT, Reroute)
        self.assertEqual(s["status"], "HELD")
        self.assertFalse(s["info"]["inference"][0]["accepted"])

    def test_wrong_account_or_effort(self):
        for response in [
            {"account": {"type": "apiKey"}},
            {"data": [{"model": MODEL, "supportedReasoningEfforts": [{"reasoningEffort": "high"}]}]},
            {"data": [{"model": "other", "supportedReasoningEfforts": [{"reasoningEffort": EFFORT}]}]},
        ]:
            client = Astra()
            with patch.object(client, "call", return_value=response), self.assertRaises(Blocked):
                client._account() if "account" in response else client._catalog()

    def test_examples_have_no_audit_identity(self):
        items = OPTIONS["astra_examples"]
        self.assertEqual([len(x["boards"]) for x in items], [7, 8, 7, 75])
        for x in items:
            self.assertFalse({"receipt", "inference", "thread_id", "digest"} & x.keys())
            self.assertTrue(all(b["action"] and b["delivery"] for b in x["boards"]))

if __name__ == "__main__":
    unittest.main()
