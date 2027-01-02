"""Run: uv run tests/test_switches.py

The switch for Last take: what is saved, what stays, and what an agent is told. No window and no microphone.
"""

import tempfile
import threading
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

from cuefollow import prompter
from cuefollow.pace import Pace
from cuefollow.prompter import Prompter, Refused
from cuefollow.takes import take_files
from cuefollow.tracker import Tracker, read_script

WORDS = "one two three four five six"


class Window(Prompter):
    """A Prompter that is on, without the window."""

    def __init__(self) -> None:
        self.look = prompter.load_settings() | {"script": "Talk"}
        self.on, self.heard, self.take, self.stale = threading.Event(), [], None, False
        self.tracker = Tracker(read_script(WORDS)[0][1].split())
        self.fonts, self.text, self.state = [], WORDS, ""
        self.wait, self.paused, self.pace = 0.0, False, Pace()
        self.on.set()
        self.new_take()

    def say(self, words: str) -> None:
        self.heard = [*self.heard, *words.split()]
        self.tracker.hear(self.heard)
        if self.take:
            self.take.hear(self.heard, self.tracker.at)


def switch(app: Window, value: str) -> None:
    app.change({"last_take": value})


with tempfile.TemporaryDirectory() as folder:
    home = Path(folder)
    takes, scripts = home / "takes", home / "scripts"
    scripts.mkdir()
    (scripts / "Talk.md").write_text(WORDS, encoding="utf-8")
    with (
        mock.patch.multiple(prompter, TAKES=takes, SCRIPTS=scripts, SAVED=home / "settings.json"),
        mock.patch.object(prompter, "screens", dict),
        mock.patch("cuefollow.takes.time.strftime", side_effect=(f"20270102-14000{i}" for i in range(9))),
    ):
        app = Window()
        assert app.look["last_take"] == "on"  # Nothing changes for who never touches the switch.
        app.say("one two three")
        assert len(take_files(takes)) == 1
        kept = take_files(takes)[0].read_bytes()

        # Off in the middle of a reading: that take ends there, no new one starts, and the old one stays.
        switch(app, "off")
        app.say("four five")
        app.new_take()  # As when the text changes or the prompter is turned on again.
        app.say("six")
        assert app.take is None
        assert [f.read_bytes() for f in take_files(takes)] == [kept]
        assert prompter.load_settings()["last_take"] == "off"

        # Back to the voice from steady scrolling: still off. And the switch alone records nothing in steady mode.
        app.change({"scroll": "steady"})
        app.change({"scroll": "voice"})
        assert app.take is None
        app.change({"scroll": "steady", "last_take": "on"})
        assert app.take is None
        app.change({"scroll": "voice", "last_take": "off"})

        # On again: saving goes on, without the words from before.
        switch(app, "on")
        app.say("one two")
        assert len(take_files(takes)) == 2

    # Agents can read old takes while it is off, and are told that these are old.
    stand_in = SimpleNamespace(look={"last_take": "off", "script": ""}, reading=lambda: False, CAREFUL=())
    with mock.patch.multiple(prompter, TAKES=takes):
        for command in ("takes", "report"):
            answer = Prompter.do(stand_in, command)  # ty: ignore[invalid-argument-type]
            assert "last_take=on" in answer["warnings"][0], command
            stand_in.look["last_take"] = "on"
            assert "warnings" not in Prompter.do(stand_in, command)  # ty: ignore[invalid-argument-type]
            stand_in.look["last_take"] = "off"
    with mock.patch.multiple(prompter, TAKES=home / "none"):
        try:
            Prompter.do(stand_in, "report")  # ty: ignore[invalid-argument-type]
            raise AssertionError("a report without a take")
        except Refused as e:
            assert "last_take=on" in str(e)
print("ok")
