"""Run: uv run tests/test_speech.py

No model and no microphone: stand-ins for the TinyASR library, transcribe-cpp and sounddevice.
"""

import json
import queue
import sys
import tempfile
import threading
import time
from array import array
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

from cuefollow import prompter, speech

SECOND = bytes(4 * speech.RATE)


def refused(choice: str, home: Path) -> str:
    try:
        speech.load(choice, home)
    except RuntimeError as e:
        return str(e)
    raise AssertionError(f"{choice} loaded")


# TinyASR: committed words stay, and the open ones are replaced.
library = mock.MagicMock()
library.tinyasr_session_push.side_effect = [
    json.dumps(events).encode() if events else None
    for events in (
        [{"type": "partial", "open": [{"text": "red"}], "tail": [{"text": "fax"}]}],
        [
            {"type": "commit", "words": [{"text": "red"}, {"text": "fox"}]},
            {"type": "partial", "open": [], "tail": [{"text": "sleeps"}]},
        ],
        None,
    )
]


class Model:
    """A transcribe-cpp model that hears one word a second while `talk` is on, and nothing past its limit."""

    talk, streaming, limit = True, True, 20

    def __init__(self, file: Path, backend: str) -> None:
        assert (file.parent.name, backend) == ("models", "cpu")
        self.capabilities = SimpleNamespace(supports_streaming=self.streaming, max_audio_ms=self.limit * 1000)

    def session(self) -> Model:
        return self

    def stream(self) -> Model:
        self.taken, self.words, self.begun = 0, [], getattr(self, "begun", 0) + 1
        return self

    def reset(self) -> None: ...

    def finalize(self) -> None:
        self.words = [w.upper() for w in self.words]  # The end of a stream can still change its words.

    def feed(self, pcm: bytes) -> None:
        self.taken += len(pcm) // 4
        if self.talk and (not self.limit or self.taken <= self.limit * speech.RATE):
            self.words.append(f"w{self.taken // speech.RATE}")

    def text(self) -> SimpleNamespace:
        return SimpleNamespace(full=" ".join(self.words), committed="wrong")


package = SimpleNamespace(Model=Model, set_log_callback=lambda _: None)

with tempfile.TemporaryDirectory() as folder:
    home = Path(folder)
    with mock.patch("ctypes.CDLL", return_value=library):
        name, engine = speech.load(speech.AUTO, home)
        assert name == "TinyASR"
        assert engine.push(SECOND) == ["red", "fax"]
        assert engine.push(SECOND) == ["red", "fox", "sleeps"] == engine.push(SECOND)
        engine.restart()
        assert engine.final == []  # ty: ignore[unresolved-attribute]

        # The user's engine.py still replaces it without a setting, unless TinyASR is chosen by name.
        own = home / "engine.py"
        own.write_text("class Engine:\n    def push(self, pcm): return ['mine']\n")
        name, engine = speech.load(speech.AUTO, home)
        assert (name, engine.push(SECOND)) == ("your engine.py", ["mine"])
        assert speech.load("TinyASR", home)[0] == "TinyASR"
        own.write_text("import nothing_like_this")
        assert refused(speech.AUTO, home).startswith("Your engine.py: ModuleNotFoundError")

    # Model files: each is a choice, and what is wrong is said in a sentence.
    assert speech.choices(home) == ["Automatic", "TinyASR"]
    (home / "models").mkdir()
    for file in ("live.gguf", "Big.gguf", "notes.txt"):
        (home / "models" / file).touch()
    assert speech.choices(home) == ["Automatic", "TinyASR", "Big.gguf", "live.gguf"]
    assert "gone.gguf is not in" in refused("gone.gguf", home)
    assert "is not in" in refused("../models/live.gguf", home)
    with mock.patch.dict(sys.modules, {"transcribe_cpp": None}):
        assert "needs the package transcribe-cpp" in refused("live.gguf", home)

    with mock.patch.dict(sys.modules, {"transcribe_cpp": package}):
        with mock.patch.object(Model, "streaming", False):
            assert "Choose a streaming model" in refused("live.gguf", home)

        # Nobody pauses: a new stream starts before the limit, and no word is lost.
        name, engine = speech.load("live.gguf", home)
        assert name == "live.gguf"
        for n in range(1, 60):
            assert len(engine.push(SECOND)) == n, n
        # A pause starts a new stream once, and keeps the words.
        model = engine.stream  # ty: ignore[unresolved-attribute]
        with mock.patch.object(Model, "talk", False):
            begun = model.begun
            for _ in range(4):
                assert len(engine.push(SECOND)) == 59
            assert model.begun == begun + 1
            for _ in range(40):  # A long silence does not use up the limit.
                engine.push(SECOND)
        assert len(engine.push(SECOND)) == 60
        engine.restart()
        assert engine.push(SECOND) == ["w1"]

        with mock.patch.object(Model, "limit", 0):  # Without a limit it is one stream.
            _, engine = speech.load("live.gguf", home)
            begun = engine.stream.begun  # ty: ignore[unresolved-attribute]
            for n in range(1, 100):
                assert len(engine.push(SECOND)) == n
            assert engine.stream.begun == begun  # ty: ignore[unresolved-attribute]

# The setting: what is there now, or the default. A saved file that is gone stays chosen, so the screen can say so.
models = ["Automatic", "TinyASR", "live.gguf"]
assert prompter.check("speech_model", "LIVE.gguf", models) == "live.gguf"
assert prompter.check("speech_model", "Automatic", models) == "Automatic"
try:
    prompter.check("speech_model", "liv.gguf", models)
    raise AssertionError("accepted")
except prompter.Refused as e:
    assert e.answer["closest"] == ["live.gguf"]


# The microphone thread: the same model is restarted, another one is loaded, and a bad one is said on the screen.
class Stream:
    def __init__(self, *_, callback) -> None:
        self.callback, self.open = callback, True

    def __enter__(self) -> None:
        def sound() -> None:
            while self.open:
                self.callback(array("f", [0.5] * 1600).tobytes())
                time.sleep(0.01)

        threading.Thread(target=sound, daemon=True).start()

    def __exit__(self, *_) -> None:
        self.open = False


loaded: list[str] = []


def load(choice: str, _home: Path) -> tuple[str, SimpleNamespace]:
    loaded.append(choice)
    if choice == "bad.gguf":
        raise RuntimeError("bad.gguf is broken.")
    return choice, SimpleNamespace(restart=lambda: loaded.append("restart"), push=lambda _pcm: [choice])


sound = SimpleNamespace(
    RawInputStream=Stream,
    PortAudioError=OSError,
    query_devices=list,
    _terminate=lambda: None,
    _initialize=lambda: None,
)
app = SimpleNamespace(
    inbox=queue.Queue(),
    on=threading.Event(),
    look={"mic": prompter.DEFAULT_MIC, "speech_model": "one", "scroll": "voice"},
)


def until(kind: str, value) -> None:
    while app.inbox.get(timeout=5) != (kind, value):
        pass


with mock.patch.dict(sys.modules, {"sounddevice": sound}), mock.patch.object(speech, "load", load):
    app.on.set()
    threading.Thread(target=prompter.listen, args=(app,), daemon=True).start()
    until("words", ["one"])
    app.look["speech_model"] = "two"
    until("words", [])
    until("state", "Loading…")
    until("words", ["two"])
    assert loaded == ["one", "two"]
    app.on.clear()
    until("level", 0.0)
    app.on.set()
    until("words", ["two"])
    assert loaded == ["one", "two", "restart"]
    app.look["speech_model"] = "bad.gguf"
    until("state", "bad.gguf is broken.")
    app.look["speech_model"] = "one"
    until("state", "Loading…")  # Not the old error while the good model loads.
    until("words", ["one"])
    app.on.clear()
    until("level", 0.0)
print("ok")
