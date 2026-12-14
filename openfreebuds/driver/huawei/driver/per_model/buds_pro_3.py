from openfreebuds.driver.huawei.driver.generic import OfbDriverHuaweiGeneric
from openfreebuds.driver.huawei.handler import *


class OfbDriverHuaweiPro3(OfbDriverHuaweiGeneric):
    """
    HUAWEI FreeBuds Pro 3
    """
    def __init__(self, address):
        super().__init__(address)
        self._spp_service_port = 1
        self.handlers = [
            # May work
            OfbHuaweiInfoHandler(),
            OfbHuaweiAncHandler(w_cancel_lvl=True, w_cancel_dynamic=True, w_voice_boost=True),
            OfbHuaweiBatteryHandler(),
            OfnHuaweiSoundQualityPreferenceHandler(),
            OfbHuaweiEqualizerPresetHandler(w_presets={
                5: "default",
                1: "hardbass",
                2: "treble",
                9: "voice",
            }),
            OfbHuaweiConfigAutoPauseHandler(),
            # Not tested, no research data
            OfbHuaweiDualConnectHandler(),
            OfbHuaweiStateInEarHandler(),
            OfbHuaweiVoiceLanguageHandler(),
            OfbHuaweiActionDoubleTapHandler(),
            OfbHuaweiActionLongTapSplitHandler(w_right=True),
            OfbHuaweiActionSwipeGestureHandler(),
            OfbHuaweiLowLatencyPreferenceHandler(),
            OfbHuaweiEqualizerPresetHandler(w_custom=True),
        ]


class OfbDriverHuaweiPro4(OfbDriverHuaweiPro3):
    """Pro 4 preset names confirmed by a device owner."""
    def __init__(self, address):
        super().__init__(address)
        self.handlers[-1] = OfbHuaweiEqualizerPresetHandler(
            w_custom=True, w_known_presets={
                5: "equalizer_preset_pro4_standard",
                11: "equalizer_preset_pro4_balanced",
                12: "equalizer_preset_pro4_classical",
            })
