from __future__ import annotations

from PyQt6.QtCore import QPoint, QRect, Qt, pyqtSignal
from PyQt6.QtGui import QBrush, QColor, QFont, QMouseEvent, QPainter
from PyQt6.QtWidgets import (
    QAbstractItemView,
    QComboBox,
    QDialog,
    QHBoxLayout,
    QHeaderView,
    QInputDialog,
    QLabel,
    QMenu,
    QPushButton,
    QStyledItemDelegate,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from desktop.ui.style import COMPUTED, CONFIRMED, DRAFT, HEADER_BG, PARAM_BG, SECTION_BG, UNIFIED, configure_independent_window
from src.services.report_generation import REPORT_NOTE_NAME, REPORT_NOTE_UNIT, format_cell_with_notes
from src.services.report_row_flags import flagged_parameter_keys

HEADER_LINE = QColor("#d9e3f0")
HEADER_TEXT = QColor("#263238")
INCLUDED_BG = QColor("#62d987")
INCLUDED_BD = QColor("#27934a")
INCLUDED_FG = QColor("#174d2b")
EXCLUDED_BG = QColor("#f3f5f8")
EXCLUDED_BD = QColor("#dfe4eb")
EXCLUDED_FG = QColor("#748094")
DIM = QColor("#9aa5b4")


_COLUMN_GROUP_TITLES = {
    "stage": "Ступени",
    "pku": "ПКУ",
    "zku": "ЗКУ",
    "eku": "ЭКУ",
}


def column_kind(column: dict | None) -> str:
    item = column or {}
    kind = str(item.get("kind") or "").strip().casefold()
    if kind == "eku":
        return "zku"
    if kind in {"stage", "pku", "zku"}:
        return kind
    label = str(item.get("label") or "")
    folded = label.casefold()
    if "пку" in folded:
        return "pku"
    if "эку" in folded or "зку" in folded:
        return "zku"
    return kind or "other"


def is_report_stage_column(column: dict | None) -> bool:
    return column_kind(column) == "stage"


def is_chamber_column(column: dict | None) -> bool:
    return column_kind(column) in {"pku", "zku"}


def column_by_key(columns: list[dict], key: str | None) -> dict | None:
    return next((item for item in columns if item.get("key") == key), None)


def _saved_change(cell: dict) -> bool:
    if (cell.get("status") or "") == "draft":
        return False
    if cell.get("excel_highlight"):
        return True
    return (cell.get("status") or "") in {"confirmed", "triangle"}


def section_descendants(parameters: list[dict]) -> dict[str, list[str]]:
    sections = [index for index, param in enumerate(parameters) if param.get("row_kind") == "section"]
    ends: dict[int, int] = {}
    for position, index in enumerate(sections):
        indent = int(parameters[index].get("indent") or 0)
        end = len(parameters)
        for next_index in sections[position + 1 :]:
            if int(parameters[next_index].get("indent") or 0) <= indent:
                end = next_index
                break
        ends[index] = end
    for index in sections:
        indent = int(parameters[index].get("indent") or 0)
        if any(parameters[row].get("row_kind") != "section" for row in range(index + 1, ends[index])):
            continue
        cursor = ends[index]
        while cursor < len(parameters) and parameters[cursor].get("row_kind") == "section":
            if int(parameters[cursor].get("indent") or 0) != indent:
                break
            next_end = ends[cursor]
            if not any(parameters[row].get("row_kind") != "section" for row in range(cursor + 1, next_end)):
                break
            ends[index] = next_end
            cursor = next_end
    return {
        parameters[index]["key"]: [
            parameters[row]["key"]
            for row in range(index + 1, ends[index])
            if parameters[row].get("row_kind") != "section"
        ]
        for index in sections
    }


def column_groups(columns: list[dict]) -> list[dict]:
    groups: list[dict] = []
    for offset, column in enumerate(columns):
        kind = column_kind(column)
        if not groups or groups[-1]["kind"] != kind:
            title = _COLUMN_GROUP_TITLES.get(kind, "Столбцы")
            if kind == "zku" and "эку" in str(column.get("label") or "").casefold():
                title = "ЭКУ"
            groups.append(
                {
                    "kind": kind,
                    "title": title,
                    "start": offset,
                    "keys": [],
                }
            )
        groups[-1]["keys"].append(column.get("key"))
    return groups


def stage_column_keys(columns: list[dict]) -> list[str]:
    return [str(item.get("key") or "") for item in columns if is_report_stage_column(item) and item.get("key")]


def included_report_selection(catalog: dict | None, cells: list[dict] | None, report_type: str) -> tuple[set[str], set[str]]:
    catalog = catalog or {}
    parameters = [item for item in catalog.get("parameters") or [] if item.get("row_kind") == "editable" and item.get("key")]
    columns = [item for item in catalog.get("columns") or [] if item.get("key")]
    kind = (report_type or "custom").strip().casefold()
    if kind in {"full", "blading"}:
        flagged = flagged_parameter_keys("blading")
        return (
            {item["key"] for item in parameters if item["key"] in flagged},
            {item["key"] for item in columns if is_report_stage_column(item)},
        )
    if kind in {"short", "flow"}:
        flagged = flagged_parameter_keys("flow")
        return (
            {item["key"] for item in parameters if item["key"] in flagged},
            {item["key"] for item in columns if is_report_stage_column(item)},
        )
    param_keys = {item["key"] for item in parameters}
    col_keys = {item["key"] for item in columns}
    saved = [cell for cell in (cells or []) if _saved_change(cell)]
    return (
        {cell.get("parameter_key") for cell in saved if cell.get("parameter_key") in param_keys},
        {
            cell.get("column_key")
            for cell in saved
            if cell.get("column_key") in col_keys
            and is_report_stage_column(column_by_key(columns, cell.get("column_key")))
        },
    )


def ordered_report_keys(catalog: dict | None, included_params: set[str], included_cols: set[str]) -> tuple[list[str], list[str]]:
    catalog = catalog or {}
    params = [item["key"] for item in catalog.get("parameters") or [] if item.get("key") in included_params]
    cols = [item["key"] for item in catalog.get("columns") or [] if item.get("key") in included_cols]
    return params, cols


def inclusion_state(keys: list[str], included: set[str]) -> str:
    if not keys:
        return "none"
    selected = sum(1 for key in keys if key in included)
    if selected == 0:
        return "none"
    if selected == len(keys):
        return "all"
    return "partial"


def _param_label(param: dict) -> str:
    label = param.get("label") or ""
    unit = param.get("unit") or ""
    if unit and label.endswith(f", {unit}"):
        return label[: -len(unit) - 2].strip()
    return label


def _status_brush(cell: dict | None, row_kind: str) -> QBrush | None:
    if row_kind != "editable":
        return QBrush(QColor(COMPUTED))
    if not cell:
        return None
    if cell.get("locked"):
        return QBrush(QColor(COMPUTED))
    if cell.get("unified"):
        return QBrush(QColor(UNIFIED))
    status = cell.get("status") or "empty"
    if status == "draft":
        return QBrush(QColor(DRAFT))
    if status == "confirmed":
        return QBrush(QColor(CONFIRMED))
    if status == "computed":
        return QBrush(QColor(COMPUTED))
    return None


class PreviewHeader(QHeaderView):
    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(Qt.Orientation.Horizontal, parent)
        self.setDefaultAlignment(Qt.AlignmentFlag.AlignCenter)
        self.setHighlightSections(False)

    def sizeHint(self):  # noqa: N802
        hint = super().sizeHint()
        hint.setHeight(max(44, hint.height() * 2))
        return hint

    def paintSection(self, painter: QPainter, rect: QRect, logicalIndex: int) -> None:  # noqa: N802
        painter.save()
        painter.fillRect(rect, QColor(HEADER_BG))
        painter.setPen(HEADER_LINE)
        painter.drawRect(rect.adjusted(0, 0, -1, -1))
        font = QFont(painter.font())
        font.setBold(True)
        font.setPointSize(10)
        painter.setFont(font)
        painter.setPen(HEADER_TEXT)
        model = self.model()
        text = str(model.headerData(logicalIndex, self.orientation()) or "") if model else ""
        if logicalIndex == 0:
            painter.drawText(
                rect.adjusted(8, 2, -8, -2),
                Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignLeft,
                text,
            )
        elif logicalIndex == 1:
            painter.drawText(rect.adjusted(4, 2, -4, -2), Qt.AlignmentFlag.AlignCenter, text)
        else:
            bottom = QRect(rect.left(), rect.top() + rect.height() // 2, rect.width(), rect.height() - rect.height() // 2)
            painter.drawText(bottom, Qt.AlignmentFlag.AlignCenter, text)
        painter.restore()

    def paintEvent(self, event) -> None:  # noqa: N802
        super().paintEvent(event)
        if self.count() <= 2:
            return
        first = self.sectionViewportPosition(2)
        last_index = self.count() - 1
        last = self.sectionViewportPosition(last_index) + self.sectionSize(last_index)
        top = QRect(first, 0, max(0, last - first), self.height() // 2)
        painter = QPainter(self.viewport())
        painter.fillRect(top, QColor("#f3f7fc"))
        painter.setPen(HEADER_LINE)
        painter.drawRect(top.adjusted(0, 0, -1, -1))
        font = QFont(painter.font())
        font.setBold(True)
        font.setPointSize(10)
        painter.setFont(font)
        painter.setPen(HEADER_TEXT)
        painter.drawText(top, Qt.AlignmentFlag.AlignCenter, "Ступени")


class _PreviewNameDelegate(QStyledItemDelegate):
    def paint(self, painter: QPainter, option, index) -> None:  # noqa: N802
        indent = int(index.data(Qt.ItemDataRole.UserRole) or 0)
        option.rect = option.rect.adjusted(6 + max(0, indent) * 14, 2, -6, -2)
        super().paint(painter, option, index)


class _ReportPreviewDialog(QDialog):
    pass


class ReportHeader(QHeaderView):
    column_toggle_requested = pyqtSignal(int)
    column_group_toggle_requested = pyqtSignal(int)
    table_toggle_requested = pyqtSignal()

    def __init__(self, table: "ReportPage") -> None:
        super().__init__(Qt.Orientation.Horizontal, table.table if hasattr(table, "table") else None)
        self._page = table
        self.setDefaultAlignment(Qt.AlignmentFlag.AlignCenter)
        self.setHighlightSections(False)
        self.setSectionsClickable(False)
        self.setSectionsMovable(False)

    def sizeHint(self):  # noqa: N802
        hint = super().sizeHint()
        hint.setHeight(max(78, hint.height() * 3))
        return hint

    def _group_title_height(self, rect: QRect) -> int:
        return max(24, rect.height() // 3)

    def _column_band(self, rect: QRect) -> QRect:
        top = self._group_title_height(rect)
        return QRect(rect.left(), rect.top() + top, rect.width(), max(0, rect.height() - top))

    def paintSection(self, painter: QPainter, rect: QRect, logicalIndex: int) -> None:  # noqa: N802
        painter.save()
        painter.fillRect(rect, QColor(HEADER_BG))
        painter.setPen(HEADER_LINE)
        painter.drawRect(rect.adjusted(0, 0, -1, -1))
        font = QFont(painter.font())
        font.setBold(True)
        font.setPointSize(10)
        painter.setFont(font)
        painter.setPen(HEADER_TEXT)
        model = self.model()
        text = str(model.headerData(logicalIndex, self.orientation()) or "") if model else ""
        if logicalIndex == 0:
            band_height = self._group_title_height(rect)
            mark = QRect(rect.center().x() - 11, max(2, band_height // 2 - 11), 22, 22)
            self._paint_mark(painter, mark, self._rows_state())
            painter.restore()
            return
        if logicalIndex < 3:
            painter.drawText(rect.adjusted(4, 2, -4, -2), Qt.AlignmentFlag.AlignCenter | Qt.TextFlag.TextWordWrap, text)
            painter.restore()
            return
        band = self._column_band(rect)
        painter.save()
        painter.setClipRect(band)
        mark = self._column_mark_rect(rect)
        columns = (self._page._catalog or {}).get("columns") or []
        key = columns[logicalIndex - 3].get("key") if logicalIndex - 3 < len(columns) else None
        included = bool(key and key in self._page._included_cols)
        self._paint_mark(painter, mark, "all" if included else "none")
        label = QRect(band.left(), mark.bottom(), band.width(), max(16, band.bottom() - mark.bottom()))
        painter.setPen(HEADER_TEXT)
        painter.drawText(label, Qt.AlignmentFlag.AlignHCenter | Qt.AlignmentFlag.AlignTop, text)
        painter.restore()
        painter.restore()

    def _column_mark_rect(self, section_rect: QRect) -> QRect:
        band = self._column_band(section_rect)
        return QRect(band.center().x() - 11, band.top() + 2, 22, 22)

    def _group_band(self, group: dict) -> QRect | None:
        start = 3 + group["start"]
        end = start + len(group["keys"]) - 1
        if end >= self.count() or start < 0:
            return None
        left = self.sectionViewportPosition(start)
        right = self.sectionViewportPosition(end) + self.sectionSize(end)
        return QRect(left, 0, max(0, right - left), self._group_title_height(self.rect()))

    def _group_mark_rect(self, group: dict) -> QRect | None:
        if group.get("kind") not in {"stage", "pku", "zku"}:
            return None
        top = self._group_band(group)
        if top is None:
            return None
        return QRect(top.left() + 4, top.center().y() - 11, 22, 22)

    def paintEvent(self, event) -> None:  # noqa: N802
        super().paintEvent(event)
        groups = column_groups((self._page._catalog or {}).get("columns") or [])
        if not groups:
            return
        painter = QPainter(self.viewport())
        font = QFont(painter.font())
        font.setBold(True)
        font.setPointSize(10)
        painter.setFont(font)
        for group in groups:
            top = self._group_band(group)
            if top is None:
                continue
            painter.fillRect(top, QColor(HEADER_BG))
            painter.setPen(HEADER_LINE)
            painter.drawRect(top.adjusted(0, 0, -1, -1))
            mark = self._group_mark_rect(group)
            if mark is not None:
                state = inclusion_state(group["keys"], self._page._included_cols)
                self._paint_mark(painter, mark, state)
                painter.setPen(HEADER_TEXT)
                painter.drawText(top.adjusted(30, 0, -4, 0), Qt.AlignmentFlag.AlignCenter, group["title"])
            else:
                painter.setPen(HEADER_TEXT)
                painter.drawText(top, Qt.AlignmentFlag.AlignCenter, group["title"])

    def _rows_state(self) -> str:
        keys = [
            item.get("key") or ""
            for item in (self._page._catalog or {}).get("parameters") or []
            if item.get("row_kind") == "editable" and item.get("key")
        ]
        return inclusion_state(keys, self._page._included_params)

    def _paint_mark(self, painter: QPainter, mark: QRect, state: str) -> None:
        included = state == "all"
        box = QRect(mark.center().x() - 11, mark.center().y() - 11, 22, 22)
        painter.setBrush(QBrush(INCLUDED_BG if included else EXCLUDED_BG))
        painter.setPen(INCLUDED_BD if included else EXCLUDED_BD)
        painter.drawRoundedRect(box, 6, 6)
        painter.setPen(INCLUDED_FG if included else EXCLUDED_FG)
        painter.drawText(box, Qt.AlignmentFlag.AlignCenter, "+" if included else ("±" if state == "partial" else "−"))

    def _section_rect(self, index: int) -> QRect:
        return QRect(self.sectionViewportPosition(index), 0, self.sectionSize(index), self.height())

    def _hit_header(self, pos) -> tuple:
        index = self.logicalIndexAt(pos)
        if index == 0:
            band_height = self._group_title_height(self.rect())
            mark = QRect(
                self.sectionViewportPosition(0) + self.sectionSize(0) // 2 - 11,
                max(2, band_height // 2 - 11),
                22,
                22,
            )
            if mark.contains(pos):
                return ("rows",)
            return ("ignore",)
        for group in column_groups((self._page._catalog or {}).get("columns") or []):
            mark = self._group_mark_rect(group)
            if mark is not None and mark.contains(pos):
                return ("group", 3 + group["start"])
            top = self._group_band(group)
            if top is not None and top.contains(pos):
                return ("ignore",)
        if index >= 3:
            rect = self._section_rect(index)
            if self._column_band(rect).contains(pos):
                return ("column", index)
        return ("ignore",)

    def mousePressEvent(self, event: QMouseEvent) -> None:  # noqa: N802
        hit = self._hit_header(event.position().toPoint())
        kind = hit[0]
        if kind == "rows":
            self.table_toggle_requested.emit()
        elif kind == "group":
            self.column_group_toggle_requested.emit(hit[1])
        elif kind == "column":
            self.column_toggle_requested.emit(hit[1])
        event.accept()


class ReportPage(QWidget):
    preview_requested = pyqtSignal(str, str)
    export_requested = pyqtSignal(str, list, list, str, str)
    issue_version_requested = pyqtSignal()
    note_add_requested = pyqtSignal(str, str, str, str)
    note_delete_requested = pyqtSignal(str, str)
    layout_changed = pyqtSignal(str, dict)
    save_named_report_requested = pyqtSignal(str, str, dict)
    open_saved_report_requested = pyqtSignal(str)

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._sheets: list[dict] = []
        self._catalog: dict | None = None
        self._cells: dict[str, dict] = {}
        self._included_params: set[str] = set()
        self._included_cols: set[str] = set()
        self._section_descendants: dict[str, list[str]] = {}
        self._sheet_id = ""
        self._busy = False
        self._reselect = False
        self._preview_windows: list[QDialog] = []
        self._notes: list[dict] = []
        self._layout: dict = {}
        self._saved_reports: list[dict] = []
        self._loading = False

        root = QVBoxLayout(self)
        root.setContentsMargins(12, 10, 12, 10)
        root.setSpacing(12)

        toolbar = QHBoxLayout()
        toolbar.setSpacing(10)
        type_box = QVBoxLayout()
        type_label = QLabel("Тип записки")
        type_label.setProperty("role", "hint")
        type_box.addWidget(type_label)
        self.type_combo = QComboBox()
        self.type_combo.addItem("Кастомный отчет", "custom")
        self.type_combo.addItem("Исходные данные по проточной части", "short")
        self.type_combo.addItem("Исходные данные по облопачиванию", "full")
        self.type_combo.setMinimumWidth(280)
        self.type_combo.currentIndexChanged.connect(self._type_changed)
        type_box.addWidget(self.type_combo)
        toolbar.addLayout(type_box)
        sheet_box = QVBoxLayout()
        sheet_label = QLabel("Лист таблицы ИД")
        sheet_label.setProperty("role", "hint")
        sheet_box.addWidget(sheet_label)
        self.sheet_combo = QComboBox()
        self.sheet_combo.setMinimumWidth(220)
        self.sheet_combo.currentIndexChanged.connect(self._sheet_changed)
        sheet_box.addWidget(self.sheet_combo)
        toolbar.addLayout(sheet_box)
        saved_box = QVBoxLayout()
        saved_label = QLabel("Сохранённый отчёт")
        saved_label.setProperty("role", "hint")
        saved_box.addWidget(saved_label)
        self.saved_combo = QComboBox()
        self.saved_combo.setMinimumWidth(240)
        self.saved_combo.currentIndexChanged.connect(self._saved_report_changed)
        saved_box.addWidget(self.saved_combo)
        toolbar.addLayout(saved_box)
        save_box = QVBoxLayout()
        save_hint = QLabel("Именной снимок")
        save_hint.setProperty("role", "hint")
        save_box.addWidget(save_hint)
        self.save_report_btn = QPushButton("Сохранить отчёт")
        self.save_report_btn.setToolTip("Сохранить текущий состав строк, столбцов и примечаний, чтобы открыть его позже")
        self.save_report_btn.clicked.connect(self._prompt_save_report)
        save_box.addWidget(self.save_report_btn)
        toolbar.addLayout(save_box)
        self.auto_save_hint = QLabel("Черновик листа сохраняется автоматически")
        self.auto_save_hint.setProperty("role", "hint")
        toolbar.addWidget(self.auto_save_hint)
        toolbar.addStretch(1)
        root.addLayout(toolbar)
        self.set_saved_reports([])

        self.table = QTableWidget()
        self.table.setObjectName("report-sheet")
        header = ReportHeader(self)
        self.table.setHorizontalHeader(header)
        header.column_toggle_requested.connect(self._toggle_header_column)
        header.column_group_toggle_requested.connect(self._toggle_header_group)
        header.table_toggle_requested.connect(self._toggle_table)
        self.table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.table.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        self.table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectItems)
        self.table.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        self.table.customContextMenuRequested.connect(self._cell_menu)
        self.table.itemSelectionChanged.connect(self._refresh_actions)
        self.table.verticalHeader().hide()
        self.table.setHorizontalScrollMode(QAbstractItemView.ScrollMode.ScrollPerPixel)
        self.table.setVerticalScrollMode(QAbstractItemView.ScrollMode.ScrollPerPixel)
        root.addWidget(self.table, 1)

        self.notes_box = QLabel()
        self.notes_box.setObjectName("report-footnotes")
        self.notes_box.setWordWrap(True)
        self.notes_box.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        self.notes_box.hide()
        root.addWidget(self.notes_box)

        buttons = QHBoxLayout()
        self.preview_btn = QPushButton("Предпросмотр")
        self.export_btn = QPushButton("Экспорт в Word")
        self.pdf_btn = QPushButton("Экспорт в PDF")
        self.issue_btn = QPushButton("Выдать версию")
        self.note_btn = QPushButton("Добавить примечание")
        self.preview_btn.clicked.connect(self._preview)
        self.export_btn.clicked.connect(lambda: self._export("docx"))
        self.pdf_btn.clicked.connect(lambda: self._export("pdf"))
        self.issue_btn.clicked.connect(self.issue_version_requested.emit)
        self.note_btn.clicked.connect(self._add_note_for_current)
        buttons.addWidget(self.preview_btn)
        buttons.addWidget(self.export_btn)
        buttons.addWidget(self.pdf_btn)
        buttons.addWidget(self.issue_btn)
        buttons.addWidget(self.note_btn)
        buttons.addStretch(1)
        root.addLayout(buttons)

        self.empty = QLabel("Сначала выберите объект и откройте таблицу ИД.")
        self.empty.setProperty("role", "hint")
        root.addWidget(self.empty)

    def set_sheets(self, sheets: list[dict], preferred_id: str | None = None) -> None:
        self._sheets = sheets
        self.sheet_combo.blockSignals(True)
        current = preferred_id or self.sheet_combo.currentData()
        self.sheet_combo.clear()
        for sheet in sheets:
            self.sheet_combo.addItem(sheet.get("name") or "", sheet.get("id"))
        if current:
            index = self.sheet_combo.findData(current)
            if index >= 0:
                self.sheet_combo.setCurrentIndex(index)
        self.sheet_combo.blockSignals(False)

    def set_table_data(
        self,
        catalog: dict | None,
        cells: list[dict],
        busy: bool = False,
        sheet_id: str | None = None,
        notes: list[dict] | None = None,
        layout: dict | None = None,
    ) -> None:
        self._loading = True
        persist_defaults = False
        try:
            self._busy = busy
            next_id = str(sheet_id or self.current_sheet_id() or "")
            sheet_changed = next_id != self._sheet_id
            self._sheet_id = next_id
            self._catalog = catalog
            self._cells = {f"{cell.get('parameter_key')}:{cell.get('column_key')}": cell for cell in cells}
            if notes is not None:
                self._notes = list(notes)
            elif sheet_changed:
                self._notes = []
            if layout is not None:
                self._layout = dict(layout)
            elif sheet_changed:
                self._layout = {}
            if sheet_changed:
                self._apply_saved_type()
            if catalog and (sheet_changed or self._reselect):
                persist_defaults = not self._stored_selection(self.current_type())
                self._restore_or_apply_type()
                self._reselect = False
        finally:
            self._loading = False
        self._rebuild()
        self._refresh_actions()
        self.empty.setVisible(catalog is None)
        if persist_defaults and catalog:
            self._emit_layout()

    def set_notes(self, notes: list[dict]) -> None:
        self._notes = list(notes)
        self._rebuild()
        self._refresh_actions()

    def set_saved_reports(self, reports: list[dict], selected_id: str | None = None) -> None:
        self._saved_reports = list(reports)
        current = selected_id if selected_id is not None else str(self.saved_combo.currentData() or "")
        self.saved_combo.blockSignals(True)
        self.saved_combo.clear()
        self.saved_combo.addItem("Черновик листа", "")
        for item in self._saved_reports:
            self.saved_combo.addItem(item.get("name") or "Отчёт", item.get("id"))
        index = self.saved_combo.findData(current)
        self.saved_combo.setCurrentIndex(index if index >= 0 else 0)
        self.saved_combo.blockSignals(False)
        self._refresh_auto_save_hint()

    def current_saved_report_id(self) -> str:
        return str(self.saved_combo.currentData() or "")

    def layout_payload(self) -> dict:
        params, cols = self._selected_keys()
        return {
            "report_type": self.current_type(),
            "parameter_keys": params,
            "column_keys": cols,
            "notes": list(self._notes),
        }

    def current_sheet_id(self) -> str:
        return str(self.sheet_combo.currentData() or "")

    def current_type(self) -> str:
        return str(self.type_combo.currentData() or "custom")

    def use_custom_report(self) -> None:
        self.type_combo.blockSignals(True)
        index = self.type_combo.findData("custom")
        if index >= 0:
            self.type_combo.setCurrentIndex(index)
        self.type_combo.blockSignals(False)
        self._reselect = True
        if self._catalog is not None:
            persist_defaults = not self._stored_selection(self.current_type())
            self._restore_or_apply_type()
            self._reselect = False
            self._rebuild()
            self._refresh_actions()
            if persist_defaults:
                self._emit_layout()

    def _type_changed(self) -> None:
        if self._loading or self._catalog is None:
            return
        self._restore_or_apply_type()
        self._rebuild()
        self._refresh_actions()
        self._emit_layout()

    def _apply_saved_type(self) -> None:
        kind = str((self._layout or {}).get("report_type") or "")
        if not kind:
            return
        index = self.type_combo.findData(kind)
        if index < 0:
            return
        self.type_combo.blockSignals(True)
        self.type_combo.setCurrentIndex(index)
        self.type_combo.blockSignals(False)

    def _stored_selection(self, report_type: str | None = None) -> dict | None:
        kind = str(report_type or self.current_type() or "custom")
        stored = ((self._layout or {}).get("by_type") or {}).get(kind)
        return stored if isinstance(stored, dict) else None

    def _restore_or_apply_type(self) -> None:
        stored = self._stored_selection()
        if stored is not None:
            self._included_params = {str(key) for key in stored.get("parameter_keys") or [] if key}
            self._included_cols = {str(key) for key in stored.get("column_keys") or [] if key}
            return
        self._apply_type_selection()

    def _apply_type_selection(self) -> None:
        self._included_params, self._included_cols = included_report_selection(
            self._catalog, list(self._cells.values()), self.current_type()
        )

    def apply_named_report(self, report: dict) -> None:
        self._loading = True
        try:
            kind = str(report.get("report_type") or "custom")
            index = self.type_combo.findData(kind)
            if index >= 0:
                self.type_combo.blockSignals(True)
                self.type_combo.setCurrentIndex(index)
                self.type_combo.blockSignals(False)
            self._included_params = {str(key) for key in report.get("parameter_keys") or [] if key}
            self._included_cols = {str(key) for key in report.get("column_keys") or [] if key}
            self._notes = list(report.get("notes") or [])
            by_type = dict((self._layout or {}).get("by_type") or {})
            by_type[kind] = {
                "parameter_keys": list(self._included_params),
                "column_keys": list(self._included_cols),
            }
            self._layout = {"report_type": kind, "by_type": by_type}
        finally:
            self._loading = False
        self._rebuild()
        self._refresh_actions()
        self._refresh_auto_save_hint()

    def _emit_layout(self) -> None:
        if self._loading:
            return
        sheet_id = self.current_sheet_id() or self._sheet_id
        if not sheet_id:
            return
        payload = self.layout_payload()
        by_type = dict((self._layout or {}).get("by_type") or {})
        by_type[payload["report_type"]] = {
            "parameter_keys": payload["parameter_keys"],
            "column_keys": payload["column_keys"],
        }
        self._layout = {"report_type": payload["report_type"], "by_type": by_type}
        self.layout_changed.emit(sheet_id, payload)
        self._refresh_auto_save_hint()

    def _refresh_auto_save_hint(self) -> None:
        if self.current_saved_report_id():
            self.auto_save_hint.setText("Изменения пишутся в выбранный сохранённый отчёт")
        else:
            self.auto_save_hint.setText("Черновик листа сохраняется автоматически")

    def _saved_report_changed(self) -> None:
        if self._loading:
            return
        report_id = self.current_saved_report_id()
        if report_id:
            self.open_saved_report_requested.emit(report_id)
            return
        sheet_id = self.current_sheet_id()
        if sheet_id:
            self.preview_requested.emit(sheet_id, self.current_type())
        self._refresh_auto_save_hint()

    def _prompt_save_report(self) -> None:
        sheet_id = self.current_sheet_id() or self._sheet_id
        if not sheet_id:
            return
        text, ok = QInputDialog.getText(self, "Сохранить отчёт", "Название отчёта")
        if not ok or not text.strip():
            return
        self.save_named_report_requested.emit(sheet_id, text.strip(), self.layout_payload())

    def _sheet_changed(self) -> None:
        sheet_id = self.current_sheet_id()
        if sheet_id:
            self.preview_requested.emit(sheet_id, self.current_type())

    def _refresh_actions(self) -> None:
        ready = bool(self._included_params and self._included_cols and self._catalog)
        self.preview_btn.setDisabled(not ready)
        self.export_btn.setDisabled(self._busy or not ready)
        self.pdf_btn.setDisabled(self._busy or not ready)
        self.issue_btn.setDisabled(self._busy or not self._catalog)
        self.note_btn.setDisabled(self._busy or self._current_cell_ref() is None)

    def _toggle_button(self, included: bool, tooltip: str, handler, partial: bool = False) -> QPushButton:
        button = QPushButton("+" if included else ("±" if partial else "−"))
        button.setProperty("included", "true" if included else "false")
        button.setToolTip(tooltip)
        button.clicked.connect(handler)
        button.style().unpolish(button)
        button.style().polish(button)
        return button

    def _rebuild(self) -> None:
        catalog = self._catalog
        scroll_x = self.table.horizontalScrollBar().value()
        scroll_y = self.table.verticalScrollBar().value()
        self.table.clear()
        if not catalog:
            self.table.setRowCount(0)
            self.table.setColumnCount(0)
            return
        columns = catalog.get("columns") or []
        parameters = [item for item in catalog.get("parameters") or [] if item.get("row_kind") != "stage_mark"]
        self._section_descendants = section_descendants(parameters)
        self.table.setColumnCount(3 + len(columns))
        self.table.setHorizontalHeaderLabels([" ", "Наименование параметра", "Ед. изм."] + [col.get("label") or "" for col in columns])
        self.table.setRowCount(len(parameters))
        note_map = self._note_map()
        header = self.table.horizontalHeader()
        header.setSectionResizeMode(0, QHeaderView.ResizeMode.Fixed)
        header.resizeSection(0, 36)
        header.setSectionResizeMode(1, QHeaderView.ResizeMode.Interactive)
        header.resizeSection(1, 320)
        header.resizeSection(2, 80)
        self.table.verticalHeader().setDefaultSectionSize(24)
        for row, param in enumerate(parameters):
            section = param.get("row_kind") == "section"
            key = param.get("key") or ""
            label = _param_label(param)
            if section:
                descendants = self._section_descendants.get(key, [])
                state = inclusion_state(descendants, self._included_params)
                covers_table = bool(descendants) and set(descendants) == set(self._all_parameter_keys())
                if descendants and not covers_table:
                    button = self._toggle_button(
                        state == "all",
                        f"{'Убрать из отчёта группу' if state == 'all' else 'Добавить в отчёт группу'}: {label}",
                        lambda _=False, section_key=key: self._toggle_section(section_key),
                        partial=state == "partial",
                    )
                    self.table.setCellWidget(row, 0, button)
            else:
                included = key in self._included_params
                button = self._toggle_button(
                    included,
                    f"{'Убрать из отчёта' if included else 'Добавить в отчёт'}: {label}",
                    lambda _=False, param_key=key: self._toggle_parameter(param_key),
                )
                self.table.setCellWidget(row, 0, button)
            name = QTableWidgetItem(
                format_cell_with_notes(
                    ("    " * int(param.get("indent") or 0)) + _param_label(param),
                    note_map.get((key, REPORT_NOTE_NAME), []),
                )
            )
            name.setFlags(Qt.ItemFlag.ItemIsEnabled | Qt.ItemFlag.ItemIsSelectable)
            name.setBackground(QBrush(QColor(SECTION_BG if section else PARAM_BG)))
            if section:
                font = name.font()
                font.setBold(True)
                name.setFont(font)
            self.table.setItem(row, 1, name)
            unit_item = QTableWidgetItem(
                format_cell_with_notes(
                    param.get("unit") or "" if param.get("row_kind") == "editable" else "",
                    note_map.get((key, REPORT_NOTE_UNIT), []),
                )
            )
            unit_item.setFlags(Qt.ItemFlag.ItemIsEnabled | Qt.ItemFlag.ItemIsSelectable)
            unit_item.setBackground(QBrush(QColor(SECTION_BG if section else PARAM_BG)))
            self.table.setItem(row, 2, unit_item)
            if section:
                dim_row = inclusion_state(self._section_descendants.get(key, []), self._included_params) == "none"
            else:
                dim_row = key not in self._included_params
            for col_index, column in enumerate(columns):
                cell = self._cells.get(f"{param.get('key')}:{column.get('key')}")
                item = QTableWidgetItem(
                    format_cell_with_notes(
                        (cell or {}).get("display") or "",
                        note_map.get((param.get("key") or "", column.get("key") or ""), []),
                    )
                )
                item.setFlags(Qt.ItemFlag.ItemIsEnabled | Qt.ItemFlag.ItemIsSelectable)
                item.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
                brush = _status_brush(cell, param.get("row_kind") or "editable")
                if brush:
                    item.setBackground(brush)
                dim_col = column.get("key") not in self._included_cols
                if dim_row or dim_col:
                    item.setForeground(QBrush(DIM))
                self.table.setItem(row, 3 + col_index, item)
            if dim_row:
                name.setForeground(QBrush(DIM))
                unit_item.setForeground(QBrush(DIM))
        self.table.horizontalScrollBar().setValue(scroll_x)
        self.table.verticalScrollBar().setValue(scroll_y)
        header.update()
        header.viewport().update()
        self._refresh_notes_box()

    def _toggle_keys(self, keys: list[str], included: set[str]) -> None:
        if keys and all(key in included for key in keys):
            included.difference_update(keys)
        else:
            included.update(keys)

    def _all_parameter_keys(self) -> list[str]:
        return [
            item["key"]
            for item in (self._catalog or {}).get("parameters") or []
            if item.get("row_kind") == "editable" and item.get("key")
        ]

    def _toggle_table(self) -> None:
        self._toggle_keys(self._all_parameter_keys(), self._included_params)
        self._rebuild()
        self._refresh_actions()
        self._emit_layout()

    def _toggle_section(self, key: str) -> None:
        self._toggle_keys(self._section_descendants.get(key, []), self._included_params)
        self._rebuild()
        self._refresh_actions()
        self._emit_layout()

    def _toggle_parameter(self, key: str) -> None:
        if key in self._included_params:
            self._included_params.discard(key)
        else:
            self._included_params.add(key)
        self._rebuild()
        self._refresh_actions()
        self._emit_layout()

    def _toggle_header_column(self, logical_index: int) -> None:
        columns = (self._catalog or {}).get("columns") or []
        index = logical_index - 3
        if 0 <= index < len(columns):
            self._toggle_column(columns[index]["key"])

    def _toggle_header_group(self, logical_index: int) -> None:
        columns = (self._catalog or {}).get("columns") or []
        index = logical_index - 3
        for group in column_groups(columns):
            if group["start"] <= index < group["start"] + len(group["keys"]):
                keys = [str(key) for key in group["keys"] if key]
                if group.get("kind") == "stage":
                    keys = stage_column_keys(columns)
                turning_on = bool(keys) and not all(key in self._included_cols for key in keys)
                self._toggle_keys(keys, self._included_cols)
                if group.get("kind") == "stage" and turning_on:
                    self._included_cols.difference_update(
                        str(item.get("key") or "")
                        for item in columns
                        if is_chamber_column(item) and item.get("key")
                    )
                self._rebuild()
                self._refresh_actions()
                self._emit_layout()
                return

    def _toggle_column(self, key: str) -> None:
        if key in self._included_cols:
            self._included_cols.discard(key)
        else:
            self._included_cols.add(key)
        self._rebuild()
        self._refresh_actions()
        self._emit_layout()

    def _selected_keys(self) -> tuple[list[str], list[str]]:
        catalog = self._catalog or {}
        params = [item["key"] for item in catalog.get("parameters") or [] if item["key"] in self._included_params]
        cols = [item["key"] for item in catalog.get("columns") or [] if item["key"] in self._included_cols]
        return params, cols

    def _preview_parameters(self) -> list[dict]:
        parameters = (self._catalog or {}).get("parameters") or []
        visible_sections = {
            key
            for key, descendants in self._section_descendants.items()
            if any(item in self._included_params for item in descendants)
        }
        return [
            item
            for item in parameters
            if item.get("row_kind") == "stage_mark"
            or item.get("key") in self._included_params
            or (item.get("row_kind") == "section" and item.get("key") in visible_sections)
        ]

    def _build_preview(self) -> QDialog | None:
        params, cols = self._selected_keys()
        if not params or not cols:
            return None
        dialog = _ReportPreviewDialog(self.window() or self)
        dialog.setObjectName("report-preview")
        dialog.setWindowTitle("Предпросмотр таблицы")
        configure_independent_window(dialog)
        dialog.setStyleSheet("QDialog#report-preview { background: #ffffff; }")
        layout = QVBoxLayout(dialog)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)
        title = QLabel("Предпросмотр таблицы")
        title.setObjectName("report-preview-title")
        title.setAlignment(Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignLeft)
        title.setStyleSheet(
            "background: #1f5e93; color: #ffffff; font-size: 14px; font-weight: 600; padding: 8px 12px;"
        )
        layout.addWidget(title)
        table = QTableWidget()
        table.setObjectName("report-preview-grid")
        table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        table.setSelectionMode(QAbstractItemView.SelectionMode.NoSelection)
        table.setWordWrap(True)
        table.setShowGrid(True)
        table.verticalHeader().hide()
        table.setHorizontalHeader(PreviewHeader(table))
        table.setItemDelegateForColumn(0, _PreviewNameDelegate(table))
        catalog = self._catalog or {}
        columns = [item for item in catalog.get("columns") or [] if item["key"] in self._included_cols]
        parameters = self._preview_parameters()
        table.setColumnCount(2 + len(columns))
        table.setHorizontalHeaderLabels(
            ["Наименование параметра", "Ед. изм."] + [col.get("label") or "" for col in columns]
        )
        table.setRowCount(len(parameters))
        note_map = self._note_map()
        header = table.horizontalHeader()
        header.setSectionResizeMode(0, QHeaderView.ResizeMode.Fixed)
        header.setSectionResizeMode(1, QHeaderView.ResizeMode.Fixed)
        table.setColumnWidth(0, 340)
        table.setColumnWidth(1, 80)
        for index in range(2, table.columnCount()):
            header.setSectionResizeMode(index, QHeaderView.ResizeMode.Stretch)
            header.setMinimumSectionSize(72)
        for row, param in enumerate(parameters):
            section = param.get("row_kind") in {"section", "computed"}
            name = QTableWidgetItem(
                format_cell_with_notes(_param_label(param), note_map.get((param.get("key") or "", REPORT_NOTE_NAME), []))
            )
            name.setFlags(Qt.ItemFlag.ItemIsEnabled)
            name.setData(Qt.ItemDataRole.UserRole, int(param.get("indent") or 0))
            name.setTextAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter)
            name.setBackground(QBrush(QColor(SECTION_BG if section else PARAM_BG)))
            if section:
                font = name.font()
                font.setBold(True)
                name.setFont(font)
            table.setItem(row, 0, name)
            unit_item = QTableWidgetItem(
                format_cell_with_notes(
                    param.get("unit") or "" if param.get("row_kind") == "editable" else "",
                    note_map.get((param.get("key") or "", REPORT_NOTE_UNIT), []),
                )
            )
            unit_item.setFlags(Qt.ItemFlag.ItemIsEnabled)
            unit_item.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
            unit_item.setBackground(QBrush(QColor(SECTION_BG if section else PARAM_BG)))
            if section:
                font = unit_item.font()
                font.setBold(True)
                unit_item.setFont(font)
            table.setItem(row, 1, unit_item)
            for col_index, column in enumerate(columns):
                cell = self._cells.get(f"{param.get('key')}:{column.get('key')}")
                item = QTableWidgetItem(
                    format_cell_with_notes(
                        (cell or {}).get("display") or "",
                        note_map.get((param.get("key") or "", column.get("key") or ""), []),
                    )
                )
                item.setFlags(Qt.ItemFlag.ItemIsEnabled)
                item.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
                brush = _status_brush(cell, param.get("row_kind") or "editable")
                if brush:
                    item.setBackground(brush)
                table.setItem(row, 2 + col_index, item)
        table.resizeRowsToContents()
        body = QWidget()
        body_layout = QVBoxLayout(body)
        body_layout.setContentsMargins(12, 12, 12, 0)
        body_layout.addWidget(table, 1)
        if self._notes:
            footnotes = QLabel()
            footnotes.setWordWrap(True)
            footnotes.setText(
                "\n".join(
                    ["Примечания"]
                    + [f"*{note.get('number')} {note.get('text') or ''}" for note in sorted(self._notes, key=lambda item: int(item.get("number") or 0))]
                )
            )
            body_layout.addWidget(footnotes)
        layout.addWidget(body, 1)
        actions = QHBoxLayout()
        actions.setContentsMargins(16, 12, 16, 16)
        actions.addStretch(1)
        close_btn = QPushButton("Закрыть")
        close_btn.clicked.connect(dialog.reject)
        actions.addWidget(close_btn)
        layout.addLayout(actions)
        return dialog

    def _preview(self) -> None:
        dialog = self._build_preview()
        if dialog is None:
            return
        dialog.destroyed.connect(lambda *_args, win=dialog: self._forget_preview_window(win))
        self._preview_windows.append(dialog)
        dialog.show()
        dialog.showMaximized()
        dialog.raise_()
        dialog.activateWindow()

    def _forget_preview_window(self, window: QDialog) -> None:
        self._preview_windows = [item for item in self._preview_windows if item is not window]

    def _export(self, output_format: str = "docx") -> None:
        params, cols = self._selected_keys()
        sheet_id = self.current_sheet_id()
        if sheet_id and params and cols:
            self.export_requested.emit(sheet_id, params, cols, output_format, self.current_type())

    def _note_map(self) -> dict[tuple[str, str], list[int]]:
        mapping: dict[tuple[str, str], list[int]] = {}
        for note in sorted(self._notes, key=lambda item: int(item.get("number") or 0)):
            mapping.setdefault((note.get("parameter_key") or "", note.get("column_key") or ""), []).append(
                int(note.get("number") or 0)
            )
        return mapping

    def _refresh_notes_box(self) -> None:
        if not self._notes:
            self.notes_box.hide()
            self.notes_box.clear()
            return
        lines = ["Примечания"]
        for note in sorted(self._notes, key=lambda item: int(item.get("number") or 0)):
            lines.append(f"*{note.get('number')} {note.get('text') or ''}")
        self.notes_box.setText("\n".join(lines))
        self.notes_box.show()

    def _current_cell_ref(self) -> tuple[str, str] | None:
        return self._cell_ref(self.table.currentRow(), self.table.currentColumn())

    def _cell_ref(self, row: int, column: int) -> tuple[str, str] | None:
        if row < 0 or column < 1 or not self._catalog:
            return None
        parameters = self._catalog.get("parameters") or []
        if row >= len(parameters):
            return None
        key = parameters[row].get("key") or ""
        if not key:
            return None
        if column == 1:
            return key, REPORT_NOTE_NAME
        if column == 2:
            return key, REPORT_NOTE_UNIT
        columns = self._catalog.get("columns") or []
        index = column - 3
        if 0 <= index < len(columns) and columns[index].get("key"):
            return key, columns[index]["key"]
        return None

    def _cell_menu(self, pos) -> None:
        index = self.table.indexAt(pos)
        ref = self._cell_ref(index.row(), index.column())
        if ref is None:
            return
        self.table.setCurrentCell(index.row(), index.column())
        menu = QMenu(self)
        menu.addAction("Добавить примечание", lambda: self._prompt_add_note(ref))
        for note in self._notes:
            if (note.get("parameter_key"), note.get("column_key")) != ref:
                continue
            number = note.get("number")
            note_id = str(note.get("id") or "")
            menu.addAction(
                f"Удалить *{number}",
                lambda _=False, item_id=note_id: self._delete_note(item_id),
            )
        menu.exec(self.table.viewport().mapToGlobal(pos))

    def _add_note_for_current(self) -> None:
        ref = self._current_cell_ref()
        if ref:
            self._prompt_add_note(ref)

    def _prompt_add_note(self, ref: tuple[str, str]) -> None:
        sheet_id = self.current_sheet_id()
        if not sheet_id:
            return
        text, ok = QInputDialog.getMultiLineText(self, "Примечание", "Текст примечания")
        if not ok or not text.strip():
            return
        self.note_add_requested.emit(sheet_id, ref[0], ref[1], text.strip())

    def _delete_note(self, note_id: str) -> None:
        sheet_id = self.current_sheet_id()
        if sheet_id and note_id:
            self.note_delete_requested.emit(sheet_id, note_id)
