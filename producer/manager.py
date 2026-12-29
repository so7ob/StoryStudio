"""Local single-story workflow. All state changes are checked against the viewed revision."""

import json
import re
import secrets
import threading
from copy import deepcopy
from datetime import UTC, datetime
from pathlib import Path

from ziydia_live.core import fingerprint, write

from .local import options, treatment
from .quality import GATES, WEIGHTS
from .spec import brief, intake, schedule

ID = re.compile(r"a01_[a-f0-9]{16}")
PREFS = ("language", "yemeni", "audience", "style", "mode")


class Conflict(Exception):
    pass


def stamp():
    return datetime.now(UTC).isoformat(timespec="milliseconds")


def load(path):
    return json.loads(path.read_text(encoding="utf-8"))


def event(state, text, actor="A01"):
    state["events"].append(
        {"time": stamp(), "actor": actor, "version": state["version"], "text": text}
    )


def plan_digest(s):
    """Only immutable planning inputs. Workflow state and timestamps change separately."""
    payload = {
        k: s[k]
        for k in (
            "id",
            "version",
            "brief",
            "info",
            "suggestion",
            "quality",
            "cost",
            "engine",
        )
    }
    payload["steps"] = [
        {k: v for k, v in step.items() if k != "status"} for step in s["steps"]
    ]
    return fingerprint(payload)


def plan_ready(s):
    s["steps"][1]["status"] = "ACCEPTED"
    s["plan_approved"] = True
    route = s["info"]["route"]
    index = 2 if route == "ziydia" else 4
    step = s["steps"][index]
    step["status"] = "WAITING_AGENT"
    s["status"] = "WAITING_AGENT"
    s["handoff"] = {
        "task": step["id"],
        "to": step["owners"][0],
        "topic": s["brief"]["topic"],
        "plan": s["digest"],
        "dispatched": False,
        "instruction": (
            "ابدأ من الموضوع وابحث في نصوص الكتب بالمكتبة الزيدية. سجّل نتيجة حقيقية واقرأ السياق قبل الإحالة إلى المدقق."
            if route == "ziydia"
            else "ابنِ حبكة متخيّلة بلا نسبة لواقعة حقيقية. عند ظهور مضمون ديني، أعده للتحقيق قبل الكتابة."
        ),
    }
    event(s, "جُهّز التكليف. لم يُستدعَ الوكيل التالي بعد.")


class Manager:
    def __init__(self, root, advisor=None):
        self.root = Path(root)
        self.root.mkdir(exist_ok=True, parents=True)
        self.lock = threading.RLock()
        self.advisor = advisor
        self.current = None
        self.history = {}
        # An interrupted model call has no result. Preserve the input, never replay silently.
        for file in self.root.glob("a01_*/producer/plan.json"):
            key = file.parents[1].name
            if not ID.fullmatch(key) or file != self.path(key):
                continue
            s = load(file)
            if s.get("id") != key:
                raise Conflict("تعارض في معرّف ملف القصة.")
            if s.get("digest") and s["digest"] != plan_digest(s):
                raise Conflict(
                    f"تغيّر محتوى الخطة {key} خارج الاستوديو. استعد النسخة السليمة قبل التشغيل."
                )
            if s["status"] == "ARCHIVED":
                self.history[key] = self.summary(s)
            elif self.current:
                raise Conflict("وجدت أكثر من خطة مفتوحة. راجع مجلد العمل.")
            else:
                self.current = s
                if s["status"] == "RUNNING":
                    s["status"] = "HELD"
                    s["steps"][1]["status"] = "HELD"
                    event(s, "انقطعت جلسة التخطيط. أعد إعداد الخطة من الطلب المحفوظ.")
                    self.save(s)

    def path(self, key):
        if not isinstance(key, str) or not ID.fullmatch(key):
            raise ValueError("معرّف غير صالح.")
        root = self.root / key
        file = root / "producer" / "plan.json"
        if any(x.is_symlink() for x in (root, file.parent, file)):
            raise ValueError("مسار غير صالح.")
        return file

    @staticmethod
    def summary(s):
        return {
            "id": s["id"],
            "topic": s["brief"]["topic"],
            "version": s["version"],
            "updated": s["updated"],
        }

    def save(self, s):
        s["sequence"] = len(s["events"])
        s["updated"] = s["events"][-1]["time"]
        write(self.path(s["id"]), s)
        if s["status"] == "ARCHIVED":
            self.history[s["id"]] = self.summary(s)
            self.current = None
        else:
            self.current = s

    def snapshot(self):
        with self.lock:
            pref = self.root / "producer" / "preferences.json"
            return {
                "current": deepcopy(self.current),
                "history": sorted(
                    self.history.values(), key=lambda r: r["updated"], reverse=True
                ),
                "model": self.advisor.name if self.advisor else None,
                "preferences": load(pref) if pref.exists() else {},
            }

    def read(self, key, version=None):
        with self.lock:
            path = self.path(key)
            if not path.is_file():
                raise ValueError("الخطة غير موجودة.")
            current = load(path)
            if version is None or version == current["version"]:
                return current
            if type(version) is not int or not 0 < version < current["version"]:
                raise ValueError("النسخة غير موجودة.")
            file = path.with_name(f"v{version}.json")
            if not file.is_file() or file.is_symlink():
                raise ValueError("النسخة غير متاحة.")
            old = load(file)
            old.update(status="STALE", plan_approved=False, handoff=None)
            return old

    def command(self, data):
        with self.lock:
            if not isinstance(data, dict):
                raise TypeError("طلب غير صالح.")
            action = data.get("action")
            s = deepcopy(self.current)
            if action == "create":
                if s:
                    raise Conflict("هناك قصة مفتوحة. أغلق خطتها أولًا.")
                return self.begin(brief(data.get("brief")))
            if (
                not s
                or data.get("id") != s["id"]
                or type(data.get("sequence")) is not int
                or data["sequence"] != s["sequence"]
            ):
                raise Conflict("تغيّرت الخطة. حدّث العرض قبل المتابعة.")
            if load(self.path(s["id"])) != self.current:
                raise Conflict(
                    "تم تعديل الخطة على القرص. أعد فتح الاستوديو قبل المتابعة."
                )
            if s["status"] == "RUNNING":
                raise Conflict("انتظر اكتمال التخطيط المحلي.")
            if action == "revise":
                return self.begin(brief(data.get("brief")), s)
            if action == "archive":
                s.update(status="ARCHIVED", handoff=None)
                event(s, "أُغلقت الخطة وحُفظت للمراجعة.", "owner")
            elif action == "approve" and s["status"] == "WAITING_USER":
                if s["steps"][0]["status"] == "WAITING_USER":
                    s["steps"][0]["status"] = "ACCEPTED"
                    event(s, "اعتمدتَ موجز الطلب.", "owner")
                    return self.plan(s)
                if (
                    s["info"]["route"] == "clarify"
                    or s["steps"][1]["status"] != "WAITING_USER"
                    or data.get("digest") != s["digest"]
                    or plan_digest(s) != s["digest"]
                ):
                    raise Conflict("تحتاج الخطة إلى مراجعة المدخلات.")
                event(s, "اعتمدتَ هذه النسخة من الخطة.", "owner")
                plan_ready(s)
            elif action == "remember":
                b = s["brief"]
                prefs = {
                    k: b[k]
                    for k in PREFS
                    if b[k] not in ("custom", "مخصص", "reference", "arabic")
                }
                write(self.root / "producer" / "preferences.json", prefs)
                event(
                    s,
                    "حُفظت تفضيلاتك العامة للطلبات الجديدة دون الموضوع أو الملاحظات.",
                    "owner",
                )
            elif action == "forget":
                (self.root / "producer" / "preferences.json").unlink(missing_ok=True)
                event(s, "حُذفت التفضيلات العامة.", "owner")
            else:
                raise Conflict("هذا الإجراء غير متاح في الحالة الحالية.")
            self.save(s)
            return self.snapshot()

    def begin(self, b, old=None):
        info = intake(b)
        if old:
            key = old["id"]
            write(self.path(key).with_name(f"v{old['version']}.json"), old)
        else:
            key = "a01_" + secrets.token_hex(8)
        s = {
            "id": key,
            "version": old["version"] + 1 if old else 1,
            "brief": b,
            "info": info,
            "steps": schedule(info, b["mode"]),
            "events": old["events"] if old else [],
            "handoff": None,
            "plan_approved": False,
            "approved": False,
            "exported": False,
            "suggestion": None,
            "cost": {"paid_allowed": False, "cloud_allowed": False, "spent": 0},
            "engine": "قواعد محلية",
            "quality": {
                "target": 95,
                "panel_min": 90,
                "weights": WEIGHTS,
                "gates": GATES,
                "score": None,
                "reviewer": "A11",
            },
        }
        if old:
            event(s, "عُدّل الطلب. أُلغيت صلاحية اعتماد النسخة السابقة وتكليفها.", "owner")
        event(s, "تحققت من الطلب وحدّدت مسار التوثيق.")
        if info["route"] == "clarify":
            s["status"] = "WAITING_INPUT"
            s["steps"][0]["status"] = "WAITING_INPUT"
            event(
                s,
                "حدّد إن كانت الحكاية خيالية أو تتضمن مادة دينية. يبقى توثيق سائر الوقائع معلّقًا.",
            )
        elif b["mode"] == "supervised":
            s["status"] = "WAITING_USER"
            s["steps"][0]["status"] = "WAITING_USER"
            event(s, "بانتظار مراجعتك لموجز الطلب قبل التخطيط.")
        else:
            s["steps"][0]["status"] = "ACCEPTED"
            return self.plan(s)
        self.save(s)
        return self.snapshot()

    def plan(self, s):
        if (
            self.advisor
            and s["info"]["route"] == "fiction"
            and len(options(s["brief"])) > 1
        ):
            s["engine"] = self.advisor.name
            s["steps"][1]["status"] = "RUNNING"
            s["status"] = "RUNNING"
            event(s, "يقارن النموذج المحلي بين معالجات افتتاحية مناسبة للموضوع.")
            self.save(s)
            threading.Thread(
                target=self.suggest, args=(deepcopy(s),), daemon=True
            ).start()
        else:
            if s["info"]["route"] == "fiction":
                s["suggestion"] = treatment(options(s["brief"])[0])
            self.finish(s)
        return self.snapshot()

    def suggest(self, s):
        try:
            keys = options(s["brief"])
            key = self.advisor(s["brief"], keys)
            suggestion = treatment(key) if key in keys else None
        except (RuntimeError, ValueError, TypeError, OSError, KeyError, IndexError):
            suggestion = None
        with self.lock:
            if (
                not self.current
                or self.current["id"] != s["id"]
                or self.current["sequence"] != s["sequence"]
            ):
                return
            if suggestion:
                s["suggestion"] = suggestion
                event(s, "اختار النموذج المحلي معالجة من القائمة المتاحة.")
            else:
                event(
                    s,
                    "تعذّر قبول اختيار النموذج. استُخدمت القواعد المحلية لاختيار المعالجة.",
                )
                s["suggestion"] = treatment(options(s["brief"])[0])
                s["engine"] = "قواعد محلية"
            self.finish(s)

    def finish(self, s):
        s["digest"] = plan_digest(s)
        event(s, "أعددت خطة المراحل وتقديرات السرد وحدود الجودة.")
        if s["brief"]["mode"] == "auto":
            event(s, "اعتُمدت الخطة وفق النمط التلقائي.")
            plan_ready(s)
        else:
            s["status"] = s["steps"][1]["status"] = "WAITING_USER"
            event(s, "بانتظار اعتمادك للخطة.")
        self.save(s)
