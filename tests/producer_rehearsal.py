"""Exercise the real A01 manager one plan at a time, with no approvals or agent dispatch."""

import argparse
import json
import sys
import tempfile
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from producer.manager import Manager, plan_digest
from producer.planning import inspect_plan

CASES = Path(__file__).resolve().parents[1] / "producer" / "rehearsals.json"


def run(out, model=None, with_order=False, door=False):
    if out:
        out.mkdir(parents=True, exist_ok=False)
    advisor = None
    if model:
        from producer.local import LocalAdvisor

        advisor = LocalAdvisor(model)
    rows = []
    tests = json.loads(CASES.read_text(encoding="utf-8"))
    if door:
        tests = [x for x in tests if x[0] in ("sound", "promise", "clue")]
    expected = {}
    if with_order:
        for label, text, position in json.loads(
            Path(__file__).with_name("a01_order.json").read_text(encoding="utf-8")
        ):
            tests.append(
                [
                    "order-" + label,
                    {"topic": "على المحك", "idea": text, "categories": ["fiction"]},
                ]
            )
            expected["order-" + label] = position
    with tempfile.TemporaryDirectory() as td:
        manager = Manager(td, advisor)
        for cid, brief in tests:
            start = time.monotonic()
            current = manager.command({"action": "create", "brief": brief})["current"]
            while current["status"] == "RUNNING":
                if time.monotonic() - start > 240:
                    raise TimeoutError(cid)
                time.sleep(0.1)
                current = manager.snapshot()["current"]
            duration = round(time.monotonic() - start, 3)
            info = current["info"]
            r = info["reading"]
            assert current["status"] == (
                "WAITING_INPUT" if cid == "ambiguous" else "WAITING_USER"
            ), cid
            assert not any(
                current[k] for k in ("handoff", "approved", "plan_approved", "exported")
            ), cid
            assert not any(step["dispatched"] for step in current["steps"])
            assert not current["cost"]["spent"] and not current["quality"]["score"]
            assert not info["research"] or not (
                info["research"]["submitted"] or info["research"]["confirmed_claims"]
            )
            if not r["insufficient"]:
                assert current["digest"] == plan_digest(current)
                assert all(c["status"] == "PASS" for c in inspect_plan(current))
                assert bool(r["advice"]) == bool(model and r["is_fiction"]), cid
                assert len(info["sample"]) == 5 or info["estimates"]["panels"] < 25
                d = info["director"]
                if r["is_fiction"]:
                    assert len(d["boards"]) == d["expected"], cid
                    if model:
                        assert d["model_pass"] and d["model_pass"]["accepted"], cid
                else:
                    assert d["status"] == "WAITING_EVIDENCE" and not d["boards"]
            if cid in expected:
                position = expected[cid]
                assert r["pressure"] == r["parts"][position - 1]["text"], cid
                if model:
                    assert int(r["advice"]["tension"]) == position, cid
            assert manager.read(current["id"]) == current
            rows.append(
                {
                    "case": cid,
                    "status": current["status"],
                    "method": r["method"],
                    "route": info["route"],
                    "reader": current["engine"],
                    "elapsed_seconds": duration,
                    "sha": current.get("digest"),
                }
            )
            print(
                cid,
                current["status"],
                r["method"],
                current["engine"],
                duration,
                flush=True,
            )
            if out:
                (out / (cid + ".json")).write_text(
                    json.dumps(current, ensure_ascii=False, indent=2), encoding="utf-8"
                )
            manager.command(
                {
                    "action": "archive",
                    "id": current["id"],
                    "sequence": current["sequence"],
                }
            )
    if out:
        (out / "manifest.json").write_text(
            json.dumps(rows, ensure_ascii=False, indent=2), encoding="utf-8"
        )
    print("PASS", len(rows), "A01 requests, no approvals, no dispatch")
    return rows


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--model", type=Path)
    ap.add_argument(
        "--out", type=Path, help="New local directory for private verification logs"
    )
    ap.add_argument(
        "--order", action="store_true", help="Include six position controls"
    )
    ap.add_argument(
        "--door", action="store_true", help="Only the three same-title door stories"
    )
    args = ap.parse_args()
    run(args.out, args.model, args.order, args.door)
