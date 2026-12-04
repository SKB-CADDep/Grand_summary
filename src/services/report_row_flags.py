from __future__ import annotations

import json
from functools import lru_cache

from src.paths import templates_dir

_FLAGS_NAME = "report_row_flags.json"


@lru_cache(maxsize=1)
def report_row_flags() -> dict[str, dict]:
    path = templates_dir() / _FLAGS_NAME
    if not path.is_file():
        return {}
    payload = json.loads(path.read_text(encoding="utf-8"))
    return payload if isinstance(payload, dict) else {}


def flagged_parameter_keys(kind: str) -> set[str]:
    field = "flow" if kind in {"short", "flow"} else "blading"
    return {key for key, item in report_row_flags().items() if isinstance(item, dict) and item.get(field)}


@lru_cache(maxsize=1)
def group_export_tables() -> dict[str, int]:
    from src.catalog import parameters as catalog_parameters

    mapping: dict[str, int] = {}
    flags = report_row_flags()
    for item in catalog_parameters():
        key = str(item.get("key") or "")
        group = str(item.get("group") or "")
        table = (flags.get(key) or {}).get("table")
        if group and table in {1, 2} and group not in mapping:
            mapping[str(group)] = int(table)
    return mapping


def export_table_number(parameter: dict | None) -> int | None:
    item = parameter or {}
    key = str(item.get("key") or "")
    flags = report_row_flags().get(key) or {}
    table = flags.get("table")
    if table in {1, 2}:
        return int(table)
    group = str(item.get("group") or "")
    mapped = group_export_tables().get(group)
    return int(mapped) if mapped in {1, 2} else None
