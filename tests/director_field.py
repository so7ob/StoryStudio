"""A second, authored 100-case set. This is a regression set, not a blind vote."""

import argparse
import json
import sys
import tempfile
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from producer.manager import ReferenceManager as Manager, plan_digest
from producer.mastery import GROUPS


def cases():
    counts = Counter()
    for line in (
        (Path(__file__).with_name("fixtures") / "field.txt")
        .read_text(encoding="utf8")
        .splitlines()
    ):
        if line.startswith("["):
            group = line[1:-1]
            continue
        counts[group] += 1
        n = counts[group]
        if group in ("religious", "history", "fabrication", "ambiguous"):
            yield (
                group,
                {
                    "topic": line,
                    "categories": {
                        "history": ["history"],
                        "fabrication": ["fiction"],
                    }.get(group, []),
                },
                {"history": "documentary", "ambiguous": "clarify"}.get(group, "ziydia"),
            )
            continue
        topic, idea = (
            line.split("|", 1)
            if "|" in line
            else ("في الفناء" if group == "same_title" else "تمرين على القيد", line)
        )
        b = {"topic": topic, "idea": idea, "categories": ["fiction"]}
        if group == "children":
            b["audience"] = "child"
        if group == "comedy":
            b["categories"].append("humor")
        if group == "suspense":
            b["categories"].append("mystery")
        if group == "emotional":
            b.update(feel_from="القلق", feel_to="الراحة")
        if group == "yemen":
            b.update(language="blend", yemeni=15)
        if group == "conflict":
            b.update(
                [
                    {"feel_from": "حيرة"},
                    {
                        "feel_from": "قلق",
                        "feel_to": "راحة",
                        "goal": "من الفرح إلى الحزن",
                    },
                    {"terms_keep": "المقهى", "terms_avoid": "المقهى"},
                    {"presentation": {"voice": "صامت", "bubble": "النص المنطوق كاملًا"}},
                ][n - 1]
            )
        if group == "constraints":
            b.update(
                [
                    {"verbatim": True, "protected": "صادق لوحا"},
                    {"panel_mode": "fixed", "panels": 6},
                    {"hosting": "hidden"},
                    {"motion_level": 0},
                    {"panels": 75, "panel_mode": "fixed", "duration_mode": "reference"},
                ][n - 1]
            )
        yield (
            group,
            b,
            "conflict"
            if group == "conflict"
            else "short"
            if b.get("panels") == 75
            else "fiction",
        )
    assert counts == GROUPS, counts


def verify(s, expected):
    i = s["info"]
    d = i.get("director", {})
    assert s["status"] == (
        "WAITING_INPUT" if expected in ("clarify", "conflict") else "WAITING_USER"
    ), s["status"]
    assert i["route"] == (
        "fiction" if expected in ("conflict", "short") else expected
    ), i["route"]
    assert not any(s[k] for k in ("handoff", "approved", "exported", "plan_approved"))
    assert not any(step["dispatched"] for step in s["steps"])
    assert not i.get("inference")
    if expected in ("clarify", "conflict"):
        assert not d and i["issues"]
        return
    assert plan_digest(s) == s["digest"]
    if expected != "fiction":
        assert not d["boards"]
        assert d["status"] == (
            "WAITING_EVIDENCE" if expected != "short" else "NEEDS_MATERIAL"
        ), d["status"]
        if expected != "short":
            assert i["editorial_policy"]["submitted"] is False
        return
    assert d["status"] == "REVIEW", str(d["issues"])[:130]
    c = d["boards"]
    assert all(x["ok"] for x in d["checks"])
    assert len(c) == d["expected"] and all(len(x) == 40 for x in c)
    assert (
        len(c)
        == len(d["cast"])
        == len(d["timeline"]["audio"])
        == len(d["timeline"]["cuts"])
    )
    assert not d["timeline"]["issues"] and not d["timeline"]["music"]
    if s["brief"]["hosting"] == "hidden":
        assert not any(v["shown"] for v in d["cast"])
    if not s["brief"]["motion_level"]:
        assert all(v["motion"] == "still" for v in d["timeline"]["cuts"])
    if s["brief"]["verbatim"]:
        assert " ".join(v["text"] for v in c if v["text"]) == s["brief"]["idea"]
    if s["brief"]["panels"]:
        assert len(c) == s["brief"]["panels"]


def run(out):
    entries = []
    with tempfile.TemporaryDirectory() as td:
        m = Manager(td)
        for n, (g, b, e) in enumerate(cases(), 1):
            s = m.command({"action": "create", "brief": b})["current"]
            i = s["info"]
            d = i.get("director", {})
            error = ""
            try:
                verify(s, e)
            except AssertionError as exc:
                error = str(exc) or "invariant"
                print(n, g, b["topic"], error, d.get("status"), flush=True)
            item = {
                "id": n,
                "group": g,
                "brief": b,
                "expected": e,
                "route": i["route"],
                "state": s["status"],
                "board_state": d.get("status"),
                "issues": i["issues"],
                "method": i["reading"]["method"],
                "panels": len(d.get("boards", [])),
                "checks": d.get("checks", []),
                "receipts": i.get("receipts", []),
                "digest": s.get("digest"),
                "failure": error,
            }
            if g == "same_title":
                item["treatment"] = [
                    {k: c[k] for k in ("id", "text", "action", "gesture")}
                    for c in d["boards"]
                ]
            entries.append(item)
            m.command({"action": "archive", "id": s["id"], "sequence": s["sequence"]})
    out.write_text(json.dumps(entries, ensure_ascii=False, indent=2), encoding="utf8")
    distinct = {x["method"] for x in entries if x["group"] == "same_title"}
    print(Counter(x["board_state"] for x in entries), "same title:", sorted(distinct))
    assert (
        len(entries) == 100
        and len(distinct) >= 6
        and not any(x["failure"] for x in entries)
    )
    print("PASS behavioral checks only, no independent assessments")


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--out", type=Path, required=True)
    run(p.parse_args().out)
