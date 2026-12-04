from __future__ import annotations

import json
from datetime import datetime, timezone

from sqlalchemy.orm import Session

from backend.models import SavedReport, Workbook
from src.services.workbooks import _new_id, list_sheet_workbooks


def _as_list(raw: str | None) -> list:
    try:
        data = json.loads(raw or "[]")
    except json.JSONDecodeError:
        return []
    return data if isinstance(data, list) else []


def _dump(payload) -> str:
    return json.dumps(payload, ensure_ascii=False)


def _root(workbook: Workbook) -> Workbook:
    return workbook.parent or workbook


def saved_report_payload(item: SavedReport) -> dict:
    return {
        "id": item.id,
        "root_workbook_id": item.root_workbook_id,
        "sheet_id": item.sheet_id,
        "name": item.name,
        "report_type": item.report_type,
        "parameter_keys": [str(key) for key in _as_list(item.parameter_keys_json) if key],
        "column_keys": [str(key) for key in _as_list(item.column_keys_json) if key],
        "notes": [row for row in _as_list(item.notes_json) if isinstance(row, dict)],
        "created_at": item.created_at,
        "updated_at": item.updated_at,
        "created_by": item.created_by or "",
    }


def list_saved_reports(session: Session, workbook: Workbook) -> list[dict]:
    root = _root(workbook)
    items = (
        session.query(SavedReport)
        .filter(SavedReport.root_workbook_id == root.id)
        .order_by(SavedReport.updated_at.desc(), SavedReport.created_at.desc())
        .all()
    )
    return [saved_report_payload(item) for item in items]


def get_saved_report(session: Session, workbook: Workbook, report_id: str) -> SavedReport | None:
    root = _root(workbook)
    return (
        session.query(SavedReport)
        .filter(SavedReport.id == report_id, SavedReport.root_workbook_id == root.id)
        .first()
    )


def _sheet_in_project(session: Session, workbook: Workbook, sheet_id: str) -> Workbook:
    sheets = list_sheet_workbooks(session, workbook)
    match = next((item for item in sheets if item.id == sheet_id), None)
    if match is None:
        raise ValueError("Лист не найден в проекте")
    return match


def create_saved_report(
    session: Session,
    workbook: Workbook,
    name: str,
    sheet_id: str,
    report_type: str,
    parameter_keys: list[str],
    column_keys: list[str],
    notes: list[dict],
    username: str,
) -> dict:
    cleaned = (name or "").strip()
    if not cleaned:
        raise ValueError("Введите название отчёта")
    sheet = _sheet_in_project(session, workbook, sheet_id)
    now = datetime.now(timezone.utc)
    item = SavedReport(
        id=_new_id(),
        root_workbook_id=_root(workbook).id,
        sheet_id=sheet.id,
        name=cleaned[:255],
        report_type=str(report_type or "custom").strip().casefold() or "custom",
        parameter_keys_json=_dump([str(key) for key in parameter_keys if key]),
        column_keys_json=_dump([str(key) for key in column_keys if key]),
        notes_json=_dump([row for row in notes if isinstance(row, dict)]),
        created_at=now,
        updated_at=now,
        created_by=username,
    )
    session.add(item)
    session.flush()
    return saved_report_payload(item)


def update_saved_report(
    session: Session,
    workbook: Workbook,
    report_id: str,
    *,
    name: str | None = None,
    report_type: str | None = None,
    parameter_keys: list[str] | None = None,
    column_keys: list[str] | None = None,
    notes: list[dict] | None = None,
) -> dict:
    item = get_saved_report(session, workbook, report_id)
    if item is None:
        raise ValueError("Сохранённый отчёт не найден")
    if name is not None:
        cleaned = name.strip()
        if not cleaned:
            raise ValueError("Введите название отчёта")
        item.name = cleaned[:255]
    if report_type is not None:
        item.report_type = str(report_type).strip().casefold() or "custom"
    if parameter_keys is not None:
        item.parameter_keys_json = _dump([str(key) for key in parameter_keys if key])
    if column_keys is not None:
        item.column_keys_json = _dump([str(key) for key in column_keys if key])
    if notes is not None:
        item.notes_json = _dump([row for row in notes if isinstance(row, dict)])
    item.updated_at = datetime.now(timezone.utc)
    session.flush()
    return saved_report_payload(item)
