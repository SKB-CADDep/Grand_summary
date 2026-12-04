from __future__ import annotations

from pathlib import Path

from PyQt6.QtCore import Qt
from PyQt6.QtGui import QCursor
from PyQt6.QtWidgets import (
    QApplication,
    QCheckBox,
    QComboBox,
    QFileDialog,
    QFrame,
    QHBoxLayout,
    QLabel,
    QMainWindow,
    QMessageBox,
    QPushButton,
    QScrollArea,
    QStackedWidget,
    QVBoxLayout,
    QWidget,
)

from desktop.client import ApiClient, ApiError
from desktop.ui.report_page import included_report_selection, ordered_report_keys
from desktop.ui.style import configure_independent_window
from desktop.ui.table_page import TablePage


class SheetCompareWindow(QMainWindow):
    def __init__(
        self,
        client: ApiClient,
        source_id: str,
        source_name: str,
        sheets: list[dict],
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(None)
        self.client = client
        self.source_id = source_id
        self.source_name = source_name
        self.sheets = list(sheets)
        self._compare_body: dict = {}
        self.setWindowTitle(f"Сравнение данных — {source_name}")
        configure_independent_window(self)
        self.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose, True)
        if parent is not None:
            self.setWindowIcon(parent.windowIcon())
        self.resize(1180, 760)
        self.setMinimumSize(880, 560)

        host = QWidget()
        self.setCentralWidget(host)
        root = QVBoxLayout(host)
        root.setContentsMargins(12, 12, 12, 12)
        self.stack = QStackedWidget()
        root.addWidget(self.stack, 1)

        picker = QWidget()
        pick = QVBoxLayout(picker)
        heading = QLabel(f"Сравнить «{source_name}» с другими вкладками")
        heading.setStyleSheet("font-size: 16px; font-weight: 600;")
        pick.addWidget(heading)
        hint = QLabel(
            "Отметьте таблицы и при необходимости задайте диапазон вкладок, затем откройте сравнение. "
            "После сравнения можно выгрузить тот же отчёт Word или PDF, что на вкладке «Отчёт»."
        )
        hint.setProperty("role", "hint")
        hint.setWordWrap(True)
        pick.addWidget(hint)
        bulk = QHBoxLayout()
        all_btn = QPushButton("Отметить все")
        none_btn = QPushButton("Снять все")
        all_btn.clicked.connect(lambda: self._set_all_sheets(True))
        none_btn.clicked.connect(lambda: self._set_all_sheets(False))
        bulk.addWidget(all_btn)
        bulk.addWidget(none_btn)
        bulk.addStretch(1)
        pick.addLayout(bulk)
        self.checks_host = QWidget()
        self.checks_layout = QVBoxLayout(self.checks_host)
        self.checks_layout.setContentsMargins(0, 0, 0, 0)
        self.checks_layout.setSpacing(4)
        self._boxes: list[QCheckBox] = []
        others = [sheet for sheet in self.sheets if str(sheet.get("id") or "") != source_id]
        if not others:
            empty = QLabel("Других вкладок для сравнения нет.")
            empty.setProperty("role", "hint")
            pick.addWidget(empty)
        for sheet in others:
            box = QCheckBox(sheet.get("name") or "")
            box.setProperty("sheet_id", sheet.get("id"))
            self.checks_layout.addWidget(box)
            self._boxes.append(box)
        self.checks_layout.addStretch(1)
        scroller = QScrollArea()
        scroller.setWidgetResizable(True)
        scroller.setFrameShape(QFrame.Shape.NoFrame)
        scroller.setWidget(self.checks_host)
        pick.addWidget(scroller, 1)
        range_row = QHBoxLayout()
        range_row.addWidget(QLabel("Диапазон с"))
        self.range_from = QComboBox()
        self.range_to = QComboBox()
        for combo in (self.range_from, self.range_to):
            combo.addItem("не выбран", None)
            for sheet in self.sheets:
                combo.addItem(sheet.get("name") or "", sheet.get("id"))
        range_row.addWidget(self.range_from, 1)
        range_row.addWidget(QLabel("по"))
        range_row.addWidget(self.range_to, 1)
        pick.addLayout(range_row)
        self.pick_error = QLabel()
        self.pick_error.setProperty("role", "warn")
        self.pick_error.hide()
        pick.addWidget(self.pick_error)
        pick_buttons = QHBoxLayout()
        pick_buttons.addStretch(1)
        cancel = QPushButton("Закрыть")
        cancel.clicked.connect(self.close)
        show = QPushButton("Показать сравнение")
        show.clicked.connect(self._run_compare)
        pick_buttons.addWidget(cancel)
        pick_buttons.addWidget(show)
        pick.addLayout(pick_buttons)
        self.stack.addWidget(picker)

        result = QWidget()
        result_layout = QVBoxLayout(result)
        result_layout.setContentsMargins(0, 0, 0, 0)
        top = QHBoxLayout()
        back = QPushButton("К выбору таблиц")
        back.clicked.connect(lambda: self.stack.setCurrentIndex(0))
        self.result_hint = QLabel()
        self.result_hint.setProperty("role", "hint")
        self.result_hint.setWordWrap(True)
        top.addWidget(back)
        top.addWidget(self.result_hint, 1)
        result_layout.addLayout(top)
        report_row = QHBoxLayout()
        report_label = QLabel("Отчёт как на вкладке «Отчёт»")
        report_label.setProperty("role", "hint")
        report_row.addWidget(report_label)
        self.report_type = QComboBox()
        self.report_type.addItem("Кастомный отчет", "custom")
        self.report_type.addItem("Исходные данные по проточной части", "short")
        self.report_type.addItem("Исходные данные по облопачиванию", "full")
        self.report_type.setMinimumWidth(280)
        self.report_type.setToolTip("Состав строк и столбцов тот же, что при выгрузке с вкладки «Отчёт».")
        self.report_type.currentIndexChanged.connect(self._refresh_report_actions)
        report_row.addWidget(self.report_type, 1)
        self.word_btn = QPushButton("Экспорт в Word")
        self.pdf_btn = QPushButton("Экспорт в PDF")
        self.word_btn.setToolTip("Две таблицы А3 альбом, как на вкладке «Отчёт».")
        self.pdf_btn.setToolTip("Цветной PDF А3 альбом, как на вкладке «Отчёт».")
        self.word_btn.clicked.connect(lambda: self._export_report("docx"))
        self.pdf_btn.clicked.connect(lambda: self._export_report("pdf"))
        report_row.addWidget(self.word_btn)
        report_row.addWidget(self.pdf_btn)
        result_layout.addLayout(report_row)
        self.report_error = QLabel()
        self.report_error.setProperty("role", "warn")
        self.report_error.hide()
        result_layout.addWidget(self.report_error)
        self.table_page = TablePage()
        self.table_page.configure_compare_view()
        self.table_page.history_needed.connect(self._load_history)
        self.table_page.last_comment_needed.connect(self._last_comment)
        result_layout.addWidget(self.table_page, 1)
        self.stack.addWidget(result)
        self._catalog: dict | None = None
        self._cells: list[dict] = []
        self._refresh_report_actions()

    def _set_all_sheets(self, checked: bool) -> None:
        for box in self._boxes:
            box.setChecked(checked)

    def selection(self) -> dict:
        return {
            "sheet_ids": [str(box.property("sheet_id")) for box in self._boxes if box.isChecked()],
            "range_from": self.range_from.currentData(),
            "range_to": self.range_to.currentData(),
            "combine": "or",
        }

    def _run_compare(self) -> None:
        body = self.selection()
        if not body["sheet_ids"] and not (body["range_from"] and body["range_to"]):
            self.pick_error.setText("Выберите вкладки или диапазон для сравнения.")
            self.pick_error.show()
            return
        self.pick_error.hide()
        self._compare_body = body
        QApplication.setOverrideCursor(QCursor(Qt.CursorShape.WaitCursor))
        try:
            payload = self.client.compare_sheet(self.source_id, body)
        except ApiError as exc:
            QMessageBox.warning(self, "Сравнение", str(exc))
            return
        finally:
            QApplication.restoreOverrideCursor()
        self.show_result(payload)

    def show_result(self, payload: dict) -> None:
        targets = payload.get("targets") or []
        if not targets:
            self.pick_error.setText("Нет вкладок по выбранным условиям.")
            self.pick_error.show()
            return
        names = "», «".join(item.get("sheet_name") or "" for item in targets)
        changed = int(payload.get("changed_count") or 0)
        self.result_hint.setText(
            f"Оранжевым отмечены отличия «{self.source_name}» от: «{names}». Изменённых ячеек: {changed}."
        )
        book = payload.get("workbook") or {}
        self._catalog = payload.get("catalog")
        self._cells = list(book.get("cells") or [])
        self.table_page.set_data(
            object_name=self.source_name,
            catalog=self._catalog,
            workbook=book,
            unsaved=[],
            sheets=self.sheets,
            can_write=False,
            busy=False,
        )
        self.stack.setCurrentIndex(1)
        self.table_page.set_history_layout("right", True, {"right": 360, "bottom": 260})
        self._refresh_report_actions()

    def _load_history(self, parameter_key: str, column_key: str) -> None:
        cell = self.table_page._cells.get(f"{parameter_key}:{column_key}") or {}
        embedded = cell.get("compare_history")
        if embedded:
            self.table_page.set_history(embedded)
            return
        if self.client is None:
            return
        try:
            payload = self.client.compare_cell(self.source_id, parameter_key, column_key, self._compare_body)
            self.table_page.set_history(payload.get("compare_history") or [])
        except ApiError:
            self.table_page.set_history([])

    def _last_comment(self, parameter_key: str, column_key: str) -> None:
        if self.client is None:
            return
        try:
            self.table_page.show_comment_tooltip(
                self.client.last_cell_comment(self.source_id, parameter_key, column_key)
            )
        except ApiError:
            self.table_page.show_comment_tooltip(None)

    def _report_keys(self) -> tuple[list[str], list[str]]:
        kind = str(self.report_type.currentData() or "custom")
        included_params, included_cols = included_report_selection(self._catalog, self._cells, kind)
        return ordered_report_keys(self._catalog, included_params, included_cols)

    def _refresh_report_actions(self) -> None:
        params, cols = self._report_keys()
        ready = bool(self.client and params and cols)
        self.word_btn.setEnabled(ready)
        self.pdf_btn.setEnabled(ready)
        if params and cols:
            self.report_error.hide()
            return
        if str(self.report_type.currentData() or "custom") == "custom":
            self.report_error.setText("Для кастомного отчёта нет сохранённых правок на этом листе. Выберите тип записки или отметьте строки на вкладке «Отчёт».")
        else:
            self.report_error.setText("Для этого типа отчёта нет строк или ступеней.")
        self.report_error.setVisible(self.stack.currentIndex() == 1)

    def _export_report(self, output_format: str) -> None:
        params, cols = self._report_keys()
        if not params or not cols:
            self._refresh_report_actions()
            return
        if output_format == "pdf":
            path, _ = QFileDialog.getSaveFileName(self, "Сохранить PDF", "таблица_ид.pdf", "PDF (*.pdf)")
        else:
            path, _ = QFileDialog.getSaveFileName(self, "Сохранить Word", "таблица_ид.docx", "Word (*.docx)")
        if not path:
            return
        QApplication.setOverrideCursor(QCursor(Qt.CursorShape.WaitCursor))
        try:
            data = self.client.export_report_table(
                self.source_id,
                params,
                cols,
                output_format=output_format,
                report_type=str(self.report_type.currentData() or "custom"),
            )
            Path(path).write_bytes(data)
        except Exception as exc:
            QMessageBox.warning(self, "Отчёт", str(exc))
            return
        finally:
            QApplication.restoreOverrideCursor()
        QMessageBox.information(self, "Отчёт", "Отчёт сохранён")
