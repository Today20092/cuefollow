"""Run: CUEFOLLOW_TEST=47654 uv run tests/test_shortcuts.py

Registers only the test combinations (Ctrl+Alt+Shift+Win) and sends no key presses.
"""

import ctypes
import queue
import threading
import time
from types import SimpleNamespace

from cuefollow.shortcuts import KEYS, NOREPEAT, WM_HOTKEY, Shortcuts

user32 = ctypes.WinDLL("user32")
ids = range(1, len(KEYS) + 1)


def until(true) -> None:
    deadline = time.monotonic() + 3
    while not true():
        assert time.monotonic() < deadline
        time.sleep(0.02)


def free(i: int) -> bool:
    """Whether this thread can take the test combination, so nobody else holds it."""
    got = bool(user32.RegisterHotKey(None, i, keys.modifiers | NOREPEAT, KEYS[i - 1][1]))
    if got:
        user32.UnregisterHotKey(None, i)
    return got


app = SimpleNamespace(on=threading.Event(), look={"shortcuts": "on"}, paused=False, calls=queue.Queue())
keys = Shortcuts(app, test=True)
assert keys.modifiers == 0xF  # Never the owner's keys.
# Windows itself may own one (Win+Ctrl+Alt+Shift+Space here), which is the "taken" case for real.
mine = [i for i in ids if i != 3 and free(i)]
assert len(mine) >= 4, "is another test copy on?"

# One combination is taken before the prompter goes on: the others still work.
assert user32.RegisterHotKey(None, 3, keys.modifiers, KEYS[2][1])
keys.start()
app.on.set()
until(lambda: not any(free(i) for i in mine))
assert [k["taken"] for k in keys.listing()] == [i not in mine for i in ids]
assert keys.listing()[2]["keys"] == "Ctrl+Alt+Shift+Win+Right"
user32.UnregisterHotKey(None, 3)

app.on.clear()
until(lambda: all(free(i) for i in [*mine, 3]))
assert not any(k["taken"] for k in keys.listing())
app.on.set()
until(lambda: not free(3))


def press(i: int) -> dict:
    assert user32.PostThreadMessageW(keys.native_id, WM_HOTKEY, i, 0)
    request, _ = app.calls.get(timeout=3)
    assert request.pop("force") is True
    return request


assert press(1) == {"command": "pause"}
app.paused = True
assert press(1) == {"command": "resume"}
assert [(r["command"], r["unit"], r["by"]) for r in map(press, ids[1:])] == [
    ("move", "paragraph", -1),
    ("move", "paragraph", 1),
    ("move", "part", -1),
    ("move", "part", 1),
    ("move", "line", -10_000),
]

# Off: the keys are free and a late press does nothing.
app.on.clear()
until(lambda: all(free(i) for i in [*mine, 3]))
user32.PostThreadMessageW(keys.native_id, WM_HOTKEY, 1, 0)
time.sleep(0.3)
assert app.calls.empty()

# Turned off in the settings: no key is taken while the prompter is on, and turning them on needs no restart.
app.look["shortcuts"] = "off"
app.on.set()
time.sleep(0.3)
assert all(free(i) for i in [*mine, 3])
assert keys.listing() == []
app.look["shortcuts"] = "on"
until(lambda: not free(3))
print("ok")
