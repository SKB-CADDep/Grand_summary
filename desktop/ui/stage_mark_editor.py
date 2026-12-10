from __future__ import annotations

from PyQt6.QtCore import QPoint, Qt, pyqtSignal
from PyQt6.QtWidgets import QHBoxLayout, QMenu, QPushButton, QSizePolicy, QWidget

from desktop.ui.style import SECTION_BG
from src.services.stage_marks import compose_stage_mark, digits_allowed, parse_stage_mark


class StageMarkEditor(QWidget):
    value_changed = pyqtSignal(str)

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._writable = True
        self._taken: set[str] = set()
        self._updating = False
        self._parts = {"prefix": "", "base": "", "digit": "", "side": ""}
        layout = QHBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)
        self.button = QPushButton("—")
        self.button.setFlat(True)
        self.button.setCursor(Qt.CursorShape.PointingHandCursor)
        self.button.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        self.setAutoFillBackground(True)
        self.button.setAutoFillBackground(True)
        self.button.setStyleSheet(
            f"QPushButton {{ border: none; background: {SECTION_BG}; color: #263238; padding: 0 4px; }}"
            f"QPushButton:disabled {{ color: #263238; background: {SECTION_BG}; }}"
        )
        self.button.clicked.connect(self._assemble)
        layout.addWidget(self.button)

    def set_taken_digits(self, taken: set[str]) -> None:
        self._taken = set(taken)

    def set_value(self, text: str) -> None:
        try:
            self._parts = parse_stage_mark(text)
        except ValueError:
            self._parts = {"prefix": "", "base": "", "digit": "", "side": ""}
        self._refresh_label()

    def value(self) -> str:
        if not self._parts.get("base"):
            return ""
        prefix = self._parts.get("prefix") or ""
        base = self._parts.get("base") or ""
        digit = self._parts.get("digit") or ""
        if not digits_allowed(prefix, base):
            digit = ""
        return compose_stage_mark(prefix, base, digit, self._parts.get("side") or "")

    def set_writable(self, writable: bool) -> None:
        self._writable = writable
        self.button.setEnabled(writable)
        self.button.setCursor(Qt.CursorShape.PointingHandCursor if writable else Qt.CursorShape.ArrowCursor)

    def _base(self) -> str:
        return self._parts.get("base") or ""

    def _refresh_label(self) -> None:
        text = self.value()
        self.button.setText(text or "—")
        self.button.setToolTip(
            "Сначала основа ВД/СД/НД, затем префикс Ч/Ц; номер цилиндра 1 или 2 только для СД/НД с «Ц»"
            if self._writable
            else text
        )

    def _assemble(self) -> None:
        if not self._writable or self._updating:
            return
        origin = self.mapToGlobal(QPoint(0, self.height()))
        base = self._choose(
            origin,
            [("ВД", "ВД"), ("СД", "СД"), ("НД", "НД"), ("", "Очистить")],
            "Основа",
        )
        if base is None:
            return
        if not base:
            self._apply_parts("", "", "", "")
            return
        prefix = self._choose(
            origin,
            [("", "без префикса"), ("Ч", "Ч"), ("Ц", "Ц")],
            "Префикс слева от основы",
        )
        if prefix is None:
            prefix = ""
        digit = ""
        if digits_allowed(prefix, base):
            chosen = self._choose(origin, self._digit_choices(), "Номер цилиндра")
            if chosen is not None:
                digit = chosen
        side = self._choose(
            origin,
            [("", "без стороны"), (" (лев.)", "(лев.)"), (" (прав.)", "(прав.)")],
            "Сторона",
        )
        if side is None:
            side = ""
        self._apply_parts(prefix, base, digit, side)

    def _apply_parts(self, prefix: str, base: str, digit: str, side: str) -> None:
        self._parts = {"prefix": prefix, "base": base, "digit": digit, "side": side}
        self._refresh_label()
        self.value_changed.emit(self.value())

    def _digit_choices(self) -> list[tuple[str, str]]:
        options = [("", "без номера")]
        for item in ("1", "2"):
            if item in self._taken:
                continue
            options.append((item, item))
        return options

    def _choose(self, origin, options: list[tuple[str, str]], title: str) -> str | None:
        menu = QMenu(self)
        heading = menu.addAction(title)
        heading.setEnabled(False)
        menu.addSeparator()
        for value, label in options:
            action = menu.addAction(label)
            action.setData(value)
        picked = menu.exec(origin)
        if picked is None or not picked.isEnabled():
            return None
        return str(picked.data() or "")
