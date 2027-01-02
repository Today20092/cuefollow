"""Run: uv run tests/test_screens.py

Which screen is the Prompter, and what doctor says. Windows' own lists are faked, so it runs anywhere.
"""

import ctypes
from unittest import mock

from cuefollow import prompter
from cuefollow.prompter import AUTO, ELGATO, WINDOW

MAIN = ("1", "DEL4321", (0, 0, 2560, 1440))
PROMPTER = ("2", "IDI3311", (2560, 0, 1024, 600))
UNKNOWN = ("3", "XYZ0001", (-1920, 0, 1920, 1080))  # Made-up codes: nobody has sent the XL's yet.
CABLE, OTHER = "VID_17E9&PID_FF1A", "VID_17E9&PID_0001"


def doctor(monitors: list, usb: set[str], screen: str = AUTO) -> dict:
    look = prompter.load_settings() | {"screen": screen}
    sound = mock.MagicMock(PortAudioError=OSError)
    with (
        mock.patch.object(prompter, "monitors", lambda: monitors),
        mock.patch.object(prompter, "usb_ids", lambda: usb),
        mock.patch.object(prompter, "load_settings", lambda: look),
        mock.patch.object(prompter, "microphones", dict),
        mock.patch.object(prompter, "loudness", lambda _: 0.5),
        mock.patch.object(prompter.speech, "load", lambda *_: ("model", mock.MagicMock())),
        mock.patch.object(ctypes, "windll", mock.MagicMock(), create=True),
        mock.patch.dict("sys.modules", sounddevice=sound),
    ):
        return prompter.doctor()


# A known Prompter has its own name and nothing to fix.
found = doctor([MAIN, PROMPTER], {CABLE})
assert found["screen"]["choices"] == [AUTO, "Screen 1 (2560x1440)", ELGATO, WINDOW]
assert found["elgato"] == {"plugged_in": True, "screen_ready": True}
assert found["to_do"] == []

# Plugged in, but not in Display mode.
found = doctor([MAIN], {CABLE})
assert found["elgato"] == {"plugged_in": True, "screen_ready": False}
assert "Elgato Studio" in found["to_do"][0] and "Camera Hub" in found["to_do"][0]

# An unknown screen is never taken for a Prompter. It can be chosen, and doctor gives the codes to send.
found = doctor([MAIN, UNKNOWN], {OTHER, "VID_046D&PID_C52B"})
assert found["elgato"] == {"plugged_in": False, "screen_ready": False}
assert "Screen 3 (1920x1080)" in found["screen"]["choices"] and "Prompter XL" in found["to_do"][0]
assert found["ids"] == {
    "screens": {"Screen 1 (2560x1440)": "DEL4321", "Screen 3 (1920x1080)": "XYZ0001"},
    "usb": [OTHER],
}
# Once it is chosen there is nothing to fix, also when it has the known cable.
for cable in (OTHER, CABLE):
    assert doctor([MAIN, UNKNOWN], {cable}, "Screen 3 (1920x1080)")["to_do"] == []

# Its codes are all that a new model needs. With two Prompters, both can be chosen.
with (
    mock.patch.object(prompter, "PROMPTER_PANELS", {"IDI3311", "XYZ0001"}),
    mock.patch.object(prompter, "PROMPTER_USB", {CABLE, OTHER}),
):
    found = doctor([MAIN, UNKNOWN], {OTHER})
    assert found["elgato"] == {"plugged_in": True, "screen_ready": True} and not found["to_do"]
    found = doctor([PROMPTER, UNKNOWN], {CABLE, OTHER})
    assert found["screen"]["choices"] == [AUTO, ELGATO, "Screen 3 (1920x1080)", WINDOW]

# None at all.
found = doctor([MAIN], set())
assert found["elgato"] == {"plugged_in": False, "screen_ready": False}
assert found["to_do"][0].startswith("No Elgato Prompter found") and found["ids"]["usb"] == []

print("screens: ok")
