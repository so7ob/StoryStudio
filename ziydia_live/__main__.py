"""Usage: python -m ziydia_live search "موضوع قصير" --case episode"""

import argparse
import json
import time
from uuid import uuid4

from .core import (
    SEARCH,
    WORK,
    Access,
    Failure,
    append,
    case_dir,
    fingerprint,
    link,
    normalized,
    now,
    phrases,
    records,
    retry_time,
    stamp,
)
from .ui import Browser


def classify_error(exc):
    if isinstance(exc, Failure):
        return exc
    name = type(exc).__name__
    if "Timeout" in name:
        return Failure("TIMEOUT")
    if name in (
        "WebDriverException",
        "ConnectionError",
        "ConnectionRefusedError",
        "URLError",
    ):
        return Failure("NETWORK_ERROR")
    return Failure("DRIVER_ERROR")


def execute(row, gate, action, factory=Browser, show=False):
    try:
        with gate.lock():
            gate.wait()
            try:
                with factory(gate, row, show) as browser:
                    action(browser)
            except Exception as exc:
                fail = classify_error(exc)
                row["error_type"] = type(exc).__name__
                if fail.status == "RATE_LIMITED" or (
                    fail.status == "TRANSIENT" and fail.retry is not None
                ):
                    row["not_before"] = gate.mark(fail)
                elif fail.status in (
                    "TIMEOUT",
                    "NETWORK_ERROR",
                    "TRANSIENT",
                    "INCOMPLETE",
                ):
                    gate.mark()
                raise fail from None
    except Failure as exc:
        row["status"] = exc.status
        if exc.http is not None:
            row["http"] = exc.http
        if exc.status == "COOLDOWN":
            row["not_before"] = exc.retry
        elif exc.retry is not None:
            row["retry_after"] = exc.retry
        if row["action"] == "read":
            row["read_status"] = "RESULT_UNREADABLE"
    row["ended"] = stamp()
    return row


def run(folder, gate, row, task, args, factory):
    for attempt in range(1, 2 + int(args.retry)):
        event = dict(
            row,
            id=uuid4().hex,
            time=stamp(),
            last_step="start",
            attempt=attempt,
            site_open=False,
            submitted=False,
            applied_filters={},
            status="INCOMPLETE",
        )
        show = getattr(args, "show_text", False) or getattr(args, "show_options", False)
        execute(event, gate, task, factory, show)
        append(folder / (row["action"] + ".jsonl"), event)
        print(json.dumps(event, ensure_ascii=False), flush=True)
        if event["status"] not in (
            "TIMEOUT",
            "NETWORK_ERROR",
            "TRANSIENT",
            "INCOMPLETE",
        ) or attempt > int(args.retry):
            break
        pause = (
            max(20, (retry_time(event["retry_after"], now()) - now()).total_seconds())
            if event.get("retry_after")
            else 20
        )
        if pause > 60:
            break
        time.sleep(pause)
    return event


def search(args, base=WORK, factory=Browser):
    terms = phrases(args.topic)
    folder = case_dir(args.case or "s" + fingerprint(normalized(args.topic))[:12], base)
    existing = records(folder / "search.jsonl")
    if any(normalized(r["topic"]) != normalized(args.topic) for r in existing):
        raise ValueError("استخدم معرّفًا جديدًا للموضوع المختلف")
    if args.term:
        if any(c in args.term for c in "/:\r\n") or not normalized(args.term):
            raise ValueError("أدخل عبارة بحث دون رابط")
        terms = [normalized(args.term)]
    for phrase in terms[:3]:
        row = dict(
            action="search",
            url=SEARCH,
            topic=args.topic,
            case=folder.name,
            phrase=phrase,
            role="source_reader",
            scope="نصوص الكتب",
            filters=dict(category=args.category, book=args.book),
            results_visible=False,
            selected=[],
            rank=args.rank,
        )

        def task(browser):
            status, urls = browser.search(phrase, args.category, args.book, args.rank)
            if status in ("RESULTS", "EMPTY") and not all(
                browser.log.get(k) for k in ("site_open", "submitted")
            ):
                raise Failure("INCOMPLETE")
            if status == "RESULTS":
                if not urls or not all(link(u) == u for u in urls):
                    raise Failure("INVALID_LINK")
                browser.log.update(
                    results_visible=True,
                    last_step="results_visible",
                    link_count=len(urls),
                )
                idx = 0 if browser.log.get("expanded") else args.rank - 1
                if idx >= len(urls):
                    raise Failure("NO_SUCH_RANK")
                browser.log.update(selected=[urls[idx]])
            if status == "EMPTY":
                browser.log.update(last_step="explicit_empty")
            browser.log.update(status=status)

        result = run(folder, Access(base), row, task, args, factory)
        if result["status"] != "EMPTY":
            break
    return result


def read(args, base=WORK, factory=Browser, *, capture=None):
    folder = case_dir(args.case, base)
    attempts = records(folder / "search.jsonl")
    result = next(
        (
            e
            for e in reversed(attempts)
            if not args.search_id or e["id"] == args.search_id
        ),
        None,
    )
    if (
        not result
        or result["status"] != "RESULTS"
        or not result.get("submitted")
        or not result.get("site_open")
        or result.get("case") != args.case
        or result.get("scope") != "نصوص الكتب"
        or result.get("action") != "search"
        or not result.get("phrase")
        or result.get("role") != "source_reader"
        or not result.get("results_visible")
        or not result.get("selected")
    ):
        raise ValueError("لا توجد نتيجة بحث حي مكتملة لهذا الاختيار")
    url = result["selected"][0]
    if link(url) != url or not url:
        raise ValueError("رابط نتيجة غير صالح")
    row = dict(
        action="read",
        case=args.case,
        role=args.role,
        search_id=result["id"],
        selected=[url],
        near=args.near,
        read_status="PENDING",
    )

    def task(browser):
        material = browser.read(url, args.near)
        if capture is not None:
            capture(material)
        browser.log.update(status="OPENED", read_status="OPENED")

    return run(folder, Access(base), row, task, args, factory)


def main():
    p = argparse.ArgumentParser(description="بحث حي في المكتبة الزيدية من دون أرشفة")
    subs = p.add_subparsers(dest="cmd", required=True)
    s = subs.add_parser("search")
    s.add_argument("topic")
    s.add_argument("--case")
    s.add_argument("--term", help="صيغة بديلة من الموضوع نفسه")
    s.add_argument(
        "--category",
        default="التفسير وعلوم القرآن",
        help="التسمية الظاهرة، أو سلسلة فارغة دون تضييق",
    )
    s.add_argument("--book", help="عنوان كتاب ظهر في واجهة الموقع")
    s.add_argument("--rank", type=int, default=1)
    s.add_argument(
        "--show-options",
        action="store_true",
        help="عرض عابر للنتائج المرئية لاختيار الرتبة دون أرشفتها",
    )
    r = subs.add_parser("read")
    r.add_argument("--case", required=True)
    r.add_argument("--search-id", help="معرّف محاولة ناجحة. الافتراضي آخر محاولة")
    r.add_argument(
        "--role", choices=["source_reader", "evidence_reviewer"], required=True
    )
    r.add_argument("--near", choices=["next", "previous"])
    r.add_argument(
        "--show-text",
        action="store_true",
        help="عرض عابر للقراءة. لا تُعد توجيهه إلى ملف",
    )
    for cmd in (s, r):
        cmd.add_argument(
            "--retry", action="store_true", help="إعادة واحدة متباعدة عند عارض فقط"
        )
    args = p.parse_args()
    if getattr(args, "rank", 1) < 1:
        p.error("rank must be positive")
    try:
        result = (search if args.cmd == "search" else read)(args)
    except (OSError, ValueError) as e:
        p.error(str(e))
    raise SystemExit(
        0
        if result["status"] in ("RESULTS", "OPENED")
        else 3
        if result["status"] == "EMPTY"
        else 2
    )


if __name__ == "__main__":
    main()
