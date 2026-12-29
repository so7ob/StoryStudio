"""A01 V7. Replay the dedicated Astra draft set with no live receipt or network."""
import json
import shutil
import subprocess
import tempfile
import time
import unittest
from copy import deepcopy
from pathlib import Path

from producer.__main__ import OPTIONS, SAMPLES
from producer.astra import Blocked, NAME
from producer.astra_story import replay
from producer.astra_verify import verify
from producer.astra_render import edited, inspect_creative
from producer.manager import Manager
from producer.trilogy import briefs
from producer.v7 import ballot
from producer.v7_timing import validate_frame, metrics


class Saved:
    name = NAME
    provider = "delegated-replay"

    def __init__(self, answers):
        self.answers = answers

    def __enter__(self):
        return self

    def __exit__(self, *args):
        pass

    def ask(self, prompt, data, schema):
        if "fix" in data:
            raise AssertionError(data["fix"])
        return next(self.answers)


def recorded(key, brief, home):
    file = SAMPLES / "v7" / (key + ".json")
    answers = iter(json.loads(file.read_text(encoding="utf8")))
    def session():
        return Saved(answers)
    session.name = NAME
    m = Manager(home, session)
    s = m.command(dict(action="create", brief=brief))["current"]
    end = time.monotonic()+15
    while s["status"] == "RUNNING" and time.monotonic() < end:
        time.sleep(.025)
        s = m.snapshot()["current"]
    if s["status"] != "WAITING_USER" or next(answers,None):
        raise AssertionError(s["events"][-1])
    return m.read(s["id"])


class Direction7(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        home = cls.enterClassContext(tempfile.TemporaryDirectory())
        cls.plans = {key:recorded(key,b,Path(home)/key) for key,b in briefs()}

    def test_replay_and_identity_boundaries(self):
        for plan, gallery in zip(self.plans.values(), OPTIONS["v7_examples"], strict=True):
            info = plan["info"]
            self.assertEqual(info["planning_revision"], 7)
            self.assertEqual([x["phase"] for x in info["inference"]],
                             "discover jury counter compare direct critic refine critic".split())
            result = replay(info)
            d = info["director"]
            self.assertEqual(d["status"], "REVIEW")
            self.assertEqual([x["action"] for x in d["boards"]],[x["action"] for x in gallery["boards"]])
            self.assertEqual([x["board"] for x in info["sample"]],list(range(1,len(d["boards"])+1)))
            self.assertFalse(any(plan[x] for x in ("approved","plan_approved","handoff","exported")))
            self.assertFalse(any(x["dispatched"] for x in plan["steps"]))
            self.assertEqual(len(result["read"]["dimensions"]),18)
            self.assertTrue(result["rounds"][0]["changes"])
            self.assertFalse(result["rounds"][-1]["required"])
            self.assertEqual(result["shots"],result["snapshots"][-1]["shots"])
            self.assertNotEqual(result["shots"],result["snapshots"][0]["shots"])
            with self.assertRaises(Blocked):
                verify(plan)

    def test_jury_redaction_and_reversal(self):
        for p in self.plans.values():
            c=p["info"]["creative"]
            ctx=c["context"]
            self.assertNotIn("panels",ctx["estimate"])
            self.assertNotIn("seconds_range",ctx["estimate"])
            data, order = ballot(ctx,c["result"]["read"])
            other, reverse = ballot(ctx,c["result"]["read"],True)
            self.assertEqual(list(order.values()),list(reversed(reverse.values())))
            self.assertTrue(set(order).isdisjoint(set(order.values())))
            self.assertNotIn("method_code",data["brief"])
            self.assertNotIn("juries",other)
            self.assertEqual(len(data["candidates"]),10)
            self.assertEqual(len(data["criteria"]),15)
            self.assertEqual(len(c["result"]["juries"]),2)
            self.assertIn(c["result"]["choice"]["selected"],[v["selected"] for v in c["result"]["juries"]])

    def test_reveal_and_effect_clocks(self):
        d=self.plans["sound"]["info"]["director"]
        self.assertEqual([x["fx_ms"] for x in d["timeline"]["audio"] if x["fx_ms"] is not None],[90,11610])
        self.assertEqual(d["timeline"]["lettering"][0]["from"],460)
        moments=[m for group in d["moments"].values() for m in group]
        self.assertEqual(min(m["from"] for m in moments if "عصفور" in m["visual"]),11255)
        self.assertEqual(min(m["from"] for m in moments if "عصفور" in m["text"]),11255)

    def test_price_repetition_and_two_line_hold(self):
        d=self.plans["promise"]["info"]["director"]
        self.assertIn("سنبلة",d["boards"][1]["action"])
        self.assertIn("سنبلة",d["boards"][-1]["action"])
        self.assertIn("قطعتان",d["boards"][2]["action"])
        cues=d["timeline"]["lettering"]
        for ms in (7905,8799,8800,9129):
            cue=next(x for x in cues if x["from"]<=ms<x["to"])
            self.assertEqual(cue["text"],"عرض تاجر ضعف الثمن")
            self.assertEqual(cue["bold"],"ضعف الثمن")
            self.assertEqual(cue["break_before"],"ضعف")
        self.assertEqual(1,sum("ضعف الثمن" in x["text"] for x in d["moments"]["B003"]))

    def test_key_is_checked_later_then_sentence_holds(self):
        d=self.plans["clue"]["info"]["director"]
        self.assertIn("المرأة",d["boards"][3]["action"])
        self.assertEqual(d["boards"][4]["text"],"")
        self.assertEqual(d["moments"]["B005"][0]["from"],11235)
        self.assertEqual(d["timeline"]["lettering"][-1]["caption"],"hold")
        self.assertEqual(d["timeline"]["lettering"][-1]["text"],"فأعادته مريم إليها")
        self.assertEqual(d["timeline"]["lettering"][-1]["to"],14310)

    def test_speech_conflicts_and_invalid_offsets(self):
        first=self.plans["promise"]["info"]["creative"]["result"]["shots"][2]
        for field,value in (("transition","continue"),("caption","append"),("fx_at",0),
                            ("motion_at",-1),("motion_at",99999),("bold","عبارة لم تقل"),
                            ("break_before","غير موجود")):
            bad=deepcopy(first)
            bad["moments"][0][field]=value
            with self.assertRaises(Blocked,msg=field):
                validate_frame(bad)

    def test_merged_pauses_and_edit_review(self):
        s=deepcopy(self.plans["sound"])
        d=s["info"]["director"]
        pause=s["info"]["creative"]["result"]["shots"][2]
        self.assertEqual(metrics([pause,pause])["longest_pause"],1610)
        c=d["boards"][0]
        c["duration"]*=2
        c["clock"][1]*=2
        for row in d["boards"][1:]:
            row["clock"]=[x+c["duration"]//2 for x in row["clock"]]
        edited(s,d)
        self.assertEqual(d["timeline"]["audio"][0]["fx_ms"],180)
        self.assertEqual(inspect_creative(s,d)["status"],"NEEDS_FIX")

    def test_loopback_gallery_and_all_web_scripts(self):
        import re
        import threading
        from urllib.request import urlopen
        from producer.__main__ import server
        with tempfile.TemporaryDirectory() as tmp, server(Manager(Path(tmp))) as httpd:
            worker=threading.Thread(target=httpd.serve_forever,daemon=True)
            worker.start()
            try:
                base="http://127.0.0.1:"+str(httpd.server_port)
                with urlopen(base+"/",timeout=5) as response:
                    page=response.read().decode()
                scripts=re.findall(r'<script src="([^"]+)"',page)
                self.assertIn("/review-seven.js",scripts)
                self.assertIn("/study.js",scripts)
                for script in scripts:
                    with urlopen(base+script,timeout=5) as response:
                        self.assertIn("javascript",response.headers["Content-Type"])
                with urlopen(base+"/api/options",timeout=5) as response:
                    options=json.load(response)
                self.assertEqual([x["study"] for x in options["v7_examples"]],list(self.plans))
                self.assertFalse(any("receipt" in x for x in options["v7_examples"]))
            finally:
                httpd.shutdown()
                worker.join(2)

    def test_host_blocking_varies_with_story(self):
        paths=[]
        for s in self.plans.values():
            rows=s["info"]["creative"]["result"]["shots"]
            paths.append(tuple(j for j,x in enumerate(rows) if x["host"]!="غائب"))
        self.assertEqual(len(set(paths)),3)

    def test_metrics_and_visual_directions(self):
        for p in self.plans.values():
            r=p["info"]["creative"]["result"]
            m=r["rounds"][-1]["metrics"]
            self.assertLess(m["pause_pct"],20)
            self.assertLessEqual(m["longest_pause"],1500)
            self.assertEqual(m["drawings"],sum(z["transition"]=="cut" for c in
                p["info"]["director"]["timeline"]["cuts"] for z in c["subshots"]))
            self.assertIn("نيلي",r["read"]["identity"])
            self.assertTrue(all(x["silent_read"] and x["placement"] for x in r["shots"]))

    @unittest.skipUnless(shutil.which("node"), "Node for canvas playback")
    def test_all_preview_layers(self):
        subprocess.run(["node",str(Path(__file__).with_name("astra_preview7.cjs"))],
                       input=json.dumps(self.plans).encode(), check=True, timeout=20)
