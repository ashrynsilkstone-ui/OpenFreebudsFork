import asyncio
import json
from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest

pytest.importorskip("PyQt6")
from PyQt6.QtWidgets import QApplication, QWidget

from openfreebuds_qt.app.module.sound_quality import OfbQtSoundQualityModule
from openfreebuds_qt.app.module.noise_control import OfbQtNoiseControlModule
from openfreebuds_qt.generic import IOfbMainWindow
from openfreebuds_qt.utils.core_event import OfbCoreEvent


@pytest.fixture
def app(monkeypatch):
    monkeypatch.setenv("QT_QPA_PLATFORM", "offscreen")
    return QApplication.instance() or QApplication([])


def sound_device(rows):
    sound = {"equalizer_rows": json.dumps(rows), "equalizer_preset": "Custom",
             "equalizer_preset_options": "equalizer_preset_default,Custom",
             "equalizer_max_custom_modes": "3", "equalizer_saved": "true"}
    async def get(group, prop=None, fallback=None):
        return sound if prop is None else sound.get(prop, fallback)
    return SimpleNamespace(get_property=get, set_property=AsyncMock(),
                           get_device_tags=AsyncMock(return_value=("HUAWEI FreeBuds Pro 4", "test"))), sound


@pytest.mark.asyncio
async def test_equalizer_variable_bands_and_no_writes_during_refresh(app):
    ofb, sound = sound_device([0] * 10)
    page = OfbQtSoundQualityModule(None, SimpleNamespace(ofb=ofb))
    page.list_item = QWidget()
    await page.update_ui(OfbCoreEvent(None))
    assert len(page._eq_rows) == 10
    assert [slider.accessibleName() for slider in page._eq_rows] == [
        "60 Hz", "125 Hz", "250 Hz", "500 Hz", "1k Hz", "2k Hz",
        "4k Hz", "8k Hz", "12k Hz", "16k Hz"]
    assert page._eq_values[0].value() == 0
    sound["equalizer_rows"] = json.dumps([10, -20, 0, 30, 0, 0])
    await page.update_ui(OfbCoreEvent(None))
    assert len(page._eq_rows) == 6
    assert page._eq_values[1].value() == -2
    ofb.set_property.assert_not_awaited()
    page.deleteLater()


@pytest.mark.asyncio
async def test_rapid_equalizer_changes_preserve_last_curve(app):
    ofb, sound = sound_device([0] * 10)
    page = OfbQtSoundQualityModule(None, SimpleNamespace(ofb=ofb))
    page.list_item = QWidget()
    await page.update_ui(OfbCoreEvent(None))
    started, release = asyncio.Event(), asyncio.Event()
    async def write(*args):
        started.set()
        await release.wait()
    ofb.set_property.side_effect = write
    page._eq_rows[0].setValue(10)
    await started.wait()
    page._eq_rows[0].setValue(35)
    page._eq_rows[1].setValue(-20)
    release.set()
    await page._wait_for_writes()
    assert json.loads(ofb.set_property.call_args.args[2])[:2] == [35, -20]
    assert page.curve.values[:2] == [35, -20]
    page.deleteLater()


@pytest.mark.asyncio
async def test_noise_control_rebuilds_level_options_and_keeps_unknown_codes(app):
    anc = {"mode": "cancellation", "mode_options": "cancellation,normal",
           "level": "future", "level_options": "comfort,ultra,future"}
    ofb = SimpleNamespace(get_property=AsyncMock(side_effect=lambda *args: anc), set_property=AsyncMock())
    page = OfbQtNoiseControlModule(None, SimpleNamespace(ofb=ofb))
    await page.update_ui(None)
    assert page.mode_buttons["awareness"].isHidden()
    assert page.level_buttons["future"].isChecked()
    await page.set_level("future")
    ofb.set_property.assert_awaited_with("anc", "level", "future")
    anc.update(mode="awareness", level="voice_boost", level_options="normal,voice_boost")
    await page.update_ui(None)
    assert set(page.level_buttons) == {"normal", "voice_boost"}
    anc.update(mode="normal")
    await page.update_ui(None)
    assert page.level_group.isHidden()
    page.deleteLater()


def test_window_can_be_restored_from_minimized_state(app):
    window = IOfbMainWindow()
    window.showMinimized()
    app.processEvents()
    window.bring_to_front()
    app.processEvents()
    assert window.isVisible()
    assert not window.isMinimized()
    window.hide()
    window.deleteLater()


@pytest.mark.asyncio
async def test_window_navigation_and_subscriptions_survive_disconnect_and_reopen(app, monkeypatch, tmp_path):
    from openfreebuds import IOpenFreebuds, OfbEventKind
    from openfreebuds_qt.app.main import OfbQtMainWindow
    from openfreebuds_qt.config import OfbQtConfigParser, ConfigLock
    import openfreebuds_qt.config.main as config_module
    import openfreebuds_qt.app.module.choose_device as choose_module
    import openfreebuds_qt.app.module.ui_settings as ui_module

    monkeypatch.setattr(config_module, "CONFIG_PATH", tmp_path / "settings.json")
    monkeypatch.setattr(OfbQtConfigParser, "instance", None)
    monkeypatch.setattr(ConfigLock, "owned", True)
    monkeypatch.setattr(choose_module, "bt_list_devices", AsyncMock(return_value=[
        {"name": "HUAWEI FreeBuds Pro 4", "address": "test-address", "connected": True}]))
    monkeypatch.setattr(ui_module, "is_run_at_boot", lambda: False)
    ofb = IOpenFreebuds()
    ofb.get_state = AsyncMock(return_value=ofb.STATE_DISCONNECTED)
    ofb.get_device_tags = AsyncMock(return_value=("HUAWEI FreeBuds Pro 4", "test-address"))
    ofb.get_property = AsyncMock(return_value=None)
    ctx = SimpleNamespace(ofb=ofb, palette=app.palette, exit=AsyncMock(),
                          updater_service=SimpleNamespace(updater=None), args=SimpleNamespace(virtual_device=None))
    window = OfbQtMainWindow(ctx)
    ctx.main_window = window
    window.show()
    await asyncio.sleep(.05)
    assert window.tabs.active_tab is window.device_picker_entry
    ofb.get_state.return_value = ofb.STATE_FAILED
    ofb.get_property.side_effect = lambda group, prop=None, fallback=None: "10013" if group == "connection" else fallback
    await window.device_picker_entry.content._update_list()
    assert "10013" in window.device_picker_entry.content.status.text()
    ofb.get_state.return_value = ofb.STATE_DISCONNECTED
    ofb.get_property.side_effect = None
    assert not window.noise_entry.list_item.isHidden()
    assert len(ofb._callbacks) == 1
    window.hide()
    await asyncio.sleep(.01)
    assert not ofb._callbacks
    window.bring_to_front()
    await asyncio.sleep(.05)
    assert len(ofb._callbacks) == 1
    ofb.get_state.return_value = ofb.STATE_CONNECTED
    await window._update_ui(OfbCoreEvent(OfbEventKind.STATE_CHANGED))
    assert window.tabs.active_tab is window.noise_entry
    ofb.get_state.return_value = ofb.STATE_DISCONNECTED
    await window._update_ui(OfbCoreEvent(OfbEventKind.STATE_CHANGED))
    assert window.tabs.active_tab is window.device_picker_entry
    window.hide()
    await asyncio.sleep(.01)
    assert not ofb._callbacks
    window.deleteLater()
