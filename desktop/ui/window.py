from __future__ import annotations

import threading
from pathlib import Path

from PyQt6.QtCore import Qt, QSize, QTimer
from PyQt6.QtGui import QKeySequence, QShortcut
from PyQt6.QtWidgets import (
    QApplication,
    QFileDialog,
    QInputDialog,
    QLabel,
    QLineEdit,
    QMainWindow,
    QMessageBox,
    QPlainTextEdit,
    QStackedWidget,
    QTableWidget,
    QVBoxLayout,
    QWidget,
)

from desktop.client import ApiClient, ApiError
from desktop.history import clear_keys, expected_at, take_snap, workbook_with_cell
from desktop.ui.chrome import MenuBar, TabStrip, Workspace
from desktop.ui.dialogs import (
    ChangelogDialog,
    GuideChoiceDialog,
    GuideOverlay,
    InstructionDialog,
    JournalDialog,
    NotificationSettingsDialog,
    NotificationsDialog,
    UnsavedDialog,
)
from desktop.ui.object_page import ObjectPage
from desktop.ui.report_page import ReportPage
from desktop.ui.compare_window import SheetCompareWindow
from desktop.ui.table_page import TablePage
from desktop.ui.triangle_page import TrianglePage

APP_TOUR = [
    {
        "title": "Меню и справка",
        "lead": "Верхняя полоса управляет окном и возвращает к этому обучению.",
        "points": [
            "«Файл → Обновить» заново загружает объекты, открытую сводку и уведомления.",
            "Стрелки назад и вперёд отменяют и повторяют любое действие этой сессии, как в Word: Ctrl+Z и Ctrl+Y.",
            "«Журнал изменений пользователей» показывает, кто и какие значения правил.",
            "«Справка» открывает инструкцию, сведения о программе и журнал изменений приложения.",
            "Круглая кнопка «?» в любой момент запускает обучение заново.",
        ],
        "target": "guide-menu",
    },
    {
        "title": "Вкладки",
        "lead": "Работа идёт слева направо: сначала объект, затем данные, затем документ.",
        "points": [
            "«Объект и треугольники» — выбор турбины и загрузка файла тепловиков.",
            "«Таблица ИД» — параметры по ступеням. Без выбранного объекта вкладка закрыта.",
            "«Отчёт» собирает файл Word и тоже открывается только после выбора объекта.",
        ],
        "target": "guide-tabs",
        "tab": "object",
    },
    {
        "title": "Объект",
        "lead": "Сводка всегда привязана к объекту из каталога.",
        "points": [
            "Начните вводить название: станцию, тип турбины или заводской номер.",
            "В списке останутся подходящие объекты. Щёлкните нужный, чтобы открыть его сводку.",
            "Новый объект в программе не создаётся: список берётся из каталога.",
        ],
        "target": "guide-object",
        "tab": "object",
    },
    {
        "title": "Треугольники",
        "lead": "Эта кнопка переносит числа из файла тепловиков в сводку.",
        "points": [
            "В файл входят листы геометрии, проточной части и остальные листы книги.",
            "Значение встаёт в ячейку по названию параметра и номеру ступени.",
            "Импорт создаёт версию 0. Дальше её правят уже в таблице ИД.",
        ],
        "target": "guide-triangle",
        "tab": "object",
    },
    {
        "title": "Таблица ИД",
        "lead": "Эта вкладка открывает таблицу исходных данных выбранного объекта.",
        "points": [
            "Строки — параметры: высоты, углы, площади и остальные величины.",
            "Под шапкой строка «Структурные обозначения ступеней»: в ячейке ступени собирается обозначение из основы, префикса, номера цилиндра и стороны.",
            "Колонки — ступени и камеры КУ.",
            "Жёлтая ячейка ещё не сохранена, зелёная уже записана с комментарием.",
        ],
        "target": "guide-tab-table",
        "tab": "table",
    },
    {
        "title": "Отчёт",
        "lead": "Эта вкладка собирает документ Word по текущей сводке.",
        "points": [
            "Отчёт строится по основной таблице: от начала работы или от последней выданной версии.",
            "«Выдать версию» фиксирует текущий срез отдельным листом и сбрасывает подсветку в основной таблице. Тип выдачи берётся из типа отчёта: проточная часть — предварительные данные, облопачивание — конечные.",
            "Можно выгрузить короткую служебку или полную сводку.",
            "В файл попадают значения и ссылки на чертежи.",
            "Комментарии к ячейкам в Word не выводятся.",
            "Кастомный отчёт по умолчанию берёт только сохранённые правки пользователя; типы «по проточной части» и «по облопачиванию» отмечают строки по таблице «Для отчета +-».",
            "Word и PDF выгружают две таблицы на А3 альбом: диафрагмы с направляющими и диски с рабочими лопатками, с обозначениями ступеней в названии.",
        ],
        "target": "guide-tab-report",
        "tab": "report",
    },
    {
        "title": "Уведомления",
        "lead": "Кнопка показывает сообщения о чужих правках.",
        "points": [
            "Если другой автор сохранил значение, предыдущему автору приходит уведомление.",
            "Пока уведомления не прочитаны, кнопка красная, с восклицательным знаком и лёгким миганием.",
            "Имя пользователя подставляется из Windows, вводить его не нужно.",
        ],
        "target": "guide-notes",
    },
]

TABLE_TOUR = [
    {
        "title": "Режимы таблицы",
        "lead": "Две кнопки слева переключают просмотр и правку.",
        "points": [
            "Глаз — просмотр. Клик выделяет строку и столбец и показывает историю, число не меняется.",
            "Карандаш — редактирование. Значение вводится прямо в ячейке.",
            "При открытии таблицы всегда включён просмотр, чтобы случайно не затереть число.",
        ],
        "target": "guide-table-mode",
        "tab": "table",
    },
    {
        "title": "Цвета ячеек",
        "lead": "Цвет фона показывает, в каком состоянии значение.",
        "points": [
            "Жёлтый — черновик: число уже изменено, но ещё не сохранено с комментарием.",
            "Зелёный — значение зафиксировано.",
            "Серый — заголовок группы или поле, которое закрыло правило.",
            "Оранжевый — число пришло из Excel и ещё подсвечено как импорт.",
        ],
        "target": "guide-table",
        "tab": "table",
    },
    {
        "title": "Ввод значения",
        "lead": "В режиме карандаша правка идёт в самой ячейке таблицы.",
        "points": [
            "Щёлкните ячейку и введите число. Десятичная запятая сохранится точкой: 0,01 станет 0.01.",
            "Стрелки на клавиатуре переходят к соседней ячейке.",
            "Пока нет комментария, ячейка остаётся жёлтой.",
            "Если у ячейки есть ссылка, курсор становится рукой. Ссылку открывает Ctrl и левая кнопка мыши.",
        ],
        "target": "guide-table",
        "tab": "table",
    },
    {
        "title": "Листы",
        "lead": "Полоса вкладок — версии одной сводки.",
        "points": [
            "Основная таблица — рабочий срез. Рядом могут быть база и выданные версии.",
            "Выданный лист появляется только после кнопки «Выдать версию» во вкладке «Отчёт» или при загрузке Excel.",
            "Правый клик по вкладке: переименовать, удалить выданный лист или назначить базовым.",
            "Базовый лист и выданная версия открываются только для просмотра. Работа идёт в основной таблице.",
            "После загрузки нескольких листов Excel оранжевые ячейки видны только в основной таблице. Подсветку можно скрыть правым кликом по вкладке.",
        ],
        "target": "guide-sheet",
        "tab": "table",
    },
    {
        "title": "Сохранение",
        "lead": "Панель справа записывает значение и хранит историю выбранной ячейки.",
        "points": [
            "«Сохранить значение» требует комментарий: без него число останется жёлтым черновиком.",
            "Значение ячейки можно править в таблице или в поле на панели истории.",
            "Ссылку на документ добавляют правым кликом по ячейке. Ссылка попадёт в Word, комментарий — нет.",
            "«Отменить черновик» возвращает последнее сохранённое значение.",
            "Ниже видно, кто, когда и с каким комментарием менял ячейку.",
            "Правый клик по панели истории скрывает её или переносит вниз либо вправо.",
        ],
        "target": "guide-edit",
        "tab": "table",
    },
    {
        "title": "Структура таблицы",
        "lead": "В меню «Работа с проектом» пункт «Редактировать структуру» меняет состав строк и столбцов текущей сводки.",
        "points": [
            "Тот же пункт открывается правым кликом по шапке и по левым столбцам структуры таблицы.",
            "Можно поправить наименование, единицу измерения и уровень вложенности.",
            "«Добавить» создаёт строку, «Добавить вложенный» — строку внутри группы, «Удалить» убирает выбранную.",
            "Там же переименовываются и добавляются столбцы шапки. «Готово» закрывает панель.",
            "На базовом и выданном листе пункт недоступен: такой лист только для просмотра.",
        ],
        "target": "guide-add-param",
        "tab": "table",
    },
]


class MainWindow(QMainWindow):
    def __init__(self, client: ApiClient) -> None:
        super().__init__()
        self.client = client
        self.setWindowTitle("Гранд сводка ИД")
        self.resize(1280, 800)
        self.setMinimumSize(QSize(960, 640))

        self.username = ""
        self.can_write = True
        self.objects: list[dict] = []
        self.selected_id = ""
        self.workbook: dict | None = None
        self.catalog: dict | None = None
        self.unsaved: list[dict] = []
        self.sheets: list[dict] = []
        self.triangles: list[dict] = []
        self.busy = False
        self.undo_stack: list[dict] = []
        self.redo_stack: list[dict] = []
        self._history_busy = False
        self.notes: list[dict] = []
        self.tab = "object"
        self.history_position = "right"
        self.history_panel_open = True
        self.history_sizes = {"right": 360, "bottom": 260}
        self.guide_overlay: GuideOverlay | None = None
        self._compare_windows: list[SheetCompareWindow] = []

        self.object_page = ObjectPage()
        self.triangle_page = TrianglePage()
        self.table_page = TablePage()
        self.report_page = ReportPage()
        self.pages = {
            "object": self.object_page,
            "table": self.table_page,
            "triangles": self.triangle_page,
            "report": self.report_page,
        }

        shell = QWidget()
        shell_layout = QVBoxLayout(shell)
        shell_layout.setContentsMargins(0, 0, 0, 0)
        shell_layout.setSpacing(0)
        self.chrome = MenuBar()
        self.chrome.refresh_requested.connect(self._refresh_application)
        self.chrome.instruction_requested.connect(self._show_instruction)
        self.chrome.about_requested.connect(self._about)
        self.chrome.changelog_requested.connect(self._show_changelog)
        self.chrome.journal_requested.connect(self._show_journal)
        self.chrome.guide_requested.connect(self._offer_guide)
        self.chrome.notes_requested.connect(self._show_notes)
        self.chrome.undo_requested.connect(lambda: self._run_history("undo", from_button=True))
        self.chrome.redo_requested.connect(lambda: self._run_history("redo", from_button=True))
        self.chrome.save_project_requested.connect(self._save_project)
        self.chrome.import_workbook_requested.connect(self._import_workbook)
        self.chrome.export_current_requested.connect(lambda: self._export_excel("current"))
        self.chrome.export_all_requested.connect(lambda: self._export_excel("all"))
        self.chrome.compose_report_requested.connect(self._compose_report)
        self.chrome.edit_structure_requested.connect(self._edit_structure)
        shell_layout.addWidget(self.chrome)

        workspace_wrap = QWidget()
        wrap = QVBoxLayout(workspace_wrap)
        wrap.setContentsMargins(14, 10, 14, 14)
        wrap.setSpacing(8)
        self.message_label = QLabel()
        self.message_label.setProperty("role", "ok")
        self.message_label.hide()
        self.error_label = QLabel()
        self.error_label.setProperty("role", "warn")
        self.error_label.hide()
        wrap.addWidget(self.error_label)
        wrap.addWidget(self.message_label)
        tab_host = QWidget()
        tab_host.setObjectName("tab-host")
        tab_host_layout = QVBoxLayout(tab_host)
        tab_host_layout.setContentsMargins(0, 0, 0, 0)
        tab_host_layout.setSpacing(-1)
        self.tab_strip = TabStrip()
        self.tab_strip.tab_changed.connect(self._try_change_tab)
        tab_host_layout.addWidget(self.tab_strip)
        self.workspace = Workspace()
        self.stack = QStackedWidget()
        for key in ("object", "table", "triangles", "report"):
            self.stack.addWidget(self.pages[key])
        self.workspace.layout_box.addWidget(self.stack)
        tab_host_layout.addWidget(self.workspace, 1)
        self.tab_strip.raise_()
        wrap.addWidget(tab_host, 1)
        shell_layout.addWidget(workspace_wrap, 1)
        self.setCentralWidget(shell)
        self.menuBar().hide()

        self._connect_pages()
        QShortcut(QKeySequence.StandardKey.Undo, self, lambda: self._run_history("undo"))
        QShortcut(QKeySequence.StandardKey.Redo, self, lambda: self._run_history("redo"))

        self.poll_notes = QTimer(self)
        self.poll_notes.timeout.connect(self._poll_notes)
        self.poll_notes.start(30_000)
        self.poll_revision = QTimer(self)
        self.poll_revision.timeout.connect(self._poll_revision)
        self.poll_revision.start(10_000)
        self._backup_running = False
        QTimer.singleShot(8_000, self._backup_database)

        self.reload_all()
        self._load_history_prefs()
        self._maybe_guide()

    def _connect_pages(self) -> None:
        self.object_page.object_selected.connect(self.select_object)
        self.object_page.object_open_table_requested.connect(self.open_object_table)
        self.object_page.subscribe_requested.connect(self._toggle_object_subscription)
        self.object_page.import_parameters_requested.connect(self._import_workbook)
        self.object_page.import_triangle_requested.connect(self._import_triangle)
        self.triangle_page.catalog_needed.connect(self._triangle_catalog)
        self.triangle_page.sync_requested.connect(self._sync_triangles)
        self.table_page.clear_excel_highlight_requested.connect(self._clear_excel_highlight)
        self.table_page.sheet_selected.connect(self.select_sheet)
        self.table_page.sheet_copy_requested.connect(self.copy_sheet)
        self.table_page.sheet_rename_requested.connect(self.rename_sheet)
        self.table_page.sheet_primary_requested.connect(self.set_primary_sheet)
        self.table_page.sheet_ordinary_requested.connect(self.unset_primary_sheet)
        self.table_page.sheet_delete_requested.connect(self.delete_sheet)
        self.table_page.sheet_issued_requested.connect(self.set_sheet_issued)
        self.table_page.sheet_base_requested.connect(self.set_base_sheet)
        self.table_page.sheet_change_highlight_requested.connect(self.set_change_highlight)
        self.table_page.sheet_compare_requested.connect(self._open_sheet_compare)
        self.table_page.draft_requested.connect(self._draft)
        self.table_page.confirm_requested.connect(self._confirm)
        self.table_page.discard_requested.connect(self._discard)
        self.table_page.unify_requested.connect(self._unify)
        self.table_page.history_needed.connect(self._load_history)
        self.table_page.add_parameter_requested.connect(self._add_parameter)
        self.table_page.update_parameter_requested.connect(self._update_parameter)
        self.table_page.delete_parameter_requested.connect(self._delete_parameter)
        self.table_page.add_column_requested.connect(self._add_column)
        self.table_page.update_column_requested.connect(self._update_column)
        self.table_page.delete_column_requested.connect(self._delete_column)
        self.table_page.comment_requested.connect(self._add_comment)
        self.table_page.last_comment_needed.connect(self._last_comment)
        self.table_page.save_all_drafts_requested.connect(self._open_unsaved)
        self.table_page.history_panel_toggled.connect(self._on_table_history_toggle)
        self.table_page.history_position_requested.connect(self._set_history_position)
        self.report_page.preview_requested.connect(self._load_report_sheet)
        self.report_page.export_requested.connect(self._export_report)
        self.report_page.issue_version_requested.connect(self.issue_version)
        self.report_page.note_add_requested.connect(self._add_report_note)
        self.report_page.note_delete_requested.connect(self._delete_report_note)
        self.report_page.layout_changed.connect(self._autosave_report_layout)
        self.report_page.save_named_report_requested.connect(self._save_named_report)
        self.report_page.open_saved_report_requested.connect(self._open_saved_report)

    def _set_busy(self, busy: bool, *, refresh: bool = True) -> None:
        was = self.busy
        self.busy = busy
        if busy and not was:
            QApplication.setOverrideCursor(Qt.CursorShape.WaitCursor)
        elif not busy and was:
            QApplication.restoreOverrideCursor()
        if refresh:
            self._refresh_pages()

    def _info(self, text: str) -> None:
        self.message_label.setText(text)
        self.message_label.setVisible(bool(text))
        self.error_label.hide()
        self.error_label.clear()

    def _fail(self, exc: Exception) -> None:
        message = str(exc)
        self.error_label.setText(message)
        self.error_label.setVisible(bool(message))
        if isinstance(exc, ApiError) and exc.status == 409:
            QMessageBox.warning(self, "Конфликт", "Ячейка уже изменена другим пользователем. Данные обновлены.")

    def _handle(self, exc: Exception) -> None:
        self._fail(exc)
        if self.workbook:
            try:
                self._reload_current()
            except Exception:
                pass

    def reload_all(self) -> None:
        try:
            me = self.client.me()
            self.username = me.get("username") or ""
            self.can_write = bool(me.get("can_write", True))
            self.chrome.set_user(self.username, self.can_write)
            self.objects = self.client.objects()
            self.notes = self.client.notifications()
            self.chrome.set_notes_count(sum(1 for item in self.notes if not item.get("read")))
            self._refresh_pages()
        except Exception as exc:
            self._fail(exc)

    def _refresh_pages(self) -> None:
        has_book = self.workbook is not None
        self.tab_strip.set_enabled(has_book, bool(self.triangles))
        self.tab_strip.set_current(self.tab)
        index = {"object": 0, "table": 1, "triangles": 2, "report": 3}[self.tab]
        self.stack.setCurrentIndex(index)
        self.object_page.set_objects(self.objects, self.selected_id)
        self.object_page.set_busy(self.busy, self.can_write, has_book)
        if self.tab == "triangles":
            self.triangle_page.set_data(self.triangles, self.sheets, self.can_write, self.busy)
        object_name = next((item.get("name") or "" for item in self.objects if item.get("id") == self.selected_id), "")
        self.table_page.set_history_layout(self.history_position, self.history_panel_open, self.history_sizes)
        self.table_page.set_data(
            object_name=object_name,
            catalog=self.catalog,
            workbook=self.workbook,
            unsaved=self.unsaved,
            sheets=self.sheets,
            can_write=self.can_write,
            busy=self.busy,
        )
        if not has_book:
            self.report_page.set_saved_reports([])
        report_sheet = self.report_page.current_sheet_id() if self.tab == "report" else None
        self.report_page.set_sheets(self.sheets, report_sheet or (self.workbook or {}).get("id"))
        if self.tab == "report" and self.workbook and self.catalog:
            current = self.report_page.current_sheet_id() or self.workbook.get("id")
            if current == self.workbook.get("id"):
                self.report_page.set_table_data(
                    self.catalog,
                    self.workbook.get("cells") or [],
                    self.busy,
                    self.workbook.get("id"),
                    self.workbook.get("report_notes") or [],
                    layout=self.workbook.get("report_layout"),
                )
        self._refresh_history_actions()
        book = self.workbook or {}
        self.chrome.set_project_actions(
            has_book=has_book,
            can_write=self.can_write,
            busy=self.busy,
            can_edit_structure=bool(
                has_book
                and self.can_write
                and not self.busy
                and not book.get("is_issued")
                and not book.get("is_base")
            ),
        )

    def _refresh_history_actions(self) -> None:
        can_undo = self.can_write and not self.busy and bool(self.undo_stack)
        can_redo = self.can_write and not self.busy and bool(self.redo_stack)
        undo_tip = f"Отменить: {self.undo_stack[-1]['label']} (Ctrl+Z)" if self.undo_stack else "Отменить (Ctrl+Z)"
        redo_tip = f"Повторить: {self.redo_stack[-1]['label']} (Ctrl+Y)" if self.redo_stack else "Повторить (Ctrl+Y)"
        self.chrome.set_history_actions(can_undo, can_redo, undo_tip, redo_tip)

    def _push_command(self, entry: dict, *, coalesce_draft: bool = False) -> None:
        if (
            coalesce_draft
            and self.undo_stack
            and self.undo_stack[-1]["kind"] == "draft"
            and self.undo_stack[-1].get("parameterKey") == entry.get("parameterKey")
            and self.undo_stack[-1].get("columnKey") == entry.get("columnKey")
            and self.undo_stack[-1].get("sheetId") == entry.get("sheetId")
        ):
            self.undo_stack[-1]["after"] = entry.get("after")
        else:
            self.undo_stack.append(entry)
        self.redo_stack.clear()
        self._refresh_history_actions()

    def _snapshot_ordinary_sheets(self) -> dict[str, dict]:
        snaps: dict[str, dict] = {}
        for item in self.sheets:
            sheet_id = item.get("id")
            if not sheet_id or item.get("is_issued") or item.get("is_base"):
                continue
            try:
                book = self.client.workbook(sheet_id)
                catalog = self.client.catalog(sheet_id)
            except Exception:
                continue
            snaps[sheet_id] = take_snap(book, catalog)
        return snaps

    def _open_sheet_quiet(self, sheet_id: str | None) -> None:
        if not sheet_id:
            return
        if (self.workbook or {}).get("id") == sheet_id:
            return
        self.workbook = self.client.workbook(sheet_id)
        self.catalog = self.client.catalog(sheet_id)
        if self.workbook.get("is_issued") or self.workbook.get("is_base"):
            self.unsaved = []
        else:
            self.unsaved = self.client.unsaved(sheet_id)

    def _restore_snap(self, sheet_id: str, target: dict, other: dict | None, entry: dict, direction: str) -> dict:
        other = other or {"cells": []}
        after = entry.get("after") or {}
        return self.client.restore_session(
            sheet_id,
            {
                "cells": target.get("cells") or [],
                "extra_columns": target.get("extra_columns"),
                "column_overrides": target.get("column_overrides"),
                "deleted_columns": target.get("deleted_columns"),
                "extra_parameters": target.get("extra_parameters"),
                "parameter_overrides": target.get("parameter_overrides"),
                "deleted_parameters": target.get("deleted_parameters"),
                "report_notes": target.get("report_notes"),
                "remove_change_ids": after.get("changeIds") if direction == "undo" else [],
                "add_changes": after.get("changes") if direction == "redo" else [],
                "clear_keys": [
                    {"parameter_key": item["parameter_key"], "column_key": item["column_key"]}
                    for item in clear_keys(other.get("cells") or [], target.get("cells") or [])
                ],
            },
        )

    def _root_id(self) -> str | None:
        if not self.workbook:
            return None
        return self.workbook.get("parent_workbook_id") or self.workbook.get("id")

    def _toggle_object_subscription(self, object_id: str, subscribed: bool) -> None:
        if not object_id:
            return
        try:
            self.client.subscribe_object(object_id, subscribed)
            self.objects = self.client.objects()
            self._refresh_pages()
            name = next((item.get("name") or "" for item in self.objects if item.get("id") == object_id), "")
            if subscribed:
                self._info(
                    f"Подписка на все уведомления объекта «{name}» включена. Уточнить можно в настройке уведомлений."
                )
            else:
                self._info(f"Подписка на все уведомления объекта «{name}» снята.")
        except Exception as exc:
            self._fail(exc)
            self._refresh_pages()

    def open_object_table(self, object_id: str) -> None:
        if not object_id:
            return
        self.select_object(object_id)
        if self.selected_id == object_id and self.workbook:
            self.tab = "table"
            self._refresh_pages()

    def select_object(self, object_id: str) -> None:
        self.selected_id = object_id
        if not object_id:
            self.workbook = None
            self.catalog = None
            self.unsaved = []
            self.sheets = []
            self.triangles = []
            self.undo_stack.clear()
            self.redo_stack.clear()
            self._refresh_pages()
            return
        self._set_busy(True)
        try:
            opened = self.client.open_workbook(object_id)
            self.objects = self.client.objects()
            self._load_sheet_tree(opened.get("id"), opened.get("id"), reset_history=True)
            self._info("Сводка открыта")
        except Exception as exc:
            self._fail(exc)
        finally:
            self._set_busy(False)

    def _load_sheet_tree(self, opened_id: str, active_id: str | None = None, *, reset_history: bool = False) -> None:
        sheets = self.client.sheets(opened_id)
        active = active_id or (sheets[0]["id"] if sheets else opened_id)
        self.workbook = self.client.workbook(active)
        self.catalog = self.client.catalog(active)
        self.unsaved = self.client.unsaved(active)
        self.sheets = sheets
        root = self._root_id() or opened_id
        self.triangles = self.client.triangles(root)
        if reset_history:
            self.undo_stack.clear()
            self.redo_stack.clear()
        self._refresh_pages()

    def _reload_current(self) -> None:
        if not self.workbook:
            return
        workbook_id = self.workbook["id"]
        self.workbook = self.client.workbook(workbook_id)
        self.catalog = self.client.catalog(workbook_id)
        self.unsaved = self.client.unsaved(workbook_id)
        root = self._root_id() or workbook_id
        self.sheets = self.client.sheets(root)
        self.triangles = self.client.triangles(root)
        self._refresh_pages()

    def select_sheet(self, sheet_id: str) -> None:
        if self.unsaved:
            self._fail(Exception("Сначала сохраните или отмените черновики текущего листа."))
            return
        if (self.workbook or {}).get("id") == sheet_id:
            return
        waiting = not self.busy
        self.busy = True
        if waiting:
            QApplication.setOverrideCursor(Qt.CursorShape.WaitCursor)
        try:
            self.workbook = self.client.workbook(sheet_id)
            if self.workbook.get("is_issued") or self.workbook.get("is_base"):
                self.unsaved = []
            else:
                self.unsaved = self.client.unsaved(sheet_id)
            self.busy = False
            self._refresh_pages()
        except Exception as exc:
            self.busy = False
            self._fail(exc)
        finally:
            if waiting:
                QApplication.restoreOverrideCursor()

    def copy_sheet(self, sheet_id: str) -> None:
        source = next((item for item in self.sheets if item.get("id") == sheet_id), None)
        name, ok = QInputDialog.getText(self, "Копия листа", "Название нового листа", text=f"{(source or {}).get('name') or ''} — копия")
        if not ok or not name.strip():
            return
        previous_id = (self.workbook or {}).get("id")
        self._set_busy(True)
        try:
            copy = self.client.copy_sheet(sheet_id, name.strip())
            self._push_command(
                {
                    "label": "Копия листа",
                    "kind": "copy_sheet",
                    "sheetId": copy["id"],
                    "sourceId": sheet_id,
                    "name": name.strip(),
                    "previousId": previous_id,
                    "created": [copy["id"]],
                }
            )
            self._load_sheet_tree(self._root_id() or copy["id"], copy["id"])
            self._info(f"Создан лист «{copy.get('sheet_name') or name}»")
        except Exception as exc:
            self._fail(exc)
        finally:
            self._set_busy(False)

    def rename_sheet(self, sheet_id: str) -> None:
        source = next((item for item in self.sheets if item.get("id") == sheet_id), None)
        name, ok = QInputDialog.getText(self, "Переименовать лист", "Новое название листа", text=(source or {}).get("name") or "")
        if not ok or not name.strip():
            return
        self._set_busy(True)
        try:
            old_name = (source or {}).get("name") or ""
            self.client.rename_sheet(self._root_id() or sheet_id, sheet_id, name.strip())
            self._push_command(
                {
                    "label": "Переименование листа",
                    "kind": "rename_sheet",
                    "sheetId": sheet_id,
                    "beforeName": old_name,
                    "afterName": name.strip(),
                }
            )
            self._reload_current()
            self._info(f"Лист переименован в «{name.strip()}».")
        except Exception as exc:
            self._fail(exc)
        finally:
            self._set_busy(False)

    def set_primary_sheet(self, sheet_id: str) -> None:
        target = next((item for item in self.sheets if item.get("id") == sheet_id), None)
        current = next((item for item in self.sheets if item.get("is_primary")), None)
        if current and QMessageBox.question(
            self,
            "Основной лист",
            f"Основной лист сейчас «{current.get('name')}». Сделать «{(target or {}).get('name')}» основным?",
        ) != QMessageBox.StandardButton.Yes:
            return
        self._set_busy(True)
        try:
            result = self.client.set_primary_sheet(self._root_id() or sheet_id, sheet_id)
            self.sheets = result.get("sheets") or self.sheets
            self._push_command(
                {
                    "label": "Основной лист",
                    "kind": "primary_sheet",
                    "sheetId": sheet_id,
                    "beforeId": (current or {}).get("id"),
                    "afterId": sheet_id,
                }
            )
            self._reload_current()
        except Exception as exc:
            self._fail(exc)
        finally:
            self._set_busy(False)

    def unset_primary_sheet(self, sheet_id: str) -> None:
        self._set_busy(True)
        try:
            result = self.client.unset_primary_sheet(self._root_id() or sheet_id, sheet_id)
            self.sheets = result.get("sheets") or self.sheets
            self._push_command(
                {
                    "label": "Снять основной лист",
                    "kind": "primary_sheet",
                    "sheetId": sheet_id,
                    "beforeId": sheet_id,
                    "afterId": None,
                }
            )
            self._reload_current()
        except Exception as exc:
            self._fail(exc)
        finally:
            self._set_busy(False)

    def set_base_sheet(self, sheet_id: str) -> None:
        source = next((item for item in self.sheets if item.get("id") == sheet_id), None)
        name = (source or {}).get("name") or "лист"
        if QMessageBox.question(
            self,
            "Базовый лист",
            f"Снять базовый срез с «{name}»? Появится лист «База (дата)», он зафиксируется и больше не изменится. Основная таблица останется рабочей.",
        ) != QMessageBox.StandardButton.Yes:
            return
        self._set_busy(True)
        try:
            result = self.client.set_base_sheet(self._root_id() or sheet_id, sheet_id)
            self.sheets = result.get("sheets") or self.sheets
            self._load_sheet_tree(
                self._root_id() or sheet_id,
                result.get("active_sheet_id") or sheet_id,
                reset_history=True,
            )
            assigned = next((item for item in self.sheets if item.get("is_base")), None)
            self._info(f"Лист «{(assigned or {}).get('name') or name}» назначен базовым.")
        except Exception as exc:
            self._fail(exc)
        finally:
            self._set_busy(False)

    def set_change_highlight(self, sheet_id: str, enabled: bool) -> None:
        self._set_busy(True)
        try:
            result = self.client.set_change_highlight(self._root_id() or sheet_id, sheet_id, enabled)
            self.sheets = result.get("sheets") or self.sheets
            self._push_command(
                {
                    "label": "Подсветка изменений" if enabled else "Скрытие подсветки",
                    "kind": "highlight",
                    "sheetId": sheet_id,
                    "enabled": enabled,
                }
            )
            self._load_sheet_tree(self._root_id() or sheet_id, result.get("active_sheet_id") or sheet_id)
            if enabled:
                self._info("Подсветка изменённых ячеек включена.")
            else:
                self._info("Подсветка изменённых ячеек скрыта.")
        except Exception as exc:
            self._fail(exc)
        finally:
            self._set_busy(False)

    def issue_version(self) -> None:
        if not self.workbook:
            return
        if self.unsaved:
            self._fail(Exception("Сначала сохраните или отмените черновики основной таблицы."))
            return
        from desktop.ui.dialogs import choose_issued_kind
        from src.issued_kinds import issued_kind_for_report_type, issued_kind_label

        kind = issued_kind_for_report_type(self.report_page.current_type())
        if not kind:
            kind = choose_issued_kind(
                self,
                "Выдать версию",
                "Зафиксировать текущую основную таблицу как выданный лист? Подсветка в основной таблице сбросится, история в ячейках сохранится.",
            )
        if not kind:
            return
        previous = self.workbook
        previous_catalog = self.catalog
        previous_id = previous["id"]
        self._set_busy(True)
        try:
            result = self.client.issue_version(self._root_id() or self.workbook["id"], kind)
            self.sheets = result.get("sheets") or self.sheets
            issued_id = result.get("issued_sheet_id") or result.get("active_sheet_id")
            after = self.client.workbook(previous_id)
            after_catalog = self.client.catalog(previous_id)
            self._push_command(
                {
                    "label": "Выдача версии",
                    "kind": "issue_version",
                    "sheetId": previous_id,
                    "issuedKind": kind,
                    "created": [issued_id] if issued_id else [],
                    "before": take_snap(previous, previous_catalog),
                    "after": take_snap(after, after_catalog),
                }
            )
            self._load_sheet_tree(self._root_id() or previous_id, issued_id)
            issued = next((item for item in self.sheets if item.get("id") == issued_id), None)
            self._info(
                f"Выдан лист «{(issued or {}).get('name') or issued_id}» ({issued_kind_label(kind)})."
            )
        except Exception as exc:
            self._fail(exc)
        finally:
            self._set_busy(False)

    def set_sheet_issued(self, sheet_id: str, issued: bool, kind: str = "") -> None:
        source = next((item for item in self.sheets if item.get("id") == sheet_id), None)
        self._set_busy(True)
        try:
            previous_kind = (source or {}).get("issued_kind") or ""
            result = self.client.set_sheet_issued(self._root_id() or sheet_id, sheet_id, issued, kind)
            self.sheets = result.get("sheets") or self.sheets
            self._push_command(
                {
                    "label": "Отметка выдачи" if issued else "Снятие отметки выдачи",
                    "kind": "sheet_issued",
                    "sheetId": sheet_id,
                    "beforeIssued": not issued,
                    "afterIssued": issued,
                    "beforeKind": previous_kind,
                    "afterKind": kind,
                }
            )
            self._load_sheet_tree(self._root_id() or sheet_id, result.get("active_sheet_id") or sheet_id)
            name = (source or {}).get("name") or ""
            if issued:
                from src.issued_kinds import issued_kind_label

                self._info(f"Лист «{name}» отмечен как выданная версия ({issued_kind_label(kind)}).")
            else:
                self._info(f"С листа «{name}» снята отметка выданной версии.")
        except Exception as exc:
            self._fail(exc)
        finally:
            self._set_busy(False)

    def delete_sheet(self, sheet_id: str) -> None:
        target = next((item for item in self.sheets if item.get("id") == sheet_id), None)
        if QMessageBox.question(self, "Удалить лист", f"Удалить лист «{(target or {}).get('name')}»?") != QMessageBox.StandardButton.Yes:
            return
        self._set_busy(True)
        try:
            result = self.client.delete_sheet(self._root_id() or sheet_id, sheet_id)
            self.sheets = result.get("sheets") or []
            active = result.get("active_sheet_id")
            if active and (not self.workbook or self.workbook.get("id") == sheet_id or sheet_id == self._root_id()):
                self._load_sheet_tree(active, active, reset_history=True)
            else:
                self.undo_stack.clear()
                self.redo_stack.clear()
                self._reload_current()
        except Exception as exc:
            self._fail(exc)
        finally:
            self._set_busy(False)

    def _edit_structure(self) -> None:
        if not self.workbook:
            return
        self.tab = "table"
        self._refresh_pages()
        self.table_page._open_header_structure()

    def _save_project(self) -> None:
        if not self.workbook:
            return
        self._set_busy(True)
        try:
            result = self.client.save_project(self._root_id() or self.workbook["id"])
            self._reload_current()
            self._info(f"Проект сохранён ({result.get('cell_count') or 0} ячеек)")
        except Exception as exc:
            self._fail(exc)
        finally:
            self._set_busy(False)

    def _import_workbook(self) -> None:
        if not self.workbook or not self.can_write:
            return
        if self.unsaved:
            self._fail(Exception("Сначала сохраните или отмените черновики текущего листа."))
            return
        path, _ = QFileDialog.getOpenFileName(self, "Импортировать Excel", "", "Excel (*.xlsx)")
        if not path:
            return
        self._set_busy(True)
        try:
            root_id = self._root_id() or self.workbook["id"]
            before_ids = {item.get("id") for item in self.sheets}
            before_sheets = self._snapshot_ordinary_sheets()
            result = self.client.import_workbook(root_id, Path(path))
            self.sheets = result.get("sheets") or self.sheets
            active = result.get("active_sheet_id") or self.workbook["id"]
            created = [item["id"] for item in self.sheets if item.get("id") not in before_ids]
            self._push_command(
                {
                    "label": "Загрузка Excel",
                    "kind": "import_excel",
                    "sheetId": active,
                    "path": path,
                    "created": created,
                    "before_sheets": before_sheets,
                }
            )
            self.tab = "table"
            self._load_sheet_tree(root_id, active)
            imported = result.get("imported") or 0
            journaled = result.get("journaled") or 0
            if journaled:
                self._info(
                    f"Импортировано значений: {imported}. Изменения между листами записаны в журнал и подсвечены оранжевым."
                )
            else:
                self._info(f"Импортировано значений: {imported}")
        except Exception as exc:
            self._fail(exc)
        finally:
            self._set_busy(False)

    def _clear_excel_highlight(self) -> None:
        if not self.workbook or not self.can_write:
            return
        self._set_busy(True)
        try:
            before_sheets = self._snapshot_ordinary_sheets()
            result = self.client.clear_excel_highlight(self._root_id() or self.workbook["id"])
            after_sheets = self._snapshot_ordinary_sheets()
            self._push_command(
                {
                    "label": "Снятие оранжевой подсветки",
                    "kind": "multi_restore",
                    "sheetId": self.workbook["id"],
                    "before_sheets": before_sheets,
                    "after_sheets": after_sheets,
                }
            )
            self._reload_current()
            cleared = result.get("cleared") or 0
            if cleared:
                self._info("Оранжевая подсветка истории снята. Записи журнала сохранены.")
            else:
                self._info("Оранжевой подсветки нет.")
        except Exception as exc:
            self._fail(exc)
        finally:
            self._set_busy(False)

    def _import_triangle(self) -> None:
        if not self.workbook:
            return
        path, _ = QFileDialog.getOpenFileName(self, "Импортировать треугольники", "", "Excel (*.xlsx *.xlsm)")
        if not path:
            return
        self._set_busy(True)
        try:
            result = self.client.import_triangle(self._root_id() or self.workbook["id"], Path(path))
            self.triangles = result.get("sheets") or []
            self.tab = "triangles"
            self._refresh_pages()
            names = "», «".join(sheet.get("name") or sheet.get("key") or "" for sheet in self.triangles)
            self._info(f"Импортированы листы «{names}».")
        except Exception as exc:
            self._fail(exc)
        finally:
            self._set_busy(False)

    def _triangle_catalog(self, sheet_id: str) -> None:
        try:
            self.triangle_page.set_catalog(self.client.catalog(sheet_id))
        except Exception as exc:
            self._fail(exc)

    def _sync_triangles(self, target_id: str, mode: str, cells: list, param) -> None:
        if mode == "all" and QMessageBox.question(
            self,
            "Перенос треугольников",
            "Все сопоставимые параметры треугольников заменят соответствующие значения в выбранном листе ИД. Продолжить?",
        ) != QMessageBox.StandardButton.Yes:
            return
        self._set_busy(True)
        try:
            pending = self.client.unsaved(target_id)
            if pending:
                self._fail(Exception("Сначала сохраните или отмените черновики на выбранном листе ИД."))
                return
            previous = self.client.workbook(target_id)
            previous_catalog = self.client.catalog(target_id)
            result = self.client.sync_triangles(
                target_id,
                {"mode": mode, "cells": cells, "target_parameter_key": param},
            )
            self.catalog = self.client.catalog(target_id)
            next_book = self.client.workbook(target_id)
            self._record(
                previous,
                previous_catalog,
                "Перенос из треугольников",
                "sync",
                {},
                next_book,
            )
            self._load_sheet_tree(self._root_id() or target_id, target_id)
            self.tab = "table"
            extra = result.get("unsupported_fields") or []
            unsupported = f" Не перенесены: {', '.join(extra)}." if extra else ""
            written = int(result.get("updated") or 0)
            skipped = int(result.get("skipped") or 0) + int(result.get("conflicts") or 0)
            self._info(
                f"Треугольники синхронизированы: записано {written}, пропущено {skipped}.{unsupported}"
            )
        except Exception as exc:
            self._fail(exc)
        finally:
            self._set_busy(False)

    def _export_excel(self, scope: str) -> None:
        if not self.workbook:
            return
        suggested = "grand_summary.xlsx"
        path, _ = QFileDialog.getSaveFileName(self, "Сохранить Excel", suggested, "Excel (*.xlsx)")
        if not path:
            return
        try:
            data = self.client.export_excel(self.workbook["id"], scope)
            Path(path).write_bytes(data)
            self._info("Файл сохранён")
        except Exception as exc:
            self._fail(exc)

    def _compose_report(self) -> None:
        if not self._remind_drafts():
            return
        main = next(
            (item for item in self.sheets if item.get("is_primary") and not item.get("is_base")),
            self.workbook,
        )
        main_id = (main or {}).get("id")
        if main_id and (not self.workbook or self.workbook.get("id") != main_id):
            try:
                self._load_sheet_tree(self._root_id() or main_id, main_id)
            except Exception as exc:
                self._fail(exc)
                return
        self.tab = "report"
        self._refresh_pages()
        if self.workbook and self.catalog:
            self.report_page.set_table_data(
                self.catalog,
                self.workbook.get("cells") or [],
                sheet_id=self.workbook.get("id"),
                notes=self.workbook.get("report_notes") or [],
                layout=self.workbook.get("report_layout"),
            )
            self._refresh_saved_reports(self.workbook.get("id"))

    def _load_report_sheet(self, sheet_id: str, _type: str) -> None:
        try:
            book = self.client.workbook(sheet_id)
            catalog = self.client.catalog(sheet_id)
            self.report_page.set_table_data(
                catalog,
                book.get("cells") or [],
                sheet_id=sheet_id,
                notes=book.get("report_notes") or [],
                layout=book.get("report_layout"),
            )
            if self.workbook and self.workbook.get("id") == sheet_id:
                self.workbook["report_notes"] = book.get("report_notes") or []
                self.workbook["report_layout"] = book.get("report_layout") or {}
            self._refresh_saved_reports(sheet_id)
        except Exception as exc:
            self._fail(exc)

    def _refresh_saved_reports(self, sheet_id: str | None = None) -> None:
        root = self._root_id() or sheet_id
        if not root:
            self.report_page.set_saved_reports([])
            return
        try:
            reports = self.client.saved_reports(root)
        except Exception as exc:
            self._fail(exc)
            return
        selected = self.report_page.current_saved_report_id()
        self.report_page.set_saved_reports(reports, selected)

    def _autosave_report_layout(self, sheet_id: str, payload: dict) -> None:
        try:
            layout = self.client.save_report_layout(
                sheet_id,
                payload.get("report_type") or "custom",
                payload.get("parameter_keys") or [],
                payload.get("column_keys") or [],
            )
            if self.workbook and self.workbook.get("id") == sheet_id:
                self.workbook["report_layout"] = layout
            report_id = self.report_page.current_saved_report_id()
            if report_id:
                self.client.update_saved_report(
                    self._root_id() or sheet_id,
                    report_id,
                    {
                        "report_type": payload.get("report_type") or "custom",
                        "parameter_keys": payload.get("parameter_keys") or [],
                        "column_keys": payload.get("column_keys") or [],
                        "notes": payload.get("notes") or self.report_page._notes,
                    },
                )
                self._refresh_saved_reports(sheet_id)
        except Exception as exc:
            self._fail(exc)

    def _save_named_report(self, sheet_id: str, name: str, payload: dict) -> None:
        root = self._root_id() or sheet_id
        try:
            created = self.client.create_saved_report(
                root,
                {
                    "name": name,
                    "sheet_id": sheet_id,
                    "report_type": payload.get("report_type") or "custom",
                    "parameter_keys": payload.get("parameter_keys") or [],
                    "column_keys": payload.get("column_keys") or [],
                    "notes": payload.get("notes") or [],
                },
            )
            reports = self.client.saved_reports(root)
            self.report_page.set_saved_reports(reports, created.get("id"))
        except Exception as exc:
            self._fail(exc)

    def _open_saved_report(self, report_id: str) -> None:
        root = self._root_id()
        if not root:
            return
        try:
            reports = self.client.saved_reports(root)
            report = next((item for item in reports if item.get("id") == report_id), None)
            if report is None:
                raise RuntimeError("Сохранённый отчёт не найден")
            sheet_id = str(report.get("sheet_id") or "")
            book = self.client.workbook(sheet_id)
            catalog = self.client.catalog(sheet_id)
            snapshot_notes = [item for item in (report.get("notes") or []) if isinstance(item, dict)]
            notes = (
                self.client.replace_report_notes(sheet_id, snapshot_notes)
                if snapshot_notes
                else book.get("report_notes") or []
            )
            layout = self.client.save_report_layout(
                sheet_id,
                report.get("report_type") or "custom",
                report.get("parameter_keys") or [],
                report.get("column_keys") or [],
            )
            if self.workbook and self.workbook.get("id") == sheet_id:
                self.workbook["report_notes"] = notes
                self.workbook["report_layout"] = layout
            self.report_page.set_sheets(self.sheets, sheet_id)
            self.report_page.set_table_data(
                catalog,
                book.get("cells") or [],
                sheet_id=sheet_id,
                notes=notes,
                layout=layout,
            )
            self.report_page.apply_named_report({**report, "notes": notes})
            self.report_page.set_saved_reports(reports, report_id)
        except Exception as exc:
            self._fail(exc)

    def _sync_active_saved_report_notes(self, notes: list) -> None:
        report_id = self.report_page.current_saved_report_id()
        sheet_id = self.report_page.current_sheet_id()
        if not report_id or not sheet_id:
            return
        try:
            self.client.update_saved_report(
                self._root_id() or sheet_id,
                report_id,
                {"notes": notes},
            )
        except Exception as exc:
            self._fail(exc)

    def _apply_report_notes(self, sheet_id: str, notes: list) -> None:
        if self.workbook and self.workbook.get("id") == sheet_id:
            self.workbook["report_notes"] = notes
        self.report_page.set_notes(notes)
        self._sync_active_saved_report_notes(notes)

    def _add_report_note(self, sheet_id: str, parameter_key: str, column_key: str, text: str) -> None:
        before = list((self.workbook or {}).get("report_notes") or []) if (self.workbook or {}).get("id") == sheet_id else None
        try:
            notes = self.client.add_report_note(sheet_id, parameter_key, column_key, text)
            self._apply_report_notes(sheet_id, notes)
            self._push_command(
                {
                    "label": "Примечание отчёта",
                    "kind": "notes",
                    "sheetId": sheet_id,
                    "beforeNotes": before if before is not None else list(notes[:-1]),
                    "afterNotes": list(notes),
                }
            )
        except Exception as exc:
            self._fail(exc)

    def _delete_report_note(self, sheet_id: str, note_id: str) -> None:
        before = list((self.workbook or {}).get("report_notes") or [])
        try:
            notes = self.client.delete_report_note(sheet_id, note_id)
            self._apply_report_notes(sheet_id, notes)
            self._push_command(
                {
                    "label": "Удаление примечания",
                    "kind": "notes",
                    "sheetId": sheet_id,
                    "beforeNotes": before,
                    "afterNotes": list(notes),
                }
            )
        except Exception as exc:
            self._fail(exc)

    def _export_report(self, sheet_id: str, params: list, cols: list, output_format: str = "docx", report_type: str = "custom") -> None:
        if output_format == "pdf":
            path, _ = QFileDialog.getSaveFileName(self, "Сохранить PDF", "таблица_ид.pdf", "PDF (*.pdf)")
        else:
            path, _ = QFileDialog.getSaveFileName(self, "Сохранить Word", "таблица_ид.docx", "Word (*.docx)")
        if not path:
            return
        try:
            data = self.client.export_report_table(
                sheet_id,
                params,
                cols,
                output_format=output_format,
                report_type=report_type,
            )
            Path(path).write_bytes(data)
            self._info("Отчёт сохранён")
        except Exception as exc:
            self._fail(exc)

    def _record(self, previous: dict, previous_catalog: dict | None, label: str, kind: str, keys: dict, next_book: dict, extra: dict | None = None, cell: dict | None = None) -> None:
        before = take_snap(previous, previous_catalog)
        after = take_snap(next_book, self.catalog, extra)
        entry = {
            "label": label,
            "kind": kind,
            "sheetId": (previous or {}).get("id") or (next_book or {}).get("id"),
            "parameterKey": keys.get("parameterKey"),
            "columnKey": keys.get("columnKey"),
            "before": before,
            "after": after,
        }
        self._push_command(entry, coalesce_draft=kind == "draft")
        self.workbook = next_book
        try:
            self.unsaved = self.client.unsaved(next_book["id"])
        except Exception:
            pass
        if cell is not None and self.tab == "table":
            self.table_page.apply_cell(cell, self.unsaved)
            self._refresh_history_actions()
            return
        self._refresh_pages()

    def _draft(self, parameter_key: str, column_key: str, value: str, hyperlink) -> None:
        if not self.workbook:
            return
        previous = self.workbook
        previous_catalog = self.catalog
        try:
            cell = self.client.patch_cell(
                self.workbook["id"],
                parameter_key,
                column_key,
                {"value": value, "hyperlink": hyperlink, "expected_updated_at": expected_at(self.workbook, parameter_key, column_key)},
            )
            next_book = workbook_with_cell(previous, cell)
            self._record(previous, previous_catalog, "Ввод в ячейке", "draft", {"parameterKey": parameter_key, "columnKey": column_key}, next_book, cell=cell)
        except Exception as exc:
            self._handle(exc)

    def _confirm(self, parameter_key: str, column_key: str, value: str, comment: str, hyperlink, *, raise_on_error: bool = False) -> None:
        if not self.workbook:
            if raise_on_error:
                raise RuntimeError("Нет открытой сводки")
            return
        if not comment.strip():
            self._fail(Exception("Комментарий обязателен для подтверждения ячейки."))
            if raise_on_error:
                raise RuntimeError("Комментарий обязателен для подтверждения ячейки.")
            return
        previous = self.workbook
        previous_catalog = self.catalog
        try:
            cell = self.client.confirm_cell(
                self.workbook["id"],
                parameter_key,
                column_key,
                {
                    "value": value,
                    "comment": comment,
                    "hyperlink": hyperlink,
                    "expected_updated_at": expected_at(self.workbook, parameter_key, column_key),
                },
            )
            next_book = workbook_with_cell(previous, cell)
            log = self.client.history(self.workbook["id"], parameter_key, column_key)
            self.table_page.set_history(log)
            last = log[0] if log else None
            extra = {
                "changeIds": [cell["last_change_id"]] if cell.get("last_change_id") else ([last["id"]] if last else []),
                "changes": [
                    {
                        "id": last["id"],
                        "parameter_key": parameter_key,
                        "column_key": column_key,
                        "author": last.get("author"),
                        "old_value": last.get("old_value"),
                        "new_value": last.get("new_value"),
                        "comment": last.get("comment"),
                    }
                ]
                if last
                else [],
            }
            self._record(previous, previous_catalog, "Сохранение значения", "confirm", {"parameterKey": parameter_key, "columnKey": column_key}, next_book, extra, cell=cell)
        except Exception as exc:
            self._handle(exc)
            if raise_on_error:
                raise

    def _discard(self, parameter_key: str, column_key: str, *, raise_on_error: bool = False) -> None:
        if not self.workbook:
            if raise_on_error:
                raise RuntimeError("Нет открытой сводки")
            return
        previous = self.workbook
        previous_catalog = self.catalog
        try:
            cell = self.client.discard_cell(self.workbook["id"], parameter_key, column_key)
            next_book = workbook_with_cell(previous, cell)
            self._record(previous, previous_catalog, "Отмена черновика", "discard", {"parameterKey": parameter_key, "columnKey": column_key}, next_book, cell=cell)
        except Exception as exc:
            self._handle(exc)
            if raise_on_error:
                raise

    def _unify(self, parameter_key: str, column_key: str, unified: bool) -> None:
        if not self.workbook:
            return
        previous, previous_catalog = self.workbook, self.catalog
        try:
            cell = self.client.set_cell_unification(self.workbook["id"], parameter_key, column_key, {"unified": unified})
            next_book = workbook_with_cell(previous, cell)
            self._record(
                previous,
                previous_catalog,
                "Унификация ячейки" if unified else "Снятие унификации",
                "unify",
                {"parameterKey": parameter_key, "columnKey": column_key},
                next_book,
                cell=cell,
            )
        except Exception as exc:
            self._handle(exc)

    def _load_history(self, parameter_key: str, column_key: str) -> None:
        if not self.workbook:
            return
        try:
            self.table_page.set_history(self.client.history(self.workbook["id"], parameter_key, column_key))
        except Exception as exc:
            self._fail(exc)

    def _open_sheet_compare(self, sheet_id: str) -> None:
        source = next((item for item in self.sheets if item.get("id") == sheet_id), None)
        if source is None:
            return
        for existing in list(self._compare_windows):
            try:
                if existing.source_id != sheet_id:
                    continue
                existing.showNormal()
                existing.raise_()
                existing.activateWindow()
                return
            except RuntimeError:
                self._forget_compare_window(existing)
        window = SheetCompareWindow(
            self.client,
            sheet_id,
            source.get("name") or "Лист",
            self.sheets,
            self,
        )
        window.destroyed.connect(lambda *_args, win=window: self._forget_compare_window(win))
        self._compare_windows.append(window)
        window.show()
        window.raise_()
        window.activateWindow()

    def _forget_compare_window(self, window: SheetCompareWindow) -> None:
        self._compare_windows = [item for item in self._compare_windows if item is not window]

    def _after_structure(self, previous: dict, previous_catalog: dict | None, label: str) -> None:
        if not self.workbook:
            return
        next_book = self.client.workbook(self.workbook["id"])
        self.catalog = self.client.catalog(self.workbook["id"])
        self._record(previous, previous_catalog, label, "structure", {}, next_book)

    def _add_parameter(self, body: dict) -> None:
        if not self.workbook:
            return
        previous, previous_catalog = self.workbook, self.catalog
        try:
            self.client.add_parameter(self.workbook["id"], body)
            self._after_structure(previous, previous_catalog, "Добавление параметра")
        except Exception as exc:
            self._handle(exc)

    def _update_parameter(self, key: str, body: dict) -> None:
        if not self.workbook:
            return
        previous, previous_catalog = self.workbook, self.catalog
        try:
            self.client.update_parameter(self.workbook["id"], key, body)
            self._after_structure(previous, previous_catalog, "Изменение параметра")
        except Exception as exc:
            self._handle(exc)

    def _delete_parameter(self, key: str) -> None:
        if not self.workbook:
            return
        if QMessageBox.question(self, "Удалить строку", "Удалить выбранную строку из этой сводки?") != QMessageBox.StandardButton.Yes:
            return
        previous, previous_catalog = self.workbook, self.catalog
        try:
            self.client.delete_parameter(self.workbook["id"], key)
            self._after_structure(previous, previous_catalog, "Удаление параметра")
        except Exception as exc:
            self._handle(exc)

    def _add_column(self, label: str) -> None:
        if not self.workbook:
            return
        previous, previous_catalog = self.workbook, self.catalog
        try:
            self.client.add_stage(self.workbook["id"], label)
            self._after_structure(previous, previous_catalog, "Добавление столбца")
        except Exception as exc:
            self._handle(exc)

    def _update_column(self, key: str, label: str) -> None:
        if not self.workbook:
            return
        previous, previous_catalog = self.workbook, self.catalog
        try:
            self.client.update_column(self.workbook["id"], key, label)
            self._after_structure(previous, previous_catalog, "Переименование столбца")
        except Exception as exc:
            self._handle(exc)

    def _delete_column(self, key: str) -> None:
        if not self.workbook:
            return
        if QMessageBox.question(self, "Удалить столбец", "Удалить столбец с этого листа?") != QMessageBox.StandardButton.Yes:
            return
        previous, previous_catalog = self.workbook, self.catalog
        try:
            self.client.delete_column(self.workbook["id"], key)
            self._after_structure(previous, previous_catalog, "Удаление столбца")
        except Exception as exc:
            self._handle(exc)

    def _focused_text(self) -> QLineEdit | QPlainTextEdit | None:
        focus = QApplication.focusWidget()
        if isinstance(focus, (QLineEdit, QPlainTextEdit)):
            return focus
        return None

    def _inside_sheet(self, widget: QWidget) -> bool:
        parent = widget.parent()
        while parent is not None:
            if isinstance(parent, QTableWidget):
                return True
            parent = parent.parent()
        return False

    def _edit_text_history(self, editor: QLineEdit | QPlainTextEdit, direction: str) -> bool:
        if direction == "undo" and editor.isUndoAvailable():
            editor.undo()
            return True
        if direction == "redo" and editor.isRedoAvailable():
            editor.redo()
            return True
        return False

    def undo_action(self) -> None:
        self._run_history("undo", from_button=True)

    def redo_action(self) -> None:
        self._run_history("redo", from_button=True)

    def _run_history(self, direction: str, from_button: bool = False) -> None:
        if self._history_busy:
            return
        editor = self._focused_text()
        if editor is not None and not from_button:
            if not self._inside_sheet(editor):
                self._edit_text_history(editor, direction)
                return
            if self._edit_text_history(editor, direction):
                return
        self._history_busy = True
        try:
            if self.tab == "table":
                self.table_page.commit_editor()
            if not self.can_write or self.busy:
                return
            stack = self.undo_stack if direction == "undo" else self.redo_stack
            other = self.redo_stack if direction == "undo" else self.undo_stack
            if not stack:
                return
            entry = stack.pop()
            other.append(entry)
            self._apply_history(entry, direction)
        finally:
            self._history_busy = False

    def _put_history_back(self, entry: dict, direction: str) -> None:
        if direction == "undo":
            if self.redo_stack and self.redo_stack[-1] is entry:
                self.redo_stack.pop()
            self.undo_stack.append(entry)
        else:
            if self.undo_stack and self.undo_stack[-1] is entry:
                self.undo_stack.pop()
            self.redo_stack.append(entry)
        self._refresh_history_actions()

    def _apply_history(self, entry: dict, direction: str) -> None:
        try:
            kind = entry.get("kind") or "session"
            if kind in {"rename_sheet", "primary_sheet", "highlight", "sheet_issued", "copy_sheet", "issue_version", "import_excel", "multi_restore", "notes"}:
                self._apply_command(entry, direction)
            else:
                sheet_id = entry.get("sheetId") or (self.workbook or {}).get("id")
                if not sheet_id:
                    raise RuntimeError("Нет открытой сводки")
                self._open_sheet_quiet(sheet_id)
                target = entry["before"] if direction == "undo" else entry["after"]
                other = entry["after"] if direction == "undo" else entry["before"]
                next_book = self._restore_snap(sheet_id, target, other, entry, direction)
                self.workbook = next_book
                self.catalog = self.client.catalog(next_book["id"])
                self.unsaved = self.client.unsaved(next_book["id"])
        except Exception as exc:
            self._put_history_back(entry, direction)
            self._handle(exc)
            return
        self._refresh_pages()
        selected = self.table_page.current_cell()
        if selected and self.workbook:
            try:
                self.table_page.set_history(self.client.history(self.workbook["id"], *selected))
            except Exception:
                pass

    def _apply_command(self, entry: dict, direction: str) -> None:
        kind = entry["kind"]
        root = self._root_id() or entry.get("sheetId")
        if kind == "rename_sheet":
            name = entry["beforeName"] if direction == "undo" else entry["afterName"]
            self.client.rename_sheet(root, entry["sheetId"], name)
            self._open_sheet_quiet(entry["sheetId"])
            self._reload_current()
            return
        if kind == "highlight":
            enabled = (not entry["enabled"]) if direction == "undo" else entry["enabled"]
            self.client.set_change_highlight(root, entry["sheetId"], enabled)
            self._load_sheet_tree(root, entry.get("sheetId"))
            return
        if kind == "primary_sheet":
            target = entry["beforeId"] if direction == "undo" else entry["afterId"]
            if target:
                self.client.set_primary_sheet(root, target)
            else:
                current = entry["afterId"] if direction == "undo" else entry["beforeId"]
                if current:
                    self.client.unset_primary_sheet(root, current)
            self._reload_current()
            return
        if kind == "sheet_issued":
            issued = entry["beforeIssued"] if direction == "undo" else entry["afterIssued"]
            kind_value = entry["beforeKind"] if direction == "undo" else entry["afterKind"]
            self.client.set_sheet_issued(root, entry["sheetId"], issued, kind_value or "")
            self._load_sheet_tree(root, entry["sheetId"])
            return
        if kind == "copy_sheet":
            if direction == "undo":
                created = (entry.get("created") or [entry.get("sheetId")])[0]
                self.client.delete_sheet(root, created)
                self._load_sheet_tree(root, entry.get("previousId") or root)
            else:
                copy = self.client.copy_sheet(entry["sourceId"], entry["name"])
                entry["created"] = [copy["id"]]
                entry["sheetId"] = copy["id"]
                self._load_sheet_tree(root, copy["id"])
            return
        if kind == "issue_version":
            if direction == "undo":
                for sheet_id in list(entry.get("created") or []):
                    self.client.delete_sheet(root, sheet_id)
                self._restore_snap(entry["sheetId"], entry["before"], entry.get("after"), entry, direction)
                self._load_sheet_tree(root, entry["sheetId"])
            else:
                result = self.client.issue_version(root, entry.get("issuedKind") or "preliminary")
                issued_id = result.get("issued_sheet_id") or result.get("active_sheet_id")
                entry["created"] = [issued_id] if issued_id else []
                after = self.client.workbook(entry["sheetId"])
                after_catalog = self.client.catalog(entry["sheetId"])
                entry["after"] = take_snap(after, after_catalog)
                self._load_sheet_tree(root, issued_id or entry["sheetId"])
            return
        if kind == "import_excel":
            if direction == "undo":
                for sheet_id in list(entry.get("created") or []):
                    try:
                        self.client.delete_sheet(root, sheet_id)
                    except Exception:
                        pass
                for sheet_id, snap in (entry.get("before_sheets") or {}).items():
                    current = take_snap(self.client.workbook(sheet_id), None)
                    self._restore_snap(sheet_id, snap, current, entry, direction)
                self._load_sheet_tree(root, entry.get("sheetId") or root)
            else:
                result = self.client.import_workbook(root, Path(entry["path"]))
                sheets = result.get("sheets") or []
                before_ids = set((entry.get("before_sheets") or {}).keys())
                entry["created"] = [item["id"] for item in sheets if item.get("id") not in before_ids]
                self._load_sheet_tree(root, result.get("active_sheet_id") or entry.get("sheetId"))
            return
        if kind == "multi_restore":
            snaps = entry["before_sheets"] if direction == "undo" else entry.get("after_sheets") or {}
            other_map = entry.get("after_sheets") if direction == "undo" else entry.get("before_sheets") or {}
            for sheet_id, snap in snaps.items():
                self._restore_snap(sheet_id, snap, other_map.get(sheet_id) or {"cells": []}, entry, direction)
            self._load_sheet_tree(root, entry.get("sheetId") or root)
            return
        if kind == "notes":
            notes = entry["beforeNotes"] if direction == "undo" else entry["afterNotes"]
            self._open_sheet_quiet(entry["sheetId"])
            next_book = self.client.restore_session(
                entry["sheetId"],
                {"cells": take_snap(self.workbook, self.catalog).get("cells") or [], "report_notes": notes},
            )
            self.workbook = next_book
            self._apply_report_notes(entry["sheetId"], notes)
            return
        raise RuntimeError(f"Неизвестная команда отмены: {kind}")

    def _try_change_tab(self, next_tab: str) -> None:
        if next_tab == "report" and self.unsaved:
            self.tab_strip.set_current(self.tab)
            if not self._remind_drafts():
                self.tab_strip.set_current(self.tab)
                return
        if next_tab == "report":
            sheet_id = self.report_page.current_sheet_id() or (self.workbook or {}).get("id")
            if sheet_id:
                self._refresh_saved_reports(sheet_id)
        self.tab = next_tab
        self._refresh_pages()

    def _confirm_unsaved_row(self, item: dict, comment: str) -> None:
        self._confirm(
            item["parameter_key"],
            item["column_key"],
            item.get("draft_value") or item.get("value") or "",
            comment,
            None,
            raise_on_error=True,
        )

    def _discard_unsaved_row(self, item: dict) -> None:
        self._discard(item["parameter_key"], item["column_key"], raise_on_error=True)

    def _remind_drafts(self) -> bool:
        """Напоминание перед отчётом. Отмена оставляет черновики и не меняет вкладку."""
        if not self.unsaved or not self.workbook:
            return True
        dialog = UnsavedDialog(
            list(self.unsaved),
            self,
            allow_discard=False,
            on_save=self._confirm_unsaved_row,
        )
        if not dialog.exec():
            return False
        try:
            self.unsaved = self.client.unsaved(self.workbook["id"])
        except Exception:
            return False
        return not self.unsaved

    def _open_unsaved(self) -> None:
        if not self.unsaved or not self.workbook:
            return
        dialog = UnsavedDialog(
            self.unsaved,
            self,
            on_save=self._confirm_unsaved_row,
            on_discard=self._discard_unsaved_row,
        )
        dialog.exec()
        try:
            self.unsaved = self.client.unsaved(self.workbook["id"])
        except Exception:
            pass
        self._reload_current()

    def _refresh_application(self) -> None:
        try:
            status = self.client.update_status()
        except Exception as exc:
            self._fail(exc)
            return
        if not status.get("supported"):
            self.reload_all()
            self._info("Окно обновлено.")
            return
        if not status.get("enabled"):
            self._info(status.get("message") or "Источник обновлений не настроен.")
            return
        if not status.get("update_available"):
            self._info(f"Установлена последняя версия ({status.get('current_version')}).")
            return
        latest = status.get("latest_version") or "новая версия"
        if QMessageBox.question(self, "Обновление", f"Доступна версия {latest}. Скачать её и перезапустить приложение?") != QMessageBox.StandardButton.Yes:
            return
        try:
            result = self.client.apply_update()
            self._info(f"Обновление до версии {result.get('version')} запущено. Приложение перезапустится.")
        except Exception as exc:
            self._fail(exc)

    def _set_history_position(self, position: str) -> None:
        self.history_position = position
        self.history_panel_open = True
        self._save_history_prefs()
        self._refresh_pages()

    def _on_table_history_toggle(self, opened: bool) -> None:
        self.history_panel_open = opened
        self._save_history_prefs()
        self.table_page.set_history_layout(self.history_position, self.history_panel_open, self.history_sizes)

    def _load_history_prefs(self) -> None:
        try:
            prefs = self.client.history_preferences()
        except Exception:
            return
        if not prefs.get("configured"):
            return
        self.history_position = prefs.get("history_position") or "right"
        self.history_panel_open = bool(prefs.get("history_panel_open", True))
        self.history_sizes = {
            "right": int(prefs.get("history_right_width") or 360),
            "bottom": int(prefs.get("history_bottom_height") or 260),
        }
        self.table_page.set_history_layout(self.history_position, self.history_panel_open, self.history_sizes)

    def _save_history_prefs(self) -> None:
        try:
            self.client.save_history_preferences(
                {
                    "history_position": self.history_position,
                    "history_panel_open": self.history_panel_open,
                    "history_right_width": self.history_sizes["right"],
                    "history_bottom_height": self.history_sizes["bottom"],
                }
            )
        except Exception:
            pass

    def _backup_database(self) -> None:
        if self._backup_running:
            return
        self._backup_running = True

        def worker() -> None:
            try:
                from src.services.db_backup import rotate_tiered_backups

                rotate_tiered_backups()
            except Exception:
                pass
            finally:
                self._backup_running = False

        threading.Thread(target=worker, daemon=True).start()

    def _poll_notes(self) -> None:
        try:
            self.notes = self.client.notifications()
            self.chrome.set_notes_count(sum(1 for item in self.notes if not item.get("read")))
        except Exception:
            pass

    def _poll_revision(self) -> None:
        if not self.workbook or self.busy:
            return
        try:
            current = self.client.workbook(self.workbook["id"])
            if current.get("updated_at") != self.workbook.get("updated_at"):
                self._reload_current()
        except Exception:
            pass

    def _add_comment(self, parameter_key: str, column_key: str, comment: str) -> None:
        if not self.workbook:
            return
        previous, previous_catalog = self.workbook, self.catalog
        try:
            cell = self.client.add_cell_comment(
                self.workbook["id"],
                parameter_key,
                column_key,
                {"comment": comment, "expected_updated_at": expected_at(self.workbook, parameter_key, column_key)},
            )
            next_book = workbook_with_cell(previous, cell)
            log = self.client.history(self.workbook["id"], parameter_key, column_key)
            last = log[0] if log else None
            extra = {
                "changeIds": [cell["last_change_id"]] if cell.get("last_change_id") else ([last["id"]] if last else []),
                "changes": [
                    {
                        "id": last["id"],
                        "parameter_key": parameter_key,
                        "column_key": column_key,
                        "author": last.get("author"),
                        "old_value": last.get("old_value"),
                        "new_value": last.get("new_value"),
                        "comment": last.get("comment"),
                    }
                ]
                if last
                else [],
            }
            self._record(
                previous,
                previous_catalog,
                "Комментарий к ячейке",
                "comment",
                {"parameterKey": parameter_key, "columnKey": column_key},
                next_book,
                extra,
                cell=cell,
            )
            self.table_page.set_history(log)
        except Exception as exc:
            self._handle(exc)

    def _last_comment(self, parameter_key: str, column_key: str) -> None:
        if not self.workbook:
            return
        try:
            text = self.client.last_cell_comment(self.workbook["id"], parameter_key, column_key)
            self.table_page.show_comment_tooltip(text)
        except Exception:
            self.table_page.show_comment_tooltip(None)

    def _table_guide_ready(self) -> bool:
        return self.tab == "table" and bool(self.selected_id) and self.workbook is not None

    def _offer_guide(self) -> None:
        choice = GuideChoiceDialog(self, table_ready=self._table_guide_ready())
        if not choice.exec():
            self._mark_guide_seen()
            return
        kind = choice.kind
        choice.deleteLater()
        QTimer.singleShot(0, lambda: self._start_guide(kind))

    def _forget_guide(self, obj=None) -> None:
        if obj is None or obj is self.guide_overlay:
            self.guide_overlay = None

    def _drop_guide_overlay(self) -> None:
        overlay = self.guide_overlay
        self.guide_overlay = None
        if overlay is None:
            return
        try:
            overlay.close()
            overlay.deleteLater()
        except RuntimeError:
            pass

    def _start_guide(self, kind: str) -> None:
        if not self.isVisible():
            return
        if kind == "table" and not self._table_guide_ready():
            return
        self._drop_guide_overlay()
        steps = APP_TOUR if kind == "app" else TABLE_TOUR
        overlay = GuideOverlay(steps, self, self._guide_focus)
        self.guide_overlay = overlay
        overlay.finished.connect(self._mark_guide_seen)
        overlay.destroyed.connect(self._forget_guide)
        overlay.setGeometry(self.rect())
        overlay.show()

    def _guide_focus(self, step: dict) -> None:
        tab = step.get("tab")
        if tab and tab != "table" and tab != self.tab:
            self.tab = tab
            self._refresh_pages()
        elif tab and tab != "table":
            self.tab_strip.set_current(tab)
        if step.get("target") == "guide-edit":
            self.table_page.set_history_layout(self.history_position, True, self.history_sizes)

    def _mark_guide_seen(self) -> None:
        try:
            self.client.mark_guide_seen()
        except Exception:
            pass

    def _maybe_guide(self) -> None:
        try:
            me = self.client.me()
        except Exception:
            return
        if me.get("guide_seen"):
            return
        QTimer.singleShot(700, self._offer_guide)

    def _show_instruction(self) -> None:
        try:
            text = self.client.instruction().get("text") or ""
        except Exception as exc:
            self._fail(exc)
            return
        InstructionDialog(text, self).exec()

    def _show_changelog(self) -> None:
        try:
            data = self.client.changelog()
        except Exception as exc:
            self._fail(exc)
            return
        ChangelogDialog(data.get("releases") or [], self).exec()

    def _show_journal(self) -> None:
        try:
            items = self.client.journal(self.workbook["id"] if self.workbook else None)
        except Exception as exc:
            self._fail(exc)
            return
        JournalDialog(items, self).exec()

    def _show_notes(self) -> None:
        dialog = NotificationsDialog(self.notes, self)
        dialog.settings_requested.connect(self._show_notification_settings)
        dialog.exec()
        for note_id in dialog.selected_ids:
            try:
                self.client.read_notification(note_id)
            except Exception:
                pass
        try:
            self.notes = self.client.notifications()
            self.chrome.set_notes_count(sum(1 for item in self.notes if not item.get("read")))
        except Exception:
            pass

    def _show_notification_settings(self) -> None:
        try:
            settings = self.client.notification_settings()
        except Exception as exc:
            self._fail(exc)
            return
        dialog = NotificationSettingsDialog(settings, self)
        if not dialog.exec():
            return
        try:
            self.client.save_notification_settings(dialog.payload())
        except Exception as exc:
            self._fail(exc)

    def _about(self) -> None:
        try:
            data = self.client.changelog()
            version = data.get("app_version") or ""
        except Exception:
            from src.app_info import APP_VERSION

            version = APP_VERSION
        rights = "ОР (запись)" if self.can_write else "просмотр"
        QMessageBox.information(
            self,
            "О приложении",
            f"Гранд сводка ИД {version}\n"
            f"Пользователь: {self.username}\n"
            f"Права: {rights}\n"
            "Система управления исходными данными проточных частей турбин.\n"
            "Разработчик: Гаврилова Н.Я., ОАП",
        )

    def resizeEvent(self, event) -> None:  # noqa: N802
        super().resizeEvent(event)
        overlay = self.guide_overlay
        if overlay is None:
            return
        try:
            overlay.setGeometry(self.rect())
            overlay._place()
        except RuntimeError:
            self.guide_overlay = None

    def closeEvent(self, event) -> None:  # noqa: N802
        if self.unsaved and self.workbook:
            dialog = UnsavedDialog(
                list(self.unsaved),
                self,
                allow_skip=True,
                allow_discard=False,
                skip_text="Закрыть программу",
                on_save=self._confirm_unsaved_row,
            )
            if not dialog.exec() or (not dialog.skipped and self.unsaved):
                event.ignore()
                return
        self._save_history_prefs()
        for window in list(self._compare_windows):
            try:
                window.close()
            except RuntimeError:
                pass
        try:
            self.client.close()
        except Exception:
            pass
        super().closeEvent(event)
