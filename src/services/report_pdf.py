from __future__ import annotations

from io import BytesIO
from pathlib import Path
from xml.sax.saxutils import escape

from reportlab.lib import colors
from reportlab.lib.enums import TA_LEFT
from reportlab.lib.pagesizes import A3, landscape
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import mm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

from src.services.report_generation import (
    HEADER_FILL,
    REPORT_NOTE_NAME,
    REPORT_NOTE_UNIT,
    _column_chunks,
    _column_widths,
    _display,
    _table_caption,
)

_HEADER = colors.HexColor(f"#{HEADER_FILL}")
_LINE = colors.HexColor("#000000")
_TIMES = "Times-Roman"
_TIMES_BOLD = "Times-Bold"


def _register_times() -> None:
    global _TIMES, _TIMES_BOLD
    try:
        regular = Path(r"C:\Windows\Fonts\times.ttf")
        bold = Path(r"C:\Windows\Fonts\timesbd.ttf")
        if regular.is_file():
            if "TimesNewRoman" not in pdfmetrics.getRegisteredFontNames():
                pdfmetrics.registerFont(TTFont("TimesNewRoman", str(regular)))
            _TIMES = "TimesNewRoman"
        if bold.is_file():
            if "TimesNewRoman-Bold" not in pdfmetrics.getRegisteredFontNames():
                pdfmetrics.registerFont(TTFont("TimesNewRoman-Bold", str(bold)))
            _TIMES_BOLD = "TimesNewRoman-Bold"
    except Exception:
        _TIMES = "Times-Roman"
        _TIMES_BOLD = "Times-Bold"


def _twips_to_pt(value: int) -> float:
    return value / 20.0


def _pdf_text(value: object) -> str:
    return escape(str(value or "")).replace("\n", "<br/>")


def _note_suffix(numbers: list[int] | None) -> str:
    if not numbers:
        return ""
    parts = []
    for number in numbers:
        parts.append(f"*<super>{int(number)}</super>")
    return "".join(parts)


def render_id_table_pdf(payload: dict) -> bytes:
    _register_times()
    buffer = BytesIO()
    page = landscape(A3)
    document = SimpleDocTemplate(
        buffer,
        pagesize=page,
        leftMargin=8.5 * mm,
        rightMargin=8.5 * mm,
        topMargin=18 * mm,
        bottomMargin=10 * mm,
        title="Отчёт ИД",
    )
    caption_style = ParagraphStyle(
        "ReportCaption",
        fontName=_TIMES,
        fontSize=12,
        leading=16,
        alignment=TA_LEFT,
        spaceAfter=6,
    )
    cell_style = ParagraphStyle(
        "ReportCell",
        fontName=_TIMES,
        fontSize=9,
        leading=11,
        alignment=TA_LEFT,
    )
    name_style = ParagraphStyle(
        "ReportName",
        fontName=_TIMES,
        fontSize=9,
        leading=11,
        alignment=TA_LEFT,
    )
    note_style = ParagraphStyle(
        "ReportNote",
        fontName=_TIMES,
        fontSize=10,
        leading=13,
        alignment=TA_LEFT,
        spaceAfter=2,
    )
    story = []
    columns = payload["columns"]
    cells = payload["cells"]
    notes_by_cell = payload["notes_by_cell"]
    for index, table in enumerate(payload["tables"]):
        for chunk_index, chunk in enumerate(_column_chunks(columns)):
            caption = (
                _table_caption(payload["object"], table["number"], payload["stage_marks"])
                if chunk_index == 0
                else f"Продолжение таблицы {table['number']}"
            )
            if index or chunk_index:
                story.append(Spacer(1, 12))
            story.append(Paragraph(_pdf_text(caption), caption_style))
            story.append(_pdf_data_table(table, chunk, cells, notes_by_cell, cell_style, name_style))
    notes = payload.get("exported_notes") or []
    if notes:
        story.append(Spacer(1, 10))
        story.append(Paragraph("Примечания", note_style))
        for note in notes:
            story.append(Paragraph(_pdf_text(f"*{note['number']} {note['text']}"), note_style))
    appendix = payload.get("appendix_title") or ""

    def _draw_header(canvas, _doc) -> None:
        if not appendix:
            return
        canvas.saveState()
        canvas.setFont(_TIMES, 11)
        canvas.drawRightString(page[0] - 8.5 * mm, page[1] - 12 * mm, appendix)
        canvas.restoreState()

    document.build(story, onFirstPage=_draw_header, onLaterPages=_draw_header)
    return buffer.getvalue()


def _pdf_data_table(table: dict, columns: list[dict], cells: dict, notes_by_cell: dict, cell_style, name_style):
    widths = [_twips_to_pt(value) for value in _column_widths(len(columns))]
    header = ["Наименование параметра", "Обозначение", "Ед. изм."] + [column.get("label") or column["key"] for column in columns]
    data = [[Paragraph(_pdf_text(item), cell_style) for item in header]]
    spans = []
    header_rows = {0}
    for row_index, (frozen, parameter) in enumerate(zip(table["frozen_rows"], table["parameters"]), start=1):
        key = parameter.get("key") or ""
        section_row = parameter.get("row_kind") in {"section", "stage_mark"}
        if section_row:
            header_rows.add(row_index)
        name = f"{_pdf_text(frozen[0])}{_note_suffix(notes_by_cell.get((key, REPORT_NOTE_NAME)))}"
        row = [
            Paragraph(name, name_style),
            Paragraph(_pdf_text(frozen[1]), cell_style),
            Paragraph(
                f"{_pdf_text(frozen[2])}{_note_suffix(notes_by_cell.get((key, REPORT_NOTE_UNIT)))}",
                cell_style,
            ),
        ]
        for column in columns:
            if section_row:
                row.append(Paragraph("", cell_style))
                continue
            cell = cells.get((parameter["key"], column["key"]))
            text = _display(cell) if cell else ""
            row.append(
                Paragraph(
                    f"{_pdf_text(text)}{_note_suffix(notes_by_cell.get((parameter['key'], column['key'])))}",
                    cell_style,
                )
            )
        data.append(row)
        if parameter.get("row_kind") == "stage_mark":
            spans.append(("SPAN", (0, row_index), (2, row_index)))
    commands = [
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("GRID", (0, 0), (-1, -1), 0.4, _LINE),
        ("LEFTPADDING", (0, 0), (-1, -1), 3),
        ("RIGHTPADDING", (0, 0), (-1, -1), 3),
        ("TOPPADDING", (0, 0), (-1, -1), 2),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 2),
    ]
    for row_index in header_rows:
        commands.append(("BACKGROUND", (0, row_index), (-1, row_index), _HEADER))
    commands.extend(spans)
    flow = Table(data, colWidths=widths, repeatRows=1)
    flow.setStyle(TableStyle(commands))
    return flow
