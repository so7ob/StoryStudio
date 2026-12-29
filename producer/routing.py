"""Local-only model routing with a shared call limit and all-or-nothing framing."""

from copy import deepcopy

from .boards import apply_shots

LIMIT = 10


def plan_shots(s, request, advisor, clock):
    d = s["info"]["director"]
    rows = request["panels"]
    batches = [rows[i : i + LIMIT] for i in range(0, len(rows), LIMIT)]
    log = s["info"]["inference"]
    if len(log) + len(batches) > s["brief"]["max_local_calls"]:
        d["shot_limit"] = {
            "required": len(batches),
            "remaining": s["brief"]["max_local_calls"] - len(log),
            "reason": "لا يغطي السقف كل اللوحات. بقي التكوين بالقواعد في جميعها.",
        }
        return None
    started = clock()
    choices = {}
    usage = {}
    full = True
    for group in batches:
        begin = clock()
        response = None
        error = ""
        try:
            response = advisor.choose_shots(deepcopy({**request, "panels": group}))
        except (
            ValueError,
            TypeError,
            RuntimeError,
            AttributeError,
            OverflowError,
            KeyError,
            IndexError,
            OSError,
        ) as ex:
            error = type(ex).__name__
        allowed = {item["id"]: item["options"] for item in group}
        valid = (
            isinstance(response, dict)
            and set(response) == {"choices", "usage"}
            and isinstance(response["choices"], dict)
            and isinstance(response["usage"], dict)
            and set(allowed) == set(response["choices"])
            and all(
                isinstance(v, str) and v in allowed[k]
                for k, v in response["choices"].items()
            )
        )
        consumed = {}
        if valid:
            choices.update(response["choices"])
            for key, n in response["usage"].items():
                if (
                    key in ("total_tokens", "completion_tokens", "prompt_tokens")
                    and type(n) is int
                    and n >= 0
                ):
                    usage[key] = usage.get(key, 0) + n
                    consumed[key] = n
        log.append(
            {
                "task": "الكادرات",
                "panels": list(allowed),
                "name": advisor.name,
                "start": begin,
                "finish": clock(),
                "accepted": False,
                "valid": valid,
                "usage": consumed,
                "error": error or ("" if valid else "invalid_result"),
                "provider": "local",
            }
        )
        if not valid:
            full = False
            break
    ok = apply_shots(
        s,
        request,
        {"choices": choices, "usage": usage} if full else None,
        started,
        clock(),
    )
    d["model_pass"].update(name=advisor.name, usage=usage)
    for row in log:
        if row["task"] == "الكادرات":
            row["accepted"] = ok
    return ok
