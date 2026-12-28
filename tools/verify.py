"""Inspect this silent cut from project root. Local checks only, not editorial approval."""

import hashlib
import json
import re
import subprocess
from collections import Counter
from pathlib import Path
from tempfile import TemporaryDirectory

from preview import BREAKS, EXAMPLE_BREAKS, inputs, proof_layer, studio

from references import source_files


def load(path):
    return json.loads(path.read_text(encoding="utf-8"))


def expect(ok, msg):
    if not ok:
        raise ValueError(msg)


def read_video(*args):
    return subprocess.check_output(
        ["ffmpeg", "-nostdin", "-v", "error", "-xerror", "-i", str(movie), *args, "-"]
    )


def ms(stamp):
    h, m, s, sub = map(int, re.split("[:,]", stamp))
    return ((h * 60 + m) * 60 + s) * 1000 + sub


args, story, base = inputs(__doc__, verify=True)
work = args.evidence_dir
breaks = EXAMPLE_BREAKS if story["id"] == "garden" else BREAKS
draft = base / "draft"
movie = draft / "review.mp4"
rows = load(draft / "timeline.json")
report = load(draft / "report.json")
expect(
    story["category"] == "religious" and story["target_seconds"] == 60, "wrong project"
)
expect(len(story["scenes"]) == len(rows), "scene count differs")
if work is not None:
    expect(
        hashlib.sha256(args.story.read_bytes()).hexdigest()
        in (work / "evidence.md").read_text(encoding="utf-8"),
        "story changed after review",
    )
    expect(story == load(base / "input.json"), "exported input differs")
    expect(story["sources"] == load(work / "sources.json"), "sources changed")
    art = load(work / "art.json")
    voice_plan = json.loads(
        re.search(
            r"```json\s*(.*?)\s*```",
            (work / "voice.md").read_text(encoding="utf-8"),
            re.S,
        )[1]
    )
    expect(story["voice"] == voice_plan["voice"], "changed voice guidance")
    expect(
        all(story[k] == art[k] for k in ("style", "host")), "visual identity mismatch"
    )
    script = load(work / "script.json")
    expect(story["title"] == script["title"], "title changed")
    script = script["scenes"] if isinstance(script, dict) else script
    expect(len(story["scenes"]) == len(script) == len(rows), "scene count differs")
expect(
    report["approved"] is False and report["draft"] is True and report["delta"] == 0,
    "unexpected review state or duration",
)
evidence = [w for claim in story["sources"].values() for w in claim["evidence"]]
urls = {w["url"] for w in evidence}
if work is not None:
    # Historical consistency only. These notes never establish a new live search.
    opened = {
        r["url"]
        for r in load(work / "audit" / "library.json")
        if r.get("heading") and r["http"] == 200
    }
    expect(urls <= opened, "missing historical record")
expect(
    set(story["sources"]) == {ref for r in rows for ref in r["refs"]},
    "unused or missing source",
)
with TemporaryDirectory() as tmp:
    source_files(story, Path(tmp))
    for name in ["sources.md", "credits.txt"]:
        expect(
            (base / name).read_bytes() == (Path(tmp) / name).read_bytes(),
            name + " differs",
        )
credits = (base / "credits.txt").read_text(encoding="utf-8")
expect(
    sorted(re.findall(r"https://\S+", credits)) == sorted(urls),
    "credit missing or repeated",
)
jobs = load(base / "jobs.json")
expect(
    len(jobs) == len({j["key"] for j in jobs}) == len({j["file"] for j in jobs}),
    "duplicate job",
)
expect(
    all(
        not j["depends_on"] or j["depends_on"] in {i["key"] for i in jobs[:k]}
        for k, j in enumerate(jobs)
    ),
    "missing dependency",
)
voice = {j["key"]: j["payload"]["input"] for j in jobs if j["category"] == "voice"}
expect(set(voice) == {"vo_" + r["id"] for r in rows}, "wrong set of voice jobs")


def load_srt(path):
    captions = []
    end = 0
    for i, chunk in enumerate(
        path.read_text(encoding="utf-8-sig").strip().split("\n\n"), 1
    ):
        number, span, *body = chunk.splitlines()
        a, b = map(ms, span.split(" --> "))
        expect(
            int(number) == i and a == end and b > a and body,
            "SRT gap or overlap " + number,
        )
        captions.append((a, b, " ".join(body)))
        end = b
    expect(end == 60000, "wrong subtitle endpoint")
    return captions


captions = load_srt(draft / "captions.srt")
revised = draft / "captions.review.srt"
review_caps = load_srt(revised) if revised.exists() or work is not None else []
expect(
    all(a % 40 == 0 and b % 40 == 0 for a, b, _ in review_caps),
    "review caption not aligned to frame",
)
elapsed = 0
shots = []
for i, (s, r) in enumerate(zip(story["scenes"], rows, strict=True)):
    sid = s["id"]
    if work is not None:
        src = script[i]
        visual = art["visual_cues"][i]
        for k in ("id", "narration", "bubble", "seconds", "kind"):
            expect(s[k] == src[k], sid + " changed " + k)
        expect(set(src["refs"]) <= set(r["refs"]), sid + " dropped references")
        expect(
            set(visual["refs"]) <= set(r["refs"]), sid + " dropped visual references"
        )
        expect(r["cue"] == voice_plan["cues"][sid], sid + " cue changed")
        expect(s.get("parts") == src.get("parts"), sid + " parts changed")
        expect(
            r["bg"] == visual["bg"] and r["side"] == visual["side"],
            sid + " visual order",
        )
    if s.get("parts"):
        expect(
            " ".join(p["text"] for p in s["parts"]) == s["narration"],
            sid + " parts differ",
        )
        expect(
            all(set(p["refs"]) <= set(s["refs"]) for p in s["parts"]),
            sid + " part references",
        )
    expect(voice["vo_" + sid] == s["narration"], sid + " narration job")
    expect(all(r[k] == v for k, v in s.items()), sid + " timeline changed")
    expect(
        r["start"] == elapsed and r["end"] == elapsed + s["seconds"],
        sid + " shot timing",
    )
    elapsed = r["end"]
    a, b = round(r["start"] * 1000), round(r["end"] * 1000)
    counts = []
    for track in (review_caps, captions):
        if not track:
            counts.append(0)
            continue
        caps = [c for c in track if a <= c[0] and c[1] <= b]
        expect(caps and caps[0][0] == a and caps[-1][1] == b, sid + " caption boundary")
        expect(
            " ".join(c[2] for c in caps).split() == s["narration"].split(),
            sid + " subtitle words",
        )
        counts.append(len(caps))
    ass = proof_layer(r, True, breaks=breaks)
    expect(",-1\n[Events]" in ass, sid + " ASS direction")
    visible = " ".join(
        line.split("}", 1)[1]
        for line in ass.splitlines()
        if line.startswith("Dialogue: 1,")
    )
    for k in ("narration", "bubble", "art"):
        expect(s[k] in visible, sid + " ASS text mismatch " + k)
    for k in ("narration", "bubble", "art", "cue"):
        expect(
            re.search("[ء-ي]", s[k]) and not re.search("[\ufffd\x00-\x1f]", s[k]),
            sid + " text " + k,
        )
    shots.append(
        dict(
            id=sid,
            start=r["start"],
            end=elapsed,
            words=len(s["narration"].split()),
            bubble_lines=len(studio.wrap(s["bubble"], 21)),
            captions=counts[1],
            review_captions=counts[0],
            refs=r["refs"],
        )
    )
expect(elapsed == 60, "wrong endpoint")
expect(sum(r["captions"] for r in shots) == len(captions), "unassigned cue")
expect(
    sum(r["review_captions"] for r in shots) == len(review_caps),
    "unassigned review cue",
)
probed = json.loads(
    subprocess.check_output(
        [
            "ffprobe",
            "-v",
            "error",
            "-show_entries",
            "stream=codec_name,codec_type,duration,start_time,nb_frames,width,height,avg_frame_rate,sample_rate,channels",
            "-of",
            "json",
            str(movie),
        ]
    )
)
streams = {r["codec_type"]: r for r in probed["streams"]}
v = streams["video"]
expect(
    len(probed["streams"]) == 2
    and all(
        float(s["start_time"]) == 0 and float(s["duration"]) == 60
        for s in streams.values()
    ),
    "stream length",
)
expect(
    (v["width"], v["height"], v["avg_frame_rate"], v["nb_frames"])
    == (960, 540, "25/1", "1500"),
    "video format",
)
pcm = read_video("-map", "0:a:0", "-c:a", "pcm_s16le", "-f", "s16le")
expect(len(pcm) >= 48000 * 60 * 2 and not any(pcm), "audio not silent")
pts = json.loads(
    subprocess.check_output(
        [
            "ffprobe",
            "-v",
            "error",
            "-select_streams",
            "v:0",
            "-show_entries",
            "frame=best_effort_timestamp_time",
            "-of",
            "json",
            str(movie),
        ]
    )
)["frames"]
expect(
    len(pts) == 1500
    and all(
        float(f["best_effort_timestamp_time"]) == i / 25 for i, f in enumerate(pts)
    ),
    "missing or shifted frame",
)
# Detect panel changes from decoded frames. Threshold is specific to this static draft.
raw = read_video(
    "-an", "-vf", "scale=96:54:flags=area", "-pix_fmt", "gray", "-f", "rawvideo"
)
size = 96 * 54
expect(len(raw) == 1500 * size, "bad decoded frame count")
diffs = [
    sum(abs(x - y) for x, y in zip(raw[i : i + size], raw[i - size : i])) / size
    for i in range(size, len(raw), size)
]
cuts = [i for i, diff in enumerate(diffs, 1) if diff > 0.2]
expect(
    cuts == [round(25 * r["start"]) for r in rows[1:]],
    "visible cuts mismatch " + str(cuts),
)
info = dict(
    status="PASS",
    historical_comparison=work is not None,
    live_research=False,
    approved=report["approved"],
    sha256=hashlib.sha256(movie.read_bytes()).hexdigest(),
    decoded_frames=len(pts),
    streams=streams,
    decoded_pcm16_all_zero=True,
    visual_cut_frames=cuts,
    visual_cut_seconds=[i / 25 for i in cuts],
    srt_cues=len(captions),
    review_srt_cues=len(review_caps),
    words=sum(r["words"] for r in shots),
    shots=shots,
    jobs=dict(Counter(j["category"] for j in jobs)),
    missing_assets=sum(not (base / "assets" / j["file"]).is_file() for j in jobs),
    claims=len(story["sources"]),
    evidence_entries=len(evidence),
    pages=sorted(urls),
)
print(json.dumps(info, indent=2, ensure_ascii=False))
