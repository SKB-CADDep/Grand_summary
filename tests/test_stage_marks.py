from src.services.stage_marks import (
    STAGE_MARK_KEY,
    compose_stage_mark,
    digits_allowed,
    normalize_stage_mark,
    parse_stage_mark,
    used_digits_for_base,
)


def test_compose_examples():
    assert compose_stage_mark("", "ВД") == "ВД"
    assert compose_stage_mark("Ч", "ВД") == "ЧВД"
    assert compose_stage_mark("Ч", "СД") == "ЧСД"
    assert compose_stage_mark("Ч", "НД") == "ЧНД"
    assert compose_stage_mark("", "СД") == "СД"
    assert compose_stage_mark("", "НД") == "НД"
    assert compose_stage_mark("Ц", "СД", "1") == "ЦСД-1"
    assert compose_stage_mark("Ц", "ВД", "", " (лев.)") == "ЦВД (лев.)"
    assert compose_stage_mark("Ц", "НД", "2", " (прав.)") == "ЦНД-2 (прав.)"


def test_digits_only_with_cylinder_prefix_on_sd_nd():
    assert not digits_allowed("", "ВД")
    assert not digits_allowed("Ч", "ВД")
    assert not digits_allowed("Ц", "ВД")
    assert digits_allowed("Ц", "СД")
    assert digits_allowed("Ц", "НД")
    assert not digits_allowed("Ц", "ВД")


def test_vd_cannot_take_digit():
    try:
        compose_stage_mark("", "ВД", "1")
        raise AssertionError("expected ValueError")
    except ValueError:
        pass
    try:
        compose_stage_mark("Ц", "ВД", "1")
        raise AssertionError("expected ValueError")
    except ValueError:
        pass
    try:
        compose_stage_mark("Ц", "СД", "3")
        raise AssertionError("expected ValueError")
    except ValueError:
        pass


def test_parse_roundtrip():
    for text in ("ЧВД", "ЦСД-1", "ЦВД (лев.)", "НД", "ЦНД-2 (прав.)"):
        assert normalize_stage_mark(text) == text
    assert normalize_stage_mark("ЦВД-1 (лев.)") == "ЦВД (лев.)"
    assert normalize_stage_mark("ЦНД-3 (прав.)") == "ЦНД (прав.)"


def test_used_digits_skip_current_column():
    used = used_digits_for_base("СД", {"s1": "ЦСД-1", "s2": "ЦСД-2"}, "s1")
    assert used == {"2"}
    assert STAGE_MARK_KEY == "stage_marks"
    parse_stage_mark("")
