import pytest

from trace_cad.engine.answers import AnswerError, extract_age, interpret, normalise, validate


def test_validation_rules(kb):
    q = kb.question("awareness")
    assert validate(q, {"state": "aware"}) == {"state": ("aware",)}
    with pytest.raises(AnswerError):
        validate(q, {"state": ["aware", "lost"]})
    with pytest.raises(AnswerError):
        validate(q, {"state": ["maybe"]})
    with pytest.raises(AnswerError):
        validate(q, {})
    multi = kb.question("cardiac_risk")
    with pytest.raises(AnswerError):
        validate(multi, {"risk": ["none", "structural"]})
    with pytest.raises(AnswerError):
        validate(multi, {"risk": []})


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("نه، از هوش نرفتم، فقط حس می‌کردم دارم غش می‌کنم", "aware"),
        ("آره واقعا بیهوش شدم و چیزی یادم نیست", "lost"),
        ("تنها بودم، مطمئن نیستم", "unsure"),
        ("هنوز گیجم", "ongoing_confusion"),
    ],
)
def test_awareness_free_text(kb, text, expected):
    reading = interpret(kb.question("awareness"), text)
    assert reading.answer["state"] == (expected,)


def test_bare_yes_cannot_choose_a_recovery_pattern(kb):
    assert "state" in interpret(kb.question("awareness"), "بله").unresolved


def test_negation_is_respected_in_checklists(kb):
    reading = interpret(kb.question("panic_features"), "یهو اومد، تپش نداشتم ولی عرق کرده بودم و می‌لرزیدم")
    assert reading.answer["onset"] == ("abrupt",)
    assert set(reading.answer["symptoms"]) == {"sweating", "trembling"}


def test_background_age_and_items(kb):
    reading = interpret(kb.question("background"), "۳۲ سالمه، روزی چهار تا قهوه می‌خورم، دارویی مصرف نمی‌کنم")
    assert reading.age == 32
    assert reading.answer["age"] == ("lt40",)
    assert reading.answer["conditions"] == ("caffeine",)


def test_bare_no_maps_to_none(kb):
    reading = interpret(kb.question("cardiac_risk"), "نه")
    assert reading.answer["risk"] == ("none",)


def test_family_history_detected_even_after_no(kb):
    reading = interpret(kb.question("cardiac_risk"), "نه، ولی داییم ۳۵ سالگی در خواب فوت کرد")
    assert reading.answer["risk"] == ("family_scd",)


def test_unparseable_text_is_unresolved(kb):
    reading = interpret(kb.question("awakening"), "سلام دکتر")
    assert "trigger" in reading.unresolved


def test_normalise_and_age_words():
    assert normalise("ي ك ۴۵") == "ی ک 45"
    assert extract_age("چهل و پنج سال دارم") == 45
    assert extract_age("تپش داشتم") is None
