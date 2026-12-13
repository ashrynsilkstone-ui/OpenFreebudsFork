import asyncio
import logging
import os
import subprocess

# noinspection PyUnresolvedReferences,PyPackageRequirements
from winsdk.windows.devices.bluetooth import BluetoothDevice
# noinspection PyUnresolvedReferences,PyPackageRequirements
from winsdk.windows.devices.enumeration import DeviceInformation, DeviceInformationKind
# noinspection PyUnresolvedReferences,PyPackageRequirements
from winsdk.windows.networking import HostName
from winsdk.windows.foundation import IPropertyValue

from openfreebuds_backend.exception import OfbBackendDependencyMissingError

extra_tools_dir = 'C:\\Program Files (x86)\\Bluetooth Command Line Tools\\bin'
extra_tools_url = "https://bluetoothinstaller.com/bluetooth-command-line-tools/BluetoothCLTools-1.2.0.56.exe"
log = logging.getLogger("OfbWindowsBackend")

no_console = subprocess.STARTUPINFO()
no_console.dwFlags |= subprocess.STARTF_USESHOWWINDOW


async def bt_is_connected(address):
    try:
        host_name = HostName(address)
        bt_device = await BluetoothDevice.from_host_name_async(host_name)
        if bt_device is not None:
            return bool(bt_device.connection_status)
    except OSError:
        log.info("Cannot open BluetoothDevice; checking association endpoint status")
    # Some Windows installations enumerate endpoints but return None from both
    # BluetoothDevice factories. The AEP property bag still reports their status.
    return any(device["address"].casefold() == address.casefold() and device["connected"]
               for device in await bt_list_devices())


async def bt_connect(address):
    if not os.path.isdir(extra_tools_dir):
        raise OfbBackendDependencyMissingError("Bluetooth Command Line Tools required", extra_tools_url)

    base_args = [extra_tools_dir + "\\btcom.exe", "-b\"{}\"".format(address)]

    try:
        await _run_commands([
            base_args + ["-r", "-s111e"],
            base_args + ["-r", "-s110b"]
        ])
        await _run_commands([
            base_args + ["-c", "-s111e"],
            base_args + ["-c", "-s110b"]
        ])
        return True
    except subprocess.CalledProcessError:
        log.exception("Can't connect device")
        return False


async def bt_disconnect(address):
    if not os.path.isdir(extra_tools_dir):
        raise OfbBackendDependencyMissingError("Bluetooth Command Line Tools required", extra_tools_url)

    base_args = [extra_tools_dir + "\\btcom.exe", "-b\"{}\"".format(address)]

    try:
        await _run_commands([
            base_args + ["-r", "-s111e"],
            base_args + ["-r", "-s110b"]
        ])
        await asyncio.sleep(1)
        return True
    except subprocess.CalledProcessError:
        log.exception("Can't disconnect device")
        return False


async def bt_list_devices():
    out = []
    address_key = "System.Devices.Aep.DeviceAddress"
    connected_key = "System.Devices.Aep.IsConnected"
    try:
        selector = BluetoothDevice.get_device_selector_from_pairing_state(True)
        devices = await DeviceInformation.find_all_async(
            selector, [address_key, connected_key], DeviceInformationKind.ASSOCIATION_ENDPOINT)
    except OSError:
        return []

    for a in devices:
        try:
            # Opening each BluetoothDevice can return None even for a connected
            # headset. Read the documented AEP properties instead.
            raw_address = a.properties.get(address_key)
            if raw_address is None:
                continue
            address = IPropertyValue._from(raw_address).get_string()
            if not address:
                continue
            raw_connected = a.properties.get(connected_key)
            connected = (IPropertyValue._from(raw_connected).get_boolean()
                         if raw_connected is not None else False)
            out.append({
                "name": a.name,
                "address": address,
                "connected": connected,
            })
        except (OSError, TypeError, ValueError):
            log.debug("Skipping unavailable Bluetooth association endpoint", exc_info=True)

    return out


async def _run_commands(commands):
    await asyncio.gather(
        *[asyncio.create_subprocess_exec(*cmd, startupinfo=no_console) for cmd in commands]
    )
