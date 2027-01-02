"""Keyboard shortcuts that work while another program has the focus.

Windows `RegisterHotKey`, not a keyboard hook: the program only ever hears these combinations. They are
taken while the prompter is on and given back when it is off, or when the setting `shortcuts` is off. A hotkey belongs to the thread that
registered it, so one thread does the registering and runs the message loop.
"""

import ctypes
import queue
import threading
from ctypes import wintypes

ALT, CONTROL, SHIFT, WIN, NOREPEAT = 0x1, 0x2, 0x4, 0x8, 0x4000
WM_HOTKEY = 0x0312


def move(unit: str, by: int) -> dict:
    return {"command": "move", "unit": unit, "by": by}


# (key, Windows key code, what it does, request). No request means pause or go on.
KEYS = (
    ("Space", 0x20, "Pause and go on", None),
    ("Left", 0x25, "Back a paragraph", move("paragraph", -1)),
    ("Right", 0x27, "Next paragraph", move("paragraph", 1)),
    ("Up", 0x26, "Restart this part", move("part", -1)),
    ("Down", 0x28, "Next part", move("part", 1)),
    ("Home", 0x24, "Start over", move("line", -10_000)),
)


class Shortcuts(threading.Thread):
    """Needs `app.on` (an Event), `app.look`, `app.paused` and `app.calls` (the queue of requests)."""

    def __init__(self, app, test: bool) -> None:
        super().__init__(daemon=True)  # Windows frees the keys when the program ends.
        self.app = app
        # Tests use combinations nobody types, so they never take keys from the owner.
        self.modifiers = CONTROL | ALT | (SHIFT | WIN if test else 0)
        self.prefix = "Ctrl+Alt+" + ("Shift+Win+" if test else "")
        self.taken: frozenset[int] = frozenset()  # Ids that another program owns.

    def wanted(self) -> bool:
        return self.app.look["shortcuts"] == "on"

    def listing(self) -> list[dict]:
        """The keys, or none when the owner turned them off."""
        if not self.wanted():
            return []
        return [
            {"keys": self.prefix + key, "does": does, "taken": i in self.taken}
            for i, (key, _, does, _) in enumerate(KEYS, 1)
        ]

    def press(self, i: int) -> None:
        request = KEYS[i - 1][3] or {"command": "resume" if self.app.paused else "pause"}
        self.app.calls.put(({**request, "force": True}, queue.Queue()))  # Nobody waits for the answer.

    def run(self) -> None:
        user32 = ctypes.WinDLL("user32")
        msg = wintypes.MSG()
        registered = False
        while True:
            if (self.app.on.is_set() and self.wanted()) != registered:
                registered = not registered
                if registered:
                    self.taken = frozenset(
                        i
                        for i, (_, code, _, _) in enumerate(KEYS, 1)
                        if not user32.RegisterHotKey(None, i, self.modifiers | NOREPEAT, code)
                    )
                else:
                    for i in range(1, len(KEYS) + 1):
                        user32.UnregisterHotKey(None, i)
                    self.taken = frozenset()
            # Sleep until a message arrives, or 0.1 s to notice that the prompter went on or off.
            user32.MsgWaitForMultipleObjects(0, None, False, 100, 0x04FF)
            while user32.PeekMessageW(ctypes.byref(msg), None, 0, 0, 1):
                if msg.message == WM_HOTKEY and self.app.on.is_set() and 1 <= msg.wParam <= len(KEYS):
                    self.press(msg.wParam)
