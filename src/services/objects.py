from __future__ import annotations

import json
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from sqlalchemy.orm import Session

from backend.models import Cell, ObjectItem, Workbook
from src.paths import objects_database_dir, objects_database_path


class ObjectCatalogError(ValueError):
    pass


def _text(value: Any) -> str:
    return "" if value is None else str(value).strip()


def _record_name(record: dict[str, Any]) -> str:
    return (
        f"{_text(record.get('station_name'))} (ст.{_text(record.get('station_number'))}) "
        f"{_text(record.get('turbine_name'))} (зав.{_text(record.get('factory_number'))})"
    )


def _catalog_files() -> list[Path]:
    path = objects_database_path()
    if path.is_file():
        return [path]
    folder = objects_database_dir()
    if folder.is_dir():
        return sorted(item for item in folder.glob("*.json") if item.is_file())
    return []


def _records_from_file(path: Path) -> list[dict[str, Any]]:
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise ObjectCatalogError(f"Не удалось прочитать каталог объектов {path}: {exc}") from exc
    if isinstance(payload, list):
        records = payload
    elif isinstance(payload, dict):
        records = [payload]
    else:
        raise ObjectCatalogError(f"Файл каталога объектов должен содержать JSON-массив или объект: {path}")
    for record in records:
        if not isinstance(record, dict) or record.get("ID_projects") is None:
            raise ObjectCatalogError(f"В каталоге найдена запись без ID_projects: {path}")
    return records


def read_object_catalog() -> list[dict[str, Any]]:
    files = _catalog_files()
    if not files:
        path = objects_database_path()
        folder = objects_database_dir()
        raise ObjectCatalogError(f"Каталог объектов не найден: {path} (папка {folder})")
    records: list[dict[str, Any]] = []
    for path in files:
        records.extend(_records_from_file(path))
    return records


def _local_object(session: Session, record: dict[str, Any]) -> ObjectItem:
    external_id = _text(record.get("ID_projects"))
    item = (
        session.query(ObjectItem)
        .filter(ObjectItem.external_id == external_id)
        .order_by(ObjectItem.created_at, ObjectItem.id)
        .first()
    )
    if item is None:
        item = ObjectItem(id=str(uuid.uuid4()), external_id=external_id, name=_record_name(record))
        session.add(item)
    item.name = _record_name(record)
    item.station = _text(record.get("station_name")) or None
    item.turbine = _text(record.get("turbine_name")) or None
    item.cylinder = None
    item.status = "active"
    return item


def list_objects(session: Session) -> list[ObjectItem]:
    catalog = read_object_catalog()
    items = [_local_object(session, record) for record in catalog]
    session.flush()
    return sorted(items, key=lambda item: item.name.casefold())


def get_object(session: Session, object_id: str) -> ObjectItem | None:
    return session.get(ObjectItem, object_id)


def _next_project_id(records: list[dict[str, Any]], session: Session) -> str:
    ids = {_text(record.get("ID_projects")) for record in records}
    for item in session.query(ObjectItem.external_id).all():
        if item[0]:
            ids.add(_text(item[0]))
    numeric_ids = [int(value) for value in ids if value.isdecimal()]
    candidate = max(numeric_ids, default=0) + 1
    while str(candidate) in ids:
        candidate += 1
    return str(candidate)


def create_object(
    session: Session,
    *,
    factory_number: str,
    turbine_name: str,
    station_name: str,
    station_number: str,
    series_turbines: str,
    kind: str,
    updated_by: str,
) -> ObjectItem:
    records = read_object_catalog()
    project_id = _next_project_id(records, session)
    record = {
        "ID_projects": project_id,
        "factory_number": factory_number.strip(),
        "turbine_name": turbine_name.strip(),
        "station_name": station_name.strip(),
        "station_number": station_number.strip(),
        "series_turbines": series_turbines.strip(),
        "kind": kind.strip(),
        "hidden": False,
        "object_version": 1,
        "updated_by": updated_by,
        "updated_at": datetime.now(timezone.utc).isoformat(),
    }
    return _local_object(session, record)


def workbook_for_object(session: Session, object_id: str) -> Workbook | None:
    item = session.get(ObjectItem, object_id)
    object_ids = [object_id]
    if item is not None and item.external_id:
        object_ids = [
            row[0]
            for row in session.query(ObjectItem.id).filter(ObjectItem.external_id == item.external_id).all()
        ]
        if object_id not in object_ids:
            object_ids.insert(0, object_id)
    return (
        session.query(Workbook)
        .filter(Workbook.object_id.in_(object_ids), Workbook.parent_workbook_id.is_(None))
        .order_by(Workbook.created_at.desc())
        .first()
    )


def last_editor_for_workbook(session: Session, workbook: Workbook) -> str | None:
    sheet_ids = [workbook.id, *[sheet.id for sheet in workbook.sheets]]
    row = (
        session.query(Cell.updated_by)
        .filter(
            Cell.workbook_id.in_(sheet_ids),
            Cell.updated_by.is_not(None),
            Cell.updated_at.is_not(None),
        )
        .order_by(Cell.updated_at.desc())
        .first()
    )
    return row[0] if row else None
