# Listening controls and Windows device discovery

This fork adds dedicated noise-control and equalizer pages, and fixes a Windows discovery failure that can leave FreeBuds Pro 4 users with application settings but no working device controls.

## Interface

- Noise control: large Off, Noise cancelling and Awareness choices; intensity and voice-boost options come from the connected device. The device's reported state determines the selected option.
- Equalizer: band-gain preview, frequency labels for the standard 10-band layout, editable dB values, keyboard-accessible sliders, reset-to-flat, save and undo. Other supported band counts use numbered bands.
- EQ writes are serialized and coalesced so quick changes across several bands retain the last complete curve. Preset changes and Save/Undo wait for outstanding writes. Import validates the curve before creating a device preset.
- The device picker remains available when automatic selection is enabled. It shows paired/connected status, offers an explicit connect button, and explains discovery and control-channel failures.
- The listening pages remain in the navigation while disconnected. A double-click on the tray icon opens the window; the existing single-click shortcut remains available. Tray settings and battery icons restore minimized windows, including windows left off-screen after a monitor change.
- New controls have German translations and use Qt palette colors for light/dark system themes.

The following screenshots show the real Qt window with a simulated FreeBuds Pro 4 device. Battery values and EQ settings are illustrative.

![Equalizer](img/listening-equalizer.png)

![Noise control](img/listening-anc.png)

## Windows fix

`BluetoothDevice.from_id_async()` and `from_host_name_async()` can return `None` even when Windows enumerates a paired, connected headset. The previous discovery code dereferenced this result and aborted the scan. The connection check had the same assumption.

Discovery now requests `System.Devices.Aep.DeviceAddress` and `System.Devices.Aep.IsConnected` from association endpoints and unboxes them through `IPropertyValue`. Entries without addresses are skipped. The connection check falls back to these endpoint properties when a `BluetoothDevice` cannot be opened. Discovery failures are retried instead of terminating automatic selection.

References: [Microsoft device-information properties](https://learn.microsoft.com/en-us/windows/apps/develop/devices-sensors/device-information-properties), [IPropertyValue](https://learn.microsoft.com/en-us/uwp/api/windows.foundation.ipropertyvalue).

## Validation

Local validation on Windows 11, Python 3.14.7 and PyQt 6.12.1:

- `python -m pytest -q`: 40 passed, 1 skipped (macOS-only tests).
- Real Windows discovery: FreeBuds Pro 4 enumerated successfully and the saved device reported connected, after reproducing the previous `NoneType` failure.
- Full Qt window smoke test: connected and disconnected navigation, hide/reopen, subscriber cleanup and rendered German listening pages.
- PyInstaller portable Windows build and packaged `--help` import/start smoke test.

End-to-end writes to physical headphones were not verified: opening the Bluetooth RFCOMM connection failed with WinError 10013. Microsoft's Bluetooth-specific documentation identifies this error as authentication failure. Detection success does not establish that ANC/EQ commands have reached the headphones. Re-pair the headphones with Windows and test those controls before treating this as a hardware-validated release.

Startup failures now retain the original Windows error code and show a specific authentication/re-pairing message for 10013. Failed connections close their sockets before the next retry. Health reports remain available even if the receive task has never started.

Reference: [Microsoft Bluetooth connection error codes](https://learn.microsoft.com/en-us/windows/win32/bluetooth/bluetooth-and-connect).

## Try on Windows

Exit any other OpenFreebuds instance from its tray menu, run the portable executable, and open the window with the tray menu or a double-click on its icon. Connect the headphones in Windows Bluetooth settings. Use **Select device** to choose FreeBuds Pro 4 if automatic selection does not pick it. For renamed headphones, select the matching device profile when prompted.

The portable executable keeps its settings in `data` beside the executable. It uses its own settings rather than the installed copy's configuration.
