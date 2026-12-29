"""Exercise eight fresh briefs sequentially through the live manager, saving unscored plans."""

import argparse
import json
import sys
import tempfile
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from producer.manager import ReferenceManager as Manager, plan_digest


def save(path, content):
    path.write_text(
        json.dumps(content, ensure_ascii=False, indent=2) + "\n", encoding="utf8"
    )


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--live-astra", action="store_true")
    p.add_argument("--out", type=Path, required=True)
    p.add_argument("--only", type=int, nargs="+")
    args = p.parse_args()
    args.out.mkdir(exist_ok=True, parents=True)
    cases = json.loads(
        Path(__file__)
        .resolve()
        .parents[1]
        .joinpath("producer", "samples")
        .joinpath("eight.json")
        .read_text(encoding="utf8")
    )
    results = []
    with tempfile.TemporaryDirectory() as temp:
        if args.live_astra:
            from producer.manager import Manager as LiveManager
            manager = LiveManager(Path(temp))
        else:
            manager = Manager(Path(temp))
        for n, case in enumerate(cases, 1):
            if args.only and n not in args.only:
                continue
            start = time.monotonic()
            s = manager.command(
                {
                    "action": "create",
                    "brief": {
                        **case,
                        "model_policy": "compare",
                        "hosting": "reference",
                    },
                }
            )["current"]
            while s["status"] == "RUNNING" and time.monotonic() - start < 300:
                time.sleep(0.2)
                s = manager.snapshot()["current"]
            save(args.out / f"{n:02}.json", s)
            i = s["info"]
            d = i.get("director", {})
            good = (
                s["status"] == "WAITING_USER"
                and d.get("status") == "REVIEW"
                and not s.get("handoff")
                and not s["plan_approved"]
                and s["digest"] == plan_digest(s)
            )
            row = {
                "topic": case["topic"],
                "state": s["status"],
                "passed": good,
                "n": len(d.get("boards", [])),
                "seconds": round(time.monotonic() - start, 2),
                "passes": [x["accepted"] for x in i.get("inference", [])],
                "digest": s.get("digest"),
            }
            results.append(row)
            save(args.out / "summary.json", results)
            print(n, row, flush=True)
            if s["status"] == "RUNNING":
                raise TimeoutError()
            manager.command(
                dict(
                    action="archive",
                    **{k: s.get(k) for k in ("id", "sequence", "digest")},
                )
            )
    assert results and all(row["passed"] for row in results)


if __name__ == "__main__":
    main()
