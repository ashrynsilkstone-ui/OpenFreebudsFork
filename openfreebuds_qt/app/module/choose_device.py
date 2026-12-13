import asyncio

from PyQt6.QtCore import Qt
from PyQt6.QtWidgets import QListWidgetItem, QLabel, QPushButton
from qasync import asyncSlot

from openfreebuds import is_device_supported, OfbEventKind
from openfreebuds_backend import bt_list_devices
from openfreebuds_qt.utils.device_auto_select import OfbQtDeviceAutoSelect
from openfreebuds_qt.app.dialog.manual_connect import OfbQtManualConnectDialog
from openfreebuds_qt.app.dialog.porifle_picker import OfbQtProfilePickerDialog
from openfreebuds_qt.utils.core_event import OfbCoreEvent
from openfreebuds_qt.app.module.common import OfbQtCommonModule
from openfreebuds_qt.utils.qt_utils import qt_error_handler, blocked_signals
from openfreebuds_qt.config.main import OfbQtConfigParser
from openfreebuds_qt.designer.module_device_select import Ui_OfbQtDeviceSelectModule


class OfbQtChooseDeviceModule(Ui_OfbQtDeviceSelectModule, OfbQtCommonModule):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.config = OfbQtConfigParser.get_instance()
        self.setupUi(self)
        self.layout().setContentsMargins(26, 24, 26, 24)
        heading = QLabel(self.tr("Your headphones"), self)
        heading.setProperty("role", "heading")
        self.layout().insertWidget(0, heading)
        self.status = QLabel(self)
        self.status.setWordWrap(True)
        self.status.setTextFormat(Qt.TextFormat.PlainText)
        self.status.setProperty("role", "status")
        self.layout().insertWidget(1, self.status)
        self.connect_button = QPushButton(self.tr("Use selected device"), self)
        self.connect_button.setProperty("primary", "true")
        self.connect_button.setEnabled(False)
        self.manual_setup_root.layout().addWidget(self.connect_button)
        self.connect_button.clicked.connect(self.on_use_selected)
        self.paired_list.currentItemChanged.connect(
            lambda current, previous: self.connect_button.setEnabled(current is not None))

    async def update_ui(self, event: OfbCoreEvent):
        async with qt_error_handler("OfbQtChooseDeviceModule_UpdateUi", self.ctx):
            if event.kind_in([OfbEventKind.DEVICE_CHANGED, OfbEventKind.STATE_CHANGED]):
                is_auto_config = self.config.get("device", "auto_setup", True)
                self.manual_setup_root.setVisible(True)
                self.auto_setup_root.setVisible(is_auto_config)
                with blocked_signals(self.auto_config_checkbox):
                    self.auto_config_checkbox.setChecked(is_auto_config)
                await self._update_list()

    @asyncSlot()
    async def on_refresh_list(self):
        async with qt_error_handler("OfbQtChooseDeviceModule_ManualRefresh", self.ctx):
            await self._update_list()

    async def _update_list(self):
        device_name, device_addr = await self.ofb.get_device_tags()
        state = await self.ofb.get_state()
        self.status.setText(
            self.tr("Connected: %1").replace("%1", device_name)
            if state == self.ofb.STATE_CONNECTED else
            self.tr("Connecting to %1… You can select another device below.").replace("%1", device_name)
            if state == self.ofb.STATE_WAIT else
            self.tr("The Bluetooth control channel could not be opened. Select your headphones below "
                    "to retry. Close other headset control apps if they are using the connection.")
            if state == self.ofb.STATE_FAILED else
            self.tr("Connect your headphones in your system Bluetooth settings, then select them below. "
                    "For a renamed device, choose the matching FreeBuds profile."))
        if state == self.ofb.STATE_FAILED:
            code = await self.ofb.get_property("connection", "error_code", "")
            if code == "10013":
                self.status.setText(self.tr(
                    "Windows rejected Bluetooth authentication (error 10013). Remove your headphones "
                    "from Windows Bluetooth settings and pair them again, then retry here."))
            elif code:
                self.status.setText(self.tr("Could not open the Bluetooth control channel (error %1). "
                                           "Select your headphones below to retry.").replace("%1", code))
        self.refresh_list_button.setEnabled(False)
        try:
            results = await bt_list_devices()
        except Exception:
            self.status.setText(self.tr("Bluetooth discovery failed. Check Bluetooth and refresh the list."))
            return
        finally:
            self.refresh_list_button.setEnabled(True)
        self.paired_list.clear()
        for row in results:
            status = self.tr("Connected") if row["connected"] else self.tr("Paired")
            entry = QListWidgetItem(f'{row["name"]}  ·  {status}', self.paired_list)
            checked = row["address"].casefold() == device_addr.casefold()
            entry.setCheckState(Qt.CheckState.Checked if checked else Qt.CheckState.Unchecked)
            entry.setData(Qt.ItemDataRole.UserRole, row["address"])
            entry.setData(Qt.ItemDataRole.UserRole + 1, row["name"])
            if checked:
                self.paired_list.setCurrentItem(entry)
        if not results:
            self.status.setText(self.tr("No paired Bluetooth devices found. Pair your headphones in "
                                       "your system Bluetooth settings, then refresh; or enter a device manually."))

    @asyncSlot()
    async def on_use_selected(self):
        item = self.paired_list.currentItem()
        if item is not None:
            await self.on_device_select(item)

    @asyncSlot(QListWidgetItem)
    async def on_device_select(self, item: QListWidgetItem):
        async with qt_error_handler("OfbQtChooseDeviceModule_SelectDevice", self.ctx):
            address = item.data(Qt.ItemDataRole.UserRole)
            name = item.data(Qt.ItemDataRole.UserRole + 1)

            if not is_device_supported(name):
                result, name = await OfbQtProfilePickerDialog(self).get_user_response()
                if not result:
                    return

            await self.ofb.start(name, address)
            self.config.set_device_data(name, address)
            self.config.save()
            await asyncio.sleep(0.5)
            await self._update_list()

    @asyncSlot()
    async def on_manual_config(self):
        async with qt_error_handler("OfbQtChooseDeviceModule_ManualSetup", self.ctx):
            result, name, address = await OfbQtManualConnectDialog(self).get_user_response()
            if not result:
                return

            await self.ofb.start(name, address)
            self.config.set_device_data(name, address)
            self.config.save()

    @asyncSlot(bool)
    async def on_auto_config_toggle(self, value):
        async with qt_error_handler("OfbQtChooseDeviceModule_AutoConfigToggle", self.ctx):
            self.config.set("device", "auto_setup", value)
            self.config.save()
            await self.update_ui(OfbCoreEvent(None, []))

            if value is True:
                await OfbQtDeviceAutoSelect.trigger(self.ofb)
