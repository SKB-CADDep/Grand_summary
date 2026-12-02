from __future__ import annotations

from decimal import Decimal, InvalidOperation
from typing import Literal

CombineMode = Literal["and", "or"]
_EMPTY_MARKERS = {"", "—", "–", "-", "−", "none", "null"}


def combine_compare_targets(
    ordered_ids: list[str],
    current_id: str,
    selected_ids: list[str] | None,
    range_from: str | None,
    range_to: str | None,
    combine: str = "or",
) -> list[str]:
    """Sheets to compare against: checked tabs, a contiguous range, or both together.

    Текущая вкладка из сравнения исключается. Параметр combine сохранён для API
    и больше не меняет набор вкладок.
    """
    del combine
    known = set(ordered_ids)
    picked = {sheet_id for sheet_id in (selected_ids or []) if sheet_id in known and sheet_id != current_id}
    range_set: set[str] = set()
    has_range = bool(range_from and range_to and range_from in known and range_to in known)
    if has_range:
        start = ordered_ids.index(range_from)  # type: ignore[arg-type]
        end = ordered_ids.index(range_to)  # type: ignore[arg-type]
        if start > end:
            start, end = end, start
        range_set = {sheet_id for sheet_id in ordered_ids[start : end + 1] if sheet_id != current_id}

    want = picked | range_set
    return [sheet_id for sheet_id in ordered_ids if sheet_id in want]


def compare_text(value: str | None) -> str:
    text = str(value or "").replace("\xa0", " ").strip()
    if text.casefold() in _EMPTY_MARKERS:
        return ""
    return text


def _as_decimal(value: str) -> Decimal | None:
    raw = value.replace(" ", "").replace(",", ".")
    if raw.count(".") > 1:
        return None
    try:
        return Decimal(raw)
    except (InvalidOperation, ValueError):
        return None


def values_differ(left: str | None, right: str | None) -> bool:
    first = compare_text(left)
    second = compare_text(right)
    if first == second:
        return False
    left_number = _as_decimal(first)
    right_number = _as_decimal(second)
    if left_number is not None and right_number is not None:
        return left_number != right_number
    return True
