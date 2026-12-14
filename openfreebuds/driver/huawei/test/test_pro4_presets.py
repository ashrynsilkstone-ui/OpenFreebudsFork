from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest
from openfreebuds.driver.constants import DEVICE_TO_DRIVER_MAP
from openfreebuds.driver.huawei.driver.per_model.buds_pro_3 import OfbDriverHuaweiPro3
from openfreebuds_qt.qt_i18n import get_eq_preset_names


@pytest.mark.asyncio
async def test_pro4_reported_presets_are_named_without_changing_other_models():
    driver = DEVICE_TO_DRIVER_MAP['HUAWEI FreeBuds Pro 4']('00:11:22:33:44:55')
    handler = driver.handlers[-1]
    handler.driver = SimpleNamespace(put_property=AsyncMock())
    package = SimpleNamespace(find_param=lambda n: {3: bytes([5, 11, 12, 42]), 2: bytes([11])}.get(n, b''))
    await handler.on_package(package)
    props = handler.driver.put_property.await_args.args[2]
    assert props['equalizer_preset_options'].split(',') == [
        'equalizer_preset_pro4_standard', 'equalizer_preset_pro4_balanced',
        'equalizer_preset_pro4_classical', 'preset_42']
    assert props['equalizer_preset'] == 'equalizer_preset_pro4_balanced'
    assert 11 not in OfbDriverHuaweiPro3('00:11:22:33:44:55').handlers[-1].known_presets
    assert all(key in get_eq_preset_names() for key in props['equalizer_preset_options'].split(',')[:3])
