"""Validate structured answers and interpret free-text answers offline.

Judges or patients will usually answer in their own words. The offline
interpreter is a transparent keyword matcher with simple Persian negation
handling; every match records the keyword and its character span, and the UI
asks the user to confirm the result before it is committed. An LLM
interpreter (agents/interpreter.py) can be layered on top, but its output is
validated against the same rules and must quote the patient's words.
"""

from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass, field

from .kb import Part, Question

Answer = dict[str, tuple[str, ...]]

_ARABIC = str.maketrans({"ي": "ی", "ك": "ک", "ى": "ی", "ة": "ه", "ۀ": "ه", "أ": "ا", "إ": "ا"})
_DIGITS = str.maketrans("۰۱۲۳۴۵۶۷۸۹٠١٢٣٤٥٦٧٨٩", "01234567890123456789")
_NEGATIONS = (
    "ندارم",
    "نداشتم",
    "نداره",
    "نبود",
    "نیست",
    "نکردم",
    "نشدم",
    "نمیکنم",
    "نمیخورم",
    "نزدم",
    "نرفتم",
    "نخوردم",
    "نکشیدم",
    "نیومد",
    "نیامد",
)
_YES = ("بله", "آره", "اره", "بلی", "yes", "yeah")
_NO = ("نه", "خیر", "نخیر", "no", "nope")

# yes/no fallbacks used only when no keyword matched
YES_NO = {
    ("panic_features", "onset"): ("abrupt", "gradual"),
    ("palpitation_onset", "sequence"): ("palp_first", None),
}

_NUMBER_WORDS = {
    "بیست": 20,
    "سی": 30,
    "چهل": 40,
    "پنجاه": 50,
    "شصت": 60,
    "هفتاد": 70,
    "هشتاد": 80,
    "نود": 90,
    "هجده": 18,
    "نوزده": 19,
    "شانزده": 16,
    "هفده": 17,
}
_UNIT_WORDS = {
    "یک": 1,
    "دو": 2,
    "سه": 3,
    "چهار": 4,
    "پنج": 5,
    "شش": 6,
    "هفت": 7,
    "هشت": 8,
    "نه": 9,
}


class AnswerError(ValueError):
    """The answer is not valid for this question."""


def normalise(text: str) -> str:
    text = unicodedata.normalize("NFKC", text).translate(_ARABIC).translate(_DIGITS).lower()
    text = text.replace("‌", " ").replace("‏", " ").replace("ـ", "")
    return re.sub(r"\s+", " ", text).strip()


# ----------------------------------------------------------------- validation
def validate(question: Question, answer: dict) -> Answer:
    """Return a clean answer or raise AnswerError. Every part is required."""
    clean: Answer = {}
    unknown_parts = set(answer) - {p.id for p in question.parts}
    if unknown_parts:
        raise AnswerError(f"Unknown part(s): {sorted(unknown_parts)}")
    for part in question.parts:
        raw = answer.get(part.id)
        if raw is None:
            raise AnswerError(f"Missing answer for {part.id}")
        if not isinstance(raw, (str, tuple, list)):
            raise AnswerError(f"Invalid answer type for {part.id}")
        values = (raw,) if isinstance(raw, str) else tuple(raw)
        if any(not isinstance(v, str) for v in values):
            raise AnswerError(f"Invalid option type for {part.id}")
        if len(values) != len(set(values)):
            raise AnswerError(f"Duplicate options in {part.id}")
        if values == ("conflicting",):
            clean[part.id] = values
            continue
        if not set(values) <= set(part.option_ids):
            raise AnswerError(f"Invalid option for {part.id}: {values}")
        if part.kind == "single" and len(values) != 1:
            raise AnswerError(f"{part.id} takes exactly one option")
        if part.kind in ("multi", "count"):
            if not values:
                raise AnswerError(f"{part.id}: choose items, '{part.none_option}' or '{part.unknown_option}'")
            exclusive = {part.none_option, part.unknown_option} & set(values)
            if exclusive and len(values) > 1:
                raise AnswerError(f"{part.id}: '{exclusive.pop()}' cannot be combined")
        clean[part.id] = values
    return clean


def unknown_answer(question: Question) -> Answer:
    """The 'I don't know' answer for every part (used by demos and tests)."""
    result: Answer = {}
    for part in question.parts:
        if part.kind == "single":
            result[part.id] = (next(o for o in part.option_ids if o in ("unknown", "unsure")),)
        else:
            result[part.id] = (part.unknown_option,)
    return result


def age_band(age: int) -> str:
    if age < 40:
        return "lt40"
    return "from40to59" if age < 60 else "ge60"


# --------------------------------------------------------- free-text matching
@dataclass
class Match:
    option: str
    keyword: str
    start: int
    end: int
    assertion: str = "present"
    temporality: str = "unspecified"


@dataclass
class Interpretation:
    answer: Answer
    matches: dict[str, list[Match]] = field(default_factory=dict)
    unresolved: list[str] = field(default_factory=list)
    age: int | None = None
    method: str = "offline_keywords"
    model_observations: list[dict] = field(default_factory=list)

    @property
    def complete(self) -> bool:
        return not self.unresolved

    def as_dict(self) -> dict:
        return {
            "method": self.method,
            "answer": {k: list(v) for k, v in self.answer.items()},
            "unresolved_parts": self.unresolved,
            "age": self.age,
            "matches": {part: [m.__dict__ for m in found] for part, found in self.matches.items()},
            "model_observations": self.model_observations,
        }


_CLAUSE_BOUNDARY = r"[،,.؛;!?]|\b(?:ولی|اما|بلکه|but|however)\b"
_PAST = r"\b(?:دیروز|قبلا|پریروز|yesterday|previously|last (?:night|week))\b"
_MULTIPLE_EPISODES = r"\b(?:different (?:episodes|nights)|first (?:episode|night)|second (?:episode|night)|شب اول|شب دوم|حمله اول|حمله دوم|حمله‌های مختلف)\b"


def _local_cues(text: str, start: int, end: int) -> tuple[str, str]:
    """Conservative cues for a proposed reading, followed by human confirmation."""
    prefix = re.split(_CLAUSE_BOUNDARY, text[:start])[-1]
    tail = re.split(_CLAUSE_BOUNDARY, text[end:], maxsplit=1)[0]
    negative_before = re.search(
        r"\b(?:no|without|denies|denied|never|don't have|didn't have|did not have|does not have|not having)\s*$", prefix
    )
    negative_after = re.match(
        r"^\s*(?:(?:را|رو|هم|اصلا|اصلاً|هیچ|قلب)\s+)?(?:نه|نمی\s*|ندارم|نداشتم|نداره|نبود|نیست|نکردم|نشدم|نرفتم|نخوردم|نکشیدم)\b",
        tail,
    )
    assertion = "absent" if negative_before or negative_after else "present"
    time = "historical" if re.search(_PAST, prefix + " " + tail) else "unspecified"
    return assertion, time


def _find(text: str, part: Part) -> list[Match]:
    found: list[Match] = []
    for option in part.options:
        for keyword in option.keywords:
            key = normalise(keyword)
            if not key:
                continue
            for hit in re.finditer(re.escape(key), text):
                negatable = option.id not in (part.none_option, part.unknown_option)
                assertion, time = _local_cues(text, hit.start(), hit.end()) if negatable else ("present", "unspecified")
                if option.id == "caffeine" and not re.search(
                    r"(?:زیاد|چندین|چهار|پنج|[4-9]\s*(?:تا|فنجان|لیوان)|بیش از)", text
                ):
                    continue
                found.append(Match(option.id, keyword, hit.start(), hit.end(), assertion, time))
    # drop matches fully contained in a longer match of a different option
    kept = []
    for m in found:
        if not any(
            o is not m and o.start <= m.start and m.end <= o.end and (o.end - o.start) > (m.end - m.start)
            for o in found
        ):
            kept.append(m)
    return kept


def extract_age(text: str) -> int | None:
    norm = normalise(text)
    for hit in re.finditer(r"(?<!\d)(\d{1,3})(?!\d)", norm):
        value = int(hit.group(1))
        around = norm[max(0, hit.start() - 12) : hit.end() + 12]
        if 1 <= value <= 110 and ("سال" in around or "سن" in around or "year" in around or len(norm) < 12):
            return value
    words = norm.split()
    for i, word in enumerate(words):
        if word in _NUMBER_WORDS:
            value = _NUMBER_WORDS[word]
            if i + 2 < len(words) and words[i + 1] == "و" and words[i + 2] in _UNIT_WORDS:
                value += _UNIT_WORDS[words[i + 2]]
            return value
    return None


def _is_bare(text: str, words: tuple[str, ...]) -> bool:
    tokens = re.findall(r"[\w']+", text)
    return len(tokens) == 1 and tokens[0] in words


def interpret(question: Question, raw_text: str) -> Interpretation:
    text = normalise(raw_text)
    result = Interpretation(answer={})
    if question.id == "duration":
        duration = re.fullmatch(
            r"(?:حدود\s+|about\s+|approximately\s+)?(\d{1,4}(?:\.\d+)?)\s*"
            r"(ثانیه|دقیقه|ساعت|seconds?|minutes?|hours?)[.!؟]?",
            text,
        )
        if duration:
            amount, unit = duration.groups()
            multiplier = {"ثانیه": 1 / 60, "second": 1 / 60, "ساعت": 60, "hour": 60}.get(unit.rstrip("s"), 1)
            minutes = float(amount) * multiplier
            if minutes > 0:
                limits = ((2, "seconds"), (5, "two_to_five"), (30, "minutes"), (60, "thirty_to_sixty"))
                band = next((option for limit, option in limits if minutes < limit), "long")
                result.answer["length"] = (band,)
                result.matches["length"] = [Match(band, duration.group(), duration.start(), duration.end())]
                return result
    for part in question.parts:
        if part.age_field:
            age = extract_age(raw_text)
            result.age = age
            result.answer[part.id] = (age_band(age),) if age is not None else ("unknown",)
            if age is None:
                result.unresolved.append(part.id)
            continue
        matches = _find(text, part)
        result.matches[part.id] = matches
        contradictory = any(
            {m.assertion for m in matches if m.option == option and m.temporality == "unspecified"}
            == {"present", "absent"}
            for option in part.items
        )
        if contradictory:
            result.answer[part.id] = ("conflicting",)
            result.unresolved.append(part.id)
            continue
        if question.id == "panic_features" and re.search(_MULTIPLE_EPISODES, text):
            result.answer[part.id] = ("unknown",)
            result.unresolved.append(part.id)
            continue
        positive = [
            m
            for m in matches
            if m.assertion == "present" and (question.id != "panic_features" or m.temporality != "historical")
        ]
        chosen = list(dict.fromkeys(m.option for m in sorted(positive, key=lambda m: m.start)))
        if part.kind == "single":
            if question.id == "awareness" and "ongoing_confusion" in chosen:
                result.answer[part.id] = ("ongoing_confusion",)
                continue
            if question.id == "awareness" and set(chosen) == {"lost", "delayed_recovery"}:
                result.answer[part.id] = ("lost_delayed_recovery",)
                continue
            if chosen:
                score: dict[str, int] = {}
                for m in positive:
                    score[m.option] = score.get(m.option, 0) + (m.end - m.start)
                if len(score) > 1:
                    result.answer[part.id] = ("conflicting",)
                    result.unresolved.append(part.id)
                else:
                    result.answer[part.id] = (chosen[0],)
                continue
            yes, no = YES_NO.get((question.id, part.id), (None, None))
            if yes and _is_bare(text, _YES):
                result.answer[part.id] = (yes,)
            elif no and _is_bare(text, _NO):
                result.answer[part.id] = (no,)
            else:
                result.unresolved.append(part.id)
            continue
        items = [c for c in chosen if c not in (part.none_option, part.unknown_option)]
        if items:
            result.answer[part.id] = tuple(items)
        elif part.unknown_option in chosen:
            result.answer[part.id] = (part.unknown_option,)
        elif _is_bare(text, _NO) or (
            part.none_option in chosen and text in {normalise(k) for k in part.option(part.none_option).keywords}
        ):
            result.answer[part.id] = (part.none_option,)
        else:
            result.unresolved.append(part.id)
    return result
