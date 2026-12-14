from PyQt6.QtCore import Qt
from PyQt6.QtWidgets import QGroupBox, QHBoxLayout, QLabel, QPushButton, QVBoxLayout
from qasync import asyncSlot

from openfreebuds_qt.app.module.common import OfbQtCommonModule
from openfreebuds_qt.qt_i18n import get_anc_level_names


class OfbQtNoiseControlModule(OfbQtCommonModule):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(26, 24, 26, 24)
        layout.setSpacing(14)
        heading = QLabel(self.tr("Noise control"), self)
        heading.setProperty("role", "heading")
        layout.addWidget(heading)
        subtitle = QLabel(self.tr("Choose how much of the world you want to hear."), self)
        subtitle.setWordWrap(True)
        subtitle.setProperty("role", "subtitle")
        layout.addWidget(subtitle)
        self.mode_group = QGroupBox(self.tr("Listening mode"), self)
        modes = QHBoxLayout(self.mode_group)
        self.mode_buttons = {}
        self._busy = False
        self._mode = None
        self._level_options = []
        for code, title, description in (
            ("cancellation", self.tr("Noise cancelling"), self.tr("Reduce background noise")),
            ("awareness", self.tr("Awareness"), self.tr("Hear your surroundings")),
            ("normal", self.tr("Off"), self.tr("Listen without noise control")),
        ):
            button = QPushButton(f"{title}\n\n{description}", self.mode_group)
            button.setCheckable(True)
            button.setMinimumHeight(110)
            button.setAccessibleName(title)
            button.clicked.connect(lambda checked=False, value=code: self.set_mode(value))
            modes.addWidget(button, 1)
            self.mode_buttons[code] = button
        layout.addWidget(self.mode_group)
        self.level_group = QGroupBox(self.tr("Intensity"), self)
        self.level_layout = QHBoxLayout(self.level_group)
        self.level_buttons = {}
        layout.addWidget(self.level_group)
        self.description = QLabel(self)
        self.description.setWordWrap(True)
        self.description.setProperty("role", "status")
        self.description.setTextFormat(Qt.TextFormat.PlainText)
        layout.addWidget(self.description)
        self.error = QLabel(self)
        self.error.setWordWrap(True)
        self.error.setTextFormat(Qt.TextFormat.PlainText)
        layout.addWidget(self.error)
        layout.addStretch()

    async def update_ui(self, event):
        anc = await self.ofb.get_property("anc")
        self.mode_group.setEnabled(anc is not None and not self._busy)
        self.level_group.setVisible(False)
        if anc is None:
            for button in self.mode_buttons.values():
                button.setChecked(False)
            self.description.setText(self.tr("Connect your headphones to use noise control."))
            return
        self._mode = anc.get("mode")
        options = anc.get("mode_options", "normal,cancellation,awareness").split(",")
        for code, button in self.mode_buttons.items():
            button.setVisible(code in options)
            button.setChecked(code == self._mode)
        descriptions = {
            "cancellation": self.tr("Noise cancelling is active."),
            "awareness": self.tr("Awareness is active."),
            "normal": self.tr("Noise control is off. Choose a listening mode above to enable it."),
        }
        self.description.setText(descriptions.get(self._mode, self.tr("Waiting for device status…")))
        options = [x for x in anc.get("level_options", "").split(",") if x]
        if self._mode not in ("cancellation", "awareness") or not options or anc.get("level") is None:
            return
        if options != self._level_options:
            for button in self.level_buttons.values():
                self.level_layout.removeWidget(button)
                button.deleteLater()
            self.level_buttons = {}
            names = get_anc_level_names()
            for code in options:
                button = QPushButton(names.get(code, code), self.level_group)
                button.setCheckable(True)
                button.setMinimumHeight(42)
                button.clicked.connect(lambda checked=False, value=code: self.set_level(value))
                self.level_layout.addWidget(button, 1)
                self.level_buttons[code] = button
            self._level_options = options
        for code, button in self.level_buttons.items():
            button.setChecked(code == anc.get("level"))
        self.level_group.setTitle(self.tr("Awareness options") if self._mode == "awareness" else self.tr("Intensity"))
        self.level_group.setVisible(True)
        self.level_group.setEnabled(not self._busy)

    async def _set(self, prop, value):
        if self._busy:
            return
        self._busy = True
        # Keep the device-confirmed selection visible until the write succeeds.
        for code, button in self.mode_buttons.items():
            button.setChecked(code == self._mode)
        self.mode_group.setEnabled(False)
        self.level_group.setEnabled(False)
        self.error.clear()
        try:
            await self.ofb.set_property("anc", prop, value)
        except Exception:
            self.error.setText(self.tr("Could not change noise control. Check the connection and try again."))
        finally:
            self._busy = False
            await self.update_ui(None)

    @asyncSlot(str)
    async def set_mode(self, mode):
        await self._set("mode", mode)

    @asyncSlot(str)
    async def set_level(self, level):
        if level in self._level_options:
            await self._set("level", level)
