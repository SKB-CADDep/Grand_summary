from __future__ import annotations

import re

STAGE_MARK_KEY = "stage_marks"
STAGE_MARK_LABEL = "Структурные обозначения ступеней"
STAGE_MARK_COMMENT = "Структурное обозначение ступени"
STAGE_MARK_PARAMETER = {
    "key": STAGE_MARK_KEY,
    "excel_row": 0,
    "label": STAGE_MARK_LABEL,
    "label_raw": STAGE_MARK_LABEL,
    "group": STAGE_MARK_KEY,
    "indent": 0,
    "row_kind": "stage_mark",
    "unit": None,
    "order": -1,
}

BASES = ("ВД", "СД", "НД")
PREFIXES = ("", "Ч", "Ц")
DIGITS = ("1", "2")
SIDES = ("", " (лев.)", " (прав.)")

_PATTERN = re.compile(
    r"^(?P<prefix>Ч|Ц)?(?P<base>ВД|СД|НД)(?:-(?P<digit>[1-3]))?(?P<side> \((?:лев|прав)\.\))?$"
)


def is_stage_mark_param(param: dict | None) -> bool:
    return bool(param) and (param.get("key") == STAGE_MARK_KEY or param.get("row_kind") == "stage_mark")


def is_stage_column(column: dict | None) -> bool:
    kind = (column or {}).get("kind")
    return kind in {None, "", "stage"}


def parse_stage_mark(text: str | None) -> dict[str, str]:
    value = (text or "").strip()
    if not value:
        return {"prefix": "", "base": "", "digit": "", "side": ""}
    match = _PATTERN.fullmatch(value)
    if not match:
        raise ValueError("Некорректное обозначение ступени")
    parts = {
        "prefix": match.group("prefix") or "",
        "base": match.group("base") or "",
        "digit": match.group("digit") or "",
        "side": match.group("side") or "",
    }
    if not digits_allowed(parts["prefix"], parts["base"]) or parts["digit"] not in DIGITS:
        parts["digit"] = ""
    _validate_parts(parts)
    return parts


def compose_stage_mark(prefix: str = "", base: str = "", digit: str = "", side: str = "") -> str:
    parts = {
        "prefix": prefix or "",
        "base": base or "",
        "digit": (digit or "").strip(),
        "side": side or "",
    }
    if not parts["base"]:
        return ""
    _validate_parts(parts)
    text = f"{parts['prefix']}{parts['base']}"
    if parts["digit"]:
        text += f"-{parts['digit']}"
    if parts["side"]:
        text += parts["side"] if parts["side"].startswith(" ") else f" {parts['side']}"
    return text


def digits_allowed(prefix: str, base: str) -> bool:
    return prefix == "Ц" and base in {"СД", "НД"}


def used_digits_for_base(base: str, marks: dict[str, str], current_column: str | None = None) -> set[str]:
    used: set[str] = set()
    if not base:
        return used
    for column_key, value in marks.items():
        if current_column and column_key == current_column:
            continue
        try:
            parts = parse_stage_mark(value)
        except ValueError:
            continue
        if parts["base"] == base and parts["digit"]:
            used.add(parts["digit"])
    return used


def normalize_stage_mark(text: str | None) -> str:
    value = (text or "").strip()
    if not value:
        return ""
    parts = parse_stage_mark(value)
    return compose_stage_mark(**parts)


def ensure_stage_mark_row(parameters: list[dict]) -> list[dict]:
    if any(item.get("key") == STAGE_MARK_KEY for item in parameters):
        return parameters
    return [dict(STAGE_MARK_PARAMETER), *parameters]


def _validate_parts(parts: dict[str, str]) -> None:
    prefix = parts.get("prefix") or ""
    base = parts.get("base") or ""
    digit = parts.get("digit") or ""
    side = parts.get("side") or ""
    if prefix not in PREFIXES:
        raise ValueError("Некорректный префикс обозначения ступени")
    if not base:
        if digit or side or prefix:
            raise ValueError("Сначала выберите основу: ВД, СД или НД")
        return
    if base not in BASES:
        raise ValueError("Основа обозначения должна быть ВД, СД или НД")
    if digit and not digits_allowed(prefix, base):
        raise ValueError("Номер цилиндра доступен только для СД и НД с префиксом «Ц»; у ВД номера нет")
    if digit and digit not in DIGITS:
        raise ValueError("Номер цилиндра может быть 1 или 2")
    if side and side not in SIDES:
        raise ValueError("Сторона указывается как (лев.) или (прав.)")
