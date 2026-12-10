from __future__ import annotations

from PyQt6.QtCore import QEvent, QSize, Qt, QTimer, pyqtSignal
from PyQt6.QtGui import QFont, QFontMetrics, QIcon
from PyQt6.QtWidgets import (
    QFrame,
    QHBoxLayout,
    QLabel,
    QMenu,
    QPushButton,
    QSizePolicy,
    QStyle,
    QStyleOptionButton,
    QVBoxLayout,
    QWidget,
)

from desktop.ui.icons import redo_icon, undo_icon
from src.app_info import SUPPORT_MENU_TITLE


class StatusBanner(QFrame):
    def __init__(self, role: str, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setObjectName("status-banner")
        self.setProperty("role", role)
        layout = QHBoxLayout(self)
        layout.setContentsMargins(12, 8, 6, 8)
        layout.setSpacing(8)
        self._label = QLabel()
        self._label.setWordWrap(True)
        self._label.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        layout.addWidget(self._label, 1)
        self.close_btn = QPushButton("×")
        self.close_btn.setObjectName("banner-close")
        self.close_btn.setToolTip("Закрыть")
        self.close_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.close_btn.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.close_btn.setFixedSize(24, 24)
        self.close_btn.clicked.connect(self.dismiss)
        layout.addWidget(self.close_btn, 0, Qt.AlignmentFlag.AlignTop)
        self.hide()

    def setText(self, text: str) -> None:
        self._label.setText(text or "")

    def text(self) -> str:
        return self._label.text()

    def clear(self) -> None:
        self._label.clear()

    def dismiss(self) -> None:
        self.clear()
        self.hide()


class MenuBar(QFrame):
    refresh_requested = pyqtSignal()
    instruction_requested = pyqtSignal()
    about_requested = pyqtSignal()
    changelog_requested = pyqtSignal()
    journal_requested = pyqtSignal()
    guide_requested = pyqtSignal()
    notes_requested = pyqtSignal()
    support_requested = pyqtSignal()
    undo_requested = pyqtSignal()
    redo_requested = pyqtSignal()
    save_project_requested = pyqtSignal()
    import_workbook_requested = pyqtSignal()
    export_current_requested = pyqtSignal()
    export_all_requested = pyqtSignal()
    compose_report_requested = pyqtSignal()
    edit_structure_requested = pyqtSignal()

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setProperty("menubar", True)
        self.setObjectName("guide-menu")
        self.setFixedHeight(40)
        layout = QHBoxLayout(self)
        layout.setContentsMargins(8, 5, 8, 5)
        layout.setSpacing(4)

        self.file_btn = self._menu_btn("Файл")
        self.file_menu = QMenu(self)
        self.file_menu.addAction("Обновить", self.refresh_requested.emit)
        self.file_btn.setMenu(self.file_menu)

        self.project_btn = self._menu_btn("Работа с проектом")
        self.project_btn.setObjectName("guide-add-param")
        self.project_menu = QMenu(self)
        self.save_project_action = self.project_menu.addAction("Сохранить проект", self.save_project_requested.emit)
        self.import_workbook_action = self.project_menu.addAction("Импортировать", self.import_workbook_requested.emit)
        self.export_sheet_action = self.project_menu.addAction("Выгрузить лист", self.export_current_requested.emit)
        self.export_all_action = self.project_menu.addAction("Выгрузить все листы", self.export_all_requested.emit)
        self.compose_report_action = self.project_menu.addAction("Составить отчет", self.compose_report_requested.emit)
        self.edit_structure_action = self.project_menu.addAction("Редактировать структуру", self.edit_structure_requested.emit)
        self.project_btn.setMenu(self.project_menu)
        self.set_project_actions(has_book=False, can_write=False, busy=False, can_edit_structure=False)

        self.undo_btn = self._history_btn(undo_icon(), "Отменить", "Отменить (Ctrl+Z)")
        self.undo_btn.setObjectName("guide-undo")
        self.undo_btn.clicked.connect(self.undo_requested.emit)
        self.redo_btn = self._history_btn(redo_icon(), "Повторить", "Повторить (Ctrl+Y)")
        self.redo_btn.clicked.connect(self.redo_requested.emit)

        self.journal_btn = self._menu_btn("Журнал изменений пользователей")
        self.journal_btn.clicked.connect(self.journal_requested.emit)

        self.help_btn = self._menu_btn("Справка")
        help_menu = QMenu(self)
        help_menu.addAction("Инструкция", self.instruction_requested.emit)
        help_menu.addAction("О приложении", self.about_requested.emit)
        help_menu.addAction("Журнал изменений приложения", self.changelog_requested.emit)
        help_menu.addAction("Обучение", self.guide_requested.emit)
        self.help_btn.setMenu(help_menu)

        self.notes_btn = self._menu_btn("Уведомления")
        self.notes_btn.setObjectName("guide-notes")
        self.notes_btn.clicked.connect(self.notes_requested.emit)

        self.support_btn = self._menu_btn(SUPPORT_MENU_TITLE)
        self.support_btn.setObjectName("guide-support")
        self.support_btn.setToolTip("Открыть черновик письма в Outlook")
        self.support_btn.clicked.connect(self.support_requested.emit)
        self._notes_unread = 0
        self._notes_pulse = False
        self._notes_timer = QTimer(self)
        self._notes_timer.setInterval(800)
        self._notes_timer.timeout.connect(self._blink_notes)

        self.guide_btn = QPushButton("?")
        self.guide_btn.setProperty("circle", True)
        self.guide_btn.setObjectName("guide-help")
        self.guide_btn.setToolTip("Обучение")
        self.guide_btn.setStyleSheet("font-weight: 700;")
        self.guide_btn.clicked.connect(self.guide_requested.emit)

        self.user_chip = QLabel("Пользователь: …")
        self.user_chip.setProperty("role", "user")
        self.user_chip.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)

        for widget in (
            self.file_btn,
            self.undo_btn,
            self.redo_btn,
            self.project_btn,
            self.journal_btn,
            self.help_btn,
            self.notes_btn,
            self.support_btn,
            self.guide_btn,
        ):
            layout.addWidget(widget)
        layout.addStretch(1)
        layout.addWidget(self.user_chip)

    def _menu_btn(self, text: str) -> QPushButton:
        button = QPushButton(text)
        button.setProperty("flatMenu", True)
        button.setFlat(True)
        return button

    def _history_btn(self, icon: QIcon, name: str, tip: str) -> QPushButton:
        button = QPushButton()
        button.setProperty("historyNav", True)
        button.setIcon(icon)
        button.setIconSize(QSize(20, 20))
        button.setFixedSize(34, 28)
        button.setCursor(Qt.CursorShape.PointingHandCursor)
        button.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        button.setAccessibleName(name)
        button.setToolTip(tip)
        return button

    def set_user(self, username: str, can_write: bool) -> None:
        suffix = "" if can_write else " (просмотр)"
        self.user_chip.setText(f"Пользователь: {username or '…'}{suffix}")

    def set_notes_count(self, unread: int) -> None:
        unread = max(0, int(unread or 0))
        changed = unread != self._notes_unread
        self._notes_unread = unread
        if unread and not self._notes_timer.isActive():
            self._notes_pulse = True
            self._notes_timer.start()
        elif not unread:
            self._notes_timer.stop()
            self._notes_pulse = False
        if changed or not unread:
            self._paint_notes()

    def _blink_notes(self) -> None:
        if not self._notes_unread:
            self._notes_timer.stop()
            self._notes_pulse = False
            self._paint_notes()
            return
        self._notes_pulse = not self._notes_pulse
        self._paint_notes()

    def _paint_notes(self) -> None:
        unread = self._notes_unread
        alert = unread > 0
        self.notes_btn.setText(f"Уведомления ({unread}) !" if alert else "Уведомления")
        self.notes_btn.setToolTip("Есть непрочитанные уведомления" if alert else "")
        self.notes_btn.setProperty("alert", alert)
        self.notes_btn.setProperty("pulse", alert and self._notes_pulse)
        self.notes_btn.style().unpolish(self.notes_btn)
        self.notes_btn.style().polish(self.notes_btn)
        self.notes_btn.update()

    def set_project_actions(
        self,
        *,
        has_book: bool,
        can_write: bool,
        busy: bool,
        can_edit_structure: bool,
    ) -> None:
        writable = bool(can_write and not busy and has_book)
        ready = bool(has_book and not busy)
        self.save_project_action.setEnabled(writable)
        self.import_workbook_action.setEnabled(writable)
        self.export_sheet_action.setEnabled(ready)
        self.export_all_action.setEnabled(ready)
        self.compose_report_action.setEnabled(ready)
        self.edit_structure_action.setEnabled(bool(can_edit_structure))

    def set_history_actions(self, can_undo: bool, can_redo: bool, undo_tip: str, redo_tip: str) -> None:
        self.undo_btn.setEnabled(can_undo)
        self.redo_btn.setEnabled(can_redo)
        self.undo_btn.setToolTip(undo_tip)
        self.redo_btn.setToolTip(redo_tip)


class TabStrip(QWidget):
    tab_changed = pyqtSignal(str)

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setObjectName("guide-tabs")
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        self.setSizePolicy(QSizePolicy.Policy.Preferred, QSizePolicy.Policy.Fixed)
        layout = QHBoxLayout(self)
        layout.setContentsMargins(6, 0, 14, 0)
        layout.setSpacing(6)
        self.buttons: dict[str, QPushButton] = {}
        for key, label, obj in (
            ("object", "Объект и треугольники", None),
            ("table", "Таблица ИД", "guide-tab-table"),
            ("triangles", "Треугольники", None),
            ("report", "Отчёт", "guide-tab-report"),
        ):
            button = QPushButton(label)
            button.setProperty("tab", True)
            button.setCheckable(True)
            button.setAutoExclusive(True)
            button.setFlat(True)
            button.setAutoDefault(False)
            button.setDefault(False)
            button.setCursor(Qt.CursorShape.PointingHandCursor)
            button.setFocusPolicy(Qt.FocusPolicy.TabFocus)
            button.setSizePolicy(QSizePolicy.Policy.Minimum, QSizePolicy.Policy.Fixed)
            if obj:
                button.setObjectName(obj)
            button.clicked.connect(lambda _=False, tab=key: self.tab_changed.emit(tab))
            self.buttons[key] = button
            layout.addWidget(button)
        layout.addStretch(1)
        self.buttons["object"].setChecked(True)
        self.buttons["object"].raise_()
        self.buttons["triangles"].hide()
        self._fitting_tabs = False
        self._fit_tab_buttons()

    def showEvent(self, event) -> None:  # noqa: N802
        super().showEvent(event)
        self._fit_tab_buttons()

    def changeEvent(self, event) -> None:  # noqa: N802
        super().changeEvent(event)
        if event.type() in {QEvent.Type.FontChange, QEvent.Type.StyleChange, QEvent.Type.PaletteChange}:
            self._fit_tab_buttons()

    def _fit_tab_buttons(self) -> None:
        if getattr(self, "_fitting_tabs", False):
            return
        self._fitting_tabs = True
        try:
            self._apply_tab_widths()
        finally:
            self._fitting_tabs = False

    def _apply_tab_widths(self) -> None:
        for button in self.buttons.values():
            button.style().unpolish(button)
            button.style().polish(button)
            button.ensurePolished()
            font = QFont(button.font())
            font.setWeight(QFont.Weight.DemiBold)
            metrics = QFontMetrics(font)
            text_size = QSize(metrics.horizontalAdvance(button.text()), metrics.height())
            option = QStyleOptionButton()
            button.initStyleOption(option)
            option.state |= QStyle.StateFlag.State_On
            option.fontMetrics = metrics
            option.text = button.text()
            hint = button.style().sizeFromContents(
                QStyle.ContentsType.CT_PushButton,
                option,
                text_size,
                button,
            )
            button.setMinimumWidth(max(hint.width() + 8, text_size.width() + 48))

    def set_current(self, key: str) -> None:
        for name, button in self.buttons.items():
            button.blockSignals(True)
            button.setChecked(name == key)
            button.blockSignals(False)
        selected = self.buttons.get(key)
        if selected:
            selected.raise_()

    def set_enabled(self, workbook: bool, triangles: bool) -> None:
        self.buttons["table"].setEnabled(workbook)
        self.buttons["report"].setEnabled(workbook)
        self.buttons["triangles"].setVisible(workbook and triangles)
        self.buttons["triangles"].setEnabled(workbook)


class Workspace(QFrame):
    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setObjectName("workspace-card")
        self.setProperty("card", True)
        self.layout_box = QVBoxLayout(self)
        self.layout_box.setContentsMargins(14, 14, 14, 14)
        self.layout_box.setSpacing(12)

    def set_page(self, widget: QWidget) -> None:
        while self.layout_box.count():
            item = self.layout_box.takeAt(0)
            if item.widget() and item.widget() is not widget:
                item.widget().setParent(self)
                item.widget().hide()
        widget.setParent(self)
        widget.show()
        self.layout_box.addWidget(widget)
        widget.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
