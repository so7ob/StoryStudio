"""Shared display state, independent of the audio transcript."""
from collections import Counter
from .astra import check


def screen(moments):
    shown = ""
    cursor = 0
    start = 0
    style = ("", "")
    for m in moments:
        text = m.get("words", m.get("text", ""))
        action = m["caption"]
        check(text == text.strip() and action in (("replace", "append") if text else ("hold", "clear")),
              "راجع توافق الكلمات وحالة الكتابة.")
        if action in ("append", "hold"):
            check(shown, "التراكم والتثبيت يتطلبان عبارة سابقة في اللوحة نفسها.")
        if action == "replace":
            start, shown = cursor, text
        elif action == "append":
            shown += " " + text
        elif action == "clear":
            shown = ""
        if text:
            cursor += len(text) + 1
        bold, br = m["bold"], m["break_before"]
        if action == "hold" and not (bold or br):
            bold, br = style
        check(bold in shown and (not br or (" " + br) in shown),
              "طابق التثقيل وبداية السطر الثاني مع النص الظاهر.")
        style = bold, br
        yield dict(text=shown, source_start=start, bold=bold, break_before=br, caption=action)


def validate_frame(x):
    moments = x["moments"]
    check(moments and moments[0]["transition"] == "cut" and moments[0]["size"] == x["shot"],
          "ابدأ بقطع يطابق حجم اللوحة.")
    check(all(len(x[k].strip()) > 4 for k in ("silent_read", "placement")),
          "علّل موضع الحكواتي واختبر الاستدلال من الرسم.")
    size = x["shot"]
    for m in moments:
        check(m["ms"] >= 100 and 0 <= m["motion_at"] < m["ms"] and -1 <= m["fx_at"] < m["ms"],
              "بداية الحركة أو المؤثر خارج اللحظة.")
        check(m["transition"] == "cut" or m["size"] == size, "تغيير الحجم يستلزم قطعًا.")
        size = m["size"]
    check(sum(m["fx_at"] >= 0 for m in moments) == int(x["effect"] != "دون مؤثر"),
          "عيّن بداية واحدة لكل مؤثر، و-1 عند غيابه.")
    return list(screen(moments))


def metrics(shots):
    now = words = silence = 0
    pauses = []
    for j, x in enumerate(shots, 1):
        for m in x["moments"]:
            ms = m["ms"]
            if m["words"]:
                words += len(m["words"].split())
            else:
                silence += ms
                if pauses and pauses[-1]["end"] == now:
                    pauses[-1].update(end=now+ms, last=j)
                else:
                    pauses.append(dict(start=now, end=now+ms, first=j, last=j))
            now += ms
    return dict(ms=now, words=words, wpm=round(60000*words/max(now, 1), 1),
                voiced_wpm=round(60000*words/max(1, now-silence), 1),
                pause_ms=silence, pause_pct=round(100*silence/max(now, 1), 1),
                longest_pause=max((p["end"]-p["start"] for p in pauses), default=0),
                pauses=pauses, host=dict(Counter(x["host"] for x in shots)),
                drawings=sum(m["transition"] == "cut" for x in shots for m in x["moments"]))
