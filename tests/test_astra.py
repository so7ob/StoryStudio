"""No network, account credentials or inference. Protocol fixtures exercise the real A01 code."""
import json
from uuid import uuid4
import tempfile
import time
import unittest
from copy import deepcopy
from pathlib import Path
from unittest.mock import patch

from producer.astra import Astra, Blocked, MODEL, EFFORT, NAME
from producer.astra_verify import verify, trilogy
from producer.astra_contract import SHOT
from producer.planning import allocate
from producer.manager import Manager, plan_digest, Conflict
from producer.__main__ import OPTIONS

SHORT = OPTIONS["rehearsals"][0][1]
LONG = OPTIONS["trials"][-1][1]


class Transcript(Astra):
    """Delivers only synthetic RPC messages. Does not execute Codex."""

    def __enter__(self):
        self.thread = str(uuid4())
        self.session = dict(thread_id=self.thread, model=MODEL, reasoning_effort=EFFORT,
                            provider="openai", auth="chatgpt", cli="fixture")
        return self

    def __exit__(self, *args):
        pass

    def respond(self, props, data):
        if "ideas" in props:
            self.src=data
            n,k,f=data["counts"]
            self.count=f
            return dict({name:"نص اختبار" for name in props},dimensions=[f"محور {j}" for j in range(18)],
                ideas=[dict(code=j+1,name=f"اسم {j}",idea=f"فكرة {j}") for j in range(n)],
                developed=[dict(code=j+1,opening=f"مطلع {j}",middle="وسط",ending="نهاية") for j in range(k)])
        if "finalists" in props and "beats" not in props:
            items=sorted(data["candidates"],key=lambda x:x["idea"])[:data["count"]]
            return dict(reason="تجربة",risk="اختبار",selected=items[0]["code"],
                        finalists=[dict(code=x["code"],ratings=[4]*15,risk="تشابه",advantage="وضوح") for x in items])
        if "finalists" in props:
            parts=self.src["parts"]
            length=1000*self.src["estimate"].get("seconds_range", [0, sum(len(x.split()) for x in parts)])[1]
            self.durations=allocate(length,[len(x.split()) for x in parts])
            return dict(reason="تجربة",closing="صامت",originality="مقارنة",
                finalists=[dict(code=j+1,ratings=[4]*15,risk="تشابه",advantage="وضوح") for j in range(self.count)],
                selected=1,secret="-",reveal=0,beats=[
                    dict(stage=1+j*7//len(parts),refs=[j+1],purpose="إيضاح") for j in range(len(parts))])
        if "boards" in props:
            def frame(n):
                text=self.src["parts"][n-1]
                item={k:"اختبار" for k in SHOT["properties"]}
                item.update(shot="insert",camera="still",host="يمين" if self.src["brief"]["hosting"]=="reference" else "غائب",
                    intensity=2,cadence="هابط",visual=f"يرى المشاهد اللوحة {n}",effect="دون مؤثر",
                    placement="اختبار الموضع",silent_read="اختبار صامت",
                    moments=[dict(words=text,ms=self.durations[n-1],visual="تفصيل",size="insert",
                       transition="cut",caption="replace",bold="",break_before="",motion_at=0,fx_at=-1)],sync=text.split()[0])
                if item["host"]=="غائب": item["gesture"]=""
                return item
            return dict(boards=[frame(j) for j in data["indexes"]])
        if "reviews" in props:
            change=data["iteration"]==0 and 1 in data["indexes"]
            return dict(explanation="فحص",strategy="patch" if change else "keep",silent_test="اختبار صامت",
                rhythm_test="اختبار الإيقاع", blocking_test="اختبار التموضع",alternative="اختبار بديل",verdict="revise" if change else "pass",reviews=[
                dict(index=j,decision="improve" if change and j==1 else "keep",
                     evidence="يرى المشاهد",note="ملاحظة") for j in data["indexes"]])
        return dict(changes=[dict(index=j,reason="مراجعة",board=dict(data["boards"][j-1],
                          cue="توجيه منقح")) for j in data["required"]])

    def call(self, method, params, timeout=55):
        if method == "account/read":
            return {"account": {"type": "chatgpt"}}
        if method != "turn/start" or params["model"] != MODEL or params["effort"] != EFFORT:
            raise AssertionError("wrong request")
        self.idx += 1
        key = self.thread + "-turn-" + str(self.idx)
        props = params["outputSchema"]["properties"]
        data = json.loads("{" + params["input"][0]["text"].split("\n{",1)[1])
        answer = self.respond(props, data)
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
        self.assertEqual(len(verify(s)["calls"]), 8)
        self.assertEqual(s["info"]["director"]["boards"][0]["delivery"],"توجيه منقح")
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
        self.assertEqual(len(verify(s)["calls"]), 16)

    def test_reject_incomplete_evidence_even_when_rehashed(self):
        s = self.run_case(SHORT)
        for k, v in [("turn_id", s["info"]["inference"][0]["receipt"]["turn_id"]), ("model", "other"),
                     ("reasoning_effort", "high"), ("rerouted", True), ("status", "failed"),
                     ("thread_id", s["info"]["inference"][0]["receipt"]["thread_id"]), ("requested_effort", "medium")]:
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
        self.assertEqual([x["accepted"] for x in s["info"]["inference"]], [True, True, True, True, False])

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

    def test_critique_and_ledger_are_required(self):
        case=self.run_case(SHORT)
        for field in ("reply","input_sha256","phase","accepted"):
            bad=deepcopy(case)
            bad["info"]["inference"][-1][field]=False
            bad["digest"]=plan_digest(bad)
            with self.assertRaises(Blocked):
                verify(bad)
        bad=deepcopy(case)
        bad["info"]["director"]["boards"][0]["action"]="القفل"
        bad["digest"]=plan_digest(bad)
        with self.assertRaises(Blocked):
            verify(bad)

    def test_rebuild_can_add_or_remove_and_rechecks_coverage(self):
        class Rebuild(Transcript):
            extra = True
            def respond(self, props, data):
                adding = type(self).extra
                if "beats" in props:
                    self.pause = ("rebuild" in data) == adding
                    result = super().respond(props, data)
                    if self.pause:
                        result["beats"].append(dict(stage=7, refs=[], purpose="وقفة"))
                    return result
                if "boards" in props and self.pause:
                    base = super().respond(props, dict(data, indexes=data["indexes"][:-1]))
                    last = deepcopy(base["boards"][-1])
                    last.update(visual="يرى المشاهد الأثر", cadence="صامت", sync="-")
                    last["moments"][0].update(words="", ms=550, caption="clear")
                    base["boards"].append(last)
                    return base
                result = super().respond(props, data)
                if "reviews" in props and data["iteration"] == 0:
                    result["strategy"] = "rebuild"
                return result
        for extra in (False, True):
            Rebuild.extra = extra
            s = self.run_case(SHORT, Rebuild)
            proof = verify(s)
            self.assertEqual(proof["strategies"], ["rebuild", "keep"])
            first, second = s["info"]["creative"]["result"]["snapshots"]
            self.assertEqual(len(second["shots"])-len(first["shots"]), 1 if extra else -1)
            self.assertEqual(proof["board_count"], len(second["shots"]))
            self.assertEqual(proof["thread_count"], 5)
            self.assertFalse(s["approved"])
            self.m.command(dict(action="archive", **{k:s[k] for k in ("id","sequence","digest")}))

    def test_rejected_frame_is_repaired_with_auditable_receipt(self):
        class Repair(Transcript):
            def respond(self, props, data):
                if "boards" in props:
                    answer = super().respond(props, data.get("original", data))
                    if "fix" not in data:
                        answer["boards"][0]["moments"][0]["transition"] = "continue"
                    return answer
                return super().respond(props, data)
        s = self.run_case(SHORT, Repair)
        proof = verify(s)
        self.assertEqual([r["phase"] for r in proof["calls"] if not r["accepted"]], ["direct"])
        self.assertEqual(len(proof["calls"]), 9)

    def test_cap_prevents_partial_review(self):
        s=self.run_case(dict(SHORT,max_local_calls=5))
        self.assertEqual(s["status"],"HELD")
        self.assertFalse(s["info"]["inference"])

    def test_final_rejection_stops(self):
        class Refuses(Transcript):
            def respond(self,props,data):
                if "reviews" in props:
                    data["iteration"]=0
                return super().respond(props,data)
        s=self.run_case(dict(SHORT,retries=1),Refuses)
        self.assertEqual(s["status"],"HELD")
        self.assertNotIn("director",s["info"])
        self.assertEqual(s["info"]["inference"][-1]["reply"]["verdict"],"revise")

    def test_trilogy_runs_sequentially_and_rejects_shared_thread(self):
        class Independent(Transcript):
            calls = 0

            def __enter__(self):
                super().__enter__()
                type(self).calls += 1
                self.thread = self.session["thread_id"] = f"fixture-{self.calls}"
                return self

        with patch("producer.astra.Astra", Independent):
            record = trilogy(Path(self.home.name))
        self.assertEqual(record["result"], "PASS_TRILOGY")
        self.assertEqual(list(record["stories"]), ["sound", "promise", "clue"])
        self.assertEqual(Independent.calls, 15)
        self.assertTrue(all(Path(x["path"]).is_file() for x in record["stories"].values()))
        self.assertEqual(json.loads((Path(record["directory"]) / "report.json").read_text()), record)
        class Recycled(Independent):
            calls = 0
            def __enter__(self):
                super().__enter__()
                self.thread = self.session["thread_id"] = f"reused-{self.calls % 5}"
                return self
        with patch("producer.astra.Astra", Recycled), self.assertRaisesRegex(Blocked, "استقلال الجلسات"):
            trilogy(Path(self.home.name))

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
