from __future__ import annotations

import re
from html import escape

from PyQt6.QtCore import QEvent, QTimer, QUrl, Qt, pyqtSignal
from PyQt6.QtGui import QAction, QBrush, QColor, QDesktopServices, QFont, QFontMetrics, QKeySequence, QPalette, QPen, QShortcut
from PyQt6.QtWidgets import (
    QAbstractItemView,
    QApplication,
    QComboBox,
    QCompleter,
    QFrame,
    QHBoxLayout,
    QHeaderView,
    QInputDialog,
    QLabel,
    QLineEdit,
    QMenu,
    QPlainTextEdit,
    QPushButton,
    QScrollArea,
    QSizePolicy,
    QSplitter,
    QStyle,
    QStyledItemDelegate,
    QTableWidget,
    QTableWidgetItem,
    QToolButton,
    QVBoxLayout,
    QWidget,
)

from desktop.ui.icons import issued_kind_icon
from desktop.ui.mode_switch import ModeSwitch
from src.issued_kinds import CHOICES, issued_kind_label, normalize_issued_kind
from desktop.ui.sheet_table import FROZEN_COLUMNS, FrozenSheetTable
from desktop.ui.stage_mark_editor import StageMarkEditor
from desktop.ui.style import COMPUTED, CONFIRMED, DRAFT, HIGHLIGHT, IMPORTED, PARAM_BG, PRIMARY, SECTION_BG, TRIANGLE, UNIFIED
from src.services.report_generation import parameter_designation, parameter_display_label
from src.services.stage_marks import (
    STAGE_MARK_COMMENT,
    STAGE_MARK_LABEL,
    is_stage_column,
    is_stage_mark_param,
    used_digits_for_base,
)

PARAM_ROLE = Qt.ItemDataRole.UserRole
COLUMN_ROLE = Qt.ItemDataRole.UserRole + 1
OPTIONS_ROLE = Qt.ItemDataRole.UserRole + 2
KIND_ROLE = Qt.ItemDataRole.UserRole + 3
STAGE_VALUE_ROLE = Qt.ItemDataRole.UserRole + 5
DATA_COLUMN = FROZEN_COLUMNS
UNIT_ROLE = Qt.ItemDataRole.UserRole + 4
STAGE_WIDTH_TEXT = "Единичные НЛ"
_SUPERSCRIPT_DIGITS = str.maketrans("0123456789", "⁰¹²³⁴⁵⁶⁷⁸⁹")
_UNIT_TOKEN = re.compile(
    r"(?<![A-Za-zА-Яа-яЁё])((?:мм|см|дм|км|м|с))(?:\^)?([−\-])?(\d+)(?![A-Za-zА-Яа-яЁё])",
    re.IGNORECASE,
)


def format_unit(value: str) -> str:
    """Показывает степень в единице верхним индексом: мм2 → мм², м-1 → м⁻¹."""
    text = value or ""
    if not text:
        return ""

    def replace(match: re.Match[str]) -> str:
        sign = "⁻" if match.group(2) else ""
        return match.group(1) + sign + match.group(3).translate(_SUPERSCRIPT_DIGITS)

    return _UNIT_TOKEN.sub(replace, text)


def _is_table_caption(label: str) -> bool:
    text = " ".join((label or "").split()).casefold()
    if not text.startswith("таблица"):
        return False
    rest = text[len("таблица") :].lstrip(" .–-—")
    return bool(rest[:1].isdigit())


def _status_color(cell: dict | None, row_kind: str, show_changes: bool = True) -> QColor | None:
    if row_kind != "editable":
        return QColor(COMPUTED)
    if not cell:
        return None
    if cell.get("compare_highlight"):
        return QColor(IMPORTED)
    if cell.get("locked"):
        return QColor(COMPUTED)
    if cell.get("unified"):
        return QColor(UNIFIED)
    status = cell.get("status") or "empty"
    if status == "draft":
        return QColor(DRAFT)
    if cell.get("excel_highlight") and show_changes:
        return QColor(IMPORTED)
    if status == "confirmed":
        return QColor(CONFIRMED)
    if status == "triangle":
        return QColor(TRIANGLE)
    if status == "computed":
        return QColor(COMPUTED)
    return None


def _show_option_matches(combo: QComboBox, text: str) -> None:
    completer = combo.completer()
    if completer is None:
        return
    completer.setCompletionPrefix(text)
    popup = completer.popup()
    popup.setMinimumWidth(max(combo.width(), 240))
    if text and completer.completionCount() == 0:
        popup.hide()
        return
    completer.complete()


def _option_editor(parent: QWidget, options: list) -> QComboBox:
    values = [str(value) for value in options if str(value).strip()]
    combo = QComboBox(parent)
    combo.setEditable(True)
    combo.setInsertPolicy(QComboBox.InsertPolicy.NoInsert)
    combo.setMaxVisibleItems(12)
    combo.addItem("")
    combo.addItems(values)
    completer = QCompleter(values, combo)
    completer.setCaseSensitivity(Qt.CaseSensitivity.CaseInsensitive)
    completer.setFilterMode(Qt.MatchFlag.MatchContains)
    completer.setCompletionMode(QCompleter.CompletionMode.PopupCompletion)
    combo.setCompleter(completer)
    line = combo.lineEdit()
    if line is not None:
        line.textEdited.connect(lambda text, box=combo: _show_option_matches(box, text))
    return combo


def _index_fill(index) -> QColor:
    brush = index.data(Qt.ItemDataRole.BackgroundRole)
    if isinstance(brush, QBrush) and brush.style() != Qt.BrushStyle.NoBrush:
        color = brush.color()
        if color.isValid() and color.alpha() > 0:
            return color
    return QColor("#ffffff")


def _paint_editor_fill(editor, index) -> None:
    color = _index_fill(index)
    css = f"background-color: {color.name()}; color: #263238; border: none;"
    editor.setStyleSheet(css)
    palette = editor.palette()
    palette.setColor(QPalette.ColorRole.Base, color)
    palette.setColor(QPalette.ColorRole.Text, QColor("#263238"))
    editor.setPalette(palette)
    if isinstance(editor, QComboBox) and editor.lineEdit() is not None:
        editor.lineEdit().setStyleSheet(css)
        editor.lineEdit().setPalette(palette)


class CellDelegate(QStyledItemDelegate):
    def createEditor(self, parent, option, index):  # noqa: N802
        options = index.data(OPTIONS_ROLE) or []
        if options:
            editor = _option_editor(parent, options)
        else:
            editor = QLineEdit(parent)
            editor.setFrame(False)
        _paint_editor_fill(editor, index)
        return editor

    def paint(self, painter, option, index):  # noqa: N802
        selected = bool(option.state & QStyle.StateFlag.State_Selected)
        fill = _index_fill(index)
        painter.save()
        painter.fillRect(option.rect, fill)
        painter.setPen(QColor("#d9e3f0"))
        painter.drawRect(option.rect.adjusted(0, 0, -1, -1))
        if selected:
            painter.setPen(QPen(QColor("#1565c0"), 2))
            painter.drawRect(option.rect.adjusted(1, 1, -2, -2))
        fg = index.data(Qt.ItemDataRole.ForegroundRole)
        if isinstance(fg, QBrush) and fg.style() != Qt.BrushStyle.NoBrush:
            painter.setPen(fg.color())
        else:
            painter.setPen(QColor("#263238"))
        font = index.data(Qt.ItemDataRole.FontRole)
        if font is not None:
            painter.setFont(font)
        text = index.data(Qt.ItemDataRole.DisplayRole) or ""
        painter.drawText(
            option.rect.adjusted(4, 1, -4, -1),
            Qt.AlignmentFlag.AlignCenter,
            str(text),
        )
        painter.restore()

    def setEditorData(self, editor, index):  # noqa: N802
        _paint_editor_fill(editor, index)
        text = index.data(Qt.ItemDataRole.EditRole) or index.data(Qt.ItemDataRole.DisplayRole) or ""
        if isinstance(editor, QComboBox):
            pos = editor.findText(str(text))
            if pos >= 0:
                editor.setCurrentIndex(pos)
            else:
                editor.setEditText(str(text))
            QTimer.singleShot(0, lambda box=editor: _show_option_matches(box, box.currentText()))
            return
        editor.setText(str(text))

    def setModelData(self, editor, model, index):  # noqa: N802
        if isinstance(editor, QComboBox):
            model.setData(index, editor.currentText(), Qt.ItemDataRole.EditRole)
            return
        model.setData(index, editor.text(), Qt.ItemDataRole.EditRole)


def _catalog_layout(catalog: dict | None) -> tuple | None:
    if not catalog:
        return None
    columns = tuple(
        (item.get("key"), item.get("label"), item.get("kind")) for item in catalog.get("columns") or []
    )
    parameters = tuple(
        (item.get("key"), item.get("label"), item.get("row_kind"), item.get("indent"), item.get("unit"))
        for item in catalog.get("parameters") or []
    )
    return (columns, parameters)


def _is_main_sheet(sheet: dict) -> bool:
    return bool(sheet.get("is_primary") and not sheet.get("is_base"))


def _is_version_sheet(sheet: dict) -> bool:
    return bool(sheet.get("is_issued") or sheet.get("is_base"))


class SheetTabBar(QFrame):
    sheet_selected = pyqtSignal(str)
    menu_requested = pyqtSignal(str, object)

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setObjectName("sheet-tabs")
        self.buttons: dict[str, QPushButton] = {}
        self._versions_collapsed = False
        self._version_ids: set[str] = set()
        self._main_id = ""
        self._sheet_signature = None
        self._toggle: QToolButton | None = None
        layout = QHBoxLayout(self)
        layout.setContentsMargins(8, 6, 8, 0)
        layout.setSpacing(3)
        self._row = QWidget()
        self._row.setMinimumHeight(36)
        self._row_layout = QHBoxLayout(self._row)
        self._row_layout.setContentsMargins(0, 2, 0, 2)
        self._row_layout.setSpacing(3)
        self._row_layout.addStretch(1)
        scroller = QScrollArea()
        scroller.setWidgetResizable(True)
        scroller.setFrameShape(QFrame.Shape.NoFrame)
        scroller.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAsNeeded)
        scroller.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        scroller.setFixedHeight(52)
        scroller.setWidget(self._row)
        layout.addWidget(scroller)

    def set_sheets(self, sheets: list[dict], current_id: str | None) -> None:
        while self._row_layout.count() > 1:
            item = self._row_layout.takeAt(0)
            widget = item.widget()
            if widget:
                widget.deleteLater()
        self.buttons = {}
        self._toggle = None
        self._version_ids = set()
        self._main_id = ""
        signature = tuple(
            (
                str(item.get("id") or ""),
                item.get("name") or "",
                bool(item.get("is_primary")),
                bool(item.get("is_issued")),
                bool(item.get("is_base")),
                str(item.get("issued_kind") or ""),
            )
            for item in sheets
        )
        current = next((item for item in sheets if str(item.get("id") or "") == str(current_id or "")), None)
        if current is not None and _is_version_sheet(current):
            self._versions_collapsed = False
        if signature == getattr(self, "_sheet_signature", None) and self.buttons:
            busy = bool(self.property("busy"))
            for sheet_id, button in self.buttons.items():
                button.setChecked(sheet_id == str(current_id or ""))
                button.setEnabled(not busy)
            current_btn = self.buttons.get(str(current_id or ""))
            if current_btn is not None:
                current_btn.raise_()
            self._apply_version_visibility()
            return
        self._sheet_signature = signature
        has_versions = any(_is_version_sheet(item) for item in sheets)
        for sheet in sheets:
            sheet_id = str(sheet.get("id") or "")
            label = sheet.get("name") or ""
            button = QPushButton(label)
            if sheet.get("is_base"):
                button.setToolTip("Базовый лист. Только просмотр.")
            elif sheet.get("is_issued"):
                kind = normalize_issued_kind(sheet.get("issued_kind"), True)
                button.setIcon(issued_kind_icon(kind))
                label_kind = issued_kind_label(kind)
                button.setToolTip(f"Выдано: {label_kind}" if label_kind else "Версия выдана")
            elif sheet.get("is_primary"):
                button.setToolTip("Основная таблица. Здесь ведётся работа.")
            button.setProperty("sheetTab", True)
            button.setProperty("mainSheet", _is_main_sheet(sheet))
            button.setProperty("baseSheet", bool(sheet.get("is_base")))
            button.setProperty("issuedSheet", bool(sheet.get("is_issued") and not sheet.get("is_base")))
            button.setCheckable(True)
            button.setAutoExclusive(True)
            button.setCursor(Qt.CursorShape.PointingHandCursor)
            button.setSizePolicy(QSizePolicy.Policy.Minimum, QSizePolicy.Policy.Fixed)
            button.setFixedHeight(36)
            bold = QFont(button.font())
            bold.setWeight(QFont.Weight.DemiBold)
            extra = 44 if sheet.get("is_issued") else 28
            button.setMinimumWidth(QFontMetrics(bold).horizontalAdvance(label) + extra)
            button.setChecked(sheet_id == current_id)
            button.setEnabled(not bool(self.property("busy")))
            button.clicked.connect(lambda _=False, sid=sheet_id: self.sheet_selected.emit(sid))
            button.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
            button.customContextMenuRequested.connect(
                lambda pos, sid=sheet_id, btn=button: self.menu_requested.emit(sid, btn.mapToGlobal(pos))
            )
            self._row_layout.insertWidget(self._row_layout.count() - 1, button)
            button.style().unpolish(button)
            button.style().polish(button)
            self.buttons[sheet_id] = button
            if _is_main_sheet(sheet):
                self._main_id = sheet_id
                if has_versions:
                    self._add_versions_toggle()
            if _is_version_sheet(sheet):
                self._version_ids.add(sheet_id)
        self._apply_version_visibility()
        current_btn = self.buttons.get(str(current_id or ""))
        if current_btn is not None:
            current_btn.raise_()

    def _add_versions_toggle(self) -> None:
        toggle = QToolButton()
        toggle.setObjectName("sheet-versions-toggle")
        toggle.setCursor(Qt.CursorShape.PointingHandCursor)
        toggle.setAutoRaise(True)
        toggle.setEnabled(not bool(self.property("busy")))
        palette = toggle.palette()
        palette.setColor(QPalette.ColorRole.ButtonText, QColor("#9aabb8"))
        toggle.setPalette(palette)
        toggle.clicked.connect(self._toggle_version_sheets)
        self._row_layout.insertWidget(self._row_layout.count() - 1, toggle)
        self._toggle = toggle

    def _toggle_version_sheets(self) -> None:
        self._versions_collapsed = not self._versions_collapsed
        self._apply_version_visibility()
        if self._versions_collapsed and self._main_id:
            current = next((button for button in self.buttons.values() if button.isChecked()), None)
            current_id = next((sid for sid, button in self.buttons.items() if button is current), "")
            if current_id in self._version_ids:
                self.sheet_selected.emit(self._main_id)

    def _apply_version_visibility(self) -> None:
        hidden = self._versions_collapsed
        for sheet_id in self._version_ids:
            button = self.buttons.get(sheet_id)
            if button is not None:
                button.setVisible(not hidden)
        if self._toggle is None:
            return
        self._toggle.setArrowType(Qt.ArrowType.RightArrow if hidden else Qt.ArrowType.DownArrow)
        self._toggle.setToolTip(
            "Показать выданные и базовый листы" if hidden else "Скрыть выданные и базовый листы"
        )


class TablePage(QWidget):
    save_project_requested = pyqtSignal()
    import_workbook_requested = pyqtSignal()
    clear_excel_highlight_requested = pyqtSignal()
    export_current_requested = pyqtSignal()
    export_all_requested = pyqtSignal()
    compose_report_requested = pyqtSignal()
    sheet_selected = pyqtSignal(str)
    sheet_copy_requested = pyqtSignal(str)
    sheet_rename_requested = pyqtSignal(str)
    sheet_primary_requested = pyqtSignal(str)
    sheet_ordinary_requested = pyqtSignal(str)
    sheet_delete_requested = pyqtSignal(str)
    sheet_issued_requested = pyqtSignal(str, bool, str)
    sheet_base_requested = pyqtSignal(str)
    sheet_change_highlight_requested = pyqtSignal(str, bool)
    sheet_compare_requested = pyqtSignal(str)
    draft_requested = pyqtSignal(str, str, str, object)
    confirm_requested = pyqtSignal(str, str, str, str, object)
    discard_requested = pyqtSignal(str, str)
    comment_requested = pyqtSignal(str, str, str)
    unify_requested = pyqtSignal(str, str, bool)
    history_needed = pyqtSignal(str, str)
    last_comment_needed = pyqtSignal(str, str)
    add_parameter_requested = pyqtSignal(dict)
    update_parameter_requested = pyqtSignal(str, dict)
    delete_parameter_requested = pyqtSignal(str)
    add_column_requested = pyqtSignal(str)
    update_column_requested = pyqtSignal(str, str)
    delete_column_requested = pyqtSignal(str)
    cell_selected = pyqtSignal(str, str)
    save_all_drafts_requested = pyqtSignal()
    history_panel_toggled = pyqtSignal(bool)
    history_position_requested = pyqtSignal(str)

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.catalog: dict | None = None
        self.workbook: dict | None = None
        self.unsaved: list[dict] = []
        self.sheets: list[dict] = []
        self.history_items: list[dict] = []
        self.can_write = False
        self.busy = False
        self.table_mode = "view"
        self.structure_edit = False
        self._cells: dict[str, dict] = {}
        self._grid_layout = None
        self._rebuilding = False
        self._selected: tuple[str, str] | None = None
        self._find_hits: list[tuple[int, int]] = []
        self._find_index = 0
        self._hover_keys: tuple[str, str] | None = None
        self._draft_save_target: tuple[str, str] | None = None
        self._history_sizes = {"right": 360, "bottom": 260}
        self._shown_parameters: list[dict] = []
        self._compare_view = False

        root = QVBoxLayout(self)
        root.setContentsMargins(8, 8, 8, 8)
        root.setSpacing(6)

        header = QHBoxLayout()
        self.title = QLabel()
        self.title.setStyleSheet("font-size: 18px; font-weight: 600;")
        header.addWidget(self.title, 1)
        root.addLayout(header)

        toolbar_wrap = QWidget()
        toolbar_wrap.setObjectName("guide-colors")
        toolbar = QHBoxLayout(toolbar_wrap)
        toolbar.setContentsMargins(0, 0, 0, 0)
        self.mode_switch = ModeSwitch()
        self.mode_switch.mode_changed.connect(self.set_mode)
        self.view_btn = self.mode_switch.view_btn
        self.edit_btn = self.mode_switch.edit_btn
        self.mode_box = self.mode_switch
        toolbar.addWidget(self.mode_box)
        self.mode_hint = QLabel()
        self.mode_hint.setProperty("role", "hint")
        toolbar.addWidget(self.mode_hint, 1)
        self.unsaved_label = QLabel()
        toolbar.addWidget(self.unsaved_label)
        root.addWidget(toolbar_wrap)

        self.structure_box = QWidget()
        struct = QVBoxLayout(self.structure_box)
        struct.setContentsMargins(0, 0, 0, 0)
        row1 = QHBoxLayout()
        self.struct_label = QLineEdit()
        self.struct_label.setPlaceholderText("Наименование")
        self.struct_unit = QLineEdit()
        self.struct_unit.setPlaceholderText("Ед. изм.")
        self.struct_unit.setMaximumWidth(90)
        self.struct_indent = QComboBox()
        self.struct_indent.addItem("0 — группа", 0)
        self.struct_indent.addItem("1", 1)
        self.struct_indent.addItem("2", 2)
        self.struct_indent.setCurrentIndex(1)
        save_row_btn = QPushButton("Сохранить строку")
        add_row_btn = QPushButton("Добавить")
        add_child_btn = QPushButton("Добавить вложенный")
        delete_row_btn = QPushButton("Удалить")
        done_struct_btn = QPushButton("Готово")
        save_row_btn.clicked.connect(self._save_parameter)
        add_row_btn.clicked.connect(self._add_parameter)
        add_child_btn.clicked.connect(self._add_child)
        delete_row_btn.clicked.connect(self._delete_parameter)
        done_struct_btn.clicked.connect(self._toggle_structure)
        for widget in (
            self.struct_label,
            self.struct_unit,
            QLabel("Уровень"),
            self.struct_indent,
            save_row_btn,
            add_row_btn,
            add_child_btn,
            delete_row_btn,
            done_struct_btn,
        ):
            row1.addWidget(widget)
        struct.addLayout(row1)
        row2 = QHBoxLayout()
        row2.addWidget(QLabel("Шапка таблицы"))
        self.column_combo = QComboBox()
        self.column_combo.currentIndexChanged.connect(self._column_picked)
        self.column_label = QLineEdit()
        self.column_label.setPlaceholderText("Наименование столбца")
        save_col_btn = QPushButton("Сохранить название")
        delete_col_btn = QPushButton("Удалить столбец")
        self.new_column = QLineEdit()
        self.new_column.setPlaceholderText("Новый столбец")
        add_col_btn = QPushButton("Добавить столбец")
        save_col_btn.clicked.connect(self._save_column)
        delete_col_btn.clicked.connect(self._delete_column)
        add_col_btn.clicked.connect(self._add_column)
        for widget in (
            self.column_combo,
            self.column_label,
            save_col_btn,
            delete_col_btn,
            self.new_column,
            add_col_btn,
        ):
            row2.addWidget(widget)
        struct.addLayout(row2)
        self.structure_panel = QScrollArea()
        self.structure_panel.setWidgetResizable(True)
        self.structure_panel.setFrameShape(QFrame.Shape.NoFrame)
        self.structure_panel.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAsNeeded)
        self.structure_panel.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.structure_panel.setFixedHeight(96)
        self.structure_panel.setWidget(self.structure_box)
        self.structure_panel.hide()
        root.addWidget(self.structure_panel)

        self.find_bar = QWidget()
        find_row = QHBoxLayout(self.find_bar)
        find_row.setContentsMargins(0, 0, 0, 0)
        self.find_input = QLineEdit()
        self.find_input.setPlaceholderText("Найти…")
        self.find_input.textChanged.connect(self._find)
        prev_btn = QPushButton("↑")
        next_btn = QPushButton("↓")
        close_find = QPushButton("Закрыть")
        prev_btn.clicked.connect(lambda: self._step_find(-1))
        next_btn.clicked.connect(lambda: self._step_find(1))
        close_find.clicked.connect(self.find_bar.hide)
        self.find_count = QLabel()
        find_row.addWidget(self.find_input)
        find_row.addWidget(prev_btn)
        find_row.addWidget(next_btn)
        find_row.addWidget(self.find_count)
        find_row.addWidget(close_find)
        self.find_bar.hide()
        root.addWidget(self.find_bar)
        QShortcut(QKeySequence.StandardKey.Find, self, self._open_find)

        self.sheet_bar = SheetTabBar()
        self.sheet_bar.setObjectName("guide-sheet")
        self.sheet_bar.sheet_selected.connect(self._sheet_changed)
        self.sheet_bar.menu_requested.connect(self._sheet_menu_at)

        self.table_caption = QLabel()
        self.table_caption.setObjectName("table-caption")
        self.table_caption.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.table_caption.setWordWrap(True)
        self.table_caption.hide()

        self.sheet_host = QFrame()
        self.sheet_host.setObjectName("id-sheet-host")
        sheet_stack = QVBoxLayout(self.sheet_host)
        sheet_stack.setContentsMargins(0, 0, 0, 0)
        sheet_stack.setSpacing(0)
        sheet_stack.addWidget(self.sheet_bar)
        sheet_stack.addWidget(self.table_caption)
        split = QSplitter()
        split.setOrientation(Qt.Orientation.Horizontal)
        self.table = FrozenSheetTable()
        self.table.setObjectName("guide-table")
        self.table.setItemDelegate(CellDelegate(self.table))
        self.table.setSelectionMode(QAbstractItemView.SelectionMode.ExtendedSelection)
        self.table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectItems)
        self.table.cellClicked.connect(self._cell_clicked)
        self.table.cellDoubleClicked.connect(self._cell_double)
        self.table.itemChanged.connect(self._item_changed)
        self.table.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        self.table.customContextMenuRequested.connect(self._cell_menu)
        self.table.frozen_cell_clicked.connect(self._cell_clicked)
        self.table.frozen_menu_requested.connect(self._frozen_menu)
        self.table.header_clicked.connect(self._header_clicked)
        self.table.header_double_clicked.connect(self._header_double_clicked)
        self.table.header_menu_requested.connect(self._header_menu)
        self.table.currentCellChanged.connect(self._current_changed)
        self.table.setMouseTracking(True)
        self.table.viewport().setMouseTracking(True)
        self.table.viewport().installEventFilter(self)
        self.table.cellEntered.connect(self._cell_entered)
        QShortcut(QKeySequence.StandardKey.Copy, self.table, self._copy_cells)
        QShortcut(QKeySequence.StandardKey.Copy, self.table.frozen, self._copy_cells)
        QShortcut(QKeySequence.StandardKey.Paste, self.table, self._paste_cells)
        split.addWidget(self.table)

        self.split = split
        self.history_panel = QWidget()
        self.history_panel.setObjectName("guide-edit")
        hist = QVBoxLayout(self.history_panel)
        hist.setContentsMargins(8, 0, 0, 0)
        hist.setSpacing(8)
        hist_header = QHBoxLayout()
        title = QLabel("История изменений")
        title.setStyleSheet("font-weight: 600;")
        hist_header.addWidget(title)
        hist.addLayout(hist_header)
        self.cell_caption = QLabel()
        self.cell_caption.setWordWrap(True)
        hist.addWidget(self.cell_caption)
        self.edit_row = QWidget()
        edit_layout = QVBoxLayout(self.edit_row)
        edit_layout.setContentsMargins(0, 0, 0, 0)
        self.value_edit = QLineEdit()
        self.value_edit.setPlaceholderText("Значение ячейки")
        self.value_edit.editingFinished.connect(self._save_value_draft)
        self.comment_edit = QLineEdit()
        self.comment_edit.setPlaceholderText("Комментарий (обязателен)")
        btn_row = QHBoxLayout()
        self.confirm_btn = QPushButton("Сохранить значение")
        self.discard_btn = QPushButton("Отменить черновик")
        self.confirm_btn.clicked.connect(self._confirm)
        self.discard_btn.clicked.connect(self._discard)
        btn_row.addWidget(self.confirm_btn)
        btn_row.addWidget(self.discard_btn)
        edit_layout.addWidget(self.value_edit)
        edit_layout.addWidget(self.comment_edit)
        edit_layout.addLayout(btn_row)
        hist.addWidget(self.edit_row)
        self.link_view = QLabel()
        self.link_view.setProperty("role", "hint")
        self.link_view.setTextFormat(Qt.TextFormat.RichText)
        self.link_view.setOpenExternalLinks(True)
        self.link_view.setTextInteractionFlags(Qt.TextInteractionFlag.TextBrowserInteraction)
        self.link_view.hide()
        hist.addWidget(self.link_view)
        self.view_hint = QLabel("Чтобы изменить значение, включите режим редактирования.")
        self.view_hint.setProperty("role", "hint")
        hist.addWidget(self.view_hint)
        self.lock_hint = QLabel()
        self.lock_hint.setProperty("role", "hint")
        hist.addWidget(self.lock_hint)
        self.comment_box = QWidget()
        comment_layout = QVBoxLayout(self.comment_box)
        comment_layout.setContentsMargins(0, 0, 0, 0)
        self.comment_label = QLabel("Комментарий к ячейке")
        self.cell_comment = QPlainTextEdit()
        self.cell_comment.setPlaceholderText("Введите комментарий")
        self.cell_comment.setMaximumHeight(70)
        comment_btns = QHBoxLayout()
        self.add_comment_btn = QPushButton("Добавить комментарий")
        cancel_comment = QPushButton("Отмена")
        self.add_comment_btn.clicked.connect(self._submit_comment)
        cancel_comment.clicked.connect(self._cancel_comment)
        comment_btns.addWidget(self.add_comment_btn)
        comment_btns.addWidget(cancel_comment)
        comment_layout.addWidget(self.comment_label)
        comment_layout.addWidget(self.cell_comment)
        comment_layout.addLayout(comment_btns)
        self.comment_box.hide()
        hist.addWidget(self.comment_box)
        self.history_table = QTableWidget(0, 5)
        self.history_table.setHorizontalHeaderLabels(["Когда", "Кто", "Было", "Стало", "Комментарий"])
        self.history_table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.history_table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        hist.addWidget(self.history_table, 1)
        self.history_empty = QLabel("Выберите ячейку, чтобы увидеть историю. Правка доступна в режиме редактирования.")
        self.history_empty.setProperty("role", "hint")
        hist.addWidget(self.history_empty)
        self.history_panel.setMinimumWidth(280)
        self.history_panel.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        self.history_panel.customContextMenuRequested.connect(self._history_menu)
        self.history_table.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        self.history_table.customContextMenuRequested.connect(self._history_menu)
        self.history_table.viewport().setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        self.history_table.viewport().customContextMenuRequested.connect(self._history_menu)
        self.history_panel.installEventFilter(self)
        split.addWidget(self.history_panel)
        split.setStretchFactor(0, 1)
        split.setSizes([900, 360])
        sheet_stack.addWidget(split, 1)
        root.addWidget(self.sheet_host, 1)
        self.sheet_host.hide()
        self._history_position = "right"
        self._comment_mode = False

        self.empty = QLabel("Сначала выберите объект на вкладке «Объект и треугольники».")
        self.empty.setProperty("role", "hint")
        root.addWidget(self.empty)
        self._apply_edit_triggers()

    def _view_only(self) -> bool:
        if self._compare_view:
            return True
        book = self.workbook or {}
        return bool(book.get("is_issued") or book.get("is_base"))

    def _cells_editable(self) -> bool:
        return bool(self.table_mode == "edit" and self.can_write and not self.busy and not self._view_only())

    def _show_change_highlight(self) -> bool:
        book = self.workbook or {}
        if "show_change_highlight" in book:
            return bool(book.get("show_change_highlight"))
        return not bool(book.get("is_issued") or book.get("is_base"))

    def set_mode(self, mode: str) -> None:
        if self._view_only():
            mode = "view"
        self.table_mode = mode
        locked = self._view_only()
        self.edit_btn.setVisible(not locked)
        self.mode_switch.set_edit_enabled(self.can_write and not locked)
        self.mode_switch.set_mode(mode, locked=locked)
        if mode != "edit":
            self.structure_edit = False
            self.structure_panel.hide()
        self._apply_edit_triggers()
        self._refresh_hints()

    def set_data(
        self,
        *,
        object_name: str,
        catalog: dict | None,
        workbook: dict | None,
        unsaved: list[dict],
        sheets: list[dict],
        can_write: bool,
        busy: bool,
    ) -> None:
        self.catalog = catalog
        self.workbook = workbook
        self.unsaved = unsaved
        self.sheets = sheets
        self.can_write = can_write
        self.busy = busy
        self.title.setText(object_name or "")
        self._cells = {
            f"{cell.get('parameter_key')}:{cell.get('column_key')}": cell for cell in (workbook or {}).get("cells") or []
        }
        has_book = catalog is not None and workbook is not None
        if not has_book:
            self._grid_layout = None
        self.empty.setVisible(not has_book and not self._compare_view)
        self.table.setVisible(has_book)
        self.sheet_bar.setVisible(has_book and not self._compare_view)
        self.sheet_host.setVisible(has_book or self._compare_view)
        if workbook and (workbook.get("is_issued") or workbook.get("is_base")):
            self.set_mode("view")
        locked = self._view_only()
        self.edit_btn.setVisible(not locked)
        self.edit_btn.setEnabled(can_write and not locked)
        self.mode_switch.set_edit_enabled(can_write and not locked)
        self.mode_switch.set_mode(self.table_mode, locked=locked)
        if self.structure_edit and self.table_mode == "edit":
            self.structure_panel.show()
        else:
            self.structure_panel.hide()
        layout = _catalog_layout(catalog)
        same_grid = layout is not None and layout == self._grid_layout and self.table.rowCount() > 0
        self._fill_sheets()
        if same_grid:
            self._refresh_data_cells()
        else:
            self._fill_columns()
            self._rebuild_table()
            self._grid_layout = layout
        self._apply_edit_triggers()
        self._refresh_hints()

    def set_history_layout(self, position: str, opened: bool, sizes: dict) -> None:
        self._history_position = position
        self._history_sizes = {
            "right": int(sizes.get("right") or 360),
            "bottom": int(sizes.get("bottom") or 260),
        }
        self.history_panel.setVisible(opened)
        if not opened:
            return
        if position == "bottom":
            self.split.setOrientation(Qt.Orientation.Vertical)
            self.split.setSizes([max(200, 800 - self._history_sizes["bottom"]), self._history_sizes["bottom"]])
        else:
            self.split.setOrientation(Qt.Orientation.Horizontal)
            self.split.setSizes([max(400, 1280 - self._history_sizes["right"]), self._history_sizes["right"]])

    def _set_history_visible(self, opened: bool) -> None:
        self.set_history_layout(self._history_position, opened, self._history_sizes)
        self.history_panel_toggled.emit(opened)

    def show_comment_tooltip(self, text: str | None) -> None:
        if text:
            self.table.setToolTip(text)
        else:
            self.table.setToolTip("")

    def set_history(self, items: list[dict]) -> None:
        items = sorted(items, key=lambda item: item.get("created_at") or "")
        self.history_items = items
        self.history_table.setRowCount(len(items) or 1)
        if not items:
            self.history_table.setItem(0, 0, QTableWidgetItem("История пуста"))
            self.history_table.setSpan(0, 0, 1, 5)
            return
        self.history_table.clearSpans()
        for row, item in enumerate(items):
            values = [
                item.get("created_at") or "",
                item.get("author") or "",
                item.get("old_value") or "",
                item.get("new_value") or "",
                item.get("comment") or "",
            ]
            for col, value in enumerate(values):
                self.history_table.setItem(row, col, QTableWidgetItem(str(value)))
        self.history_table.resizeColumnsToContents()

    def configure_compare_view(self) -> None:
        self._compare_view = True
        for widget in (
            self.mode_box,
            self.unsaved_label,
            self.sheet_bar,
            self.empty,
            self.edit_row,
            self.comment_box,
        ):
            widget.hide()
        self.view_hint.setText("Выберите ячейку, чтобы увидеть её историю.")
        self.set_history_layout("right", True, self._history_sizes)
        self.set_mode("view")

    def current_cell(self) -> tuple[str, str] | None:
        return self._selected

    def _has_excel_highlight(self) -> bool:
        if not self._show_change_highlight():
            return False
        return any(cell.get("excel_highlight") for cell in self._cells.values())

    def _refresh_hints(self) -> None:
        if self._compare_view:
            self.mode_hint.setText("Оранжевым отмечены ячейки, которые отличаются от выбранных вкладок. Только просмотр.")
            return
        if (self.workbook or {}).get("is_base"):
            self.mode_hint.setText("Базовый лист доступен только для просмотра.")
        elif (self.workbook or {}).get("is_issued"):
            kind_label = issued_kind_label((self.workbook or {}).get("issued_kind"), True)
            suffix = f" ({kind_label})" if kind_label else ""
            self.mode_hint.setText(f"Версия выдана{suffix}. Лист доступен только для просмотра.")
        elif self.table_mode == "edit":
            if self._has_excel_highlight():
                self.mode_hint.setText("Оранжевый — история из Excel, жёлтый — черновик, зелёный — сохранено.")
            else:
                self.mode_hint.setText("Жёлтый — черновик, зелёный — сохранено, серый — группа или заблокировано правилом.")
        elif self._has_excel_highlight():
            self.mode_hint.setText("Оранжевым отмечены изменения между листами Excel.")
        else:
            self.mode_hint.setText("Просмотр: значения не меняются. Чтобы править ячейки, включите режим редактирования.")
        if self.unsaved:
            self.unsaved_label.setText(f"Несохранено ячеек: {len(self.unsaved)}")
            self.unsaved_label.setProperty("role", "warn")
        else:
            self.unsaved_label.setText("Несохранённых ячеек нет")
            self.unsaved_label.setProperty("role", "hint")
        self.unsaved_label.style().unpolish(self.unsaved_label)
        self.unsaved_label.style().polish(self.unsaved_label)

    def _apply_edit_triggers(self) -> None:
        editing = self._cells_editable()
        if editing:
            self.table.setEditTriggers(
                QAbstractItemView.EditTrigger.DoubleClicked | QAbstractItemView.EditTrigger.EditKeyPressed
            )
        else:
            self.table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self._set_stage_mark_writable(editing)
        self._apply_cell_edit_flags(editing)

    def _apply_cell_edit_flags(self, editing: bool) -> None:
        if self.table.rowCount() == 0:
            return
        blocked = self.table.signalsBlocked()
        self.table.blockSignals(True)
        try:
            parameters = self._shown_parameters or []
            columns = (self.catalog or {}).get("columns") or []
            for row, param in enumerate(parameters):
                row_kind = param.get("row_kind") or "editable"
                for col_index, column in enumerate(columns):
                    item = self.table.item(row, DATA_COLUMN + col_index)
                    if item is None:
                        continue
                    cell = self._cells.get(f"{param.get('key')}:{column.get('key')}")
                    flags = Qt.ItemFlag.ItemIsEnabled | Qt.ItemFlag.ItemIsSelectable
                    if (
                        editing
                        and row_kind == "editable"
                        and not (cell or {}).get("locked")
                        and not (cell or {}).get("unified")
                    ):
                        flags |= Qt.ItemFlag.ItemIsEditable
                    item.setFlags(flags)
        finally:
            self.table.blockSignals(blocked)

    def _sheet_kind(self) -> str:
        book = self.workbook or {}
        if book.get("is_base"):
            return "base"
        if book.get("is_issued"):
            return "issued"
        if book.get("is_primary"):
            return "main"
        return "other"

    def _apply_sheet_chrome(self) -> None:
        kind = self._sheet_kind()
        for widget in (self.sheet_host, self.sheet_bar, self.table):
            widget.setProperty("sheetKind", kind)
            widget.style().unpolish(widget)
            widget.style().polish(widget)
            widget.update()

    def _fill_sheets(self) -> None:
        self.sheet_bar.setProperty("busy", self.busy)
        self.sheet_bar.set_sheets(self.sheets, (self.workbook or {}).get("id"))
        self._apply_sheet_chrome()

    def _fill_columns(self) -> None:
        current = self.column_combo.currentData()
        self.column_combo.blockSignals(True)
        self.column_combo.clear()
        for column in (self.catalog or {}).get("columns") or []:
            self.column_combo.addItem(column.get("label") or column.get("key"), column.get("key"))
        if current:
            index = self.column_combo.findData(current)
            if index >= 0:
                self.column_combo.setCurrentIndex(index)
        self._column_picked()
        self.column_combo.blockSignals(False)

    def apply_cell(self, cell: dict, unsaved: list[dict] | None = None) -> None:
        if unsaved is not None:
            self.unsaved = unsaved
        param = cell.get("parameter_key")
        column = cell.get("column_key")
        if not param or not column:
            self._refresh_hints()
            return
        self._cells[f"{param}:{column}"] = cell
        text = cell.get("display") or cell.get("draft_value") or cell.get("value") or ""
        parameters = self._shown_parameters
        columns = (self.catalog or {}).get("columns") or []
        row = next((index for index, item in enumerate(parameters) if item.get("key") == param), -1)
        col = next((index for index, item in enumerate(columns) if item.get("key") == column), -1)
        if row < 0 or col < 0:
            self._refresh_hints()
            return
        item = self.table.item(row, DATA_COLUMN + col)
        if item is None:
            self._refresh_hints()
            return
        self.table.blockSignals(True)
        try:
            widget = self.table.cellWidget(row, DATA_COLUMN + col)
            if isinstance(widget, StageMarkEditor):
                item.setText("")
                item.setData(STAGE_VALUE_ROLE, str(text))
                if widget.value() != str(text):
                    widget.set_value(str(text))
            elif item.text() != str(text):
                item.setText(str(text))
            color = _status_color(
                cell,
                parameters[row].get("row_kind") or "editable",
                show_changes=self._show_change_highlight(),
            )
            item.setBackground(QBrush(color) if color else QBrush())
            self._decorate_cell_item(item, cell, selected=self._selected == (param, column))
            if self._selected == (param, column):
                self.discard_btn.setEnabled(cell.get("status") == "draft")
                self.value_edit.blockSignals(True)
                self.value_edit.setText(str(text))
                self.value_edit.blockSignals(False)
                self.link_view.hide()
        finally:
            self.table.blockSignals(False)
        self._refresh_stage_mark_digits()
        self._refresh_hints()

    def reveal_cell(self, parameter_key: str | None, column_key: str | None) -> None:
        if not parameter_key or not column_key:
            return
        self._select_keys(str(parameter_key), str(column_key), emit=True)
        parameters = self._shown_parameters
        columns = (self.catalog or {}).get("columns") or []
        row = next((index for index, item in enumerate(parameters) if item.get("key") == parameter_key), -1)
        col = next((index for index, item in enumerate(columns) if item.get("key") == column_key), -1)
        if row < 0 or col < 0:
            return
        visual = DATA_COLUMN + col
        self.table.setCurrentCell(row, visual)
        self.table.reveal_cell(row, visual)

    def _hide_row_numbers(self) -> None:
        for grid in (self.table, self.table.frozen):
            header = grid.verticalHeader()
            header.setVisible(False)
            header.setFixedWidth(0)
            grid.setCornerButtonEnabled(False)

    def _parameter_column_width(self) -> int:
        header_font = QFont(self.table.font())
        header_font.setBold(True)
        header_font.setPointSize(10)
        width = QFontMetrics(header_font).horizontalAdvance("Наименование параметра") + 28
        metrics = QFontMetrics(self.table.font())
        item = self._name_width_item()
        if item is None:
            for row in range(self.table.rowCount()):
                current = self.table.item(row, 1)
                if current is not None:
                    width = max(width, metrics.horizontalAdvance(current.text()) + 28)
            return width
        return max(width, metrics.horizontalAdvance(item.text()) + 28)

    def _name_width_item(self) -> QTableWidgetItem | None:
        for row, param in enumerate(self._shown_parameters):
            if int(param.get("excel_row") or 0) == 7 or param.get("key") == "r007":
                return self.table.item(row, 1)
        if self.table.rowCount() >= 7:
            return self.table.item(6, 1)
        return None

    def _stage_width_row(self) -> int | None:
        for row, param in enumerate(self._shown_parameters):
            if int(param.get("excel_row") or 0) == 15 or param.get("key") == "r015":
                return row
        if self.table.rowCount() >= 15:
            return 14
        return None

    def _stage_column_width(self) -> int:
        metrics = QFontMetrics(self.table.font())
        width = metrics.horizontalAdvance(STAGE_WIDTH_TEXT) + 20
        row = self._stage_width_row()
        if row is None:
            return width
        for index, column in enumerate((self.catalog or {}).get("columns") or []):
            if column.get("kind") not in (None, "", "stage"):
                continue
            item = self.table.item(row, DATA_COLUMN + index)
            if item is not None and item.text():
                width = max(width, metrics.horizontalAdvance(item.text()) + 20)
        return width

    def _number_column_width(self) -> int:
        header_font = QFont(self.table.font())
        header_font.setBold(True)
        header_font.setPointSize(10)
        width = QFontMetrics(header_font).horizontalAdvance("№") + 10
        metrics = QFontMetrics(self.table.font())
        for row in range(self.table.rowCount()):
            if self.table.columnSpan(row, 0) > 1:
                continue
            item = self.table.item(row, 0)
            text = item.text().strip() if item is not None else ""
            if text.isdigit():
                width = max(width, metrics.horizontalAdvance(text) + 10)
        return width

    def _designation_column_width(self) -> int:
        header_font = QFont(self.table.font())
        header_font.setBold(True)
        header_font.setPointSize(10)
        width = QFontMetrics(header_font).horizontalAdvance("Обозначение") + 28
        metrics = QFontMetrics(self.table.font())
        for row in range(self.table.rowCount()):
            item = self.table.item(row, 2)
            if item is not None and item.text():
                width = max(width, metrics.horizontalAdvance(item.text()) + 28)
        return width

    def _rebuild_table(self) -> None:
        catalog = self.catalog
        self._rebuilding = True
        self.table.blockSignals(True)
        try:
            self.table.clear()
            if not catalog:
                self._shown_parameters = []
                self.table_caption.clear()
                self.table_caption.hide()
                self.table.setRowCount(0)
                self.table.setColumnCount(0)
                return
            columns = catalog.get("columns") or []
            titles: list[str] = []
            parameters = []
            for param in catalog.get("parameters") or []:
                label = param.get("label") or ""
                if _is_table_caption(label):
                    titles.append(" ".join(label.split()))
                else:
                    parameters.append(param)
            if not titles:
                sheet_name = (self.workbook or {}).get("sheet_name") or ""
                if _is_table_caption(sheet_name):
                    titles.append(" ".join(sheet_name.split()))
            self._shown_parameters = parameters
            self.table_caption.setText("\n".join(titles))
            self.table_caption.setVisible(bool(titles))
            self.table.setColumnCount(DATA_COLUMN + len(columns))
            self.table.setRowCount(len(parameters))
            self.table.clearSpans()
            self.table.setHorizontalHeaderLabels(
                ["№", "Наименование параметра", "Обозначение", "Ед. изм."] + [col.get("label") or "" for col in columns]
            )
            header = self.table.horizontalHeader()
            header.setSectionResizeMode(0, QHeaderView.ResizeMode.Interactive)
            header.resizeSection(1, 80)
            header.setMinimumSectionSize(18)
            self.table.verticalHeader().setDefaultSectionSize(22)
            self._hide_row_numbers()
            number = 0
            for row, param in enumerate(parameters):
                unit = param.get("unit") or ""
                stage_mark = is_stage_mark_param(param)
                editable = param.get("row_kind") == "editable"
                if editable:
                    number += 1
                row_bg = QBrush(QColor(SECTION_BG if not editable else PARAM_BG))
                if stage_mark:
                    self.table.setSpan(row, 0, 1, DATA_COLUMN)
                    label_item = QTableWidgetItem(STAGE_MARK_LABEL)
                    label_item.setFlags(Qt.ItemFlag.ItemIsEnabled | Qt.ItemFlag.ItemIsSelectable)
                    label_item.setData(PARAM_ROLE, param.get("key"))
                    label_item.setData(KIND_ROLE, "param")
                    label_item.setBackground(row_bg)
                    label_item.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
                    self.table.setItem(row, 0, label_item)
                    self.table.setRowHeight(row, 32)
                else:
                    number_item = QTableWidgetItem(str(number) if editable else "")
                    number_item.setFlags(Qt.ItemFlag.ItemIsEnabled | Qt.ItemFlag.ItemIsSelectable)
                    number_item.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
                    number_item.setBackground(row_bg)
                    self.table.setItem(row, 0, number_item)
                    name = QTableWidgetItem(("    " * int(param.get("indent") or 0)) + parameter_display_label(param))
                    name.setFlags(Qt.ItemFlag.ItemIsEnabled | Qt.ItemFlag.ItemIsSelectable)
                    name.setData(PARAM_ROLE, param.get("key"))
                    name.setData(KIND_ROLE, "param")
                    name.setBackground(row_bg)
                    self.table.setItem(row, 1, name)
                    designation = QTableWidgetItem(parameter_designation(param))
                    designation.setFlags(Qt.ItemFlag.ItemIsEnabled | Qt.ItemFlag.ItemIsSelectable)
                    designation.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
                    designation.setBackground(row_bg)
                    self.table.setItem(row, 2, designation)
                    unit_item = QTableWidgetItem(format_unit(unit) if editable else "")
                    unit_item.setData(UNIT_ROLE, unit)
                    unit_item.setFlags(Qt.ItemFlag.ItemIsEnabled | Qt.ItemFlag.ItemIsSelectable)
                    unit_item.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
                    unit_item.setBackground(row_bg)
                    self.table.setItem(row, 3, unit_item)
                for col_index, column in enumerate(columns):
                    cell = self._cells.get(f"{param.get('key')}:{column.get('key')}")
                    text = (cell or {}).get("display") or (cell or {}).get("draft_value") or (cell or {}).get("value") or ""
                    item = QTableWidgetItem("" if stage_mark and is_stage_column(column) else str(text))
                    flags = Qt.ItemFlag.ItemIsEnabled | Qt.ItemFlag.ItemIsSelectable
                    cell_editable = (
                        editable
                        and not (cell or {}).get("locked")
                        and not (cell or {}).get("unified")
                        and self._cells_editable()
                    )
                    if cell_editable:
                        flags |= Qt.ItemFlag.ItemIsEditable
                    item.setFlags(flags)
                    item.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
                    item.setData(PARAM_ROLE, param.get("key"))
                    item.setData(COLUMN_ROLE, column.get("key"))
                    item.setData(OPTIONS_ROLE, (cell or {}).get("options") or param.get("options") or [])
                    item.setData(KIND_ROLE, "cell")
                    if stage_mark:
                        item.setData(STAGE_VALUE_ROLE, str(text))
                    color = _status_color(
                        cell,
                        param.get("row_kind") or "editable",
                        show_changes=self._show_change_highlight(),
                    )
                    if color:
                        item.setBackground(QBrush(color))
                    elif stage_mark:
                        item.setBackground(row_bg)
                    self._decorate_cell_item(item, cell)
                    self.table.setItem(row, DATA_COLUMN + col_index, item)
                    if stage_mark and is_stage_column(column):
                        editor = StageMarkEditor(self.table)
                        editor.set_value(str(text))
                        editor.set_writable(self._cells_editable())
                        editor.value_changed.connect(
                            lambda value, p=param.get("key"), c=column.get("key"): self._stage_mark_changed(p, c, value)
                        )
                        self.table.setCellWidget(row, DATA_COLUMN + col_index, editor)
            self._refresh_stage_mark_digits()
            self.table.resizeColumnsToContents()
            header = self.table.horizontalHeader()
            header.resizeSection(0, self._number_column_width())
            header.resizeSection(1, self._parameter_column_width())
            header.resizeSection(2, self._designation_column_width())
            header.resizeSection(3, 80)
            stage_width = self._stage_column_width()
            for index, column in enumerate(columns):
                if column.get("kind") not in (None, "", "stage"):
                    continue
                header.resizeSection(DATA_COLUMN + index, stage_width)
            self.table.sync_frozen()
            self._hide_row_numbers()
            if self._selected:
                self._apply_highlight(*self._selected)
        finally:
            self.table.blockSignals(False)
            self._rebuilding = False

    def _refresh_data_cells(self) -> None:
        catalog = self.catalog or {}
        columns = catalog.get("columns") or []
        parameters = self._shown_parameters or []
        if self.table.rowCount() != len(parameters) or self.table.columnCount() != DATA_COLUMN + len(columns):
            self._rebuild_table()
            return
        self._rebuilding = True
        self.table.blockSignals(True)
        try:
            show_changes = self._show_change_highlight()
            cells_editable = self._cells_editable()
            for row, param in enumerate(parameters):
                row_kind = param.get("row_kind") or "editable"
                base = QBrush(QColor(SECTION_BG if row_kind != "editable" else PARAM_BG))
                for col_index, column in enumerate(columns):
                    item = self.table.item(row, DATA_COLUMN + col_index)
                    if item is None:
                        continue
                    cell = self._cells.get(f"{param.get('key')}:{column.get('key')}")
                    text = (cell or {}).get("display") or (cell or {}).get("draft_value") or (cell or {}).get("value") or ""
                    widget = self.table.cellWidget(row, DATA_COLUMN + col_index)
                    if isinstance(widget, StageMarkEditor):
                        item.setText("")
                        item.setData(STAGE_VALUE_ROLE, str(text))
                        widget.set_value(str(text))
                        widget.set_writable(cells_editable)
                    else:
                        item.setText(str(text))
                    flags = Qt.ItemFlag.ItemIsEnabled | Qt.ItemFlag.ItemIsSelectable
                    editable = (
                        row_kind == "editable"
                        and not (cell or {}).get("locked")
                        and not (cell or {}).get("unified")
                        and cells_editable
                    )
                    if editable:
                        flags |= Qt.ItemFlag.ItemIsEditable
                    item.setFlags(flags)
                    item.setData(OPTIONS_ROLE, (cell or {}).get("options") or param.get("options") or [])
                    color = _status_color(cell, row_kind, show_changes=show_changes)
                    item.setBackground(QBrush(color) if color else base)
                    self._decorate_cell_item(item, cell)
            if self._selected:
                self._apply_highlight(*self._selected)
        finally:
            self.table.blockSignals(False)
            self._rebuilding = False
        self._refresh_stage_mark_digits()

    def _stage_mark_changed(self, parameter_key: str | None, column_key: str | None, value: str) -> None:
        if self._rebuilding or not parameter_key or not column_key:
            return
        if not self._cells_editable():
            return
        current = self._cells.get(f"{parameter_key}:{column_key}") or {}
        previous = current.get("display") or current.get("draft_value") or current.get("value") or ""
        if value == previous:
            return
        item_row = next((i for i, item in enumerate(self._shown_parameters) if item.get("key") == parameter_key), -1)
        columns = (self.catalog or {}).get("columns") or []
        item_col = next((i for i, item in enumerate(columns) if item.get("key") == column_key), -1)
        if item_row >= 0 and item_col >= 0:
            item = self.table.item(item_row, DATA_COLUMN + item_col)
            if item is not None:
                item.setText("")
                item.setData(STAGE_VALUE_ROLE, value)
        self.confirm_requested.emit(parameter_key, column_key, value, STAGE_MARK_COMMENT, current.get("hyperlink"))
        self._refresh_stage_mark_digits()

    def _set_stage_mark_writable(self, writable: bool) -> None:
        for row in range(self.table.rowCount()):
            for col in range(DATA_COLUMN, self.table.columnCount()):
                widget = self.table.cellWidget(row, col)
                if isinstance(widget, StageMarkEditor):
                    widget.set_writable(writable and self._cells_editable())

    def _refresh_stage_mark_digits(self) -> None:
        marks: dict[str, str] = {}
        row = next((i for i, item in enumerate(self._shown_parameters) if is_stage_mark_param(item)), -1)
        if row < 0:
            return
        for col in range(DATA_COLUMN, self.table.columnCount()):
            widget = self.table.cellWidget(row, col)
            item = self.table.item(row, col)
            key = item.data(COLUMN_ROLE) if item is not None else None
            if not key:
                continue
            if isinstance(widget, StageMarkEditor):
                marks[str(key)] = widget.value()
            elif item is not None:
                marks[str(key)] = item.text()
        for col in range(DATA_COLUMN, self.table.columnCount()):
            widget = self.table.cellWidget(row, col)
            item = self.table.item(row, col)
            if not isinstance(widget, StageMarkEditor) or item is None:
                continue
            key = str(item.data(COLUMN_ROLE) or "")
            base = widget._base()
            widget.set_taken_digits(used_digits_for_base(base, marks, key))

    def _keys_at(self, row: int, column: int) -> tuple[str, str] | None:
        item = self.table.item(row, column)
        if not item:
            return None
        param = item.data(PARAM_ROLE)
        col = item.data(COLUMN_ROLE)
        if param and col:
            return str(param), str(col)
        if param and column == 1:
            self.struct_label.setText(self.table.item(row, 1).text().strip() if self.table.item(row, 1) else "")
            unit_item = self.table.item(row, 3)
            raw_unit = unit_item.data(UNIT_ROLE) if unit_item is not None else ""
            self.struct_unit.setText("" if raw_unit is None else str(raw_unit))
            return None
        return None

    def _select_keys(self, parameter_key: str, column_key: str, emit: bool = True) -> None:
        self._selected = (parameter_key, column_key)
        self._apply_highlight(parameter_key, column_key)
        cell = self._cells.get(f"{parameter_key}:{column_key}") or {}
        editing = self._cells_editable()
        locked = bool(cell.get("locked") or cell.get("unified") or self._view_only())
        self.value_edit.blockSignals(True)
        self.value_edit.setText(self._cell_value(parameter_key, column_key))
        self.value_edit.blockSignals(False)
        self.value_edit.setEnabled(editing and not locked)
        self.link_view.hide()
        param = next((item for item in (self.catalog or {}).get("parameters") or [] if item.get("key") == parameter_key), None)
        col = next((item for item in (self.catalog or {}).get("columns") or [] if item.get("key") == column_key), None)
        unit = format_unit((param or {}).get("unit") or "")
        label = parameter_display_label(param or {})
        self.cell_caption.setText(f"{label}{', ' + unit if unit else ''} / ступень {(col or {}).get('label') or ''}")
        self.history_empty.hide()
        self.edit_row.setVisible(editing and not self._compare_view and not is_stage_mark_param(param))
        if self._compare_view:
            self.view_hint.setText("Только просмотр. История выбранной ячейки — в таблице справа.")
            self.view_hint.show()
            self.comment_box.hide()
        else:
            self.view_hint.setVisible(not editing)
        if cell.get("unified"):
            self.lock_hint.setText("Унификация включена. Изменение значения ячейки запрещено.")
            self.lock_hint.show()
        elif cell.get("locked"):
            self.lock_hint.setText("Поле автоматически заблокировано правилом унификации.")
            self.lock_hint.show()
        else:
            self.lock_hint.hide()
        self.discard_btn.setEnabled(cell.get("status") == "draft")
        if emit:
            self.cell_selected.emit(parameter_key, column_key)
            self.history_needed.emit(parameter_key, column_key)

    def _apply_highlight(self, parameter_key: str, column_key: str) -> None:
        catalog = self.catalog or {}
        parameters = self._shown_parameters
        columns = catalog.get("columns") or []
        sel_row = next((i for i, item in enumerate(parameters) if item.get("key") == parameter_key), -1)
        sel_col = next((i for i, item in enumerate(columns) if item.get("key") == column_key), -1)
        blocked = self.table.signalsBlocked()
        self.table.blockSignals(True)
        try:
            for row, param in enumerate(parameters):
                for col in range(self.table.columnCount()):
                    item = self.table.item(row, col)
                    if not item:
                        continue
                    cell = None
                    if col >= DATA_COLUMN:
                        cell = self._cells.get(f"{param.get('key')}:{columns[col - DATA_COLUMN].get('key')}")
                    if col < DATA_COLUMN:
                        color = QColor(SECTION_BG if param.get("row_kind") != "editable" else PARAM_BG)
                    else:
                        color = _status_color(
                            cell,
                            param.get("row_kind") or "editable",
                            show_changes=self._show_change_highlight(),
                        )
                    if row == sel_row or (col >= DATA_COLUMN and col - DATA_COLUMN == sel_col):
                        if color is None:
                            color = QColor(HIGHLIGHT)
                    if color:
                        item.setBackground(QBrush(color))
                    else:
                        item.setBackground(QBrush())
                    selected = row == sel_row and col >= DATA_COLUMN and col - DATA_COLUMN == sel_col
                    if col >= DATA_COLUMN:
                        self._decorate_cell_item(item, cell, selected=selected)
                    else:
                        item.setForeground(QBrush(QColor("#263238")))
                    if col < DATA_COLUMN:
                        self.table.paint_frozen_item(row, col, item)
        finally:
            self.table.blockSignals(blocked)

    def _cell_entered(self, row: int, column: int) -> None:
        keys = self._keys_at(row, column)
        cell = self._cells.get(f"{keys[0]}:{keys[1]}") if keys else None
        hand = bool((cell or {}).get("hyperlink"))
        self.table.viewport().setCursor(
            Qt.CursorShape.PointingHandCursor if hand else Qt.CursorShape.ArrowCursor
        )
        if keys and keys != self._hover_keys:
            self._hover_keys = keys
            self.last_comment_needed.emit(*keys)

    def _cell_clicked(self, row: int, column: int) -> None:
        keys = self._keys_at(row, column)
        if keys and QApplication.keyboardModifiers() & Qt.KeyboardModifier.ControlModifier:
            cell = self._cells.get(f"{keys[0]}:{keys[1]}") or {}
            if cell.get("hyperlink"):
                self._open_hyperlink(str(cell["hyperlink"]))
                self._select_keys(*keys)
                return
        if not keys:
            parameters = self._shown_parameters
            if 0 <= row < len(parameters):
                self.struct_label.blockSignals(True)
                param = parameters[row]
                label = param.get("label") or ""
                unit = param.get("unit") or ""
                if unit and label.endswith(f", {unit}"):
                    label = label[: -len(unit) - 2].strip()
                self.struct_label.setText(label)
                self.struct_unit.setText(unit)
                indent = int(param.get("indent") or 1)
                self.struct_indent.setCurrentIndex(min(max(indent, 0), 2))
                self.struct_label.setProperty("param_key", param.get("key"))
                self.struct_label.blockSignals(False)
            return
        self._select_keys(*keys)

    def _cell_double(self, row: int, column: int) -> None:
        keys = self._keys_at(row, column)
        if keys:
            self._select_keys(*keys)
        if self.table_mode != "edit":
            return

    def _current_changed(self, row: int, column: int, _prev_row: int, _prev_col: int) -> None:
        keys = self._keys_at(row, column)
        if keys:
            self._select_keys(*keys)

    def _item_changed(self, item: QTableWidgetItem) -> None:
        if self._rebuilding or self.table.signalsBlocked() or self.table_mode != "edit":
            return
        param = item.data(PARAM_ROLE)
        column = item.data(COLUMN_ROLE)
        if not param or not column:
            return
        param_row = next((item for item in self._shown_parameters if item.get("key") == param), None)
        if is_stage_mark_param(param_row):
            return
        current = self._cells.get(f"{param}:{column}") or {}
        text = item.text()
        previous = current.get("display") or current.get("draft_value") or current.get("value") or ""
        if text == previous:
            return
        self.draft_requested.emit(str(param), str(column), text, current.get("hyperlink"))

    def _copy_grid(self) -> QTableWidget:
        focus = QApplication.focusWidget()
        if focus is self.table.frozen or self.table.frozen.isAncestorOf(focus):
            return self.table.frozen
        return self.table

    def _selection_text(self, grid: QTableWidget | None = None) -> str:
        grid = grid or self._copy_grid()
        indexes = [index for index in grid.selectedIndexes() if index.isValid()]
        if not indexes:
            row, column = grid.currentRow(), grid.currentColumn()
            if row < 0 or column < 0:
                return ""
            indexes = [grid.model().index(row, column)]
        rows = sorted({index.row() for index in indexes})
        cols = sorted({index.column() for index in indexes})
        lines: list[str] = []
        for row in range(rows[0], rows[-1] + 1):
            cells: list[str] = []
            for column in range(cols[0], cols[-1] + 1):
                cells.append(self._grid_cell_text(grid, row, column))
            lines.append("\t".join(cells))
        return "\n".join(lines)

    def _copy_cells(self) -> None:
        text = self._selection_text()
        if text == "" and self._selected:
            text = self._cell_value(*self._selected)
        if text == "" and not self._selected:
            return
        QApplication.clipboard().setText(text)

    def _can_paste(self) -> bool:
        return bool(self._cells_editable() and self.catalog)

    def _paste_cells(self) -> None:
        if not self._can_paste():
            return
        raw = QApplication.clipboard().text()
        if raw is None:
            return
        text = str(raw).replace("\r\n", "\n").replace("\r", "\n")
        if text.endswith("\n"):
            text = text[:-1]
        if text == "":
            return
        start_row = self.table.currentRow()
        start_col = self.table.currentColumn()
        if start_row < 0:
            start_row = 0
        if start_col < DATA_COLUMN:
            start_col = DATA_COLUMN
        lines = text.split("\n")
        parameters = self._shown_parameters
        columns = (self.catalog or {}).get("columns") or []
        for row_offset, line in enumerate(lines):
            values = line.split("\t")
            for col_offset, value in enumerate(values):
                row = start_row + row_offset
                column = start_col + col_offset
                if row >= len(parameters) or column < DATA_COLUMN:
                    continue
                col_index = column - DATA_COLUMN
                if col_index >= len(columns):
                    continue
                param = parameters[row]
                if param.get("row_kind") != "editable":
                    continue
                parameter_key = param.get("key")
                column_key = columns[col_index].get("key")
                if not parameter_key or not column_key:
                    continue
                cell = self._cells.get(f"{parameter_key}:{column_key}") or {}
                if cell.get("locked") or cell.get("unified"):
                    continue
                item = self.table.item(row, column)
                if item is None:
                    continue
                if item.text() == value:
                    continue
                item.setText(value)

    def _cell_value(self, parameter_key: str, column_key: str) -> str:
        cell = self._cells.get(f"{parameter_key}:{column_key}") or {}
        parameters = self._shown_parameters
        columns = (self.catalog or {}).get("columns") or []
        row = next((index for index, item in enumerate(parameters) if item.get("key") == parameter_key), -1)
        col = next((index for index, item in enumerate(columns) if item.get("key") == column_key), -1)
        if row >= 0 and col >= 0:
            text = self._grid_cell_text(self.table, row, DATA_COLUMN + col)
            if text:
                return text
        return cell.get("display") or cell.get("draft_value") or cell.get("value") or ""

    def _grid_cell_text(self, grid: QTableWidget, row: int, column: int) -> str:
        if grid is self.table:
            widget = self.table.cellWidget(row, column)
            if isinstance(widget, StageMarkEditor):
                return widget.value()
        item = grid.item(row, column)
        if item is None:
            return ""
        stored = item.data(STAGE_VALUE_ROLE)
        if stored:
            return str(stored)
        return item.text()

    def commit_editor(self) -> None:
        self._commit_editor()

    def _commit_editor(self) -> None:
        if self.table.state() == QAbstractItemView.State.EditingState:
            editor = self.table.focusWidget()
            self.table.setFocus()
            if editor is not None and editor is not self.table:
                editor.clearFocus()
            QApplication.processEvents()

    def _has_drafts(self) -> bool:
        if self.unsaved:
            return True
        return any((cell or {}).get("status") == "draft" for cell in self._cells.values())

    def _can_save_draft(self, parameter_key: str, column_key: str) -> bool:
        if not self._cells_editable():
            return False
        cell = self._cells.get(f"{parameter_key}:{column_key}") or {}
        if cell.get("locked") or cell.get("unified"):
            return False
        if cell.get("status") == "draft":
            return True
        if any(
            item.get("parameter_key") == parameter_key and item.get("column_key") == column_key
            for item in self.unsaved
        ):
            return True
        return self._cell_value(parameter_key, column_key) != (
            cell.get("display") or cell.get("draft_value") or cell.get("value") or ""
        )

    def _confirm(self) -> None:
        if not self._selected:
            return
        self._commit_editor()
        param, column = self._selected
        comment = self.comment_edit.text().strip()
        if not comment:
            self._set_history_visible(True)
            self.comment_edit.setFocus()
            return
        self.confirm_requested.emit(
            param,
            column,
            self.value_edit.text() if self.value_edit.isVisible() else self._cell_value(param, column),
            comment,
            self._current_hyperlink(param, column),
        )
        self.comment_edit.clear()
        self.cell_comment.clear()
        self.comment_box.hide()
        self._draft_save_target = None

    def _discard(self) -> None:
        if self._selected:
            self.discard_requested.emit(*self._selected)

    def _unify(self) -> None:
        if not self._selected or not self._cells_editable():
            return
        param, column = self._selected
        cell = self._cells.get(f"{param}:{column}") or {}
        self.unify_requested.emit(param, column, not bool(cell.get("unified")))

    def _toggle_structure(self) -> None:
        if not self.structure_edit:
            self._open_header_structure()
            return
        self.structure_edit = False
        self.structure_panel.hide()
        self._refresh_hints()

    def _param_key(self) -> str:
        return str(self.struct_label.property("param_key") or "")

    def _save_parameter(self) -> None:
        key = self._param_key()
        if not key:
            return
        indent = int(self.struct_indent.currentData())
        self.update_parameter_requested.emit(
            key,
            {
                "label": self.struct_label.text().strip(),
                "unit": self.struct_unit.text().strip(),
                "indent": indent,
                "row_kind": "section" if indent == 0 else "editable",
            },
        )

    def _add_parameter(self) -> None:
        indent = int(self.struct_indent.currentData())
        self.add_parameter_requested.emit(
            {
                "label": self.struct_label.text().strip() or "Новый параметр",
                "unit": self.struct_unit.text().strip(),
                "indent": indent,
                "row_kind": "section" if indent == 0 else "editable",
                "insert_after": self._param_key() or None,
            }
        )

    def _add_child(self) -> None:
        parent_key = self._param_key()
        parent = next((item for item in (self.catalog or {}).get("parameters") or [] if item.get("key") == parent_key), None)
        indent = min(int((parent or {}).get("indent") or 0) + 1, 2)
        self.add_parameter_requested.emit(
            {
                "label": self.struct_label.text().strip() or "Новый параметр",
                "unit": self.struct_unit.text().strip(),
                "indent": indent,
                "row_kind": "editable",
                "insert_after": parent_key or None,
                "group": (parent or {}).get("key"),
            }
        )

    def _delete_parameter(self) -> None:
        key = self._param_key()
        param = next((item for item in (self.catalog or {}).get("parameters") or [] if item.get("key") == key), None)
        if key and not is_stage_mark_param(param):
            self.delete_parameter_requested.emit(key)

    def _column_picked(self) -> None:
        key = self.column_combo.currentData()
        column = next((item for item in (self.catalog or {}).get("columns") or [] if item.get("key") == key), None)
        if column:
            self.column_label.setText(column.get("label") or "")

    def _save_column(self) -> None:
        key = self.column_combo.currentData()
        if key and self.column_label.text().strip():
            self.update_column_requested.emit(str(key), self.column_label.text().strip())

    def _delete_column(self) -> None:
        key = self.column_combo.currentData()
        if key:
            self.delete_column_requested.emit(str(key))

    def _add_column(self) -> None:
        label = self.new_column.text().strip()
        if label:
            self.add_column_requested.emit(label)
            self.new_column.clear()

    def _sheet_writable(self) -> bool:
        return bool(self.can_write and not self.busy and not self._view_only())

    def _column_key_at(self, logical_index: int) -> str | None:
        columns = (self.catalog or {}).get("columns") or []
        index = logical_index - DATA_COLUMN
        if 0 <= index < len(columns):
            return str(columns[index].get("key") or "") or None
        return None

    def _select_header_column(self, key: str) -> None:
        index = self.column_combo.findData(key)
        if index >= 0:
            self.column_combo.setCurrentIndex(index)
            self._column_picked()

    def _open_header_structure(self) -> None:
        if not self._sheet_writable():
            return
        self.set_mode("edit")
        self.structure_edit = True
        self.structure_panel.show()
        self._refresh_hints()

    def _header_clicked(self, index: int) -> None:
        key = self._column_key_at(index)
        if key:
            self._select_header_column(key)

    def _header_double_clicked(self, index: int) -> None:
        key = self._column_key_at(index)
        if key:
            self._rename_header_column(key)

    def _header_menu(self, index: int, global_pos) -> None:
        menu = QMenu(self)
        writable = self._sheet_writable()
        key = self._column_key_at(index)
        edit = menu.addAction("Редактировать структуру", self._open_header_structure)
        edit.setEnabled(writable)
        header_edit = menu.addAction("Редактировать структуру шапки", self._open_header_structure)
        header_edit.setEnabled(writable)
        if key:
            column = next((item for item in (self.catalog or {}).get("columns") or [] if item.get("key") == key), None)
            rename = menu.addAction(
                f"Переименовать «{(column or {}).get('label') or key}»…",
                lambda: self._rename_header_column(key),
            )
            rename.setEnabled(writable)
            delete = menu.addAction("Удалить столбец", lambda: self._delete_header_column(key))
            delete.setEnabled(writable)
        add = menu.addAction("Добавить столбец…", self._prompt_add_column)
        add.setEnabled(writable)
        menu.exec(global_pos)

    def _rename_header_column(self, key: str) -> None:
        if not self._sheet_writable():
            return
        column = next((item for item in (self.catalog or {}).get("columns") or [] if item.get("key") == key), None)
        text, ok = QInputDialog.getText(
            self,
            "Столбец шапки",
            "Наименование столбца",
            QLineEdit.EchoMode.Normal,
            (column or {}).get("label") or "",
        )
        if ok and text.strip():
            self.update_column_requested.emit(key, text.strip())

    def _prompt_add_column(self) -> None:
        if not self._sheet_writable():
            return
        text, ok = QInputDialog.getText(self, "Новый столбец", "Наименование столбца")
        if ok and text.strip():
            self.add_column_requested.emit(text.strip())

    def _delete_header_column(self, key: str) -> None:
        self._select_header_column(key)
        self.delete_column_requested.emit(key)

    def _decorate_cell_item(self, item: QTableWidgetItem, cell: dict | None, selected: bool = False) -> None:
        font = item.font()
        has_link = bool((cell or {}).get("hyperlink"))
        font.setUnderline(has_link)
        item.setFont(font)
        if selected or has_link:
            item.setForeground(QBrush(QColor(PRIMARY)))
        else:
            item.setForeground(QBrush(QColor("#263238")))
        url = str((cell or {}).get("hyperlink") or "").strip()
        tips: list[str] = []
        against = (cell or {}).get("compare_against") or []
        if against:
            lines = [
                f"«{item.get('sheet_name') or ''}»: {item.get('value') if item.get('value') not in (None, '') else '—'}"
                for item in against
            ]
            tips.append("Отличается от:\n" + "\n".join(lines))
        if url:
            tips.append("Нажмите Ctrl+ЛКМ, чтобы открыть ссылку")
        item.setToolTip("\n".join(tips))

    def _show_cell_link(self, cell: dict | None) -> None:
        url = str((cell or {}).get("hyperlink") or "").strip()
        if not url:
            self.link_view.hide()
            self.link_view.clear()
            return
        safe = escape(url, quote=True)
        self.link_view.setText(f'Ссылка: <a href="{safe}">{safe}</a>')
        self.link_view.show()

    def _current_hyperlink(self, parameter_key: str, column_key: str) -> str | None:
        cell = self._cells.get(f"{parameter_key}:{column_key}") or {}
        url = str(cell.get("hyperlink") or "").strip()
        return url or None

    def _save_value_draft(self) -> None:
        if not self._selected or self.table_mode != "edit" or not self._sheet_writable():
            return
        param, column = self._selected
        cell = self._cells.get(f"{param}:{column}") or {}
        if cell.get("locked") or cell.get("unified"):
            return
        text = self.value_edit.text()
        previous = cell.get("display") or cell.get("draft_value") or cell.get("value") or ""
        if text == previous:
            return
        self.draft_requested.emit(param, column, text, cell.get("hyperlink"))

    def _edit_hyperlink(self, parameter_key: str, column_key: str) -> None:
        if not self._cells_editable():
            return
        self._select_keys(parameter_key, column_key)
        self._set_history_visible(True)
        cell = self._cells.get(f"{parameter_key}:{column_key}") or {}
        text, ok = QInputDialog.getText(
            self,
            "Ссылка в ячейке",
            "Ссылка на документ",
            QLineEdit.EchoMode.Normal,
            cell.get("hyperlink") or "",
        )
        if ok:
            self._set_hyperlink(parameter_key, column_key, text.strip() or None)

    def _set_hyperlink(self, parameter_key: str, column_key: str, hyperlink: str | None) -> None:
        self.draft_requested.emit(parameter_key, column_key, self._cell_value(parameter_key, column_key), hyperlink)

    def _open_hyperlink(self, url: str) -> None:
        target = (url or "").strip()
        if not target:
            return
        QDesktopServices.openUrl(QUrl.fromUserInput(target))

    def _sheet_changed(self, sheet_id: str) -> None:
        if sheet_id and sheet_id != (self.workbook or {}).get("id"):
            self.sheet_selected.emit(str(sheet_id))

    def _sheet_menu_at(self, sheet_id: str, global_pos) -> None:
        menu = self._sheet_context_menu(sheet_id)
        if menu:
            menu.exec(global_pos)

    def _sheet_context_menu(self, sheet_id: str) -> QMenu | None:
        sheet = next((item for item in self.sheets if item.get("id") == sheet_id), None)
        if not sheet:
            return None
        menu = QMenu(self)
        writable = self.can_write and not self.busy
        compare = menu.addAction("Сравнить данные", lambda: self.sheet_compare_requested.emit(sheet_id))
        compare.setEnabled(len(self.sheets) > 1 and not self.busy)
        menu.addSeparator()
        rename = menu.addAction("Переименовать лист", lambda: self.sheet_rename_requested.emit(sheet_id))
        rename.setEnabled(writable and not sheet.get("is_base"))
        if not sheet.get("is_base"):
            assign_base = menu.addAction("Назначить базовым листом", lambda: self.sheet_base_requested.emit(sheet_id))
            assign_base.setEnabled(writable)
        if not sheet.get("is_primary") and not sheet.get("is_base"):
            if sheet.get("is_issued"):
                kind_menu = menu.addMenu("Тип выдачи")
                current = normalize_issued_kind(sheet.get("issued_kind"), True)
                for key, name in CHOICES:
                    action = kind_menu.addAction(issued_kind_icon(key), name)
                    action.setCheckable(True)
                    action.setChecked(key == current)
                    action.triggered.connect(
                        lambda _checked=False, sid=sheet_id, kind=key: self.sheet_issued_requested.emit(sid, True, kind)
                    )
                clear = menu.addAction(
                    "Снять отметку «Выдано»",
                    lambda _=False, sid=sheet_id: self.sheet_issued_requested.emit(sid, False, ""),
                )
                clear.setEnabled(writable)
                kind_menu.setEnabled(writable)
            else:
                issue_menu = menu.addMenu("Отметить как выданный")
                for key, name in CHOICES:
                    issue_menu.addAction(
                        issued_kind_icon(key),
                        name,
                        lambda _checked=False, sid=sheet_id, kind=key: self.sheet_issued_requested.emit(sid, True, kind),
                    )
                issue_menu.setEnabled(writable)
        if sheet.get("is_primary") and not sheet.get("is_base"):
            show_changes = bool(sheet.get("show_change_highlight", True))
            highlight = menu.addAction(
                "Скрыть подсветку изменённых ячеек" if show_changes else "Показать изменённые ячейки",
                lambda _checked=False, sid=sheet_id, enabled=not show_changes: self.sheet_change_highlight_requested.emit(
                    sid, enabled
                ),
            )
            highlight.setEnabled(writable)
        delete = menu.addAction("Удалить лист", lambda: self.sheet_delete_requested.emit(sheet_id))
        delete.setEnabled(
            writable and len(self.sheets) > 1 and not sheet.get("is_base") and not sheet.get("is_primary")
        )
        return menu

    def eventFilter(self, watched, event) -> bool:  # noqa: N802
        if watched is self.table.viewport() and event.type() == QEvent.Type.Leave:
            self.table.viewport().setCursor(Qt.CursorShape.ArrowCursor)
        if event.type() == QEvent.Type.ContextMenu and self.history_panel.isVisible():
            if watched in {self.history_table, self.history_table.viewport()}:
                return super().eventFilter(watched, event)
            if (watched is self.history_panel or self.history_panel.isAncestorOf(watched)) and not isinstance(
                watched, (QLineEdit, QPlainTextEdit)
            ):
                global_pos = event.globalPosition().toPoint() if hasattr(event, "globalPosition") else event.globalPos()
                self._exec_history_menu(global_pos)
                return True
        return super().eventFilter(watched, event)

    def _history_context_menu(self) -> QMenu:
        menu = QMenu(self)
        menu.addAction("Скрыть историю", lambda: self._set_history_visible(False))
        menu.addSeparator()
        heading = menu.addAction("Расположение панели")
        heading.setEnabled(False)
        right = menu.addAction("Справа", lambda: self.history_position_requested.emit("right"))
        bottom = menu.addAction("Снизу", lambda: self.history_position_requested.emit("bottom"))
        on_bottom = self._history_position == "bottom"
        right.setText("Справа" if on_bottom else "✓ Справа")
        bottom.setText("✓ Снизу" if on_bottom else "Снизу")
        return menu

    def _exec_history_menu(self, global_pos) -> None:
        self._history_context_menu().exec(global_pos)

    def _history_menu(self, pos) -> None:
        if not self.history_panel.isVisible():
            return
        sender = self.sender()
        origin = sender.mapToGlobal(pos) if sender is not None else self.history_panel.mapToGlobal(pos)
        self._exec_history_menu(origin)

    def _frozen_menu(self, global_pos) -> None:
        index = self.table.frozen.indexAt(self.table.frozen.viewport().mapFromGlobal(global_pos))
        self._show_table_menu(index.row(), index.column(), global_pos)

    def _cell_menu(self, pos) -> None:
        item = self.table.itemAt(pos)
        row = item.row() if item else self.table.indexAt(pos).row()
        column = item.column() if item else self.table.indexAt(pos).column()
        self._show_table_menu(row, column, self.table.viewport().mapToGlobal(pos))

    def _show_table_menu(self, row: int, column: int, global_pos) -> None:
        keys = self._keys_at(row, column) if row >= 0 and column >= 0 else None
        menu = QMenu(self)
        if 0 <= column < DATA_COLUMN:
            structure = menu.addAction("Редактировать структуру", self._open_header_structure)
            structure.setEnabled(self._sheet_writable())
        copy_act = menu.addAction("Копировать", self._copy_cells)
        copy_act.setEnabled(row >= 0 and column >= 0)
        paste_act = menu.addAction("Вставить", self._paste_cells)
        paste_act.setEnabled(self._can_paste())
        if not keys:
            menu.addAction("Найти в таблице", self._open_find)
            if self.history_panel.isVisible():
                menu.addAction("Скрыть историю", lambda: self._set_history_visible(False))
            else:
                menu.addAction("Показать историю", lambda: self._set_history_visible(True))
            menu.exec(global_pos)
            return
        param, col_key = keys
        self._select_keys(param, col_key)
        cell = self._cells.get(f"{param}:{col_key}") or {}
        locked = bool(cell.get("locked") or cell.get("unified") or not self._cells_editable())
        edit_act = menu.addAction("Изменить данные в ячейке", lambda: self._start_edit(param, col_key))
        edit_act.setEnabled(self._cells_editable() and not cell.get("locked") and not cell.get("unified"))
        menu.addAction("Найти в таблице", self._open_find)
        if self.history_panel.isVisible():
            menu.addAction("Скрыть историю", lambda: self._set_history_visible(False))
        menu.addAction("Показать историю", lambda: self._show_history_for(param, col_key))
        unify = QAction("Снять унификацию" if cell.get("unified") else "Установить унификацию", self)
        unify.triggered.connect(self._unify)
        unify.setEnabled(self._cells_editable())
        menu.addAction(unify)
        link_label = "Изменить ссылку…" if cell.get("hyperlink") else "Добавить ссылку…"
        link_act = menu.addAction(link_label, lambda: self._edit_hyperlink(param, col_key))
        link_act.setEnabled(self._cells_editable() and not cell.get("locked") and not cell.get("unified"))
        if cell.get("hyperlink"):
            menu.addAction("Открыть ссылку", lambda: self._open_hyperlink(str(cell.get("hyperlink"))))
            clear_link = menu.addAction("Удалить ссылку", lambda: self._set_hyperlink(param, col_key, None))
            clear_link.setEnabled(self._cells_editable() and not cell.get("locked") and not cell.get("unified"))
        comment_act = menu.addAction("Оставить комментарий", self._open_comment)
        comment_act.setEnabled(self._cells_editable() and not cell.get("locked"))
        save_act = menu.addAction("Сохранить черновик", lambda: self._start_draft_save(param, col_key))
        save_act.setEnabled(self._can_save_draft(param, col_key))
        all_act = menu.addAction("Сохранить все черновики", lambda: self.save_all_drafts_requested.emit())
        all_act.setEnabled(self._has_drafts() and self._cells_editable())
        menu.exec(global_pos)

    def _show_history_for(self, parameter_key: str, column_key: str) -> None:
        self._set_history_visible(True)
        self._select_keys(parameter_key, column_key)

    def _start_edit(self, parameter_key: str, column_key: str) -> None:
        if not self._cells_editable():
            return
        self._select_keys(parameter_key, column_key)
        row = self.table.currentRow()
        col = self.table.currentColumn()
        if row >= 0 and col >= DATA_COLUMN:
            self.table.editItem(self.table.item(row, col))

    def _open_comment(self) -> None:
        self._draft_save_target = None
        self._set_history_visible(True)
        self.comment_label.setText("Комментарий к ячейке")
        self.add_comment_btn.setText("Добавить комментарий")
        self.comment_box.show()
        self.cell_comment.setFocus()

    def _start_draft_save(self, parameter_key: str, column_key: str) -> None:
        if not self._cells_editable():
            return
        self._commit_editor()
        self._select_keys(parameter_key, column_key)
        self._draft_save_target = None
        self._set_history_visible(True)
        self.comment_box.hide()
        self.comment_edit.setFocus()
        self.comment_edit.selectAll()

    def _cancel_comment(self) -> None:
        self._draft_save_target = None
        self.cell_comment.clear()
        self.comment_box.hide()
        self.add_comment_btn.setText("Добавить комментарий")

    def _submit_comment(self) -> None:
        text = self.cell_comment.toPlainText().strip()
        if not text:
            self.cell_comment.setFocus()
            return
        if self._draft_save_target:
            param, column = self._draft_save_target
            self.confirm_requested.emit(
                param,
                column,
                self._cell_value(param, column),
                text,
                self._current_hyperlink(param, column),
            )
            self._cancel_comment()
            self.comment_edit.clear()
            return
        if not self._selected:
            return
        self.comment_requested.emit(*self._selected, text)
        self._cancel_comment()

    def _open_find(self) -> None:
        self.find_bar.show()
        self.find_input.setFocus()
        self.find_input.selectAll()

    def _find(self, text: str) -> None:
        needle = text.strip().casefold()
        self._find_hits = []
        if needle:
            for row in range(self.table.rowCount()):
                for col in range(self.table.columnCount()):
                    item = self.table.item(row, col)
                    if item and needle in item.text().casefold():
                        self._find_hits.append((row, col))
        self._find_index = 0
        self.find_count.setText(f"{len(self._find_hits)} совп." if self._find_hits else "")
        if self._find_hits:
            row, col = self._find_hits[0]
            self.table.setCurrentCell(row, col)

    def _step_find(self, delta: int) -> None:
        if not self._find_hits:
            return
        self._find_index = (self._find_index + delta) % len(self._find_hits)
        row, col = self._find_hits[self._find_index]
        self.table.setCurrentCell(row, col)
