"""Bind a proposed scheduling action to explicit text in the current request."""

import re


TIME = re.compile(r"(?<!\d)(?:[01]\d|2[0-3]):[0-5]\d(?!\d)|(?<!\d)24:00(?!\d)", re.ASCII)
DURATION = re.compile(r"(?<![\d.:/+-])([1-9][0-9]{0,3})[\s-]*((?:minutes?|mins?|hours?|hrs?)\b|分钟|小时)", re.I)
HOUR = re.compile(r"\b(?:an?|one|first)(?: uninterrupted)? hour\b", re.I)
SLOT = re.compile(r"^slot ([1-9][0-9]{0,3})\s+", re.I)
FREE = re.compile(r"\bbusy\s*:?\s*none\b|\bno (?:other )?(?:meetings|busy intervals|conflicts)\b|无占用")
BUSY = re.compile(r"\b(?:busy|except|occupied|blocked|unavailable|booked)\b|除|忙|占用|有会|会议")
ASK = ("Please provide one working window, all busy intervals and a duration. "
       "For example, 09:00–12:00, busy 09:30–10:00, 45 minutes. Use ‘busy none’ for a free window.")


def explicit_schedule(prompt):
    """Support one window followed by a complete busy list. Abstain on ambiguity.

    Never use an old chat, a retrieved note or an invented time as a calendar.
    """
    words = prompt.strip().casefold()
    times = list(TIME.finditer(words))
    if not 2 <= len(times) <= 66 or len(times) % 2:
        return None
    # Require actual ranges. Pairing arbitrary time mentions can turn a deadline
    # or an incomplete meeting into an invented busy interval.
    for start, end in zip(times[::2], times[1::2]):
        join = words[start.end():end.start()].strip()
        between = join == "and" and words[:start.start()].rstrip().endswith("between")
        if start.group() >= end.group() or (not between and join not in ("-", "–", "—", "to", "至", "到")):
            return None
    if BUSY.search(words[:times[0].start()]) or re.search(
            r"\d\s*[ap]\.?m\b|\b(?:not|never|no)\s+busy\b(?! intervals)|\bhalf\b", words):
        return None
    after = words[times[1].end():]
    if len(times) == 2:
        if not FREE.search(after) or BUSY.search(FREE.sub("", after)):
            return None
    else:
        intro = words[times[1].end():times[2].start()]
        if FREE.search(words) or not BUSY.search(intro) or BUSY.search(words[times[-1].end():]):
            return None
        for end, start in zip(times[3::2], times[4::2]):
            if not re.fullmatch(r"[\s,;、，]*(?:and|和|及)?\s*", words[end.end():start.start()]):
                return None

    # Every digit must belong to a recognized clock or the single duration.
    # Otherwise a malformed time in a longer busy list could silently disappear.
    rest = TIME.sub(" ", words)
    durations = [m for pattern in (DURATION, HOUR, SLOT) for m in pattern.finditer(rest)]
    if len(durations) != 1:
        return None
    duration = durations[0]
    if re.search(r"\d", rest[:duration.start()] + rest[duration.end():]):
        return None
    if duration.re is DURATION:
        amount, unit = duration.groups()
        minutes = int(amount) * (60 if unit.startswith("h") or unit == "小时" else 1)
    else:
        minutes = int(duration[1]) if duration.re is SLOT else 60
    if minutes > 1440:
        return None
    values = [match.group() for match in times]
    return {"start": values[0], "end": values[1], "minutes": minutes,
            "busy": [a + "-" + b for a, b in zip(values[2::2], values[3::2])]}
