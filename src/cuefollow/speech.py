"""Speech to words. Everything the rest of the program knows about speech models is `load` and `choices`.

An engine has two methods, and raises RuntimeError with a sentence for the user when it cannot go on:
  restart()                 forget what was heard
  push(pcm) -> list[str]    take new sound (32-bit float, mono, RATE) and return every word since restart();
                            the last words may still change
See docs/models.md.
"""

import ctypes
import json
from pathlib import Path
from typing import Protocol

RATE = 16000
AUTO = "Automatic"  # The user's engine.py when there is one, otherwise TinyASR.
TINY = "TinyASR"
ENGINE = Path(__file__).parent / "engine"


class Engine(Protocol):
    def restart(self) -> None: ...

    def push(self, pcm: bytes) -> list[str]: ...


class TinyAsr:
    """Live English recognition on the CPU."""

    # shortcut: the model stays in memory (about 40 MB) after a switch to another one, free it if people switch often.

    def __init__(self) -> None:
        self.lib = lib = ctypes.CDLL(str(ENGINE / "tinyasr.dll"))
        p, s, n = ctypes.c_void_p, ctypes.c_char_p, ctypes.c_size_t
        for name, result, takes in (
            ("load_file", p, [s, s, s, n]),
            ("set_threads", None, [p, ctypes.c_uint32]),
            ("session_new", p, [p, s, p, ctypes.c_uint32, ctypes.c_int, s, n]),
            ("session_push", s, [p, s, n]),
            ("session_free", None, [p]),
        ):
            f = getattr(lib, f"tinyasr_{name}")
            f.restype, f.argtypes = result, takes
        err = ctypes.create_string_buffer(512)
        model = lib.tinyasr_load_file(
            str(ENGINE / "en-es-it-pt.tzf").encode(), str(ENGINE / "silero_vad.onnx").encode(), err, 512
        )
        if not model:
            raise RuntimeError(f"Speech model: {err.value.decode()}")
        lib.tinyasr_set_threads(model, 4)
        self.model, self.session = model, None
        self.restart()

    def restart(self) -> None:
        """Forget what was heard."""
        err = ctypes.create_string_buffer(512)
        self.lib.tinyasr_session_free(self.session)
        self.session = self.lib.tinyasr_session_new(self.model, b"en", None, 1, 0, err, 512)
        if not self.session:
            raise RuntimeError(f"Speech model: {err.value.decode()}")
        self.final: list[str] = []
        self.open: list[str] = []

    def push(self, pcm: bytes) -> list[str]:
        """Take 32-bit float mono audio at 16 kHz and return every word heard so far."""
        for event in json.loads(self.lib.tinyasr_session_push(self.session, pcm, len(pcm) // 4) or b"[]"):
            if event["type"] == "commit":
                self.final += [w["text"] for w in event["words"]]
                self.open = []
            elif event["type"] == "partial":
                self.open = [w["text"] for w in event["open"] + event["tail"]]
        return self.final + self.open


class Gguf:
    """A live model file for transcribe.cpp, the library that Handy uses. An optional package."""

    PAUSE = 7 * RATE // 10  # No new words for this long is a pause.

    def __init__(self, file: Path) -> None:
        try:
            import transcribe_cpp  # ty: ignore[unresolved-import]  # the optional extra `gguf`
        except ImportError as e:
            raise RuntimeError(f"{file.name} needs the package transcribe-cpp. See docs/models.md.") from e
        transcribe_cpp.set_log_callback(lambda *_: None)  # It logs several lines for each push.
        # The processor, so the graphics card stays free for the recording.
        model = transcribe_cpp.Model(file, backend="cpu")
        can = model.capabilities
        if not can.supports_streaming:
            raise RuntimeError(f"{file.name} gives no words until you stop. Choose a streaming model.")
        self.limit = can.max_audio_ms * RATE // 1000  # Samples one stream can take. 0: no limit.
        self.session = model.session()
        self.stream = self.session.stream()
        self.restart()

    def restart(self) -> None:
        self.final: list[str] = []
        self._begin()

    def _begin(self) -> None:
        self.stream.reset()
        self.stream = self.session.stream()
        self.open: list[str] = []
        self.taken = self.same = 0  # Samples in this stream, and since its words last changed.

    def push(self, pcm: bytes) -> list[str]:
        new = len(pcm) // 4
        self.stream.feed(pcm)
        # `full`, because the committed words of some models never change again, even when they were wrong.
        words = self.stream.text().full.split()
        self.taken += new
        self.same = self.same + new if words == self.open else 0
        self.open = words
        if self.limit and self._full():
            self.stream.finalize()
            self.final += self.stream.text().full.split()
            self._begin()
        return self.final + self.open

    def _full(self) -> bool:
        """Time for a new stream: at a pause, or at the last moment. Past its limit a model hears nothing."""
        pause = self.same >= self.PAUSE and (self.open or self.taken > self.limit // 4)
        return bool(pause) or self.taken > self.limit - 2 * RATE


def own(home: Path) -> Engine:
    """The class `Engine` in the user's engine.py."""
    file = home / "engine.py"
    names: dict = {"__file__": str(file), "__name__": "engine"}
    try:
        exec(compile(file.read_text(encoding="utf-8-sig"), str(file), "exec"), names)  # noqa: S102
        return names["Engine"]()
    except Exception as e:  # Whatever is wrong in that file, say it instead of stopping.
        raise RuntimeError(f"Your engine.py: {type(e).__name__}: {e}") from e


def choices(home: Path) -> list[str]:
    """What the setting `speech_model` can be: the built-in ones and the files in the models folder."""
    return [AUTO, TINY, *sorted((f.name for f in (home / "models").glob("*.gguf")), key=str.lower)]


def load(choice: str, home: Path) -> tuple[str, Engine]:
    """(name to show, engine), or RuntimeError or OSError with the reason. Can take seconds."""
    if choice == AUTO and (home / "engine.py").is_file():
        return "your engine.py", own(home)
    if choice in (AUTO, TINY):
        return TINY, TinyAsr()
    if choice not in choices(home):
        raise RuntimeError(f"{choice} is not in {home / 'models'}.")
    return choice, Gguf(home / "models" / choice)
