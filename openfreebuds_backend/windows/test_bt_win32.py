from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest

pytest.importorskip("winsdk")
import openfreebuds  # Load the platform backend in the application's import order.
from openfreebuds_backend.windows import bt_win32 as backend


def endpoint(name, address=None, connected=None):
    props = {}
    if address is not None:
        props["System.Devices.Aep.DeviceAddress"] = SimpleNamespace(get_string=lambda: address)
    if connected is not None:
        props["System.Devices.Aep.IsConnected"] = SimpleNamespace(get_boolean=lambda: connected)
    return SimpleNamespace(name=name, properties=props)


@pytest.mark.asyncio
async def test_discovery_uses_endpoint_properties_and_skips_stale_entries(monkeypatch):
    find = AsyncMock(return_value=[endpoint("Stale"),
        endpoint("HUAWEI FreeBuds Pro 4", "AA:BB:CC:DD:EE:FF", True), endpoint("Other", "11:22", False)])
    monkeypatch.setattr(backend, "DeviceInformation", SimpleNamespace(find_all_async=find))
    monkeypatch.setattr(backend, "IPropertyValue", SimpleNamespace(_from=lambda value: value))
    monkeypatch.setattr(backend, "BluetoothDevice", SimpleNamespace(
        get_device_selector_from_pairing_state=lambda paired: "paired"))
    assert await backend.bt_list_devices() == [
        {"name": "HUAWEI FreeBuds Pro 4", "address": "AA:BB:CC:DD:EE:FF", "connected": True},
        {"name": "Other", "address": "11:22", "connected": False}]
    assert find.call_args.args[2] == backend.DeviceInformationKind.ASSOCIATION_ENDPOINT


@pytest.mark.asyncio
async def test_connection_status_when_windows_cannot_open_device(monkeypatch):
    monkeypatch.setattr(backend, "BluetoothDevice", SimpleNamespace(from_host_name_async=AsyncMock(return_value=None)))
    monkeypatch.setattr(backend, "bt_list_devices", AsyncMock(return_value=[
        {"address": "AA:BB:CC:DD:EE:FF", "connected": True}]))
    assert await backend.bt_is_connected("aa:bb:cc:dd:ee:ff")
    assert not await backend.bt_is_connected("00:00:00:00:00:00")


@pytest.mark.asyncio
async def test_unavailable_bluetooth_returns_empty_list(monkeypatch):
    monkeypatch.setattr(backend, "DeviceInformation", SimpleNamespace(find_all_async=AsyncMock(side_effect=OSError())))
    assert await backend.bt_list_devices() == []
