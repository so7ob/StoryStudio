"""Local single-story workflow. All state changes are checked against the viewed revision."""

import json
import re
import secrets
import threading
from copy import deepcopy
from datetime import UTC, datetime
from pathlib import Path

from ziydia_live.core import fingerprint, write

from .accountability import (
    edit_timing,
    execution,
    forget,
    gate,
    pattern_report,
    patterns,
    reset_review,
    review_seal,
)
from .boards import amend, build, shot_request
from .direction import angle_keys, design_input, direct
from .knowledge import Knowledge
from .mastery import record
from .permissions import guard
from .planning import inspect_plan, prepare
from .quality import GATES, WEIGHTS
from .reading_model import accepted, request_for
from .routing import plan_shots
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
    if route == "documentary":
        s["status"] = s["steps"][2]["status"] = "HELD"
        event(
            s,
            "خطة الوقائع معتمدة. تنتظر تحديد مصادر مأذونة ومراجعة الوقائع قبل تكليف الكاتب.",
        )
        return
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
        "job_id": f"{s['id']}-v{s['version']}-{step['id']}",
        "version": s["version"],
        "deliverable": step["output"],
        "acceptance": step["test"],
        "questions": s["info"]["research"]["questions"]
        if route == "ziydia" and s["info"]["research"].get("questions")
        else [],
        "constraints": {
            "paid": False,
            "publish": False,
            "limit": s["brief"].get("retries", 5),
        },
        "creative_brief": deepcopy(s["info"]["reading"])
        if route == "fiction"
        else None,
        "source_policy": "https://ziydia.com/search" if route == "ziydia" else None,
        "research": deepcopy(s["info"]["research"]) if route == "ziydia" else None,
        "instruction": (
            "ابدأ من الموضوع وابحث في نصوص الكتب بالمكتبة الزيدية. سجّل نتيجة حقيقية واقرأ السياق قبل الإحالة إلى المدقق."
            if route == "ziydia"
            else "ابنِ حبكة متخيّلة بلا نسبة لواقعة حقيقية. عند ظهور مضمون ديني، أعده للتحقيق قبل الكتابة."
        ),
    }
    event(s, "جُهّز التكليف. لم يُستدعَ الوكيل التالي بعد.")


class ReferenceManager:
    """Historical V5 planning and test harness. Production entry points use Manager below."""

    reference_mode = True
    def __init__(self, root, advisor=None, camera=None):
        self.root = Path(root)
        self.root.mkdir(exist_ok=True, parents=True)
        self.lock = threading.RLock()
        self.advisor = advisor
        self.camera = camera if camera is not None else advisor
        self.knowledge = Knowledge(self.root)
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
            if "review_seal" in s and review_seal(s) != s["review_seal"]:
                raise Conflict("تغيّرت مراجعات النسخة خارج الاستوديو.")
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
        if s.get("reviews") or s.get("review_seal"):
            s["review_seal"] = review_seal(s)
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
                "knowledge": self.knowledge.visible(),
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
                raise Conflict("انتظر اكتمال التخطيط.")
            if action == "pause" and s["status"] in (
                "WAITING_USER",
                "WAITING_AGENT",
                "WAITING_INPUT",
                "HELD",
            ):
                s["paused_from"] = s["status"]
                s["status"] = "PAUSED"
                event(s, "أوقفتَ مسار التخطيط مع الاحتفاظ بحالته.", "owner")
                self.save(s)
                return self.snapshot()
            if action == "resume" and s["status"] == "PAUSED":
                s["status"] = s.pop("paused_from")
                event(s, "استأنفتَ الخطة من الموضع المحفوظ.", "owner")
                self.save(s)
                return self.snapshot()
            if s["status"] == "PAUSED" and action != "archive":
                raise Conflict("استأنف الخطة قبل تعديلها.")
            if action == "forget_patterns":
                forget(self)
                event(
                    s, "أوقفت استخدام إحصاءات القصص السابقة في الخطط الجديدة.", "owner"
                )
                self.save(s)
                return self.snapshot()
            if action in (
                "board_edit",
                "approach",
                "review",
                "retime",
                "choose_method",
            ):
                d = s["info"].get("director")
                if (
                    not d
                    or s["status"] != "WAITING_USER"
                    or s["steps"][1]["status"] != "WAITING_USER"
                    or not s.get("digest")
                    or data.get("digest") != s["digest"]
                    or s["digest"] != plan_digest(s)
                ):
                    raise Conflict(
                        "المراجعة متاحة للنسخة الحالية من الخطة قبل اعتمادها."
                    )
                if (
                    action in ("approach", "choose_method")
                    and s["brief"].get("authority", {}).get("approach") == "lock"
                ):
                    raise Conflict("المعالجة محمية. غيّر الصلاحية في الموجز أولًا.")
                if action == "choose_method":
                    code = data.get("method_code")
                    if type(code) is not int or code not in {
                        x["code"] for x in d.get("concepts", {}).get("finalists", [])
                    }:
                        raise ValueError("اختر منهجًا مرشحًا من هذه الخطة.")
                    return self.begin(brief({**s["brief"], "method_code": code}), s)
                if action == "approach":
                    if "exploration" not in d or data.get("approach") == s["brief"].get(
                        "approach"
                    ):
                        raise ValueError("اختر معالجة بديلة من القائمة.")
                    return self.begin(
                        brief(
                            {
                                **s["brief"],
                                "approach": data.get("approach"),
                                "method_code": 0,
                                "exploration_mode": "professional",
                            }
                        ),
                        s,
                    )
                if action == "review":
                    result = record(s, data, stamp())
                    s.setdefault("reviews", []).append(result)
                    event(
                        s,
                        "سجّلت مراجعة مرتبطة بهذه النسخة. بقي اعتماد الوكيل معلّقًا.",
                        "owner",
                    )
                else:
                    previous = deepcopy(s)
                    retime = action == "retime"
                    if d.get("revision", 0) < 5:
                        raise Conflict("أعد التخطيط لترقية البطاقات قبل تحريرها.")
                    if retime and s["brief"]["authority"]["duration"] == "lock":
                        raise Conflict("توقيت الخطة محمي.")
                    if not retime and s["brief"]["authority"]["composition"] == "lock":
                        raise Conflict("التكوين محمي. غيّر الصلاحية في الموجز أولًا.")
                    changed = edit_timing(s, data) if retime else amend(s, data)
                    old = s["version"]
                    write(self.path(s["id"]).with_name(f"v{old}.json"), s)
                    s.update(
                        version=old + 1,
                        plan_approved=False,
                        approved=False,
                        exported=False,
                        handoff=None,
                        reviews=[],
                    )
                    for step in s["steps"]:
                        step["brief_version"] = s["version"]
                    e = s["info"]["estimates"]
                    s["info"].update(
                        director=changed,
                        changes=["timing" if retime else "board." + data["board"]],
                        comparison={
                            "version": old,
                            "previous": {
                                k: e[k] for k in ("seconds", "words", "panels")
                            },
                            "same_input": True,
                            "prior_approval": False,
                        },
                    )
                    reset_review(s, previous, "timing" if retime else "board")
                    if changed.get("revision") in (6, 7):
                        from .astra_render import sync_views, inspect_creative
                        sync_views(s,changed)
                        inspect_creative(s,changed)
                        s["info"]["checks"]=inspect_plan(s)
                    execution(s)
                    s["digest"] = plan_digest(s)
                    event(
                        s,
                        "أعدت توزيع التوقيت في نسخة جديدة."
                        if retime
                        else "حفظت تصحيح اللوحة "
                        + data["board"]
                        + " في نسخة جديدة وأعدت فحوص اللوحات. تبقى المراجعات على نسختها الأصلية.",
                        "owner",
                    )
                self.save(s)
                return self.snapshot()
            if action in ("add_card", "disable_card"):
                self.knowledge.change(s, data, stamp())
                event(
                    s,
                    "حدّثت توجيهات العمل. تسري على الخطط الجديدة أو عند إعداد نسخة جديدة.",
                    "owner",
                )
                self.save(s)
                return self.snapshot()
            if (
                action == "reframe"
                and s["info"].get("reading")
                and s["info"].get("sample")
            ):
                if data.get("digest") != s.get("digest") or s.get(
                    "digest"
                ) != plan_digest(s):
                    raise Conflict("عُد إلى آخر نسخة قبل تبديل المعالجة.")
                if s["brief"].get("authority", {}).get("perspective") == "lock":
                    raise Conflict("زاوية النظر محمية. راجع الصلاحيات أولًا.")
                changed = {
                    **s["brief"],
                    "perspective": "primary"
                    if s["brief"]["perspective"] == "alternate"
                    else "alternate",
                }
                return self.begin(brief(changed), s)
            if action == "replan":
                return self.begin(brief(s["brief"]), s)
            if action == "revise":
                new = brief(data.get("brief"))
                if s["status"] != "WAITING_INPUT":
                    guard(s, new, data.get("unlock"))
                return self.begin(new, s)
            if action == "archive":
                s.update(status="ARCHIVED", handoff=None)
                event(s, "أُغلقت الخطة وحُفظت للمراجعة.", "owner")
            elif action == "approve" and s["status"] == "WAITING_USER":
                if s["info"].get("planning_revision", 0) < 3:
                    raise Conflict(
                        "خطة من إصدار سابق. استخدم إعادة التخطيط أولًا لحفظها وإنشاء نسخة مدققة."
                    )
                if s["steps"][0]["status"] == "WAITING_USER":
                    s["steps"][0]["status"] = "ACCEPTED"
                    event(s, "اعتمدتَ موجز الطلب.", "owner")
                    return self.plan(s)
                if not self.reference_mode:
                    raise Conflict("هذه نسخة مراجعة الوكيل الأول. التسليم للوكيل التالي متوقف.")
                if (
                    any(c["status"] != "PASS" for c in inspect_plan(s))
                    or s["info"]["route"] == "clarify"
                    or s["steps"][1]["status"] != "WAITING_USER"
                    or data.get("digest") != s["digest"]
                    or plan_digest(s) != s["digest"]
                ):
                    raise Conflict("تحتاج الخطة إلى مراجعة المدخلات.")
                if (
                    s["info"].get("director", {}).get("status")
                    in ("NEEDS_FIX", "NEEDS_MATERIAL")
                    and s["brief"]["idea"]
                ):
                    raise Conflict("راجع فحوص اللوحات وصحّح المعالجة قبل اعتماد خطتها.")
                if any(v["decision"] == "amend" for v in s.get("reviews", [])):
                    raise Conflict(
                        "توجد ملاحظات تتطلّب تصحيحًا. عدّل اللوحة أو الموجز أولًا."
                    )
                if gate(s):
                    raise Conflict(
                        "تتطلب عناصر الاستشارة أو التصحيحات إعادة مراجعة هذه النسخة من المالك."
                    )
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
        if not self.reference_mode:
            from .astra import MODEL, EFFORT
            s["engine"] = "في انتظار القراءة"
            s["cost"].update(cloud_allowed=True, provider="codex-chatgpt", model=MODEL, effort=EFFORT)
        info["planning_revision"] = 3
        prepare(s)
        if b["learn_patterns"]:
            info["patterns"] = pattern_report(patterns(self))
        if (
            b["model_policy"] == "require"
            and not self.advisor
            and info["route"] == "fiction"
        ):
            info["issues"].append(
                "اشترطت نموذجًا محليًا ولا يوجد نموذج متصل. شغّل النموذج أو غيّر السياسة."
            )
        if old:
            reset_review(s, old, "تعديل الموجز")
            if old.get("info",{}).get("creative") and not self.reference_mode:
                prior=old["info"]["director"]
                if old["brief"]["idea"]==b["idea"]:
                    info["owner_revision"]={
                        "edits":prior.get("edits",[]),"timing": [c["clock"] for c in prior["boards"]] if prior.get("timing_origin") else [],
                        "prior_treatment":prior["concepts"]["selected"]["name"],
                        "requested_treatment":next((x for x in prior["concepts"]["finalists"]
                                                    if x["code"] == b["method_code"]), None),
                        "feedback":[r["note"] for r in old.get("reviews",[]) if r["decision"]=="amend"],
                    }
        self.knowledge.apply(s)
        if old:
            # Compare content separately from defaults that older formats did not have.
            try:
                previous = brief(old["brief"])
            except (TypeError, ValueError):
                previous = old["brief"]
            info["changes"] = [k for k, v in b.items() if v != previous.get(k)]
            info["comparison"] = {
                "version": old["version"],
                "previous": {
                    k: old["info"]["estimates"].get(k)
                    for k in ("seconds", "words", "panels")
                },
                "same_input": not info["changes"],
                "prior_approval": old["plan_approved"],
            }
            if old["info"].get("reading") and old["info"].get("sample"):
                before = old["info"]["reading"]
                info["comparison"]["treatment"] = {
                    k: before[k] for k in ("question", "opening", "name", "lens")
                }
            event(
                s,
                "حُفظت النسخة السابقة. لا ينتقل اعتماد أو تكليف إلى هذه النسخة.",
                "owner",
            )
        event(s, "تحققت من الطلب وحدّدت مسار التوثيق.")
        if info["issues"]:
            s["status"] = s["steps"][0]["status"] = "WAITING_INPUT"
            event(s, " ".join(info["issues"]))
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
        framing = s["brief"]["framing"] == "local"
        creative = (
            s["info"]["route"] == "fiction" and s["brief"]["fiction_reader"] == "auto"
        )
        if framing and not self.advisor:
            event(s, "لم يُضبط نموذج محلي. ستختار القواعد المعالجة البصرية.")
        s["info"]["inference"] = []
        if (
            self.advisor
            and (creative or framing)
            and s["brief"]["model_policy"] != "rules"
        ):
            s["engine"] = self.advisor.name
            s["steps"][1]["status"] = "RUNNING"
            s["status"] = "RUNNING"
            event(
                s,
                "يقارن النموذج المحلي بين خيارات الإخراج من إعدادات العرض."
                if framing
                else "يقرأ النموذج المحلي مقاطع الفكرة الخيالية، ويختار موضع التوتر ومركز النظر وتغيّر الشعور.",
            )
            self.save(s)
            threading.Thread(
                target=self.suggest, args=(deepcopy(s),), daemon=True
            ).start()
        else:
            self.finish(s)
        return self.snapshot()

    def suggest(self, s):
        try:
            self._suggest(s)
        except (
            RuntimeError,
            TypeError,
            KeyError,
            ValueError,
            IndexError,
            OverflowError,
            AttributeError,
            OSError,
            ArithmeticError,
        ) as exc:
            # Never strand a single-story workflow on an unexpected advisor or drafting failure.
            with self.lock:
                current = deepcopy(self.current)
                if (
                    not current
                    or current["id"] != s["id"]
                    or current["version"] != s["version"]
                    or current["status"] != "RUNNING"
                ):
                    return
                current["status"] = current["steps"][1]["status"] = "HELD"
                event(
                    current,
                    "تعذر إكمال التخطيط المحلي. راجع النموذج أو أعد التخطيط بالقواعد. "
                    + type(exc).__name__,
                )
                self.save(current)

    def _suggest(self, s):
        b = s["brief"]
        framing = b["framing"] == "local"
        interpretation = None
        started_at = stamp()
        indices = []
        failure = ""
        angle = None
        try:
            if framing:
                keys = angle_keys(b)
                result = self.advisor.frame(design_input(b), keys)
                if isinstance(result, str) and result in keys:
                    angle = result
            elif s["info"]["route"] == "fiction":
                payload = request_for(b, s["info"]["reading"])
                indices = list(payload["segments"])
                result = self.advisor.read_story(deepcopy(payload))
                if accepted(payload, result):
                    interpretation = result
        except (
            RuntimeError,
            ValueError,
            TypeError,
            OSError,
            KeyError,
            IndexError,
            AttributeError,
            OverflowError,
        ) as exc:
            failure = type(exc).__name__
        s["info"]["inference"].append(
            {
                "segments": indices,
                "error": failure
                or ("" if interpretation or angle else "invalid_result"),
                "task": "تكوين" if framing else "قراءة",
                "name": s["engine"],
                "start": started_at,
                "finish": stamp(),
                "accepted": bool(angle or interpretation),
                "provider": "local",
            }
        )
        shots = None
        drafted = False
        if interpretation and callable(
            getattr(type(self.camera), "choose_shots", None)
        ):
            # Publish a real intermediate checkpoint. Never hold the lock during inference.
            with self.lock:
                if (
                    not self.current
                    or self.current["id"] != s["id"]
                    or self.current["sequence"] != s["sequence"]
                ):
                    return
                event(
                    s,
                    "تلقّيت الاختيارات الدرامية. أعدّ اللوحات وأفحص إمكان اقتراح الكادرات محليًا.",
                )
                self.save(s)
                s = deepcopy(s)
            direct(s, angle, interpretation)
            s["info"]["director"] = build(s)
            drafted = True
            request = shot_request(s)
            if request:
                shots = plan_shots(s, request, self.camera, stamp)
        with self.lock:
            if (
                not self.current
                or self.current["id"] != s["id"]
                or self.current["sequence"] != s["sequence"]
            ):
                return
            if angle:
                event(s, "اختار النموذج المحلي التكوين من إعدادات العرض وحدها.")
            elif interpretation:
                event(
                    s, "حُصرت قراءة النموذج في مقاطع الفكرة وخيارات الأداء المسموح بها."
                )
            else:
                s["engine"] = "قواعد محلية"
                event(
                    s,
                    "لم تُقبل استجابة النموذج. واصل المدير بالتحليل المحلي المقيّد بالطلب.",
                )
            if drafted and shots is not None:
                event(
                    s,
                    "طبّقت اختيارات الكادر المقيدة لكل لوحة. سطور القصة من الموجز، والتوجيهات من القواعد."
                    if shots
                    else "رُفض إخراج النموذج للكادرات. بقيت اقتراحات القواعد مع توثيق الإخفاق.",
                )
            self.finish(s, angle, interpretation, drafted)

    def finish(self, s, selected=None, interpretation=None, drafted=False):
        info = s["info"]
        if not drafted:
            direct(s, selected, interpretation)
            info["director"] = build(s)
        event(
            s,
            "المعالجة المقترحة «"
            + info["reading"]["name"]
            + "». لم يُعتمد أي نص أو مشهد.",
        )
        execution(s)
        info["checks"] = inspect_plan(s)
        if any(c["status"] != "PASS" for c in info["checks"]):
            s["status"] = s["steps"][1]["status"] = "HELD"
            event(s, "توقفت الخطة لوجود فحص غير مكتمل. راجع القائمة ثم عدّل المدخلات.")
            self.save(s)
            return
        s["digest"] = plan_digest(s)
        event(
            s,
            "تحقّقت من اتساق التوقيت واللوحات وأعددت شروط التكليف دون استدعاء أي وكيل آخر.",
        )
        event(s, "أعددت خطة المراحل وتقديرات السرد وحدود الجودة.")
        if (
            info["director"]["status"] in ("NEEDS_FIX", "NEEDS_MATERIAL")
            and s["brief"]["idea"]
        ):
            s["status"] = s["steps"][1]["status"] = "WAITING_USER"
            event(s, "الاعتماد معلّق حتى تُعالج ملاحظات اللوحات.")
        elif self.reference_mode and s["brief"]["mode"] == "auto" and not gate(s):
            event(s, "اعتُمدت الخطة وفق النمط التلقائي.")
            plan_ready(s)
        else:
            s["status"] = s["steps"][1]["status"] = "WAITING_USER"
            event(s, "بانتظار اعتمادك للخطة." if self.reference_mode else "الخطة جاهزة للمراجعة مع المالك. لم يبدأ أي وكيل آخر.")
        self.save(s)


class Manager(ReferenceManager):
    """A01 production entry. No engine substitution when access or a batch fails."""

    reference_mode = False

    def __init__(self, root, advisor=None):
        from .astra import Astra
        super().__init__(root, advisor or Astra)
        from .crew.service import Crew
        self.crew = Crew(self)

    def command(self, data):
        if isinstance(data, dict) and isinstance(data.get("brief"), dict):
            data = deepcopy(data)
            b = data["brief"]
            b.update(model_policy="require", framing="rules", fiction_reader="auto")
            b.setdefault("max_local_calls", 12)
        with self.lock:
            if self.crew.active:
                raise Conflict("أوقف الفريق بعد المهمة الحالية قبل تعديل الخطة.")
            return super().command(data)

    def begin(self, b, old=None):
        # Framing is assigned during the full Astra pass, not the old layout-only pass.
        b.update(model_policy="require", framing="rules", fiction_reader="auto")
        return super().begin(b, old)

    def plan(self, s):
        info = s["info"]
        info["inference"] = []
        if info["route"] != "fiction" or not info["reading"]["is_fiction"]:
            s["status"] = s["steps"][1]["status"] = "HELD"
            event(s, "تنتظر هذه المادة التوثيق. القصص الدينية تتطلب بحثًا حيًا في المكتبة الزيدية. لم تُرسل إلى النموذج.")
        else:
            s["engine"] = "في انتظار تأكيد Astra"
            s["steps"][1]["status"] = s["status"] = "RUNNING"
            event(s, "أتحقق من جلسة Astra 6.3 ودرجة max قبل إرسال القصة.")
        self.save(s)
        if s["status"] == "RUNNING":
            threading.Thread(target=self.suggest, args=(deepcopy(s),), daemon=True).start()
        return self.snapshot()

    def suggest(self, s):
        from .astra import Blocked, NAME
        from .astra_story import run

        try:
            s["engine"] = NAME
            run(self, s, stamp, event)
        except Exception as exc:
            # Save a recoverable hold, without persisting an incomplete storyboard.
            with self.lock:
                q = deepcopy(self.current)
                if (
                    not q or q["id"] != s["id"] or q["version"] != s["version"]
                    or q["status"] != "RUNNING"
                ):
                    return
                q["info"]["inference"] = s["info"].get("inference", [])
                q["engine"] = "توقفت المعالجة"
                q["status"] = q["steps"][1]["status"] = "HELD"
                reason = str(exc) if isinstance(exc, Blocked) else (
                    "تعذر إتمام طلب Astra أو تدقيقه. " + type(exc).__name__
                )
                event(q, reason)
                self.save(q)
