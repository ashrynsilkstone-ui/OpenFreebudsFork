import asyncio
import json

from PyQt6.QtCore import Qt
from PyQt6.QtGui import QIcon
from PyQt6.QtWidgets import (QSlider, QMenu, QInputDialog, QMessageBox, QFileDialog,
                            QWidget, QVBoxLayout, QHBoxLayout, QLabel, QPushButton, QDoubleSpinBox)
from qasync import asyncSlot

from openfreebuds.exceptions import OfbTooManyItemsError
from openfreebuds.utils.logger import create_logger
from openfreebuds_qt.app.module.common import OfbQtCommonModule
from openfreebuds_qt.designer.sound_quality import Ui_OfbQtSoundQualityModule
from openfreebuds_qt.qt_i18n import get_eq_preset_names
from openfreebuds_qt.utils import get_img_colored
from openfreebuds_qt.utils.async_dialog import run_dialog_async
from openfreebuds_qt.utils.core_event import OfbCoreEvent
from openfreebuds_qt.utils.qt_utils import fill_combo_box, blocked_signals, qt_error_handler
from openfreebuds_qt.app.widget.equalizer_curve import EqualizerCurve, EQ_FREQUENCIES, PRO4_EQ_FREQUENCIES

log = create_logger("OfbQtSoundQualityModule")


class OfbQtSoundQualityModule(Ui_OfbQtSoundQualityModule, OfbQtCommonModule):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)

        self.eq_preset_option_names = get_eq_preset_names()

        self.menu_actions = [
            (self.tr("New preset…"), self.new_preset),
            (self.tr("Delete…"), self.delete_preset),
            (None, None),
            (self.tr("Export to file…"), self.export_file),
            (self.tr("Load file…"), self.load_file),
        ]

        self.dialog_preset_copy = QMessageBox(QMessageBox.Icon.Information,
                             self.tr("Notice"),
                             self.tr("This preset isn't available in your device, it will be created as "
                                     "custom preset."),
                             QMessageBox.StandardButton.Ok)
        self.dialog_preset_copy.setWindowModality(Qt.WindowModality.WindowModal)

        self.dialog_too_many_presets = QMessageBox(QMessageBox.Icon.Critical,
                             self.tr("Failed"),
                             self.tr("Can't create: too many custom preset created in device."),
                             QMessageBox.StandardButton.Ok)
        self.dialog_too_many_presets.setWindowModality(Qt.WindowModality.WindowModal)

        self._eq_last_options: list[str] = []
        self._eq_rows: list[QSlider] = []
        self._last_preset_data: list[int] = []
        self._last_copy_options: list[str] = []
        self._eq_values = []
        self._eq_columns = []
        self._pending_rows = None
        self._write_task = None
        self._selected_preset = None
        self._frequencies = EQ_FREQUENCIES
        self._rendered_frequencies = None

        self.setupUi(self)
        self.layout().setContentsMargins(26, 24, 26, 24)
        self.layout().setSpacing(14)
        self.label_4.setText(self.tr("Equalizer & sound"))
        self.label_4.setProperty("role", "heading")
        # Keep the EQ at the top; codec preference is a secondary setting.
        self.layout().removeWidget(self.sq_root)
        self.layout().insertWidget(self.layout().count() - 1, self.sq_root)
        self.custom_edit_button.setMaximumWidth(180)
        self.custom_edit_button.setText(self.tr("Manage presets"))
        self.undo_btn.setText(self.tr("Undo"))
        self.undo_btn.setToolTip(self.tr("Restore the saved preset"))
        self.save_btn.setProperty("primary", "true")
        self.label.setText(self.tr("Prefer higher-quality codecs when supported by your Bluetooth driver."))
        self.label_2.setText(self.tr("Prefer a stable connection and efficient audio codecs."))
        self.custom_eq_rows.setFixedHeight(215)
        self.curve = EqualizerCurve(self.custom_eq)
        self.curve.setFixedHeight(115)
        self.custom_eq.layout().setSpacing(8)
        self.custom_eq.layout().insertWidget(0, self.curve)
        band_hint = QWidget(self.custom_eq)
        band_layout = QHBoxLayout(band_hint)
        band_layout.setContentsMargins(0, 0, 0, 0)
        for title, alignment in ((self.tr("Bass"), Qt.AlignmentFlag.AlignLeft),
                                 (self.tr("Midrange"), Qt.AlignmentFlag.AlignCenter),
                                 (self.tr("Treble"), Qt.AlignmentFlag.AlignRight)):
            label = QLabel(title, band_hint)
            label.setAlignment(alignment)
            band_layout.addWidget(label, 1)
        self.custom_eq.layout().insertWidget(1, band_hint)
        self.flat_button = QPushButton(self.tr("Reset all bands to 0 dB"), self.custom_eq)
        self.flat_button.clicked.connect(self.on_flat)
        self.custom_eq.layout().insertWidget(3, self.flat_button)
        self.eq_hint = QLabel(self.tr("Choose a preset, or create one to adjust individual frequency bands."), self)
        self.eq_hint.setWordWrap(True)
        self.eq_root.layout().addWidget(self.eq_hint, 1, 0, 1, 3)
        self.error = QLabel(self)
        self.error.setWordWrap(True)
        self.error.setTextFormat(Qt.TextFormat.PlainText)
        self.layout().insertWidget(self.layout().count() - 1, self.error)

        self.undo_btn.setIcon(
            QIcon(get_img_colored("undo", self.palette().text().color().getRgb()))
        )

        self.custom_menu = QMenu()
        self.custom_edit_button.setMenu(self.custom_menu)
        for name, action in self.menu_actions:
            if name is None:
                self.custom_menu.addSeparator()
            else:
                # noinspection PyUnresolvedReferences
                menu_action = self.custom_menu.addAction(name)
                menu_action.triggered.connect(action)
                if action == self.delete_preset:
                    self.delete_action = menu_action
                elif action == self.export_file:
                    self.export_action = menu_action

        self.custom_eq.setVisible(False)

    def _add_slider(self, i):
        column = QWidget(self.custom_eq_rows)
        layout = QVBoxLayout(column)
        layout.setContentsMargins(0, 0, 0, 0)
        slider = QSlider(Qt.Orientation.Vertical, column)
        slider.setRange(-60, 60)
        slider.setSingleStep(1)
        slider.setPageStep(10)
        slider.setTracking(False)
        slider.setMinimumHeight(135)
        frequency = self._frequencies[i] if len(self._last_preset_data) == len(self._frequencies) else str(i + 1)
        name = f"{frequency} Hz" if len(self._last_preset_data) == 10 else self.tr("Band %1").replace("%1", str(i + 1))
        slider.setAccessibleName(name)
        label = QLabel(frequency, column)
        label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        label.setToolTip(name)
        value_box = QDoubleSpinBox(column)
        value_box.setRange(-6, 6)
        value_box.setDecimals(1)
        value_box.setSingleStep(0.1)
        value_box.setSuffix(" dB")
        value_box.setButtonSymbols(QDoubleSpinBox.ButtonSymbols.NoButtons)
        value_box.setAlignment(Qt.AlignmentFlag.AlignCenter)
        value_box.setKeyboardTracking(False)
        value_box.setAccessibleName(self.tr("Gain at %1").replace("%1", name))
        layout.addWidget(value_box)
        layout.addWidget(slider, 1, Qt.AlignmentFlag.AlignHCenter)
        layout.addWidget(label)
        self.custom_eq_rows_layout.addWidget(column, 1)
        self._eq_rows.append(slider)
        self._eq_values.append(value_box)
        self._eq_columns.append(column)
        slider.valueChanged.connect(lambda value: self._edit_band(i, value))
        value_box.valueChanged.connect(lambda value: slider.setValue(round(value * 10)))

    def _render_rows(self, rows):
        if len(rows) != len(self._eq_rows) or self._rendered_frequencies != self._frequencies:
            self._rendered_frequencies = self._frequencies
            for column in self._eq_columns:
                self.custom_eq_rows_layout.removeWidget(column)
                column.deleteLater()
            self._eq_rows, self._eq_values, self._eq_columns = [], [], []
            for i in range(len(rows)):
                self._add_slider(i)
        for i, value in enumerate(rows):
            with blocked_signals(self._eq_rows[i]), blocked_signals(self._eq_values[i]):
                self._eq_rows[i].setValue(value)
                self._eq_values[i].setValue(value / 10)
                self._eq_rows[i].setToolTip(f"{value / 10:+.1f} dB")
        self.curve.set_values(rows)

    def _edit_band(self, i, value):
        if i >= len(self._last_preset_data):
            return
        self._last_preset_data[i] = value
        self._render_rows(self._last_preset_data)
        self._queue_rows()

    def _queue_rows(self):
        self._pending_rows = (self._selected_preset, list(self._last_preset_data))
        self.save_panel.setVisible(True)
        self.error.clear()
        if self._write_task is None or self._write_task.done():
            self._write_task = asyncio.create_task(self._flush_rows())

    async def _flush_rows(self):
        try:
            while self._pending_rows is not None:
                preset, rows = self._pending_rows
                self._pending_rows = None
                # Do not apply a queued curve to a preset changed elsewhere.
                if await self.ofb.get_property("sound", "equalizer_preset") != preset:
                    break
                await self.ofb.set_property("sound", "equalizer_rows", json.dumps(rows))
        except Exception:
            log.exception("Equalizer write failed")
            self._pending_rows = None
            self.error.setText(self.tr("Could not apply the equalizer. Check the connection and try again."))

    async def _wait_for_writes(self):
        if self._write_task is not None:
            await self._write_task

    def on_flat(self):
        if self._last_preset_data:
            self._last_preset_data = [0] * len(self._last_preset_data)
            self._render_rows(self._last_preset_data)
            self._queue_rows()

    async def update_ui(self, event: OfbCoreEvent):
        sound = await self.ofb.get_property("sound")
        device_name, _ = await self.ofb.get_device_tags()
        self._frequencies = PRO4_EQ_FREQUENCIES if device_name == "HUAWEI FreeBuds Pro 4" else EQ_FREQUENCIES
        self.eq_root.setVisible(True)
        self.eq_preset_box.setEnabled(sound is not None)
        if sound is None:
            self.custom_eq.setVisible(False)
            self.save_panel.setVisible(False)
            self.sq_root.setVisible(False)
            self.custom_edit_button.setVisible(False)
            self.eq_hint.setText(self.tr("Connect your headphones to load equalizer presets."))
            return

        self.custom_edit_button.setVisible(int(sound.get("equalizer_max_custom_modes", "0")) > 0)
        self.save_panel.setVisible(not json.loads(sound.get("equalizer_saved", "true")))

        if event.is_changed("sound", "quality_preference"):
            value = sound.get("quality_preference")
            self.sq_root.setVisible(value is not None)
            if value == "sqp_connectivity":
                self.sq_radio_connection.setChecked(True)
            elif value == "sqp_quality":
                self.sq_radio_sound.setChecked(True)
            else:
                self.sq_radio_sound.setChecked(False)
                self.sq_radio_connection.setChecked(False)

        self.eq_hint.setText(self.tr("Choose a preset, or create one to adjust individual frequency bands."))
        if event.is_changed("sound"):
            value = sound.get("equalizer_preset")
            self._selected_preset = value
            options = sound.get("equalizer_preset_options")
            copy_options = sound.get("equalizer_preset_create_options")
            self.eq_preset_box.setEnabled(value is not None and options is not None)
            if copy_options is not None:
                self._last_copy_options = [opt for opt in copy_options.split(",") if opt]
            if options is not None:
                self._eq_last_options = list(options.split(","))
                fill_combo_box(self.eq_preset_box, self._eq_last_options, self.eq_preset_option_names, value)

        if event.is_changed("sound"):
            try:
                rows = json.loads(sound.get("equalizer_rows") or "null")
            except (TypeError, ValueError):
                rows = None
                self.error.setText(self.tr("The device returned an unsupported equalizer curve."))
            if rows is not None and (not isinstance(rows, list) or not 1 <= len(rows) <= 32
                                     or any(type(v) is not int or not -60 <= v <= 60 for v in rows)):
                rows = None
                self.error.setText(self.tr("The device returned an unsupported equalizer curve."))
            self.custom_eq.setVisible(rows is not None)
            self.delete_action.setEnabled(rows is not None)
            self.export_action.setEnabled(rows is not None)
            if self._write_task is None or self._write_task.done():
                self._last_preset_data = rows or []
                if rows is not None:
                    self._render_rows(rows)

    @asyncSlot()
    async def on_custom_save(self):
        async with qt_error_handler("OfbQtSoundQualityModule_EqCustomSave", self.ctx):
            await self._wait_for_writes()
            await self.ofb.set_property("sound", "equalizer_saved", "true")

    @asyncSlot()
    async def on_custom_reset(self):
        async with qt_error_handler("OfbQtSoundQualityModule_EqCustomReset", self.ctx):
            await self._wait_for_writes()
            await self.ofb.set_property("sound", "equalizer_saved", "false")

    @asyncSlot()
    async def on_sq_set_connectivity(self):
        async with qt_error_handler("OfbQtSoundQualityModule_SetConnectivity", self.ctx):
            await self.ofb.set_property("sound", "quality_preference", "sqp_connectivity")

    @asyncSlot()
    async def on_sq_set_quality(self):
        async with qt_error_handler("OfbQtSoundQualityModule_SetQuality", self.ctx):
            await self.ofb.set_property("sound", "quality_preference", "sqp_quality")

    @asyncSlot(int)
    async def on_eq_preset_change(self, index: int):
        if not 0 <= index < len(self._eq_last_options):
            return
        async with qt_error_handler("OfbQtSoundQualityModule_ChangePreset", self.ctx):
            await self._wait_for_writes()
            value = self._eq_last_options[index]

            if value in self._last_copy_options:
                self.dialog_preset_copy.show()

            try:
                await self.ofb.set_property("sound", "equalizer_preset", value)
            except OfbTooManyItemsError:
                self.dialog_too_many_presets.show()

    @asyncSlot()
    async def new_preset(self):
        async with qt_error_handler("OfbQtSoundQualityModule_NewPreset", self.ctx):
            try:
                dialog = QInputDialog(self)
                dialog.setWindowModality(Qt.WindowModality.WindowModal)
                dialog.setInputMode(QInputDialog.InputMode.TextInput)
                dialog.setWindowTitle(self.tr("Create new equalizer preset"))
                dialog.setLabelText(self.tr("Enter new preset name:"))
                if not await run_dialog_async(dialog):
                    return False

                log.info(f"Create new mode with name {dialog.textValue()}")
                await self.ofb.set_property("sound", "equalizer_preset", dialog.textValue())
                return True
            except OfbTooManyItemsError:
                self.dialog_too_many_presets.show()
                return False

    @asyncSlot()
    async def delete_preset(self):
        if await self.ofb.get_property("sound", "equalizer_rows") is None:
            return

        async with qt_error_handler("OfbQtSoundQualityModule_DeletePreset", self.ctx):
            dialog = QMessageBox(QMessageBox.Icon.Question,
                                 self.tr("Delete equalizer mode?"),
                                 self.tr("Will delete following mode:") + "\n" + self.eq_preset_box.currentText(),
                                 QMessageBox.StandardButton.Ok | QMessageBox.StandardButton.Cancel,
                                 self)
            dialog.setWindowModality(Qt.WindowModality.WindowModal)
            if not await run_dialog_async(dialog):
                return

            log.info(f"Delete mode with name {self.eq_preset_box.currentText()}")
            await self.ofb.set_property("sound", "equalizer_rows", "null")

    @asyncSlot()
    async def export_file(self):
        if await self.ofb.get_property("sound", "equalizer_rows") is None:
            return

        async with qt_error_handler("OfbQtSoundQualityModule_ExportFile", self.ctx):
            dialog = QFileDialog(self, self.tr("Save equalizer preset to file…"))
            dialog.setWindowModality(Qt.WindowModality.WindowModal)
            dialog.setAcceptMode(QFileDialog.AcceptMode.AcceptSave)
            if not await run_dialog_async(dialog):
                return
            paths = dialog.selectedFiles()
            if len(paths) < 1:
                return

            with open(paths[0], "w") as f:
                f.write(await self.ofb.get_property("sound", "equalizer_rows"))

    @asyncSlot()
    async def load_file(self):
        async with qt_error_handler("OfbQtSoundQualityModule_LoadFile", self.ctx):
            dialog = QFileDialog(self, self.tr("Load equalizer preset from file…"))
            dialog.setWindowModality(Qt.WindowModality.WindowModal)
            dialog.setAcceptMode(QFileDialog.AcceptMode.AcceptOpen)
            if not await run_dialog_async(dialog):
                return
            paths = dialog.selectedFiles()
            if len(paths) < 1:
                return

            with open(paths[0], "r") as f:
                data = f.read()

            try:
                rows = json.loads(data)
                if (not isinstance(rows, list) or len(rows) != len(self._last_preset_data or EQ_FREQUENCIES)
                        or any(type(v) is not int or not -60 <= v <= 60 for v in rows)):
                    raise ValueError("Invalid equalizer curve")
            except (ValueError, TypeError):
                self.error.setText(self.tr("Invalid preset file. Use an exported EQ curve with gains from -6 to +6 dB."))
                return

            if not await self.new_preset():
                return
            await asyncio.sleep(0.5)
            await self.ofb.set_property("sound", "equalizer_rows", data)
            await asyncio.sleep(0.25)
            await self.ofb.set_property("sound", "equalizer_saved", "true")
