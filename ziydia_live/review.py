"""Bind a human/agent decision to the exact story, locations and two live readings."""

import argparse
import json
from copy import deepcopy
from datetime import datetime
from pathlib import Path

from .core import (
    AUTHOR,
    BOOK,
    ROOT,
    WORK,
    case_dir,
    fingerprint,
    link,
    records,
    stamp,
    write,
)

FIELDS = (
    "id",
    "refs",
    "kind",
    "narration",
    "bubble",
    "art",
    "bg",
    "side",
    "pose",
    "cue",
    "chapter",
    "parts",
)
IDENTITY = ("title", "style", "host", "voice", "category")
META = ("title", "author", "edition", "book_url", "author_url", "school")
DEFINITION = "R01/1.1"
REVIEWED_FIELDS = (
    list(IDENTITY) + list(FIELDS) + ["sources.*", "evidence.*", "book metadata"]
)


def load(path):
    return json.loads(path.read_text(encoding="utf-8-sig"))


def metadata(e, books):
    book = books.get(e.get("book_id"), {})
    return {
        **{k: book.get(k) for k in META},
        "registered_location": book.get("pages", {}).get(
            f"{e.get('volume')}.{e.get('page')}"
        ),
    }


def subjects(d, books):
    result = {}
    for cid, claim in d["sources"].items():
        scenes = [
            {k: s[k] for k in FIELDS if k in s} for s in d["scenes"] if cid in s["refs"]
        ]
        proof = {
            "schema": DEFINITION,
            "identity": {k: d.get(k) for k in IDENTITY},
            "id": cid,
            "claim": claim,
            "books": [metadata(e, books) for e in claim.get("evidence", [])],
            "scenes": scenes,
        }
        result[cid] = proof
    return result


def packet(d, books):
    claims = {}
    for cid, subject in subjects(d, books).items():
        claims[cid] = dict(
            digest=fingerprint(subject),
            decision="PENDING",
            reason="",
            date=None,
            scenes=[s["id"] for s in subject["scenes"]],
            evidence=[
                dict(
                    url=e["url"],
                    speaker=e.get("speaker", ""),
                    reason="",
                    decision="PENDING",
                    date=None,
                    source_read=None,
                    review_read=None,
                )
                for e in subject["claim"]["evidence"]
            ],
        )
    return dict(
        schema=DEFINITION,
        story=d["id"],
        approved=False,
        reviewer="evidence_reviewer",
        fields=REVIEWED_FIELDS.copy(),
        claims=claims,
    )


def dated(value):
    try:
        t = datetime.fromisoformat(value)
        return t if t.tzinfo else None
    except (TypeError, ValueError):
        return None


def valid_read(action, search, role, e, meta, case):
    if (
        not action
        or not search
        or not dated(action.get("ended"))
        or not dated(search.get("ended"))
    ):
        return False
    if not (
        search.get("case") == case == action.get("case")
        and search.get("action") == "search"
        and search.get("role") == "source_reader"
        and search.get("phrase")
        and search.get("topic")
        and search.get("status") == "RESULTS"
        and search.get("scope") == "نصوص الكتب"
        and search.get("site_open")
        and search.get("submitted")
        and search.get("results_visible")
        and action.get("action") == "read"
        and action.get("role") == role
        and action.get("status") == "OPENED"
        and action.get("read_status") == "OPENED"
        and action.get("displayed") is True
        and action.get("search_id") == search.get("id")
        and action.get("selected") == search.get("selected")
        and dated(search["ended"]) <= dated(action["ended"])
    ):
        return False
    loc = action.get("location", {})
    if (
        not loc
        or not loc.get("url")
        or loc.get("url") not in (search.get("selected") or [])
        or link(loc.get("url")) != loc.get("url")
    ):
        return False
    if e.get("url") != loc.get("url"):
        if not action.get("near") or loc.get("book_id") != e.get("book_id"):
            return False
        loc = action.get("neighbor") or {}
    return (
        all(e[k] == loc.get(k) for k in ("url", "volume", "page", "book_id"))
        and action.get("book_url") == meta["book_url"]
        and action.get("author_url") == meta["author_url"]
    )


def supported(e, meta, decision, reads, searches, case, at):
    if not (
        decision.get("decision") == "PASS"
        and decision.get("url") == e["url"]
        and (decision.get("speaker") or "").strip()
        and (decision.get("reason") or "").strip()
        and dated(decision.get("date"))
        and at
        and dated(decision["date"]) <= at
    ):
        return False
    if not (
        meta["school"] == "zaydi"
        and all(meta[k] for k in META)
        and meta["registered_location"] == e["url"]
        and link(e["url"]) == e["url"]
        and link(meta["book_url"], BOOK) == meta["book_url"]
        and link(meta["author_url"], AUTHOR) == meta["author_url"]
        and meta["book_url"].endswith("/" + e["book_id"])
    ):
        return False
    a, b = (reads.get(decision.get(k)) for k in ("source_read", "review_read"))
    if (
        not a
        or not b
        or a.get("id") == b.get("id")
        or a.get("search_id") != b.get("search_id")
    ):
        return False
    search = searches.get(a.get("search_id"))
    return (
        valid_read(a, search, "source_reader", e, meta, case)
        and valid_read(b, search, "evidence_reviewer", e, meta, case)
        and dated(a["ended"]) <= dated(b["ended"]) <= dated(decision["date"])
    )


def evaluate(d, books, decisions, folder):
    """A fingerprint can invalidate approval, never grant it."""
    reads = {e["id"]: e for e in records(folder / "read.jsonl")}
    searches = {e["id"]: e for e in records(folder / "search.jsonl")}
    result = {}
    header_ok = (
        decisions.get("reviewer") == "evidence_reviewer"
        and decisions.get("schema") == DEFINITION
        and decisions.get("fields") == REVIEWED_FIELDS
        and decisions.get("story") == d["id"]
        and decisions.get("approved") is False
    )
    for cid, sub in subjects(d, books).items():
        review = decisions.get("claims", {}).get(cid, {})
        ev = sub["claim"].get("evidence", [])
        checks = review.get("evidence", [])
        if not header_ok or not review:
            status = "PENDING"
        elif review.get("digest") != fingerprint(sub) or review.get("scenes") != [
            s["id"] for s in sub["scenes"]
        ]:
            status = "STALE"
        elif review.get("decision") in ("BLOCKED", "RETURN", "EXCLUDED"):
            status = review["decision"]
        elif review.get("decision") != "PASS":
            status = "PENDING"
        elif (
            not ev
            or not sub["scenes"]
            or len(checks) != len(ev)
            or not (review.get("reason") or "").strip()
            or not all(
                supported(
                    e, m, r, reads, searches, folder.name, dated(review.get("date"))
                )
                for e, m, r in zip(ev, sub["books"], checks)
            )
        ):
            status = "UNVERIFIED"
        else:
            status = "PASS"
        result[cid] = status
    return result


def validate_story(d, books):
    import references

    if d.get("category") != "religious" or not d.get("sources") or not d.get("scenes"):
        raise ValueError("R01 requires a religious story with scenes and evidence")
    references.check_sources(d, books=books)
    ids = [s["id"] for s in d["scenes"]]
    used = {c for s in d["scenes"] for c in s["refs"]}
    if (
        len(set(ids)) != len(ids)
        or used != set(d["sources"])
        or any(not s["refs"] for s in d["scenes"])
    ):
        raise ValueError("All claims and scenes must be linked, with unique scene IDs")
    for scene in d["scenes"]:
        for part in scene.get("parts", []):
            if not part.get("refs") or not set(part["refs"]) <= set(scene["refs"]):
                raise ValueError("Untracked reference within a scene")


def require_current(d, books, folder):
    validate_story(d, books)
    path = folder / "review.json"
    decisions = load(path) if path.is_file() else {}
    states = evaluate(d, books, decisions, folder)
    pending = [f"{cid}={v}" for cid, v in states.items() if v != "PASS"]
    if pending:
        raise ValueError("R01 review required: " + ", ".join(pending))


def matrix(d, books, decisions, folder):
    states = evaluate(d, books, decisions, folder)
    rows = []
    for cid, sub in subjects(d, books).items():
        claim = sub["claim"]
        verdict = decisions.get("claims", {}).get(cid, {})
        entries = verdict.get("evidence", [])
        for i, (ev, meta) in enumerate(zip(claim["evidence"], sub["books"])):
            entry = (
                entries[i]
                if i < len(entries) and entries[i].get("url") == ev["url"]
                else {}
            )
            rows.append(
                dict(
                    claim_id=cid,
                    scene_ids=[s["id"] for s in sub["scenes"]],
                    ref=claim["ref"],
                    claim=claim["claim"],
                    book=meta,
                    evidence=ev,
                    speaker=entry.get("speaker")
                    or ev.get("speaker")
                    or "غير متحقق حيًا",
                    digest=fingerprint(sub),
                    claim_state=states[cid],
                    decision=entry.get("decision", "PENDING")
                    if states[cid] not in ("STALE", "UNVERIFIED")
                    else states[cid],
                    reason=entry.get("reason") or verdict.get("reason"),
                    date=entry.get("date") or verdict.get("date"),
                    source_read=entry.get("source_read"),
                    review_read=entry.get("review_read"),
                )
            )
    scenes = [
        dict(
            id=s["id"],
            kind=s.get("kind"),
            bubble=s.get("bubble"),
            refs=s["refs"],
            states={cid: states[cid] for cid in s["refs"]},
        )
        for s in d["scenes"]
    ]
    return dict(
        schema=DEFINITION,
        case=folder.name,
        story=d["id"],
        approved=False,
        generated=stamp(),
        fields=REVIEWED_FIELDS.copy(),
        states=states,
        scenes=scenes,
        rows=rows,
        comparison_only="r01_case" not in d,
        verdicts={
            cid: {
                k: v
                for k, v in decisions.get("claims", {}).get(cid, {}).items()
                if k in ("reason", "date", "digest")
            }
            for cid in states
        },
    )


def save_matrix(out, data):
    write(out / "matrix.json", data)
    lines = [
        "# مقابلة الوقائع والإحالات · " + data["case"],
        "",
        "البيانات في صفوف المراجعة المعلّقة تصف الإحالة المطلوب التحقق منها. لا تُثبت فتح المتن. اعتماد المالك معلّق.",
        "",
    ]
    if data.get("comparison_only"):
        lines += [
            "**للمقارنة فقط** · "
            + data["story"]
            + " · لا تُحتسب مواضع نسخة المقارنة نتائج لبحث جديد.",
            "",
        ]
    if data.get("reason"):
        lines += [data["reason"], ""]

    def row(*cols):
        lines.append(
            "| "
            + " | ".join(
                str(x or "—").replace("|", "/").replace("\n", " ") for x in cols
            )
            + " |"
        )

    if data.get("scenes"):
        lines += [
            "## المشاهد",
            "",
            "| المشهد | الفقاعة | النوع | الوقائع | قرار المراجعة |",
            "|---|---|---|---|---|",
        ]
        for s in data["scenes"]:
            row(
                s["id"],
                s["bubble"],
                s["kind"],
                "، ".join(s["refs"]),
                "، ".join(dict.fromkeys(s["states"].values())),
            )
        lines += [""]
    if data["rows"]:
        lines += ["## بيانات المراجع", ""]
        known = {}
        for item in data["rows"]:
            known[item["evidence"]["book_id"]] = item["book"]
        for number, b in known.items():
            lines.append(
                f"- {number} · [{b['title']}]({b['book_url']})، {b['author']}، {b['edition']}"
            )
    for cid, status in data["states"].items():
        items = [r for r in data["rows"] if r["claim_id"] == cid]
        first = items[0]
        info = data["verdicts"][cid]
        lines += [
            "",
            f"## {cid} · {first['ref']} · {status}",
            "",
            "الادعاء المعروض للمراجعة — " + first["claim"],
            "",
            "المشاهد — " + "، ".join(first["scene_ids"]),
            "",
            "تعليل المراجع — "
            + (info.get("reason") or "معلّق")
            + " · "
            + (info.get("date") or "دون تاريخ"),
            "",
            "| الشاهد | الدلالة المطلوبة | صاحب القول | قرار الشاهد | سبب القرار |",
            "|---|---|---|---|---|",
        ]
        for r in items:
            e = r["evidence"]
            row(
                f"[{e['book_id']}، ج{e['volume']} ص{e['page']}]({e['url']}) · {e['type']}",
                e["note"],
                r["speaker"],
                r["decision"],
                r["reason"],
            )
    (out / "matrix.md").write_text("\n".join(lines) + "\n", encoding="utf-8")


def chapter_bindings(stories):
    # Keep only the fields that assembly overwrites. Recompute the rest from the
    # actual combined story when revalidating, including edited text or artwork.
    return [
        dict(
            story=d["id"],
            title=d["title"],
            case=d.get("r01_case"),
            nested=d.get("r01_chapters"),
            original_chapters={
                s["id"]: {k: s[k] for k in ("chapter", "chapter_index") if k in s}
                for s in d["scenes"]
            },
        )
        for d in stories
    ]


def check_project(d, base=WORK, books=None):
    if books is None:
        from references import BOOKS

        books = BOOKS
    if "r01_case" in d:
        if "r01_chapters" in d:
            raise ValueError("Ambiguous R01 scope")
        require_current(d, books, case_dir(d["r01_case"], base))
        return
    bindings = d.get("r01_chapters")
    if not isinstance(bindings, list) or not bindings:
        raise ValueError("Missing R01 chapters")
    received = 0
    for i, binding in enumerate(bindings, 1):
        prefix = f"F{i:02}_"
        scenes = []
        for part in d["scenes"]:
            if not part["id"].startswith(prefix):
                continue
            if (
                part["chapter"] != binding["title"]
                or part["chapter_index"] != i
                or not all(k.startswith(prefix) for k in [part["bg"], *part["refs"]])
            ):
                raise ValueError("Changed R01 chapter")
            s = {k: v for k, v in part.items() if k not in ("chapter", "chapter_index")}
            s["id"] = s["id"][len(prefix) :]
            s["bg"] = s["bg"][len(prefix) :]
            s["refs"] = [k[len(prefix) :] for k in part["refs"]]
            if "parts" in s:
                s["parts"] = deepcopy(s["parts"])
                for unit in s["parts"]:
                    if "refs" not in unit:
                        continue
                    if not all(k.startswith(prefix) for k in unit["refs"]):
                        raise ValueError("Cross-chapter reference")
                    unit["refs"] = [k[len(prefix) :] for k in unit["refs"]]
            s.update(binding["original_chapters"][s["id"]])
            scenes.append(s)
        received += len(scenes)
        if not scenes:
            raise ValueError("Missing R01 chapter")
        sub = {
            **d,
            "id": binding["story"],
            "title": binding["title"],
            "scenes": scenes,
            "sources": {
                k[len(prefix) :]: v
                for k, v in d["sources"].items()
                if k.startswith(prefix)
            },
        }
        sub.pop("r01_chapters")
        if binding["case"] is not None:
            require_current(sub, books, case_dir(binding["case"], base))
        elif binding["nested"]:
            sub["r01_chapters"] = binding["nested"]
            check_project(sub, base, books)
    if received != len(d["scenes"]):
        raise ValueError("Untracked R01 scene")


def proposed_books(registered, proposals):
    """Review a proposal without changing the canonical registry or reassigning a page."""
    books = deepcopy(registered)
    for number, proposal in proposals.items():
        if number not in books:
            books[number] = deepcopy(proposal)
            continue
        existing = books[number]
        if any(k in proposal and existing.get(k) != proposal[k] for k in META):
            raise ValueError("Do not change an existing book identity")
        for key, url in proposal["pages"].items():
            if existing["pages"].setdefault(key, url) != url:
                raise ValueError("Conflicting registered page")
    return books


def main():
    import references

    p = argparse.ArgumentParser(description="ربط قرار المراجعة بالمشاهد والإحالات")
    p.add_argument("action", choices=["prepare", "check", "export"])
    p.add_argument("story", type=Path)
    p.add_argument("--case", required=True)
    p.add_argument("--proposal", type=Path, help="بيانات إحالة مقترحة قبل الدمج اليدوي")
    args = p.parse_args()
    try:
        folder = case_dir(args.case)
        out = ROOT / "out" / "r01" / args.case
        d = load(args.story)
        if d.get("r01_case", args.case) != args.case:
            raise ValueError("Wrong case")
        if args.action == "export" and (
            args.proposal or d.get("r01_case") != args.case
        ):
            raise ValueError(
                "Export needs the reviewed registry and a matching r01_case"
            )
        books = (
            proposed_books(references.BOOKS, load(args.proposal))
            if args.proposal
            else references.BOOKS
        )
        validate_story(d, books)
        if args.action == "prepare":
            template = packet(d, books)
            dest = folder / ("packet-" + fingerprint(template)[:16] + ".json")
            if not dest.exists():
                write(dest, template)
            print(dest)
            return
        path = folder / "review.json"
        data = matrix(d, books, load(path) if path.is_file() else {}, folder)
        save_matrix(out, data)
        passed = all(v == "PASS" for v in data["states"].values())
        summary = dict(
            approved=False,
            editorial="PASS" if passed else "HELD",
            time=stamp(),
            story_digest=fingerprint(d),
            comparison_only=data["comparison_only"],
            states=data["states"],
            exported=False,
        )
        write(out / "report.json", summary)
        print(json.dumps(data["states"], ensure_ascii=False))
        require_current(d, books, folder)
        if args.action == "export":
            references.source_files(d, out)
            write(out / "report.json", {**summary, "exported": True})
    except (KeyError, OSError, ValueError, TypeError) as exc:
        p.exit(2, str(exc) + "\n")


if __name__ == "__main__":
    main()
