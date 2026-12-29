"""The three door stories. Only the gallery reads stored responses."""
import json
from pathlib import Path

from .astra_review import line, patched
from .boards import SHOTS

ROOT = Path(__file__).parent
NAMES = {"sound": "الرنين", "promise": "الرغيف", "clue": "المفتاح"}


def briefs():
    stories = dict(json.loads((ROOT / "rehearsals.json").read_text(encoding="utf8")))
    for key in NAMES:
        yield key, dict(stories[key], mode="joint", exploration_mode="professional")


def gallery():
    """Produce read-only web examples, with no production calls or synthetic receipts."""
    examples = []
    for key, title in NAMES.items():
        path = ROOT / "samples" / "v6" / (key + ".json")
        read, choice, draft, first, fix, final = json.loads(path.read_text(encoding="utf8"))
        edits = {x["index"]: x["reason"] for x in fix["changes"]}
        shots = patched(fix, draft["boards"], sorted(edits))
        boards, now = [], 0
        for j, shot in enumerate(shots, 1):
            moments = []
            for m in shot["moments"]:
                end = now + m["ms"]
                moments.append({"from": now, "to": end, "text": m["words"], "visual": m["visual"]})
                now = end
            boards.append(dict(
                id=f"B{j:03}", size=SHOTS[shot["shot"]][0], action=shot["visual"],
                text=line(shot), delivery=shot["cue"], effect=shot["effect"], sync=shot["sync"],
                moments=moments, change=edits.get(j), criticism=first["reviews"][j-1]["note"],
                checked=final["reviews"][j-1]["note"],
            ))
        examples.append(dict(
            name="A01 V6 · باب الدكان · " + title, boards=boards,
            audit=dict(choice=choice["reason"], changes=final["explanation"]),
            **{k: read[k] for k in ("title", "understanding", "motif", "caution")},
        ))
    return examples


def gallery7():
    """The delegated drafts are examples, never live production inputs."""
    from .v7_timing import metrics
    examples = []
    for key, title in NAMES.items():
        path = ROOT / "samples" / "v7" / (key + ".json")
        read, _, _, choice, draft, first, fix, final = json.loads(path.read_text(encoding="utf8"))
        edits = {x["index"]: x["reason"] for x in fix["changes"]}
        shots = patched(fix, draft["boards"], sorted(edits))
        boards, now = [], 0
        for j, shot in enumerate(shots, 1):
            moments = []
            for m in shot["moments"]:
                end = now + m["ms"]
                moments.append({**m, "from": now, "to": end, "text": m["words"]})
                now = end
            boards.append(dict(
                id=f"B{j:03}", size=SHOTS[shot["shot"]][0], action=shot["visual"],
                text=line(shot), delivery=shot["cue"], effect=shot["effect"], sync=shot["sync"],
                moments=moments, change=edits.get(j), criticism=first["reviews"][j-1]["note"],
                checked=final["reviews"][j-1]["note"], before=draft["boards"][j-1]["visual"],
                placement=shot["placement"], silent_read=shot["silent_read"],
            ))
        examples.append(dict(
            name="A01 V7 · باب الدكان · " + title, boards=boards, study=key,
            audit=dict(choice=choice["reason"], changes=final["explanation"],
                       before=metrics(draft["boards"]), after=metrics(shots)),
            **{k: read[k] for k in ("title", "understanding", "motif", "caution")},
        ))
    return examples
