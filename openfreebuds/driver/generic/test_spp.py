from types import SimpleNamespace
from unittest.mock import AsyncMock, Mock
from importlib import import_module

import pytest

from openfreebuds.driver.generic.spp import OfbDriverSppGeneric
from openfreebuds.driver.generic.spp_transport import _BluetoothSocketTransport
from openfreebuds.exceptions import FbStartupError


@pytest.mark.asyncio
async def test_failed_connection_preserves_windows_authentication_error(monkeypatch):
    module = import_module("openfreebuds.driver.generic.spp")
    error = PermissionError("Authentication failed")
    error.winerror = 10013
    monkeypatch.setattr(module, "get_default_transport", lambda: SimpleNamespace(open=AsyncMock(side_effect=error)))
    driver = OfbDriverSppGeneric("test-device")
    with pytest.raises(FbStartupError, match="10013") as caught:
        await driver.start()
    assert caught.value.__cause__ is error
    assert await driver.get_property("connection", "error_code") == "10013"
    assert not driver.started
    assert (await driver.get_health_report())["recv_task_alive"] is False


@pytest.mark.asyncio
async def test_failed_connect_closes_socket(monkeypatch):
    module = import_module("openfreebuds.driver.generic.spp_transport")
    sock = Mock()
    sock.connect.side_effect = PermissionError("Authentication failed")
    monkeypatch.setattr(module.socket, "socket", Mock(return_value=sock))
    with pytest.raises(PermissionError):
        await _BluetoothSocketTransport().open("test-device", 1)
    sock.close.assert_called_once()


@pytest.mark.asyncio
async def test_transport_creation_failure_closes_socket(monkeypatch):
    module = import_module("openfreebuds.driver.generic.spp_transport")
    sock = Mock()
    monkeypatch.setattr(module.socket, "socket", Mock(return_value=sock))
    monkeypatch.setattr(module.asyncio, "open_connection", AsyncMock(side_effect=ValueError("Invalid transport")))
    with pytest.raises(ValueError):
        await _BluetoothSocketTransport().open("test-device", 1)
    sock.close.assert_called_once()
