"""Live research invariants. No dependency on a book catalogue or downloaded pages."""

import hashlib
import json
import os
import re
import time
import unicodedata
from contextlib import contextmanager
from datetime import datetime, timedelta, timezone
from email.utils import parsedate_to_datetime
from pathlib import Path
from urllib.parse import urljoin, urlsplit

ROOT = Path(__file__).resolve().parents[1]
WORK = ROOT / "work" / "r01"
SITE = "https://ziydia.com"
SEARCH = SITE + "/search"
RATE_WAIT = 300
SPACING = 6
PAGE = re.compile(
    r"https://ziydia\.com/book/([1-9][0-9]*)/(page|p)/([1-9][0-9]*)/([1-9][0-9]*)"
)
BOOK = re.compile(r"https://ziydia\.com/book/([1-9][0-9]*)")
AUTHOR = re.compile(r"https://ziydia\.com/authors/([1-9][0-9]*)")
HEADER = re.compile(r"الجزء\s*([٠-٩0-9]+)\s*(?:[·•،|\-]\s*)?(?:ال)?صفحة\s*([٠-٩0-9]+)")
EMPTY = re.compile(
    r"لا توجد نتائج(?: بحث)?(?: مطابقة)?|لم (?:نعثر|يتم العثور) على (?:أي )?نتائج|لا توجد أي نتائج|لا يوجد نتائج"
)


def now():
    return datetime.now().astimezone()


def stamp():
    return now().isoformat(timespec="seconds")


def normalized(text):
    return " ".join(
        "".join(
            c
            for c in unicodedata.normalize("NFC", text)
            if unicodedata.category(c) not in ("Mn", "Cf") and c != "ـ"
        ).split()
    )


def phrases(topic):
    clean = normalized(topic)
    if (
        not re.search(r"[ء-ي]", clean)
        or len(topic) > 300
        or any(c in topic for c in "\r\n:/")
    ):
        raise ValueError("أدخل موضوعًا عربيًا أو لفظًا دون رابط")
    clean = re.split(r"[،,؛]", clean)[0].strip()
    base = re.sub(r"^(?:قصة|حكاية)\s+", "", clean)
    name = re.split(r"\s+(?:في|من)\s+سورة\s+", base)[0]
    # User-supplied lexical hint. This is a search term, never a source or claim.
    terms = ["ليصرمنها"] if "أصحاب الجنة" in base and "القلم" in base else []
    terms += [name, re.sub(r"^(?:أصحاب|اصحاب|سورة)\s+", "", name)]
    if "سورة " in base:
        terms.append("سورة " + base.split("سورة ", 1)[1].strip())
    terms.extend([" ".join(name.split()[-3:]), name.replace("أ", "ا")])
    result = list(dict.fromkeys(x for x in terms if re.search("[ء-ي]", x)))
    if not result:
        raise ValueError("عبارة فارغة")
    return result


def case_dir(name, base=WORK):
    if not re.fullmatch("[a-zA-Z][a-zA-Z0-9_-]{0,50}", name):
        raise ValueError("invalid case")
    path = base / name
    if path.is_symlink():
        raise ValueError("case must not be a symlink")
    return path


def fingerprint(data):
    return hashlib.sha256(
        json.dumps(
            data, ensure_ascii=False, sort_keys=True, separators=(",", ":")
        ).encode()
    ).hexdigest()


def records(path):
    if not path.exists():
        return []
    return [
        json.loads(line)
        for line in path.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]


def append(path, row):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a", encoding="utf-8") as f:
        f.write(json.dumps(row, ensure_ascii=False) + "\n")


def write(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    part = path.with_suffix(".tmp-" + str(os.getpid()))
    part.write_text(
        json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    part.replace(path)


def link(raw, kind=PAGE):
    """Only canonical links actually emitted by the site's DOM."""
    if not isinstance(raw, str) or re.search(r"[\s\\\x00-\x1f]", raw):
        return None
    try:
        u = urlsplit(urljoin(SITE + "/", raw))
    except ValueError:
        return None
    if u.scheme != "https" or u.netloc != "ziydia.com":
        return None
    canonical = SITE + u.path
    return canonical if kind.fullmatch(canonical) else None


def parse_page(url, text):
    """Require both a visible reader heading and nonempty Arabic body after it."""
    m = PAGE.fullmatch(url)
    if not m:
        raise Failure("INVALID_LINK")
    h = HEADER.search(text)
    if not h:
        raise Failure("NO_HEADING")
    volume, page = map(int, h.groups())
    if (
        min(volume, page) < 1
        or int(m[4]) != volume
        or (m[2] == "p" and int(m[3]) != page)
    ):
        raise Failure("HEADING_MISMATCH")
    body = re.split(
        r"(?:^|\n)\s*(?:نسخ\s*بحث|عرض ملف PDF|جار[يٍ]? التحميل|التالي\s*السابقة|حقوق النشر|جميع الحقوق|اسأل AI|لا يوجد محتوى|لا يتوفر نص|لم يتم العثور على الصفحة|لا توجد بيانات|تعذّر تحميل)",
        text[h.end() :].strip(),
        maxsplit=1,
    )[0].strip()
    if len(re.findall(r"[ء-ي]", body)) < 18 or len(body.split()) < 5:
        raise Failure("EMPTY_BODY")
    return dict(book_id=m[1], volume=volume, page=page, url=url), body


def classify(links, notice, completed):
    if not completed:
        return "INCOMPLETE"
    if any(link(s) for s in links):
        return "RESULTS"
    if not links and EMPTY.search(normalized(notice)):
        return "EMPTY"
    return "INCOMPLETE"


class Failure(Exception):
    def __init__(self, status, http=None, retry=None):
        self.status, self.http, self.retry = status, http, retry
        super().__init__(status)


def retry_time(value, at):
    if value is not None:
        s = str(value).strip()
        if re.fullmatch("[0-9]{1,10}", s):
            return at + timedelta(seconds=max(SPACING, int(s)))
        try:
            dt = parsedate_to_datetime(s)
            if dt.tzinfo is None:
                dt = dt.replace(tzinfo=timezone.utc)
            return max(at + timedelta(seconds=SPACING), dt.astimezone(at.tzinfo))
        except (ValueError, OverflowError, TypeError):
            pass
    return at + timedelta(seconds=RATE_WAIT)


class Access:
    """Single local writer, shared cooldown even across different research cases."""

    def __init__(self, base=WORK):
        self.path = base / "access.json"

    @contextmanager
    def lock(self):
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with self.path.with_suffix(".lock").open("a+b") as f:
            try:
                if os.name == "nt":
                    import msvcrt

                    f.seek(0)
                    msvcrt.locking(f.fileno(), msvcrt.LK_NBLCK, 1)
                else:
                    import fcntl

                    fcntl.flock(f, fcntl.LOCK_EX | fcntl.LOCK_NB)
            except OSError:
                raise Failure("BUSY") from None
            yield self

    def wait(self):
        if not self.path.exists():
            return
        state = json.loads(self.path.read_text(encoding="utf-8"))
        seconds = (datetime.fromisoformat(state["not_before"]) - now()).total_seconds()
        if seconds <= 0:
            return
        if state["status"] == "RATE_LIMITED":
            raise Failure("COOLDOWN", retry=state["not_before"])
        time.sleep(seconds)

    def mark(self, failure=None):
        at = now()
        limited = failure is not None and (
            failure.status == "RATE_LIMITED" or failure.retry is not None
        )
        end = (
            retry_time(failure.retry, at)
            if limited
            else at + timedelta(seconds=SPACING)
        )
        write(
            self.path,
            dict(
                status="RATE_LIMITED" if limited else "WAIT",
                at=at.isoformat(),
                not_before=end.isoformat(),
            ),
        )
        return end.isoformat()
