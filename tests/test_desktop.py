from __future__ import annotations

import inspect

from desktop import run as desktop_run


def test_issued_kind_follows_report_type():
    from src.issued_kinds import FINAL, PRELIMINARY, issued_kind_for_report_type

    assert issued_kind_for_report_type("short") == PRELIMINARY
    assert issued_kind_for_report_type("flow") == PRELIMINARY
    assert issued_kind_for_report_type("full") == FINAL
    assert issued_kind_for_report_type("blading") == FINAL
    assert issued_kind_for_report_type("custom") is None


def test_desktop_run_has_no_webengine():
    source = inspect.getsource(desktop_run)
    assert "QWebEngineView" not in source
    assert "QtWebEngine" not in source
    assert "require_frontend_build" not in source


def test_api_client_talks_to_app(client):
    from desktop.client import ApiClient

    api = ApiClient()
    try:
        me = api.me()
        assert "username" in me
        assert api.objects() == client.get("/api/objects").json()
    finally:
        api.close()


def test_native_ui_imports_without_webengine():
    from desktop.ui.window import MainWindow
    from desktop.ui.table_page import TablePage
    from desktop.ui.object_page import ObjectPage
    from desktop.ui.triangle_page import TrianglePage
    from desktop.ui.report_page import ReportHeader, ReportPage

    assert MainWindow is not None
    assert TablePage is not None
    assert ObjectPage is not None
    assert TrianglePage is not None
    assert ReportPage is not None
    source = inspect.getsource(MainWindow)
    assert "QWebEngineView" not in source
    assert "create_object" not in source
    page_source = inspect.getsource(ObjectPage)
    assert "object_create_requested" not in page_source
    assert "Создать объект" not in page_source
    from desktop.ui.chrome import TabStrip
    from desktop.ui.sheet_table import FrozenSheetTable
    tab_source = inspect.getsource(TabStrip)
    assert "setMinimumWidth" in tab_source
    table_source = inspect.getsource(TablePage)
    assert "Скрыть историю" in table_source
    assert "Показать историю" in table_source
    assert "Добавить ссылку" in table_source
    assert "структуру шапки" in table_source
    assert "clear_highlight_btn" not in table_source
    assert "Снять оранжевую подсветку" not in table_source
    assert "Копировать" in table_source
    assert "_paste_cells" in table_source
    assert "Отметить как выданный" in table_source
    assert "Тип выдачи" in table_source
    assert "edit_btn.setVisible" in table_source
    from desktop.ui.chrome import MenuBar as _MenuBar

    menu_source = inspect.getsource(_MenuBar)
    assert "Работа с проектом" in menu_source
    assert "Выгрузить все листы" in menu_source
    assert "Редактировать структуру" in menu_source
    assert "Сохранить проект" not in table_source
    assert "Выгрузить всё" not in table_source
    report_source = inspect.getsource(ReportPage)
    assert "Предпросмотр таблицы" in report_source
    assert "Выдать версию" in report_source
    assert "Добавить примечание" in report_source
    assert "Сохранить отчёт" not in report_source
    assert "Черновик листа" not in report_source
    assert "Состав строк и столбцов этого листа запоминается сам" in report_source
    from desktop.ui.report_page import PreviewHeader, _COLUMN_GROUP_TITLES

    assert _COLUMN_GROUP_TITLES["stage"] == "Ступени"
    assert "Ступени" in inspect.getsource(PreviewHeader)
    triangle_source = inspect.getsource(TrianglePage)
    assert "Перенести выделенное" in triangle_source
    assert "triangle-subtabs" in triangle_source
    from desktop.ui.triangle_page import (
        SKIP_LEFT_COLUMNS,
        SKIP_TOP_ROWS,
        TriangleGrid,
        excel_from_body,
        is_source_cell,
    )

    assert SKIP_TOP_ROWS == 7
    assert SKIP_LEFT_COLUMNS == 1
    assert excel_from_body(0, 0) == (11, 2)
    assert is_source_cell(11, 2)
    assert not is_source_cell(10, 2)
    grid_source = inspect.getsource(TriangleGrid)
    assert "ExtendedSelection" in grid_source
    assert "triangle-grid-header" in grid_source
    assert "header_menu_requested" in inspect.getsource(FrozenSheetTable)
    assert FrozenSheetTable is not None
    from desktop.ui.table_page import _status_color
    from desktop.ui.style import COMPUTED, CONFIRMED, DRAFT, IMPORTED

    assert _status_color({"status": "initial", "value": "120"}, "editable") is None
    assert _status_color({"status": "draft"}, "editable").name() == DRAFT
    assert _status_color({"status": "confirmed"}, "editable").name() == CONFIRMED
    assert _status_color({"status": "initial", "excel_highlight": True}, "editable").name() == IMPORTED
    assert _status_color({"status": "initial", "excel_highlight": True}, "editable", show_changes=False) is None
    assert _status_color({"status": "confirmed"}, "editable", show_changes=False).name() == CONFIRMED
    assert _status_color({"status": "computed"}, "editable").name() == COMPUTED
    assert _status_color({"status": "empty"}, "section").name() == COMPUTED


def test_clear_orange_highlight_is_not_a_context_action():
    import inspect

    from desktop.ui.table_page import TablePage

    assert not hasattr(TablePage, "_add_clear_highlight_action")
    assert "Снять оранжевую подсветку" not in inspect.getsource(TablePage)


def test_object_search_popup_closes_after_pick(monkeypatch):
    monkeypatch.setenv("QT_QPA_PLATFORM", "offscreen")
    from PyQt6.QtWidgets import QApplication

    app = QApplication.instance() or QApplication([])
    from desktop.ui.object_page import ObjectPage

    page = ObjectPage()
    page.set_objects(
        [
            {"id": "1", "name": "Турбина А-1", "has_workbook": False},
            {"id": "2", "name": "Станция Север", "has_workbook": True},
        ],
        "",
    )
    page._on_typed("турбин")
    assert page.popup.isVisible()
    assert page.suggestions.count() == 1
    from PyQt6.QtGui import QPalette

    highlighted = page.suggestions.palette().color(QPalette.ColorRole.HighlightedText)
    assert highlighted.name() == "#263238"
    page._pick(page.suggestions.item(0))
    assert not page.popup.isVisible()
    assert page.search.text() == "Турбина А-1"
    app.processEvents()


def test_object_tab_shows_work_summary(monkeypatch):
    monkeypatch.setenv("QT_QPA_PLATFORM", "offscreen")
    from PyQt6.QtCore import QPoint
    from PyQt6.QtWidgets import QApplication

    app = QApplication.instance() or QApplication([])
    from desktop.ui.object_page import ObjectPage

    page = ObjectPage()
    opened: list[str] = []
    page.object_open_table_requested.connect(opened.append)
    page.set_objects(
        [
            {"id": "1", "name": "Черновик", "has_workbook": False},
            {
                "id": "2",
                "name": "Станция Север",
                "station": "Север",
                "turbine": "К-300",
                "has_workbook": True,
                "sheet_count": 3,
                "workbook_updated_at": "2026-11-28T10:00:00+00:00",
                "last_edited_by": "petr",
                "started_by": "ivan",
                "recent_summary": "10.12: Выдан лист 01.04.2026; 09.12: Отчёт; 08.12: Импорт Excel",
                "subscribed": True,
            },
        ],
        "",
    )
    assert page.work_table.rowCount() == 1
    assert "есть сводка" in page.work_hint.text()
    assert page.work_table.item(0, 0).text() == "Станция Север"
    assert page.work_table.item(0, 3).text() == "3"
    assert page.work_table.horizontalHeaderItem(5).text() == "Кто изменил"
    assert page.work_table.item(0, 5).text() == "petr"
    assert page.work_table.item(0, 6).text() == "ivan"
    assert page.work_table.horizontalHeaderItem(7).text() == "Недавно"
    assert "Подписаться" in page.work_table.horizontalHeaderItem(8).text()
    assert "выдача" in page.work_table.horizontalHeaderItem(7).toolTip().casefold()
    recent = page.work_table.item(0, 7).text()
    assert recent.count("\n") == 2
    assert "Выдан лист" in recent
    assert "Отчёт" in recent
    page.resize(1280, 720)
    page.show()
    app.processEvents()
    assert page.work_table.columnWidth(7) <= 220
    assert page.work_table.horizontalScrollBar().maximum() == 0
    from PyQt6.QtWidgets import QCheckBox

    box = page.work_table.cellWidget(0, 8)
    assert isinstance(box, QCheckBox)
    assert box.isChecked() is True
    subscribed: list[tuple[str, bool]] = []
    page.subscribe_requested.connect(lambda oid, flag: subscribed.append((oid, flag)))
    box.setChecked(False)
    assert subscribed == [("2", False)]
    page._open_work_row(0, 0)
    assert opened == ["2"]
    page.work_table.selectRow(0)
    assert page.work_table.currentRow() == 0
    page._clear_work_selection_if_empty(QPoint(0, 0))
    assert page.work_table.currentRow() == 0
    page._clear_work_selection_if_empty(QPoint(8, 4000))
    assert page.work_table.selectedItems() == []
    app.processEvents()


def test_object_tab_keeps_full_label_when_selected(monkeypatch):
    monkeypatch.setenv("QT_QPA_PLATFORM", "offscreen")
    from PyQt6.QtGui import QFontMetrics
    from PyQt6.QtWidgets import QApplication

    app = QApplication.instance() or QApplication([])
    from desktop.ui.chrome import TabStrip
    from desktop.ui.style import APP_QSS

    app.setStyleSheet(APP_QSS)
    tabs = TabStrip()
    tabs.show()
    app.processEvents()
    button = tabs.buttons["object"]
    assert button.isChecked()
    metrics = QFontMetrics(button.font())
    assert button.minimumWidth() >= metrics.horizontalAdvance(button.text()) + 48


def test_combo_boxes_show_a_dropdown_arrow(monkeypatch):
    monkeypatch.setenv("QT_QPA_PLATFORM", "offscreen")
    from PyQt6.QtWidgets import QApplication, QComboBox

    app = QApplication.instance() or QApplication([])
    from desktop.ui.style import APP_QSS

    app.setStyleSheet(APP_QSS)

    def has_arrow(box: QComboBox) -> bool:
        box.resize(220, 40)
        box.show()
        app.processEvents()
        image = box.grab().toImage()
        for x in range(image.width() - 28, image.width() - 6):
            for y in range(8, image.height() - 8):
                color = image.pixelColor(x, y)
                if color.alpha() > 180 and color.red() < 140 and color.green() < 150 and color.blue() < 160:
                    return True
        return False

    plain = QComboBox()
    plain.addItems(["Исходные данные по проточной части", "Исходные данные по облопачиванию"])
    material = QComboBox()
    material.setEditable(True)
    material.addItems(["Сталь 20", "Сталь 15Х1М1Ф"])
    assert has_arrow(plain)
    assert has_arrow(material)
    plain.close()
    material.close()


def _rendered(widget):
    from PyQt6.QtCore import Qt
    from PyQt6.QtGui import QImage

    image = QImage(widget.size(), QImage.Format.Format_ARGB32)
    image.fill(Qt.GlobalColor.transparent)
    widget.render(image)
    return image


def test_combo_popup_corners_are_rounded(monkeypatch):
    monkeypatch.setenv("QT_QPA_PLATFORM", "offscreen")
    from PyQt6.QtWidgets import QApplication, QComboBox

    app = QApplication.instance() or QApplication([])
    from desktop.ui.style import APP_QSS, install_rounded_popups
    from desktop.ui.table_page import _option_editor

    app.setStyleSheet(APP_QSS)
    install_rounded_popups(app)
    box = QComboBox()
    box.addItems(["Исходные данные по проточной части", "Исходные данные по облопачиванию"])
    box.resize(240, 36)
    box.show()
    box.showPopup()
    app.processEvents()
    image = _rendered(box.view().window())
    assert image.pixelColor(0, 0).alpha() == 0
    assert image.pixelColor(image.width() - 1, 0).alpha() == 0
    middle = image.pixelColor(image.width() // 2, image.height() // 2)
    assert middle.alpha() == 255
    assert middle.name() in {"#ffffff", "#dbeafe"}
    box.hidePopup()
    box.close()

    material = _option_editor(None, ["12Х18Н10Т", "Сталь 20", "15Х1М1Ф"])
    material.resize(260, 36)
    material.show()
    app.processEvents()
    field = material.grab().toImage()
    assert field.pixelColor(16, field.height() // 2).name() == "#ffffff"
    material.setEditText("ст")
    material.completer().complete()
    app.processEvents()
    matches = _rendered(material.completer().popup())
    assert matches.pixelColor(0, 0).alpha() == 0
    choice = matches.pixelColor(matches.width() // 2, matches.height() // 2)
    assert choice.alpha() == 255
    assert choice.name() == "#ffffff"
    material.close()


def test_triangle_grid_hides_preamble_and_keeps_excel_coords(monkeypatch):
    monkeypatch.setenv("QT_QPA_PLATFORM", "offscreen")
    from PyQt6.QtWidgets import QApplication

    app = QApplication.instance() or QApplication([])
    from desktop.ui.triangle_page import TriangleGrid

    rows = [[f"{row}-{col}" for col in range(5)] for row in range(15)]
    grid = TriangleGrid()
    grid.fill("geometry", rows, {})
    assert grid.header.rowCount() == 3
    assert grid.header.columnCount() == 4
    assert grid.header.item(0, 0).text() == "7-1"
    assert grid.header.verticalHeader().isHidden()
    assert grid.body.item(0, 0).text() == "10-1"
    assert grid.body.verticalHeader().isHidden()
    grid.body.item(0, 1).setSelected(True)
    grid.body.item(1, 1).setSelected(True)
    selected = grid.current_sheet_selection()
    assert {"sheet_key": "geometry", "row": 11, "column": 3} in selected
    assert {"sheet_key": "geometry", "row": 12, "column": 3} in selected
    app.processEvents()


def test_triangle_grid_hides_trailing_empty_columns(monkeypatch):
    monkeypatch.setenv("QT_QPA_PLATFORM", "offscreen")
    from PyQt6.QtWidgets import QApplication

    app = QApplication.instance() or QApplication([])
    from desktop.ui.triangle_page import TriangleGrid

    rows = [[""] * 12 for _ in range(12)]
    rows[10][1] = "1"
    rows[10][3] = "800"
    grid = TriangleGrid()
    grid.fill("source", rows, {})
    assert grid.body.columnCount() == 3
    assert grid.body.item(0, 0).text() == "1"
    assert grid.body.item(0, 2).text() == "800"

    rows[7][1] = "Шапка"
    grid.fill("source", rows, {}, [[8, 2, 8, 6]])
    assert grid.header.columnCount() == 5
    app.processEvents()


def test_triangle_designation_tooltip_names_id_parameter(monkeypatch):
    monkeypatch.setenv("QT_QPA_PLATFORM", "offscreen")
    from PyQt6.QtWidgets import QApplication

    app = QApplication.instance() or QApplication([])
    from desktop.ui.triangle_page import TrianglePage

    rows = [[""] * 6 for _ in range(12)]
    rows[7][2] = "Направляющая лопатка"
    rows[8][2] = "e,"
    rows[8][3] = "хв-ка"
    rows[9][2] = "мм"
    rows[10][2] = "100"
    page = TrianglePage()
    page.set_data(
        [
            {
                "key": "geometry",
                "name": "Геом. данные",
                "rows": rows,
                "merged_ranges": [[8, 3, 8, 4]],
                "coordinate_mapping": {"3": ["r011"], "4": ["r060", "r061"]},
            }
        ],
        [],
        False,
        False,
    )
    assert page.grid.header.item(1, 1).toolTip() == ""
    page.set_catalog(
        {
            "parameters": [
                {"key": "r011", "label": "Парциальность (e,)", "row_kind": "editable"},
                {"key": "r060", "label": "Тип (Профиль)", "row_kind": "editable"},
                {"key": "r061", "label": "Чертеж профиля хвостовика (профиль)", "row_kind": "editable"},
            ]
        }
    )
    assert page.grid.header.item(1, 1).text() == "e,"
    assert page.grid.header.item(1, 1).toolTip() == "Таблица ИД: Парциальность"
    assert page.grid.header.item(2, 1).toolTip() == "Таблица ИД: Парциальность"
    assert page.grid.header.item(0, 1).toolTip() == ""
    assert "Тип" in page.grid.header.item(1, 2).toolTip()
    assert "Чертеж профиля хвостовика" in page.grid.header.item(1, 2).toolTip()
    assert page.grid.body.item(0, 1).toolTip() == ""
    app.processEvents()


def test_unmapped_parameter_picker_is_a_searchable_tree(monkeypatch):
    monkeypatch.setenv("QT_QPA_PLATFORM", "offscreen")
    from PyQt6.QtWidgets import QApplication

    app = QApplication.instance() or QApplication([])
    from desktop.ui.triangle_page import TrianglePage

    page = TrianglePage()
    page.set_catalog(
        {
            "parameters": [
                {"key": "r005", "label": "Сопловая лопатка:", "row_kind": "section", "indent": 0},
                {
                    "key": "r007",
                    "label": "Угол установки профиля в корневом сечении (α'уст)",
                    "row_kind": "editable",
                    "indent": 1,
                },
                {
                    "key": "r010",
                    "label": "Высота сопловой лопатки (L'), мм",
                    "row_kind": "editable",
                    "indent": 1,
                    "unit": "мм",
                },
                {"key": "r017", "label": "Диафрагма:", "row_kind": "section", "indent": 0},
                {"key": "r021", "label": "Тип исполнения", "row_kind": "editable", "indent": 1},
            ]
        }
    )
    combo = page.param_combo
    assert combo.currentData() == ""
    assert combo._label.text() == "Не задан"
    arrow = combo._arrow.pixmap()
    assert arrow is not None
    assert arrow.width() <= 12
    assert arrow.height() <= 8
    assert combo._arrow.width() == 22
    assert combo._tree.topLevelItemCount() == 3
    nozzle = combo._tree.topLevelItem(1)
    diaphragm = combo._tree.topLevelItem(2)
    assert nozzle.text(0) == "Сопловая лопатка:"
    assert nozzle.childCount() == 2
    assert nozzle.isExpanded() is False
    nozzle.setExpanded(True)
    assert nozzle.isExpanded() is True
    nozzle.setExpanded(False)
    assert nozzle.isExpanded() is False
    combo._item_clicked(nozzle, 0)
    assert combo.currentData() == ""
    height = nozzle.child(1)
    assert "Высота сопловой лопатки" in height.text(0)
    combo._search.setText("высота")
    assert nozzle.isHidden() is False
    assert nozzle.isExpanded() is True
    assert nozzle.child(0).isHidden() is True
    assert height.isHidden() is False
    assert diaphragm.isHidden() is True
    combo._item_clicked(height, 0)
    assert combo.currentData() == "r010"
    assert "Высота сопловой лопатки" in combo._label.text()
    combo._search.setText("")
    combo._item_clicked(combo._tree.topLevelItem(0), 0)
    assert combo.currentData() == ""
    app.processEvents()


def test_triangle_caption_and_flow_path_number_column(monkeypatch):
    monkeypatch.setenv("QT_QPA_PLATFORM", "offscreen")
    from PyQt6.QtWidgets import QApplication

    app = QApplication.instance() or QApplication([])
    from desktop.ui.triangle_page import TriangleGrid

    geometry = [[""] * 4 for _ in range(15)]
    geometry[7][1] = "Таблица  .1 - Основные геометрические данные"
    geometry[8][1] = "№ст"
    geometry[8][2] = "e,"
    geometry[10][1] = "2.0"
    geometry[10][2] = "100"
    grid = TriangleGrid()
    grid.fill("geometry", geometry, {}, [[9, 2, 10, 2], [9, 3, 9, 4]])
    assert grid.caption.text() == "Таблица .1 - Основные геометрические данные"
    assert not grid.caption.isHidden()
    assert grid.header.rowCount() == 2
    assert grid.header.item(0, 0).text() == "№ст"
    assert grid.header.rowSpan(0, 0) == 2
    assert grid.header_stage.item(0, 0).text() == "№ст"
    assert grid.header_stage.rowSpan(0, 0) == 2
    assert grid.header_stage.columnCount() == 1
    assert grid.body_stage.item(0, 0).text() == "2.0"
    grid.resize(220, 240)
    grid.body.setColumnWidth(1, 600)
    grid.header.setColumnWidth(1, 600)
    grid.show()
    app.processEvents()
    pinned = grid.body_stage.x()
    grid.body.horizontalScrollBar().setValue(grid.body.horizontalScrollBar().maximum())
    app.processEvents()
    assert grid.body_stage.x() == pinned
    assert grid.body_stage.isVisible()
    assert grid.body_stage.item(0, 0).text() == "2.0"
    assert grid.header_stage.item(0, 0).text() == "№ст"
    assert grid.header.columnSpan(0, 1) == 2
    assert grid.header.verticalHeader().isHidden()
    assert grid.body.item(0, 0).text() == "2.0"
    assert grid.header.rowHeight(0) == 24
    assert grid.header.wordWrap() is False

    flow = [[""] * 4 for _ in range(15)]
    flow[6][1] = "Таблица   . Параметры проточной части"
    flow[7][1] = "№"
    flow[7][2] = "Направляющая лопатка"
    flow[10][1] = "2"
    flow[10][2] = "2170ТЧ"
    grid.fill("flow_path", flow, {}, [[8, 3, 8, 4], [8, 2, 9, 2]])
    assert grid.caption.text() == "Таблица . Параметры проточной части"
    assert grid.header.item(0, 0).text() == "№"
    assert grid.header_stage.item(0, 0).text() == "№"
    assert grid.body_stage.item(0, 0).text() == "2"
    assert grid.header.rowSpan(0, 0) == 2
    assert grid.header.item(0, 1).text() == "Направляющая лопатка"
    assert grid.header.columnSpan(0, 1) == 2
    assert grid.body.item(0, 0).text() == "2"
    assert grid.body.item(0, 1).text() == "2170ТЧ"
    flow[7][2] = "Площадь, мм2"
    flow[10][2] = "12Х13"
    grid.fill("flow_path", flow, {}, [[8, 3, 8, 4], [8, 2, 9, 2]])
    assert grid.header.item(0, 1).text() == "Площадь, мм²"
    assert grid.body.item(0, 1).text() == "12Х13"
    assert grid.body.verticalHeader().isHidden()
    grid.body.item(0, 1).setSelected(True)
    assert {"sheet_key": "flow_path", "row": 11, "column": 3} in grid.current_sheet_selection()
    app.processEvents()


def test_material_cell_editor_filters_typed_text(monkeypatch):
    monkeypatch.setenv("QT_QPA_PLATFORM", "offscreen")
    from PyQt6.QtCore import Qt
    from PyQt6.QtGui import QColor
    from PyQt6.QtWidgets import QApplication, QTableWidget, QTableWidgetItem

    app = QApplication.instance() or QApplication([])
    from desktop.ui.table_page import OPTIONS_ROLE, CellDelegate

    table = QTableWidget(1, 1)
    item = QTableWidgetItem("")
    item.setBackground(QColor("#fff59d"))
    item.setData(OPTIONS_ROLE, ["12Х13", "12Х18Н10Т", "20Х13", "Сталь 20"])
    table.setItem(0, 0, item)
    editor = CellDelegate(table).createEditor(table, None, table.model().index(0, 0))
    assert "#fff59d" in editor.styleSheet().casefold()
    completer = editor.completer()
    assert completer is not None
    assert completer.filterMode() == Qt.MatchFlag.MatchContains
    assert editor.count() == 5
    completer.setCompletionPrefix("12х")
    assert completer.completionCount() == 2
    completer.setCompletionPrefix("сталь")
    assert completer.completionCount() == 1
    assert completer.currentCompletion() == "Сталь 20"
    app.processEvents()


def test_unread_notes_highlight_the_button(monkeypatch):
    monkeypatch.setenv("QT_QPA_PLATFORM", "offscreen")
    from PyQt6.QtWidgets import QApplication

    app = QApplication.instance() or QApplication([])
    from desktop.ui.chrome import MenuBar

    bar = MenuBar()
    bar.set_notes_count(0)
    assert bar.notes_btn.text() == "Уведомления"
    assert bar.notes_btn.property("alert") is False
    assert bar._notes_timer.isActive() is False

    bar.set_notes_count(2)
    assert bar.notes_btn.text() == "Уведомления (2) !"
    assert bar.notes_btn.property("alert") is True
    assert bar._notes_timer.isActive() is True
    pulsing = bar.notes_btn.property("pulse")
    bar._blink_notes()
    assert bar.notes_btn.property("alert") is True
    assert bar.notes_btn.property("pulse") is not pulsing
    assert "!" in bar.notes_btn.text()

    bar.set_notes_count(0)
    assert bar.notes_btn.text() == "Уведомления"
    assert bar.notes_btn.property("alert") is False
    assert bar.notes_btn.property("pulse") is False
    assert bar._notes_timer.isActive() is False
    app.processEvents()


def test_notifications_dialog_has_settings_button(monkeypatch):
    monkeypatch.setenv("QT_QPA_PLATFORM", "offscreen")
    from PyQt6.QtWidgets import QApplication, QLabel, QPushButton

    app = QApplication.instance() or QApplication([])
    from desktop.ui.dialogs import NotificationSettingsDialog, NotificationsDialog

    dialog = NotificationsDialog([{"id": "n1", "message": "Пётр изменил ячейку"}])
    opened: list[bool] = []
    dialog.settings_requested.connect(lambda: opened.append(True))
    button = next(item for item in dialog.findChildren(QPushButton) if item.text() == "Настроить уведомления")
    button.click()
    assert opened == [True]
    settings = NotificationSettingsDialog(
        {
            "watch_my_cells": True,
            "objects": [
                {
                    "object_id": "obj",
                    "object_name": "Станция Север",
                    "enabled": True,
                    "watch_my_cells": True,
                    "watch_all_cells": False,
                }
            ],
        }
    )
    assert settings.watch_mine.isChecked() is True
    assert "нажмите галочку" in settings.findChildren(QLabel)[0].text().casefold()
    assert "вкл." in settings.table.cellWidget(0, 1).text()
    assert settings.table.horizontalHeaderItem(1).toolTip()
    assert "объекту" in settings.table.horizontalHeaderItem(1).toolTip()
    assert "меняли раньше" in settings.table.horizontalHeaderItem(2).toolTip()
    assert "любых изменениях" in settings.table.horizontalHeaderItem(3).toolTip()
    assert settings.table.cellWidget(0, 1).toolTip() == settings.table.horizontalHeaderItem(1).toolTip()
    settings.table.cellWidget(0, 1).setChecked(False)
    payload = settings.payload()
    assert payload["objects"][0]["enabled"] is False
    app.processEvents()


def test_project_menu_lists_former_table_actions(monkeypatch):
    monkeypatch.setenv("QT_QPA_PLATFORM", "offscreen")
    from PyQt6.QtWidgets import QApplication, QMenu

    app = QApplication.instance() or QApplication([])
    from desktop.ui.chrome import MenuBar
    from desktop.ui.table_page import DATA_COLUMN, TablePage

    bar = MenuBar()
    labels = [action.text() for action in bar.project_menu.actions()]
    assert labels == [
        "Сохранить проект",
        "Импортировать",
        "Выгрузить лист",
        "Выгрузить все листы",
        "Составить отчет",
        "Редактировать структуру",
    ]
    assert bar.save_project_action.isEnabled() is False
    bar.set_project_actions(has_book=True, can_write=True, busy=False, can_edit_structure=True)
    assert bar.save_project_action.isEnabled() is True
    assert bar.edit_structure_action.isEnabled() is True
    page = TablePage()
    captured: list[list[str]] = []

    def fake_exec(self, *_args, **_kwargs):
        captured.append([action.text() for action in self.actions()])
        return None

    original = QMenu.exec
    QMenu.exec = fake_exec
    try:
        page._show_table_menu(0, 0, page.mapToGlobal(page.rect().topLeft()))
        page._show_table_menu(0, DATA_COLUMN, page.mapToGlobal(page.rect().topLeft()))
    finally:
        QMenu.exec = original
    assert "Редактировать структуру" in captured[0]
    assert "Редактировать структуру" not in captured[1]
    app.processEvents()


def test_status_banner_can_be_closed(monkeypatch):
    monkeypatch.setenv("QT_QPA_PLATFORM", "offscreen")
    from PyQt6.QtWidgets import QApplication

    app = QApplication.instance() or QApplication([])
    from desktop.ui.chrome import StatusBanner

    banner = StatusBanner("ok")
    banner.setText("Проект сохранён")
    banner.show()
    assert banner.isVisible()
    banner.close_btn.click()
    assert banner.isHidden()
    assert banner.text() == ""
    app.processEvents()


def test_issued_kind_dialog_yes_no_opens(monkeypatch):
    monkeypatch.setenv("QT_QPA_PLATFORM", "offscreen")
    from PyQt6.QtWidgets import QApplication, QDialogButtonBox, QPushButton

    app = QApplication.instance() or QApplication([])
    from desktop.ui.dialogs import IssuedKindDialog

    dialog = IssuedKindDialog(
        None,
        title="Выдать версию",
        prompt="Вы уверены, что хотите выдать версию?",
        default_kind="preliminary",
        yes_no=True,
    )
    assert dialog.combo.count() == 3
    assert dialog.combo.currentData() == "preliminary"
    box = dialog.findChild(QDialogButtonBox)
    assert box is not None
    labels = [button.text() for button in box.findChildren(QPushButton)]
    assert "Да" in labels
    assert "Нет" in labels
    app.processEvents()


def test_user_journal_is_its_own_menu_button(monkeypatch):
    monkeypatch.setenv("QT_QPA_PLATFORM", "offscreen")
    from PyQt6.QtWidgets import QApplication, QPushButton

    app = QApplication.instance() or QApplication([])
    from desktop.ui.chrome import MenuBar

    bar = MenuBar()
    layout = bar.layout()
    assert layout.indexOf(bar.undo_btn) < layout.indexOf(bar.project_btn)
    assert layout.indexOf(bar.project_btn) < layout.indexOf(bar.journal_btn)
    help_labels = [action.text() for action in bar.help_btn.menu().actions()]
    assert "Журнал изменений пользователей" not in help_labels
    journal = next(
        button for button in bar.findChildren(QPushButton) if button.text() == "Журнал изменений пользователей"
    )
    opened: list[bool] = []
    bar.journal_requested.connect(lambda: opened.append(True))
    journal.click()
    assert opened == [True]
    app.processEvents()


def test_support_menu_opens_outlook_draft(monkeypatch):
    monkeypatch.setenv("QT_QPA_PLATFORM", "offscreen")
    from PyQt6.QtWidgets import QApplication, QPushButton

    app = QApplication.instance() or QApplication([])
    from desktop.ui.chrome import MenuBar
    from src.app_info import SUPPORT_MENU_TITLE

    bar = MenuBar()
    support = next(button for button in bar.findChildren(QPushButton) if button.text() == SUPPORT_MENU_TITLE)
    opened: list[bool] = []
    bar.support_requested.connect(lambda: opened.append(True))
    support.click()
    assert opened == [True]
    app.processEvents()


def test_history_presentation_opens_from_the_history_panel(monkeypatch):
    monkeypatch.setenv("QT_QPA_PLATFORM", "offscreen")
    from PyQt6.QtWidgets import QApplication, QPushButton

    app = QApplication.instance() or QApplication([])
    from desktop.ui.chrome import MenuBar
    from desktop.ui.table_page import TablePage

    bar = MenuBar()
    assert all(button.text() != "Представление" for button in bar.findChildren(QPushButton))
    page = TablePage()
    page.set_history_layout("bottom", True, {"right": 360, "bottom": 260})
    menu = page._history_context_menu()
    labels = [action.text() for action in menu.actions()]
    assert "Скрыть историю" in labels
    assert "Справа" in labels
    assert "✓ Снизу" in labels
    chosen: list[str] = []
    page.history_position_requested.connect(chosen.append)
    next(action for action in menu.actions() if action.text() == "Справа").trigger()
    assert chosen == ["right"]
    app.processEvents()


def test_sheet_compare_opens_id_table_with_orange_diffs(monkeypatch):
    monkeypatch.setenv("QT_QPA_PLATFORM", "offscreen")
    from PyQt6.QtCore import Qt
    from PyQt6.QtWidgets import QApplication, QCheckBox, QLabel, QPushButton, QWidget

    app = QApplication.instance() or QApplication([])
    from desktop.ui.compare_window import SheetCompareWindow
    from desktop.ui.style import IMPORTED
    from desktop.ui.table_page import DATA_COLUMN, TablePage, _status_color

    page = TablePage()
    page.set_data(
        object_name="Объект",
        catalog={"parameters": [], "columns": []},
        workbook={"id": "main", "is_primary": True, "is_issued": False, "cells": [], "sheet_name": "Основная таблица"},
        unsaved=[],
        sheets=[
            {"id": "main", "name": "Основная таблица", "is_primary": True},
            {"id": "a", "name": "15.03.2026", "is_issued": True},
            {"id": "b", "name": "01.04.2026", "is_issued": True},
        ],
        can_write=True,
        busy=False,
    )
    labels = [action.text() for action in page._sheet_context_menu("main").actions()]
    assert "Сравнить данные" in labels

    host = QWidget()
    window = SheetCompareWindow(
        client=None,
        source_id="main",
        source_name="Основная таблица",
        sheets=[
            {"id": "main", "name": "Основная таблица"},
            {"id": "a", "name": "15.03.2026"},
            {"id": "b", "name": "01.04.2026"},
        ],
        parent=host,
    )
    assert window.parent() is None
    assert [box.text() for box in window.findChildren(QCheckBox)] == ["15.03.2026", "01.04.2026"]
    labels_btn = [button.text() for button in window.findChildren(QPushButton)]
    assert "Отметить все" in labels_btn
    assert "Экспорт в Word" not in labels_btn
    assert "Экспорт в PDF" not in labels_btn
    assert not any("Отчёт как на вкладке" in (label.text() or "") for label in window.findChildren(QLabel))
    window._set_all_sheets(True)
    assert [box.isChecked() for box in window.findChildren(QCheckBox)] == [True, True]
    window._set_all_sheets(False)
    window.findChildren(QCheckBox)[0].setChecked(True)
    window.range_from.setCurrentIndex(window.range_from.findData("a"))
    window.range_to.setCurrentIndex(window.range_to.findData("b"))
    assert window.selection() == {
        "sheet_ids": ["a"],
        "range_from": "a",
        "range_to": "b",
        "combine": "or",
    }
    flags = window.windowFlags()
    assert flags & Qt.WindowType.WindowMinimizeButtonHint
    assert flags & Qt.WindowType.WindowMaximizeButtonHint
    assert flags & Qt.WindowType.WindowCloseButtonHint
    window.show_result(
        {
            "changed_count": 1,
            "targets": [{"sheet_id": "a", "sheet_name": "15.03.2026"}],
            "catalog": {
                "parameters": [{"key": "r010", "label": "Высота", "row_kind": "editable", "indent": 1, "unit": "мм"}],
                "columns": [{"key": "s1", "label": "1", "kind": "stage"}],
            },
            "workbook": {
                "id": "main",
                "is_issued": True,
                "show_change_highlight": True,
                "cells": [
                    {
                        "parameter_key": "r010",
                        "column_key": "s1",
                        "value": "140",
                        "display": "140",
                        "status": "initial",
                        "compare_highlight": True,
                        "compare_against": [{"sheet_name": "15.03.2026", "value": "130", "differs": True}],
                    }
                ],
            },
        }
    )
    assert window.stack.currentIndex() == 1
    assert window.table_page.history_panel.isHidden() is False
    item = window.table_page.table.item(0, DATA_COLUMN)
    assert item.text() == "140"
    assert item.background().color().name() == IMPORTED
    assert _status_color(
        {"status": "initial", "compare_highlight": True}, "editable"
    ).name() == IMPORTED
    window.table_page.set_history(
        [
            {
                "created_at": "2026-03-15T00:00:00+00:00",
                "author": "user",
                "old_value": "120",
                "new_value": "140",
                "comment": "Изменение листа «15.03.2026»",
            }
        ]
    )
    assert window.table_page.history_table.item(0, 4).text() == "Изменение листа «15.03.2026»"
    app.processEvents()


def test_table_guide_button_is_available_only_on_the_id_table(monkeypatch):
    monkeypatch.setenv("QT_QPA_PLATFORM", "offscreen")
    from PyQt6.QtWidgets import QApplication, QPushButton

    app = QApplication.instance() or QApplication([])
    from desktop.ui.dialogs import GuideChoiceDialog

    locked = GuideChoiceDialog(table_ready=False)
    locked_table = next(button for button in locked.findChildren(QPushButton) if "таблиц" in button.text().casefold())
    assert locked_table.isEnabled() is False
    assert "Таблица ИД" in locked_table.toolTip()
    ready = GuideChoiceDialog(table_ready=True)
    ready_table = next(button for button in ready.findChildren(QPushButton) if "таблиц" in button.text().casefold())
    assert ready_table.isEnabled() is True
    app.processEvents()


def test_guide_spotlight_keeps_the_target_visible(monkeypatch):
    monkeypatch.setenv("QT_QPA_PLATFORM", "offscreen")
    from PyQt6.QtCore import QPoint
    from PyQt6.QtWidgets import QApplication, QPushButton, QWidget

    app = QApplication.instance() or QApplication([])
    from desktop.ui.dialogs import GuideOverlay

    host = QWidget()
    host.resize(900, 600)
    target = QPushButton("Объект", host)
    target.setObjectName("guide-object")
    target.setStyleSheet("background: #ffffff; color: #263238; border: none;")
    target.setGeometry(40, 80, 220, 36)
    bar = QWidget(host)
    bar.setObjectName("guide-menu")
    bar.setGeometry(0, 0, 900, 40)
    host.show()
    overlay = GuideOverlay(
        [
            {
                "title": "Объект",
                "points": ["Начните вводить название", "В списке останутся подходящие объекты"],
                "target": "guide-object",
            },
            {
                "title": "Меню",
                "points": ["Файл обновляет окно", "Справка открывает инструкцию"],
                "target": "guide-menu",
            },
        ],
        host,
        None,
    )
    overlay.show()
    host.move(160, 90)
    app.processEvents()
    overlay._place()
    origin = overlay.mapFromGlobal(target.mapToGlobal(QPoint(0, 0)))
    assert overlay._hole.topLeft() == origin
    center = origin + QPoint(target.width() // 2, target.height() // 2)
    assert overlay._hole.contains(center)
    assert not overlay.card.geometry().intersects(overlay._hole)
    assert not overlay.mask().contains(center)
    texts = [label.text() for label in overlay.findChildren(type(overlay.title))]
    assert "Начните вводить название" in texts
    assert "В списке останутся подходящие объекты" in texts
    assert "Начните вводить название. В списке" not in " ".join(texts)
    image = host.grab().toImage()
    sample = origin + QPoint(8, 6)
    field = image.pixelColor(sample.x(), sample.y())
    shade = image.pixelColor(12, 120)
    assert field.lightness() > 200
    assert shade.lightness() < field.lightness()
    overlay._next()
    app.processEvents()
    bar_origin = overlay.mapFromGlobal(bar.mapToGlobal(QPoint(0, 0)))
    bar_center = bar_origin + QPoint(bar.width() // 2, bar.height() // 2)
    assert overlay._hole.topLeft() == bar_origin
    assert overlay._hole.contains(bar_center)
    assert not overlay.card.geometry().contains(bar_center)
    overlay.close()
    host.close()


def test_id_table_link_cell_uses_pointing_hand(monkeypatch):
    monkeypatch.setenv("QT_QPA_PLATFORM", "offscreen")
    from PyQt6.QtCore import QEvent, Qt
    from PyQt6.QtWidgets import QApplication

    app = QApplication.instance() or QApplication([])
    from desktop.ui.table_page import DATA_COLUMN, TablePage

    page = TablePage()
    page.set_data(
        object_name="Объект",
        catalog={
            "columns": [{"key": "s1", "label": "1"}],
            "parameters": [
                {"key": "r010", "label": "Высота сопловой лопатки (L'), мм", "row_kind": "editable", "indent": 1, "unit": "мм"},
            ],
        },
        workbook={
            "id": "sheet",
            "is_primary": False,
            "is_issued": False,
            "cells": [
                {
                    "parameter_key": "r010",
                    "column_key": "s1",
                    "value": "120",
                    "display": "120",
                    "hyperlink": "https://example.test/drawing",
                    "status": "confirmed",
                }
            ],
        },
        unsaved=[],
        sheets=[{"id": "sheet", "name": "Лист", "is_primary": False}],
        can_write=True,
        busy=False,
    )
    page._cell_entered(0, DATA_COLUMN)
    assert page.table.viewport().cursor().shape() == Qt.CursorShape.PointingHandCursor
    assert page.table.item(0, DATA_COLUMN).toolTip() == "Нажмите Ctrl+ЛКМ, чтобы открыть ссылку"
    page._cell_entered(0, 1)
    assert page.table.viewport().cursor().shape() == Qt.CursorShape.ArrowCursor
    page._cell_entered(0, DATA_COLUMN)
    page.eventFilter(page.table.viewport(), QEvent(QEvent.Type.Leave))
    assert page.table.viewport().cursor().shape() == Qt.CursorShape.ArrowCursor
    app.processEvents()


def test_base_sheet_is_read_only_in_the_table(monkeypatch):
    monkeypatch.setenv("QT_QPA_PLATFORM", "offscreen")
    from PyQt6.QtWidgets import QApplication

    app = QApplication.instance() or QApplication([])
    from desktop.ui.table_page import TablePage

    page = TablePage()
    page.set_data(
        object_name="Объект",
        catalog={"columns": [{"key": "s1", "label": "1"}], "parameters": []},
        workbook={"id": "base", "is_primary": False, "is_issued": False, "is_base": True, "cells": []},
        unsaved=[],
        sheets=[
            {"id": "work", "name": "Основная таблица", "is_primary": True, "is_issued": False, "is_base": False},
            {"id": "base", "name": "База (28.11.2026)", "is_primary": False, "is_issued": False, "is_base": True},
        ],
        can_write=True,
        busy=False,
    )
    assert page.edit_btn.isHidden()
    assert "Базовый лист" in page.mode_hint.text()
    assert page.sheet_bar.buttons["base"].toolTip() == "Базовый лист. Только просмотр."
    assert page.sheet_bar.buttons["base"].property("baseSheet") is True
    assert page.sheet_bar.buttons["work"].property("baseSheet") is False
    assert page.sheet_bar.buttons["work"].property("mainSheet") is True
    assert page.sheet_bar._toggle is not None
    assert page.sheet_host.property("sheetKind") == "base"
    assert page.sheet_bar.property("sheetKind") == "base"
    assert page.sheet_bar.buttons["work"].isChecked() is False
    assert page.sheet_bar.buttons["base"].isChecked() is True
    app.processEvents()


def test_issued_sheet_shows_flag_and_is_read_only(monkeypatch):
    monkeypatch.setenv("QT_QPA_PLATFORM", "offscreen")
    from PyQt6.QtWidgets import QApplication

    app = QApplication.instance() or QApplication([])
    from desktop.ui.style import CONFIRMED
    from desktop.ui.table_page import TablePage, _status_color

    page = TablePage()
    page.set_data(
        object_name="Объект",
        catalog={"columns": [{"key": "s1", "label": "1"}], "parameters": []},
        workbook={"id": "issued", "is_primary": False, "is_issued": True, "show_change_highlight": False, "cells": []},
        unsaved=[],
        sheets=[
            {"id": "primary", "name": "Основная таблица", "is_primary": True, "is_issued": False},
            {"id": "issued", "name": "01.04.2026", "is_primary": False, "is_issued": True, "issued_kind": "preliminary"},
        ],
        can_write=True,
        busy=False,
    )
    assert page.edit_btn.isHidden()
    assert page.sheet_bar.buttons["issued"].icon().isNull() is False
    assert "Предварительные данные" in page.sheet_bar.buttons["issued"].toolTip()
    assert page.sheet_bar.buttons["primary"].icon().isNull()
    assert page.sheet_bar.buttons["primary"].property("mainSheet") is True
    assert page.sheet_bar.buttons["issued"].property("mainSheet") is False
    assert page.sheet_bar.buttons["issued"].property("issuedSheet") is True
    assert page.sheet_host.property("sheetKind") == "issued"
    assert page.sheet_bar.buttons["issued"].isChecked() is True
    assert page.sheet_bar.buttons["primary"].isChecked() is False
    assert "только для просмотра" in page.mode_hint.text()
    assert "Предварительные данные" in page.mode_hint.text()
    assert page._show_change_highlight() is False
    page.workbook["show_change_highlight"] = True
    assert page._show_change_highlight() is True
    assert _status_color({"status": "confirmed"}, "editable", show_changes=False).name() == CONFIRMED
    app.processEvents()


def test_issued_sheet_kinds_use_flag_or_circle(monkeypatch):
    monkeypatch.setenv("QT_QPA_PLATFORM", "offscreen")
    from PyQt6.QtWidgets import QApplication

    app = QApplication.instance() or QApplication([])
    from desktop.ui.table_page import TablePage

    page = TablePage()
    page.set_data(
        object_name="Объект",
        catalog={"columns": [{"key": "s1", "label": "1"}], "parameters": []},
        workbook={"id": "main", "is_primary": True, "is_issued": False, "cells": []},
        unsaved=[],
        sheets=[
            {"id": "main", "name": "Основная таблица", "is_primary": True, "is_issued": False},
            {"id": "pre", "name": "01.04.2026", "is_issued": True, "issued_kind": "preliminary"},
            {"id": "fin", "name": "02.04.2026", "is_issued": True, "issued_kind": "final"},
            {"id": "upd", "name": "03.04.2026", "is_issued": True, "issued_kind": "update"},
        ],
        can_write=True,
        busy=False,
    )
    assert "Предварительные данные" in page.sheet_bar.buttons["pre"].toolTip()
    assert "Конечные данные" in page.sheet_bar.buttons["fin"].toolTip()
    assert "Обновление" in page.sheet_bar.buttons["upd"].toolTip()
    assert page.sheet_bar.buttons["pre"].icon().cacheKey() != page.sheet_bar.buttons["fin"].icon().cacheKey()
    assert page.sheet_bar.buttons["pre"].icon().cacheKey() != page.sheet_bar.buttons["upd"].icon().cacheKey()
    assert page.sheet_bar._toggle is not None
    menu = page._sheet_context_menu("pre")
    titles = [action.text() for action in menu.actions()]
    assert "Тип выдачи" in titles
    assert "Снять отметку «Выдано»" in titles
    create_menu = page._sheet_context_menu("main")
    assert "Отметить как выданный" not in [action.text() for action in create_menu.actions()]
    app.processEvents()


def test_sheet_tabs_collapse_issued_and_base(monkeypatch):
    monkeypatch.setenv("QT_QPA_PLATFORM", "offscreen")
    from PyQt6.QtCore import Qt
    from PyQt6.QtWidgets import QApplication

    app = QApplication.instance() or QApplication([])
    from desktop.ui.table_page import TablePage

    page = TablePage()
    selected: list[str] = []
    page.sheet_selected.connect(selected.append)
    page.set_data(
        object_name="Объект",
        catalog={"columns": [{"key": "s1", "label": "1"}], "parameters": []},
        workbook={"id": "issued", "is_primary": False, "is_issued": True, "cells": []},
        unsaved=[],
        sheets=[
            {"id": "work", "name": "Основная таблица", "is_primary": True, "is_issued": False, "is_base": False},
            {"id": "base", "name": "База (28.11.2026)", "is_primary": False, "is_issued": False, "is_base": True},
            {"id": "issued", "name": "01.04.2026", "is_primary": False, "is_issued": True},
            {"id": "copy", "name": "Копия", "is_primary": False, "is_issued": False, "is_base": False},
        ],
        can_write=True,
        busy=False,
    )
    bar = page.sheet_bar
    assert bar._toggle is not None
    assert bar._toggle.arrowType() == Qt.ArrowType.DownArrow
    assert not bar.buttons["base"].isHidden()
    assert not bar.buttons["issued"].isHidden()
    bar._toggle.click()
    assert bar.buttons["base"].isHidden()
    assert bar.buttons["issued"].isHidden()
    assert not bar.buttons["work"].isHidden()
    assert not bar.buttons["copy"].isHidden()
    assert bar._toggle.arrowType() == Qt.ArrowType.RightArrow
    assert selected[-1] == "work"
    page.set_data(
        object_name="Объект",
        catalog={"columns": [{"key": "s1", "label": "1"}], "parameters": []},
        workbook={"id": "work", "is_primary": True, "is_issued": False, "cells": []},
        unsaved=[],
        sheets=[
            {"id": "work", "name": "Основная таблица", "is_primary": True},
            {"id": "issued", "name": "01.04.2026", "is_issued": True},
        ],
        can_write=True,
        busy=False,
    )
    assert page.sheet_bar.buttons["issued"].isHidden()
    page.sheet_bar._toggle.click()
    assert not page.sheet_bar.buttons["issued"].isHidden()
    app.processEvents()


def test_cells_copy_from_any_sheet_and_paste_into_working_table(monkeypatch):
    monkeypatch.setenv("QT_QPA_PLATFORM", "offscreen")
    from PyQt6.QtWidgets import QApplication

    app = QApplication.instance() or QApplication([])
    from desktop.ui.sheet_table import FROZEN_COLUMNS
    from desktop.ui.table_page import TablePage

    catalog = {
        "columns": [{"key": "s1", "label": "1"}],
        "parameters": [{"key": "r010", "label": "Высота", "row_kind": "editable", "indent": 1, "unit": "мм"}],
    }
    page = TablePage()
    page.set_data(
        object_name="Объект",
        catalog=catalog,
        workbook={
            "id": "issued",
            "is_primary": False,
            "is_issued": True,
            "cells": [{"parameter_key": "r010", "column_key": "s1", "value": "130", "display": "130", "status": "initial"}],
        },
        unsaved=[],
        sheets=[
            {"id": "main", "name": "Основная таблица", "is_primary": True, "is_issued": False},
            {"id": "issued", "name": "01.04.2026", "is_primary": False, "is_issued": True},
        ],
        can_write=True,
        busy=False,
    )
    page.table.setCurrentCell(0, FROZEN_COLUMNS)
    page._copy_cells()
    assert QApplication.clipboard().text() == "130"
    assert page._can_paste() is False

    drafts: list[tuple[str, str, str]] = []
    page.draft_requested.connect(lambda p, c, v, _h: drafts.append((p, c, v)))
    page.set_data(
        object_name="Объект",
        catalog=catalog,
        workbook={"id": "main", "is_primary": True, "is_issued": False, "cells": []},
        unsaved=[],
        sheets=[{"id": "main", "name": "Основная таблица", "is_primary": True}],
        can_write=True,
        busy=False,
    )
    page.set_mode("edit")
    page.table.setCurrentCell(0, FROZEN_COLUMNS)
    QApplication.clipboard().setText("155")
    page._paste_cells()
    assert drafts == [("r010", "s1", "155")]
    app.processEvents()


def test_main_table_is_read_only_until_edit_mode(monkeypatch):
    monkeypatch.setenv("QT_QPA_PLATFORM", "offscreen")
    from PyQt6.QtCore import Qt
    from PyQt6.QtWidgets import QAbstractItemView, QApplication

    app = QApplication.instance() or QApplication([])
    from desktop.ui.sheet_table import FROZEN_COLUMNS
    from desktop.ui.table_page import TablePage

    page = TablePage()
    page.set_data(
        object_name="Объект",
        catalog={
            "columns": [{"key": "s1", "label": "1"}],
            "parameters": [{"key": "r010", "label": "Высота", "row_kind": "editable", "indent": 1, "unit": "мм"}],
        },
        workbook={
            "id": "main",
            "is_primary": True,
            "is_issued": False,
            "cells": [{"parameter_key": "r010", "column_key": "s1", "value": "120", "display": "120", "status": "initial"}],
        },
        unsaved=[],
        sheets=[{"id": "main", "name": "Основная таблица", "is_primary": True}],
        can_write=True,
        busy=False,
    )
    item = page.table.item(0, FROZEN_COLUMNS)
    assert page.table_mode == "view"
    assert page.view_btn.property("active") is True
    assert page.edit_btn.property("active") is False
    assert page.mode_switch.track.position == 0.0
    assert page.table.editTriggers() == QAbstractItemView.EditTrigger.NoEditTriggers
    assert not bool(item.flags() & Qt.ItemFlag.ItemIsEditable)
    assert page._can_paste() is False
    page.set_mode("edit")
    assert page.view_btn.property("active") is False
    assert page.edit_btn.property("active") is True
    assert page.mode_switch.track.position == 1.0
    item = page.table.item(0, FROZEN_COLUMNS)
    assert page.table.editTriggers() != QAbstractItemView.EditTrigger.NoEditTriggers
    assert bool(item.flags() & Qt.ItemFlag.ItemIsEditable)
    assert page._can_paste() is True
    app.processEvents()


def test_parameter_names_fit_on_one_line(monkeypatch):
    monkeypatch.setenv("QT_QPA_PLATFORM", "offscreen")
    from PyQt6.QtGui import QFontMetrics
    from PyQt6.QtWidgets import QApplication

    app = QApplication.instance() or QApplication([])
    from desktop.ui.table_page import TablePage

    long_name = "Угол установки профиля в корневом сечении (α'уст)"
    page = TablePage()
    page.set_data(
        object_name="Объект",
        catalog={
            "columns": [{"key": "s1", "label": "1"}],
            "parameters": [
                {"key": "r005", "label": "Сопловая лопатка:", "row_kind": "section", "indent": 0},
                {"key": "r007", "label": long_name, "row_kind": "editable", "indent": 1, "unit": "°"},
                {"key": "r010", "label": "Высота сопловой лопатки (L'), мм", "row_kind": "editable", "indent": 1, "unit": "мм"},
            ],
        },
        workbook={"id": "sheet", "is_primary": True, "is_issued": False, "cells": [], "sheet_name": "Исходные данные"},
        unsaved=[],
        sheets=[{"id": "sheet", "name": "Исходные данные", "is_primary": True}],
        can_write=True,
        busy=False,
    )
    assert page.table.item(0, 0).text() == ""
    assert page.table.item(1, 0).text() == "1"
    assert page.table.item(2, 0).text() == "2"
    name = page.table.item(1, 1).text()
    assert "\n" not in name
    assert "α'уст" not in name
    assert "Угол установки профиля в корневом сечении" in name
    assert page.table.wordWrap() is False
    assert page.table.frozen.wordWrap() is False
    assert page.table.columnWidth(1) >= QFontMetrics(page.table.font()).horizontalAdvance(name)
    assert page.table.frozen.columnWidth(1) == page.table.columnWidth(1)
    assert page.table.horizontalHeaderItem(0).text() == "№"
    assert page.table.horizontalHeaderItem(2).text() == "Обозначение"
    assert page.table.horizontalHeaderItem(3).text() == "Ед. изм."
    assert page.table.item(1, 2).text() == "α'уст"
    assert page.table.item(1, 3).text() == "°"
    assert "\n" not in page.table.item(1, 2).text()
    longer = "Ширина профиля в рабочем положении (корневое сечение)"
    page.set_data(
        object_name="Объект",
        catalog={
            "columns": [{"key": "s1", "label": "1"}],
            "parameters": [
                {"key": "r004", "excel_row": 4, "label": "Характеристики проточной части:", "row_kind": "section", "indent": 0},
                {"key": "r005", "excel_row": 5, "label": "Сопловая лопатка:", "row_kind": "section", "indent": 0},
                {"key": "r006", "excel_row": 6, "label": "Чертеж теоретического профиля (Профиль)", "row_kind": "editable", "indent": 1},
                {"key": "r007", "excel_row": 7, "label": long_name, "row_kind": "editable", "indent": 1, "unit": "°"},
                {"key": "r012", "excel_row": 12, "label": longer + " (B'к), мм", "row_kind": "editable", "indent": 1, "unit": "мм"},
            ],
        },
        workbook={"id": "sheet", "is_primary": True, "is_issued": False, "cells": [], "sheet_name": "Исходные данные"},
        unsaved=[],
        sheets=[{"id": "sheet", "name": "Исходные данные", "is_primary": True}],
        can_write=True,
        busy=False,
    )
    reference = page.table.item(3, 1).text()
    assert "Угол установки профиля в корневом сечении" in reference
    fitted = QFontMetrics(page.table.font()).horizontalAdvance(reference) + 28
    assert page.table.columnWidth(1) >= fitted
    assert page.table.columnWidth(1) < QFontMetrics(page.table.font()).horizontalAdvance(page.table.item(4, 1).text())
    plain = {
        "key": "r004",
        "label": "Базовая конструкция (турбина, ступень)",
        "row_kind": "section",
        "indent": 0,
    }
    from desktop.ui.table_page import parameter_designation, parameter_display_label

    assert parameter_designation(plain) == ""
    kept = {
        "key": "r012",
        "label": "Ширина профиля в рабочем положении (корневое сечение) (B'к), мм",
        "unit": "мм",
    }
    assert parameter_display_label(kept) == "Ширина профиля в рабочем положении (корневое сечение)"
    assert parameter_designation(kept) == "B'к"
    sine = {
        "key": "r008",
        "label": "Синус эффективного угла выхода (sinα₁Э,)",
    }
    assert parameter_designation(sine) == "sinα₁Э"
    assert "α" in parameter_designation(sine)
    assert "₁" in parameter_designation(sine)
    page.set_history(
        [
            {"created_at": "2026-04-01T00:00:02+00:00", "author": "user", "old_value": "130", "new_value": "140", "comment": "Изменение листа «01.04.2026»"},
            {"created_at": "2026-03-01T00:00:00+00:00", "author": "user", "old_value": None, "new_value": "120", "comment": "Данные из основного листа"},
            {"created_at": "2026-03-15T00:00:01+00:00", "author": "user", "old_value": "120", "new_value": "130", "comment": "Изменение листа «15.03.2026»"},
        ]
    )
    assert page.history_table.item(0, 4).text() == "Данные из основного листа"
    assert page.history_table.item(1, 4).text() == "Изменение листа «15.03.2026»"
    assert page.history_table.item(2, 4).text() == "Изменение листа «01.04.2026»"


def test_id_table_units_use_superscript(monkeypatch):
    monkeypatch.setenv("QT_QPA_PLATFORM", "offscreen")
    from PyQt6.QtWidgets import QApplication

    app = QApplication.instance() or QApplication([])
    from desktop.ui.table_page import UNIT_ROLE, TablePage, format_unit

    assert format_unit("мм2") == "мм²"
    assert format_unit("мм3") == "мм³"
    assert format_unit("кг/см2") == "кг/см²"
    assert format_unit("м-1") == "м⁻¹"
    assert format_unit("мм^2") == "мм²"
    assert format_unit("мм") == "мм"
    assert format_unit("°") == "°"
    assert format_unit("Площадь, мм2") == "Площадь, мм²"
    assert format_unit("12Х13") == "12Х13"
    assert format_unit("15Х1М1Ф") == "15Х1М1Ф"
    assert format_unit("2170ТЧ") == "2170ТЧ"
    assert format_unit("К-230-12,8") == "К-230-12,8"
    page = TablePage()
    page.set_data(
        object_name="Объект",
        catalog={
            "columns": [{"key": "s1", "label": "1", "kind": "stage"}],
            "parameters": [
                {"key": "r009", "label": "Теоретическая выходная площадь (Fc,), мм2", "row_kind": "editable", "unit": "мм2"},
                {"key": "r010", "label": "Высота сопловой лопатки, мм", "row_kind": "editable", "unit": "мм"},
            ],
        },
        workbook={"id": "sheet", "is_primary": True, "is_issued": False, "cells": [], "sheet_name": "Исходные данные"},
        unsaved=[],
        sheets=[{"id": "sheet", "name": "Исходные данные", "is_primary": True}],
        can_write=True,
        busy=False,
    )
    assert page.table.item(0, 3).text() == "мм²"
    assert page.table.item(0, 3).data(UNIT_ROLE) == "мм2"
    assert page.table.frozen.item(0, 3).text() == "мм²"
    assert page.table.item(1, 3).text() == "мм"
    page._select_keys("r009", "s1", emit=False)
    assert "мм²" in page.cell_caption.text()


def test_stage_columns_follow_row_15(monkeypatch):
    monkeypatch.setenv("QT_QPA_PLATFORM", "offscreen")
    from PyQt6.QtGui import QFontMetrics
    from PyQt6.QtWidgets import QApplication

    app = QApplication.instance() or QApplication([])
    from desktop.ui.table_page import DATA_COLUMN, TablePage

    page = TablePage()
    long_value = "Чертеж теоретического профиля очень длинный"
    page.set_data(
        object_name="Объект",
        catalog={
            "columns": [
                {"key": "s1", "label": "1", "kind": "stage"},
                {"key": "s2", "label": "2", "kind": "stage"},
                {"key": "pku1", "label": "ПКУ", "kind": "pku"},
            ],
            "parameters": [
                {"key": f"r{index:03d}", "excel_row": index, "label": f"Параметр {index}", "row_kind": "editable"}
                for index in range(4, 16)
            ],
        },
        workbook={
            "id": "sheet",
            "is_primary": True,
            "is_issued": False,
            "sheet_name": "Исходные данные",
            "cells": [
                {"parameter_key": "r015", "column_key": "s1", "display": "Единичные НЛ"},
                {"parameter_key": "r015", "column_key": "s2", "display": "12"},
                {"parameter_key": "r006", "column_key": "s1", "display": long_value},
            ],
        },
        unsaved=[],
        sheets=[{"id": "sheet", "name": "Исходные данные", "is_primary": True}],
        can_write=True,
        busy=False,
    )
    metrics = QFontMetrics(page.table.font())
    fitted = metrics.horizontalAdvance("Единичные НЛ") + 20
    assert page.table.columnWidth(DATA_COLUMN) >= fitted
    assert page.table.columnWidth(DATA_COLUMN + 1) == page.table.columnWidth(DATA_COLUMN)
    assert page.table.columnWidth(DATA_COLUMN) < metrics.horizontalAdvance(long_value)
    assert page.table.columnWidth(DATA_COLUMN + 2) < page.table.columnWidth(DATA_COLUMN)


def test_id_table_header_uses_the_same_horizontal_scroll_as_the_body():
    from PyQt6.QtCore import Qt
    from PyQt6.QtWidgets import QApplication, QTableWidgetItem

    app = QApplication.instance() or QApplication([])
    from desktop.ui.sheet_table import FrozenSheetTable
    from desktop.ui.style import APP_QSS

    table = FrozenSheetTable()
    table.setStyleSheet(APP_QSS)
    table.setColumnCount(12)
    table.setRowCount(4)
    for column in range(12):
        table.setHorizontalHeaderItem(column, QTableWidgetItem(str(column)))
        table.setColumnWidth(column, 160)
    table.resize(420, 220)
    table.show()
    app.processEvents()
    table.sync_frozen()
    bar = table.horizontalScrollBar()
    bar.setValue(min(120, bar.maximum()))
    app.processEvents()
    assert bar.value() > 0
    assert table.horizontalHeader().offset() == bar.value()
    assert table.horizontalHeader().horizontalScrollBarPolicy() == Qt.ScrollBarPolicy.ScrollBarAlwaysOff
    assert not table.horizontalHeader().horizontalScrollBar().isVisible()
    assert table.frozen.horizontalHeader().isVisible()
    assert table.frozen.horizontalHeader().offset() == 0
    assert table.frozen.horizontalHeader().sectionViewportPosition(0) == 0
    assert table.frozen.geometry().x() == table.frameWidth()
    assert table.frozen.geometry().y() == table.frameWidth()
    assert table.horizontalHeader().sectionViewportPosition(0) < 0
    assert table.frozen.horizontalHeader().horizontalScrollBarPolicy() == Qt.ScrollBarPolicy.ScrollBarAlwaysOff
    assert not table.frozen.horizontalHeader().horizontalScrollBar().isVisible()
    table.horizontalHeader().resizeSection(1, 280)
    app.processEvents()
    assert table.columnWidth(1) == 280
    assert table.horizontalHeader().sectionSize(1) == 280
    assert table.frozen.columnWidth(1) == 280
    table.frozen.horizontalHeader().resizeSection(2, 90)
    app.processEvents()
    assert table.columnWidth(2) == 90
    assert table.frozen.columnWidth(2) == 90
    frozen_width = sum(table.columnWidth(index) for index in range(4))
    assert table.frozen.width() == frozen_width
    table.close()
    app.processEvents()


def test_reveal_cell_centers_in_area_right_of_frozen_columns():
    from PyQt6.QtWidgets import QApplication, QTableWidgetItem

    app = QApplication.instance() or QApplication([])
    from desktop.ui.sheet_table import FrozenSheetTable
    from desktop.ui.style import APP_QSS

    table = FrozenSheetTable()
    table.setStyleSheet(APP_QSS)
    table.setColumnCount(10)
    table.setRowCount(3)
    for column in range(10):
        table.setHorizontalHeaderItem(column, QTableWidgetItem(str(column)))
        table.setColumnWidth(column, 80 if column < 4 else 100)
        table.setItem(0, column, QTableWidgetItem("x"))
    table.resize(640, 240)
    table.show()
    app.processEvents()
    table.sync_frozen()
    table.reveal_cell(0, 7)
    app.processEvents()
    frozen = table.frozen_width()
    left = table.columnViewportPosition(7)
    assert left >= frozen - 1
    view = table.viewport().width()
    assert left + table.columnWidth(7) <= view + table.columnWidth(7)
    mid = (frozen + view) / 2
    center = left + table.columnWidth(7) / 2
    assert abs(center - mid) <= table.columnWidth(7)
    table.close()
    app.processEvents()


def test_report_selects_groups_blocks_rows_and_column_groups():
    import json
    from pathlib import Path

    from PyQt6.QtCore import QRect
    from PyQt6.QtWidgets import QApplication

    app = QApplication.instance() or QApplication([])
    from desktop.ui.report_page import ReportPage, column_groups, section_descendants

    catalog_path = Path(__file__).parents[1] / "templates" / "parameter_catalog.json"
    real = json.loads(catalog_path.read_text(encoding="utf-8"))
    tree = section_descendants(real["parameters"])
    assert "r006" in tree["r004"]
    assert "r018" in tree["r004"]
    assert "r006" in tree["r005"]
    assert "r018" not in tree["r005"]
    assert set(tree["r034"]).issubset(set(tree["r017"]))
    assert "r006" not in tree["r017"]

    page = ReportPage()
    catalog = {
        "columns": [
            {"key": "s1", "label": "1", "kind": "stage"},
            {"key": "s2", "label": "2", "kind": "stage"},
            {"key": "pku1", "label": "1 ПКУ", "kind": "pku"},
        ],
        "parameters": [
            {"key": "chapter", "label": "Характеристики проточной части:", "row_kind": "section", "indent": 0},
            {"key": "nozzle", "label": "Сопловая лопатка:", "row_kind": "section", "indent": 0},
            {"key": "r1", "label": "Высота", "row_kind": "editable", "indent": 1, "group": "nozzle"},
            {"key": "r2", "label": "Угол", "row_kind": "editable", "indent": 1, "group": "nozzle"},
            {"key": "diaphragm", "label": "Диафрагма:", "row_kind": "section", "indent": 0},
            {"key": "nested", "label": "Тип ДУ:", "row_kind": "section", "indent": 1},
            {"key": "r3", "label": "Толщина", "row_kind": "editable", "indent": 2, "group": "nested"},
        ],
    }
    page.set_table_data(catalog, [], sheet_id="sheet")
    assert page.table.cellWidget(0, 0) is None
    assert page.table.cellWidget(1, 0) is not None
    page._toggle_table()
    assert page._included_params == {"r1", "r2", "r3"}
    page._toggle_table()
    assert page._included_params == set()
    page._toggle_section("nozzle")
    assert page._included_params == {"r1", "r2"}
    page._toggle_parameter("r1")
    assert page._included_params == {"r2"}
    assert page.table.cellWidget(1, 0).text() == "±"
    page._toggle_section("chapter")
    assert page._included_params == {"r1", "r2", "r3"}
    assert [item["key"] for item in page._preview_parameters()] == [
        "chapter",
        "nozzle",
        "r1",
        "r2",
        "diaphragm",
        "nested",
        "r3",
    ]
    page._toggle_section("nested")
    assert page._included_params == {"r1", "r2"}
    page._toggle_header_group(3)
    assert page._included_cols == {"s1", "s2"}
    page._toggle_column("s1")
    assert page._included_cols == {"s2"}
    page._toggle_header_group(5)
    assert page._included_cols == {"s2", "pku1"}
    page._toggle_column("pku1")
    assert page._included_cols == {"s2"}
    page._toggle_column("s1")
    assert page._included_cols == {"s1", "s2"}
    page._toggle_column("pku1")
    assert page._included_cols == {"s1", "s2", "pku1"}
    page._toggle_header_group(3)
    assert page._included_cols == {"pku1"}
    page._toggle_header_group(3)
    assert page._included_cols == {"s1", "s2"}
    header = page.table.horizontalHeader()
    groups = column_groups(catalog["columns"])
    assert [group["kind"] for group in groups] == ["stage", "pku"]
    assert header._group_mark_rect(groups[0]) is not None
    assert header._group_mark_rect(groups[1]) is not None
    assert header._group_mark_rect(groups[1]).width() == 22
    page.show()
    app.processEvents()
    pku_index = 5
    pku_rect = QRect(header.sectionViewportPosition(pku_index), 0, header.sectionSize(pku_index), header.height())
    pku_mark = header._column_mark_rect(pku_rect)
    pku_title = header._group_band(groups[1])
    pku_group_mark = header._group_mark_rect(groups[1])
    assert pku_title is not None
    assert pku_group_mark is not None
    assert pku_mark.top() >= pku_title.bottom()
    assert not pku_mark.intersects(pku_title)
    assert header._hit_header(pku_group_mark.center())[0] == "group"
    assert header._hit_header(pku_mark.center())[0] == "column"
    mixed = column_groups(
        [
            {"key": "s1", "label": "1", "kind": "stage"},
            {"key": "pku1", "label": "1 ПКУ"},
            {"key": "eku1", "label": "1 ЭКУ"},
        ]
    )
    assert [group["kind"] for group in mixed] == ["stage", "pku", "zku"]
    assert mixed[2]["title"] == "ЭКУ"
    assert header._group_mark_rect(mixed[1]) is not None
    assert header._group_mark_rect(mixed[2]) is not None
    page.close()
    app.processEvents()


def test_custom_report_starts_selected_and_marks_saved_changes():
    from PyQt6.QtWidgets import QApplication

    app = QApplication.instance() or QApplication([])
    from desktop.ui.report_page import ReportPage

    page = ReportPage()
    assert page.current_type() == "custom"
    assert page.type_combo.currentText() == "Кастомный отчет"
    assert page.pdf_btn.text() == "Экспорт в PDF"
    catalog = {
        "columns": [
            {"key": "s1", "label": "1", "kind": "stage"},
            {"key": "s2", "label": "2", "kind": "stage"},
            {"key": "pku1", "label": "1 ПКУ", "kind": "pku"},
        ],
        "parameters": [
            {"key": "nozzle", "label": "Сопловая лопатка:", "row_kind": "section", "indent": 0},
            {"key": "r010", "label": "Высота", "row_kind": "editable", "indent": 1},
            {"key": "r011", "label": "Парциальность", "row_kind": "editable", "indent": 1},
            {"key": "r047", "label": "Высота рабочих", "row_kind": "editable", "indent": 1},
        ],
    }
    page.set_table_data(
        catalog,
        [
            {"parameter_key": "r010", "column_key": "s1", "status": "confirmed", "value": "46"},
            {"parameter_key": "r011", "column_key": "s2", "status": "draft", "value": "1"},
            {"parameter_key": "r047", "column_key": "pku1", "status": "initial", "excel_highlight": True, "value": "20"},
        ],
        sheet_id="sheet",
    )
    assert page._included_params == {"r010"}
    assert page._included_cols == {"s1"}
    page.type_combo.setCurrentIndex(page.type_combo.findData("short"))
    assert page.current_type() == "short"
    assert page._included_params == {"r010", "r047"}
    assert page._included_cols == {"s1", "s2"}
    page.type_combo.setCurrentIndex(page.type_combo.findData("full"))
    assert page._included_params == {"r010", "r047"}
    assert page._included_cols == {"s1", "s2"}
    page.use_custom_report()
    assert page.current_type() == "custom"
    assert page._included_params == {"r010"}
    assert page._included_cols == {"s1"}
    from desktop.ui.report_page import _status_brush

    assert _status_brush({"status": "initial", "excel_highlight": True}, "editable") is None
    page.close()
    app.processEvents()


def test_report_preview_opens_as_independent_window():
    from PyQt6.QtCore import Qt
    from PyQt6.QtWidgets import QApplication, QLabel, QTableWidget

    app = QApplication.instance() or QApplication([])
    from desktop.ui.report_page import PreviewHeader, ReportPage
    from desktop.ui.style import SECTION_BG

    page = ReportPage()
    page.set_table_data(
        {
            "columns": [
                {"key": "s1", "label": "1", "kind": "stage"},
                {"key": "s2", "label": "2", "kind": "stage"},
            ],
            "parameters": [
                {"key": "nozzle", "label": "Сопловая лопатка:", "row_kind": "section", "indent": 0},
                {"key": "r1", "label": "Высота сопловой лопатки", "row_kind": "editable", "indent": 1, "unit": "мм"},
            ],
        },
        [{"parameter_key": "r1", "column_key": "s1", "display": "120", "status": "confirmed"}],
        sheet_id="sheet",
    )
    page._included_params = {"r1"}
    page._included_cols = {"s1", "s2"}
    dialog = page._build_preview()
    assert dialog is not None
    dialog.show()
    app.processEvents()
    flags = dialog.windowFlags()
    assert flags & Qt.WindowType.WindowMinimizeButtonHint
    assert flags & Qt.WindowType.WindowMaximizeButtonHint
    assert flags & Qt.WindowType.WindowCloseButtonHint
    assert not (dialog.windowState() & Qt.WindowState.WindowFullScreen)
    title = dialog.findChild(QLabel, "report-preview-title")
    assert title is not None and title.text() == "Предпросмотр таблицы"
    assert dialog.grab().toImage().pixelColor(12, 8).name() == "#1f5e93"
    table = dialog.findChild(QTableWidget, "report-preview-grid")
    assert isinstance(table.horizontalHeader(), PreviewHeader)
    assert table.columnWidth(0) == 340
    assert table.columnWidth(1) == 80
    assert [table.horizontalHeaderItem(index).text() for index in range(table.columnCount())] == [
        "Наименование параметра",
        "Ед. изм.",
        "1",
        "2",
    ]
    assert table.item(0, 0).text() == "Сопловая лопатка:"
    assert table.item(0, 0).font().bold()
    assert table.item(0, 0).background().color().name() == SECTION_BG
    assert table.item(1, 0).data(Qt.ItemDataRole.UserRole) == 1
    assert table.item(1, 1).text() == "мм"
    assert table.item(1, 2).text() == "120"
    assert table.item(1, 2).background().color().name() == "#c8e6c9"
    dialog.close()
    page.close()
    app.processEvents()


def test_report_page_shows_numbered_notes_under_table():
    from PyQt6.QtWidgets import QApplication

    from src.services.report_generation import note_marker

    app = QApplication.instance() or QApplication([])
    from desktop.ui.report_page import ReportPage

    page = ReportPage()
    page.set_table_data(
        {
            "columns": [{"key": "s1", "label": "1", "kind": "stage"}],
            "parameters": [
                {"key": "r010", "label": "Высота", "row_kind": "editable", "indent": 1, "unit": "мм"},
            ],
        },
        [{"parameter_key": "r010", "column_key": "s1", "display": "150", "status": "confirmed"}],
        sheet_id="sheet",
        notes=[
            {
                "id": "n1",
                "parameter_key": "r010",
                "column_key": "s1",
                "text": "Уточнить чертёж",
                "number": 1,
            }
        ],
    )
    page.show()
    app.processEvents()
    assert page.note_btn.text() == "Добавить примечание"
    assert note_marker(1) in page.table.item(0, 3).text()
    assert page.table.item(0, 3).text().startswith("150")
    assert page.notes_box.isVisible()
    assert "*1 Уточнить чертёж" in page.notes_box.text()
    page.set_table_data(
        {
            "columns": [{"key": "s1", "label": "1", "kind": "stage"}],
            "parameters": [
                {"key": "r010", "label": "Высота", "row_kind": "editable", "indent": 1, "unit": "мм"},
            ],
        },
        [{"parameter_key": "r010", "column_key": "s1", "display": "150", "status": "confirmed"}],
        sheet_id="sheet",
    )
    assert "*1 Уточнить чертёж" in page.notes_box.text()
    page.set_table_data(
        {
            "columns": [{"key": "s1", "label": "1", "kind": "stage"}],
            "parameters": [
                {"key": "r010", "label": "Высота", "row_kind": "editable", "indent": 1, "unit": "мм"},
            ],
        },
        [],
        sheet_id="other",
        notes=[],
        layout={
            "report_type": "custom",
            "by_type": {"custom": {"parameter_keys": ["r010"], "column_keys": ["s1"]}},
        },
    )
    assert page._included_params == {"r010"}
    assert page._included_cols == {"s1"}
    assert not page.notes_box.isVisible()
    page.close()
    app.processEvents()


def test_stage_mark_digit_menu_shows_plain_numbers_without_hyphen(monkeypatch):
    monkeypatch.setenv("QT_QPA_PLATFORM", "offscreen")
    from PyQt6.QtWidgets import QApplication

    app = QApplication.instance() or QApplication([])
    from desktop.ui.stage_mark_editor import StageMarkEditor

    editor = StageMarkEditor()
    assert editor._digit_choices() == [("", "без номера"), ("1", "1"), ("2", "2")]
    editor.set_taken_digits({"2"})
    assert editor._digit_choices() == [("", "без номера"), ("1", "1")]
    editor.set_value("ЦСД-1")
    assert editor.value() == "ЦСД-1"
    editor.close()
    app.processEvents()


def test_stage_mark_row_merges_frozen_columns_and_hosts_editor(monkeypatch):
    monkeypatch.setenv("QT_QPA_PLATFORM", "offscreen")
    from PyQt6.QtCore import Qt
    from PyQt6.QtGui import QFont, QFontMetrics
    from PyQt6.QtWidgets import QApplication

    app = QApplication.instance() or QApplication([])
    from desktop.ui.stage_mark_editor import StageMarkEditor
    from desktop.ui.table_page import TablePage
    from src.services.stage_marks import STAGE_MARK_KEY, STAGE_MARK_LABEL

    page = TablePage()
    page.set_mode("edit")
    page.set_data(
        object_name="Объект",
        catalog={
            "columns": [
                {"key": "s1", "label": "1", "kind": "stage"},
                {"key": "pku1", "label": "1 ПКУ", "kind": "pku"},
            ],
            "parameters": [
                {"key": STAGE_MARK_KEY, "label": STAGE_MARK_LABEL, "row_kind": "stage_mark", "indent": 0},
                {"key": "r004", "label": "Характеристики проточной части:", "row_kind": "section", "indent": 0},
                {"key": "r010", "label": "Высота", "row_kind": "editable", "indent": 1, "unit": "мм"},
            ],
        },
        workbook={
            "id": "sheet",
            "is_primary": True,
            "is_issued": False,
            "cells": [{"parameter_key": STAGE_MARK_KEY, "column_key": "s1", "value": "ЦСД-1", "display": "ЦСД-1"}],
            "sheet_name": "Исходные данные",
        },
        unsaved=[],
        sheets=[{"id": "sheet", "name": "Исходные данные", "is_primary": True}],
        can_write=True,
        busy=False,
    )
    assert page.table.columnSpan(0, 0) == 4
    assert page.table.item(0, 0).text() == STAGE_MARK_LABEL
    assert page.table.item(0, 0).textAlignment() & Qt.AlignmentFlag.AlignHCenter
    header_font = QFont(page.table.font())
    header_font.setBold(True)
    header_font.setPointSize(10)
    assert page.table.columnWidth(0) <= QFontMetrics(header_font).horizontalAdvance("№") + 12
    assert page.table.columnWidth(0) < QFontMetrics(page.table.font()).horizontalAdvance(STAGE_MARK_LABEL)
    assert page.table.item(1, 1).text().startswith("Характеристики проточной части")
    editor = page.table.cellWidget(0, 4)
    assert isinstance(editor, StageMarkEditor)
    assert editor.value() == "ЦСД-1"
    assert page.table.item(0, 4).text() == ""
    assert page.table.cellWidget(0, 5) is None
    page.close()
    app.processEvents()


def test_changed_cells_sends_only_the_diff():
    from desktop.history import changed_cells, clear_keys

    before = [
        {"parameter_key": "r010", "column_key": "s1", "value": "1", "status": "confirmed", "locked": False, "unified": False, "excel_highlight": False},
        {"parameter_key": "r010", "column_key": "s2", "value": "2", "status": "confirmed", "locked": False, "unified": False, "excel_highlight": False},
    ]
    after = [
        {"parameter_key": "r010", "column_key": "s1", "value": "9", "draft_value": "9", "status": "draft", "locked": False, "unified": False, "excel_highlight": False},
        {"parameter_key": "r010", "column_key": "s2", "value": "2", "status": "confirmed", "locked": False, "unified": False, "excel_highlight": False},
    ]
    patch = changed_cells(before, after)
    assert len(patch) == 1
    assert patch[0]["parameter_key"] == "r010"
    assert patch[0]["column_key"] == "s1"
    assert patch[0]["status"] == "draft"
    assert clear_keys(after, before) == []
    removed = [
        {"parameter_key": "r010", "column_key": "s1", "value": "1", "status": "confirmed"},
        {"parameter_key": "r099", "column_key": "s1", "value": "x", "status": "confirmed"},
    ]
    keys = clear_keys(removed, before)
    assert {(item["parameter_key"], item["column_key"]) for item in keys} == {("r099", "s1")}


def test_take_snap_keeps_unified_highlight_and_notes():
    from desktop.history import take_snap

    snap = take_snap(
        {
            "id": "w1",
            "cells": [
                {
                    "parameter_key": "r010",
                    "column_key": "s1",
                    "value": "1",
                    "unified": True,
                    "excel_highlight": True,
                    "locked": False,
                }
            ],
            "report_notes": [{"id": "n1", "text": "примечание"}],
        },
        {
            "extra_columns": [],
            "column_overrides": {},
            "deleted_columns": [],
            "extra_parameters": [],
            "parameter_overrides": {},
            "deleted_parameters": [],
        },
    )
    assert snap["sheetId"] == "w1"
    assert snap["cells"][0]["unified"] is True
    assert snap["cells"][0]["excel_highlight"] is True
    assert snap["report_notes"][0]["id"] == "n1"


def test_undo_history_survives_sheet_switch_and_records_any_action():
    from desktop.ui.window import MainWindow

    source = inspect.getsource(MainWindow)
    assert "reset_history: bool = False" in source
    assert "self._push_command(" in source
    assert '"kind": "copy_sheet"' in source
    assert '"kind": "import_excel"' in source
    assert '"kind": "issue_version"' in source
    assert "Вы уверены, что хотите выдать версию?" in source
    assert "choose_issued_kind" in inspect.getsource(MainWindow.issue_version)
    assert "issued_kind_for_report_type" in source
    assert "Перенос из треугольников" in source
    assert "Унификация ячейки" in source
    assert "Комментарий к ячейке" in source
    assert "Примечание отчёта" in source
    assert "self.undo_stack.clear()\n            self.redo_stack.clear()\n            self.busy = False" not in source
    run_history = inspect.getsource(MainWindow._run_history)
    assert "from_button" in run_history
    assert "if not self.can_write or self.busy:" in run_history
    assert "not self.workbook" not in run_history
    apply_history = inspect.getsource(MainWindow._apply_history)
    assert "_reveal_after_history" in apply_history
    assert "_apply_command" in apply_history
    restore = inspect.getsource(MainWindow._restore_snap)
    assert "changed_cells" in restore
    extra = inspect.getsource(MainWindow._change_extra)
    assert "reversed(log)" in extra
    assert "log[0]" not in inspect.getsource(MainWindow._confirm)
    assert "log[0]" not in inspect.getsource(MainWindow._add_comment)
