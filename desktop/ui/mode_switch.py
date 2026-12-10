from __future__ import annotations

from PyQt6.QtCore import QRectF, QSize, Qt, pyqtProperty, pyqtSignal
from PyQt6.QtGui import QColor, QPainter, QMouseEvent
from PyQt6.QtWidgets import QHBoxLayout, QSizePolicy, QToolButton, QWidget

from desktop.ui.icons import eye_icon, pencil_icon
from desktop.ui.style import PRIMARY

_IDLE = "#8aa0b3"
_TRACK = "#c5d9ee"


class _SliderTrack(QWidget):
    released = pyqtSignal(bool)

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._position = 0.0
        self._dragging = False
        self.setFixedSize(40, 20)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setFocusPolicy(Qt.FocusPolicy.NoFocus)

    def get_position(self) -> float:
        return self._position

    def set_position(self, value: float) -> None:
        self._position = max(0.0, min(1.0, float(value)))
        self.update()

    position = pyqtProperty(float, get_position, set_position)

    def paintEvent(self, event) -> None:  # noqa: N802
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        groove = QRectF(0.5, 0.5, self.width() - 1, self.height() - 1)
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QColor(_TRACK))
        painter.drawRoundedRect(groove, groove.height() / 2, groove.height() / 2)
        knob = groove.height() - 4
        travel = max(0.0, groove.width() - knob - 4)
        x = groove.x() + 2 + travel * self._position
        painter.setBrush(QColor(PRIMARY))
        painter.drawEllipse(QRectF(x, groove.y() + 2, knob, knob))

    def _ratio(self, event: QMouseEvent) -> float:
        width = max(1, self.width())
        return max(0.0, min(1.0, event.position().x() / width))

    def mousePressEvent(self, event: QMouseEvent) -> None:  # noqa: N802
        if event.button() != Qt.MouseButton.LeftButton or not self.isEnabled():
            return
        self._dragging = True
        self.set_position(self._ratio(event))

    def mouseMoveEvent(self, event: QMouseEvent) -> None:  # noqa: N802
        if self._dragging:
            self.set_position(self._ratio(event))

    def mouseReleaseEvent(self, event: QMouseEvent) -> None:  # noqa: N802
        if event.button() != Qt.MouseButton.LeftButton:
            return
        if self._dragging:
            self.set_position(self._ratio(event))
        self._dragging = False
        self.released.emit(self._position >= 0.5)


class ModeSwitch(QWidget):
    mode_changed = pyqtSignal(str)

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setObjectName("guide-table-mode")
        self.setSizePolicy(QSizePolicy.Policy.Fixed, QSizePolicy.Policy.Fixed)
        self._mode = "view"
        layout = QHBoxLayout(self)
        layout.setContentsMargins(6, 3, 6, 3)
        layout.setSpacing(2)
        self.view_btn = self._icon_button("mode-view", "Режим просмотра")
        self.edit_btn = self._icon_button("mode-edit", "Режим редактирования")
        self.track = _SliderTrack(self)
        self.track.released.connect(self._track_released)
        self.view_btn.clicked.connect(lambda: self._request("view"))
        self.edit_btn.clicked.connect(lambda: self._request("edit"))
        layout.addWidget(self.view_btn)
        layout.addWidget(self.track)
        layout.addWidget(self.edit_btn)
        self._refresh_icons()

    @staticmethod
    def _icon_button(name: str, tip: str) -> QToolButton:
        button = QToolButton()
        button.setObjectName(name)
        button.setToolTip(tip)
        button.setAutoRaise(True)
        button.setCheckable(True)
        button.setCursor(Qt.CursorShape.PointingHandCursor)
        button.setFixedSize(28, 28)
        button.setIconSize(QSize(18, 18))
        button.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        return button

    def _request(self, mode: str) -> None:
        if mode == "edit" and (not self.edit_btn.isEnabled() or self.edit_btn.isHidden()):
            self._refresh_icons()
            self._move_track(0.0)
            return
        if mode == self._mode:
            self._refresh_icons()
            self._move_track(1.0 if mode == "edit" else 0.0)
            return
        self.mode_changed.emit(mode)

    def _track_released(self, edit: bool) -> None:
        self._request("edit" if edit else "view")

    def _move_track(self, target: float) -> None:
        self.track.set_position(target)

    def set_mode(self, mode: str, *, locked: bool = False) -> None:
        if locked:
            mode = "view"
        self._mode = "edit" if mode == "edit" else "view"
        self.edit_btn.setVisible(not locked)
        self.track.setVisible(not locked)
        self.track.setEnabled(not locked and self.edit_btn.isEnabled())
        self._move_track(1.0 if self._mode == "edit" else 0.0)
        self._refresh_icons()

    def set_edit_enabled(self, enabled: bool) -> None:
        self.edit_btn.setEnabled(enabled)
        self.track.setEnabled(enabled and self.edit_btn.isVisible())
        self._refresh_icons()

    def _refresh_icons(self) -> None:
        view_on = self._mode == "view"
        edit_on = self._mode == "edit"
        self.view_btn.setChecked(view_on)
        self.edit_btn.setChecked(edit_on)
        self.view_btn.setIcon(eye_icon(PRIMARY if view_on else _IDLE))
        self.edit_btn.setIcon(pencil_icon(PRIMARY if edit_on else _IDLE))
        self.view_btn.setProperty("active", view_on)
        self.edit_btn.setProperty("active", edit_on)
        for button in (self.view_btn, self.edit_btn):
            button.style().unpolish(button)
            button.style().polish(button)
        self.setToolTip("Режим редактирования" if edit_on else "Режим просмотра")
