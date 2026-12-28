"""R00 silent Arabic proof. Requires an existing plan and never calls a generator."""

import argparse
import json
import sys
from pathlib import Path

root = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(root))
import studio

# Break the narration at a phrase boundary without editing any words.
BREAKS = dict(zip((f"S{i:02}" for i in range(1, 11)), [7, 6, 4, 6, 6, 9, 6, 9, 4, 7]))
EXAMPLE_BREAKS = dict(zip(BREAKS, [6, 8, 5, 7, 7, 8, 6, 7, 4, 6]))


def inputs(description, *, verify=False):
    parser = argparse.ArgumentParser(description=description)
    parser.add_argument(
        "story", nargs="?", type=Path, default=root / "examples" / "garden.json"
    )
    parser.add_argument("--out", type=Path, default=root / "out")
    if verify:
        parser.add_argument(
            "--evidence-dir",
            type=Path,
            help="Optional R00 comparison with archived production notes",
        )
    args = parser.parse_args()
    story = json.loads(args.story.read_text(encoding="utf-8-sig"))
    studio.validate(story)
    if (
        story.get("category") != "religious"
        or story["target_seconds"] != 60
        or [s["id"] for s in story["scenes"]] != list(BREAKS)
    ):
        parser.error(
            "R00 layout expects 10 religious story scenes S01 through S10 in 60 seconds"
        )
    if story["id"] == "garden60" and any(s["seconds"] != 6 for s in story["scenes"]):
        parser.error("The original garden60 layout assumes ten six-second scenes")
    folder = args.out / story["id"]
    if story != json.loads((folder / "input.json").read_text(encoding="utf-8")):
        parser.error("Run studio.py plan with this story and --out first")
    return args, story, folder


original_layer = studio.overlays


def proof_layer(row, draft, *, breaks=BREAKS):
    if not draft:
        raise ValueError("Only a silent draft is supported")
    # Encoding -1 lets libass use the first strong character of each line.
    # Keep the original bubble vector and all the project source files intact.
    header, end = studio.HEADER.split("\n[Events]", 1)
    if not header.endswith(",1"):
        raise ValueError("Review the ASS style encoding")
    header = header[:-2] + ",-1\n[Events]" + end
    vector = next(
        line
        for line in original_layer(row, False).splitlines()
        if line.startswith("Dialogue: 0,") and r"\p1" in line
    )
    lines = [header.rstrip(), vector]

    def draw(x, y, txt, size, hex_rgb, mode="", layer=1):
        color = hex_rgb[4:] + hex_rgb[2:4] + hex_rgb[:2]
        lines.append(
            rf"Dialogue: {layer},0:00:00.00,0:01:00.00,Base,,0,0,0,,{{\pos({x},{y})\fs{size}\c&H{color}&{mode}}}{txt}"
        )

    def block(x, y, words, gap, size, color):
        for i, line in enumerate(words):
            draw(x, round(y + gap * (i - (len(words) - 1) / 2)), line, size, color)

    x, xx = (522, 1404) if row["side"] == "L" else (1398, 516)
    sid = row["id"]
    bubble = studio.wrap(row["bubble"], 21)
    if len(bubble) == 2:
        words = row["bubble"].split()
        k = min(
            range(1, len(words)),
            key=lambda i: abs(len(" ".join(words[:i])) - len(" ".join(words[i:]))),
        )
        bubble = [" ".join(words[:k]), " ".join(words[k:])]
    block(x, 204, bubble, 112, 126, "172637")
    draw(x, 552, "وضعيّة الراوي", 64, "83CCC0")
    draw(x, 655, studio.POSES[row["pose"]], 94, "FFFBF0")
    draw(xx, 105, "معاينة التوقيت   /   " + sid, 73, "F0BC76")
    draw(xx, 215, "وصف اللوحة", 64, "83CCC0")
    art = studio.wrap(row["art"], 34)
    if len(art) > 5:
        raise ValueError("Review the art layout for " + sid)
    block(xx, 473, art, 86, 81, "FFF3DC")
    # Ten equal spans, with the current scene in gold, starting at the right.
    for j, key in enumerate(BREAKS):
        draw(
            1665 - j * 177,
            766,
            "m 0 0 l 163 0 163 6 0 6",
            60,
            "F0BC76" if sid == key else "30505F",
            r"\an7\p1",
            0,
        )
    words = row["narration"].split()
    k = breaks[sid]
    parts = [" ".join(words[:k]), " ".join(words[k:])]
    if not all(parts) or " ".join(parts) != row["narration"]:
        raise ValueError("Review narration break for " + sid)
    block(960, 912, parts, 107, 100, "E2F0F6")
    return "\n".join(lines) + "\n"


def main():
    args, d, folder = inputs(__doc__)
    jobs = studio.tasks(d)
    if list(jobs.values()) != json.loads(
        (folder / "jobs.json").read_text(encoding="utf-8")
    ):
        raise ValueError("Queue differs from the planned assets")
    breaks = EXAMPLE_BREAKS if d["id"] == "garden" else BREAKS
    studio.overlays = lambda row, draft: proof_layer(row, draft, breaks=breaks)
    try:
        studio.render(d, folder, jobs, folder / "assets", True)
    finally:
        studio.overlays = original_layer


if __name__ == "__main__":
    main()
