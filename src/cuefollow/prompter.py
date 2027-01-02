"""A teleprompter that follows your voice. Run `cuefollow --help`."""

import argparse
import contextlib
import ctypes
import io
import json
import math
import os
import queue
import re
import shutil
import subprocess
import sys
import tempfile
import threading
import time
import tkinter as tk
import tkinter.font as tkfont
import urllib.request
import webbrowser
from array import array
from bisect import bisect_right
from ctypes import wintypes
from difflib import SequenceMatcher, get_close_matches
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from types import ModuleType
from typing import NoReturn

from cuefollow import notes, report, speech, style
from cuefollow.pace import Corner, Countdown, Pace, clock
from cuefollow.remote import Phone
from cuefollow.shortcuts import Shortcuts
from cuefollow.speech import RATE
from cuefollow.takes import Recorder
from cuefollow.tracker import Tracker, plain, read_script

# --- The microphone ---------------------------------------------------------


def loudness(pcm: bytes) -> float:
    """0 (silent) to 1 (full scale), on a decibel scale."""
    samples = array("f", pcm)
    rms = math.sqrt(sum(x * x for x in samples) / max(1, len(samples)))
    return max(0.0, min(1.0, 1 + math.log10(max(rms, 1e-6)) / 3))


def sound() -> ModuleType:
    """sounddevice. Its import starts PortAudio, so it fails when the sound of Windows does not work."""
    try:
        import sounddevice
    except Exception as e:  # Its own error class cannot be imported then either.
        raise ValueError(f"The sound of this computer does not start. {e}") from e
    return sounddevice


def microphones() -> dict[str, int]:
    """Input name to device number. MME only: it resamples, and other apps can use the mic too.

    None when the sound does not work: then `listen` and `doctor` say what is wrong.
    """
    with contextlib.suppress(ValueError):
        sd = sound()
        with contextlib.suppress(sd.PortAudioError):
            return {
                d["name"]: d["index"]
                for d in sd.query_devices()
                if d["max_input_channels"] and "MME" in sd.query_hostapis(d["hostapi"])["name"]
            }
    return {}


def listen(app: Prompter) -> None:
    """Thread: while the prompter is on, microphone to ("words" | "level" | "state", value) messages."""
    out, engine, model = app.inbox, None, ""
    while True:
        app.on.wait()
        if app.look["scroll"] == "steady":  # Leave the microphone and the model alone.
            time.sleep(0.1)
            continue
        try:
            sd = sound()
        except ValueError as e:
            out.put(("state", f"No microphone. {e}"))
            time.sleep(1)
            continue
        audio: queue.Queue[bytes] = queue.Queue()
        try:
            if engine and model == app.look["speech_model"]:
                engine.restart()
            else:
                if model != app.look["speech_model"]:  # Not again and again after an error.
                    out.put(("state", "Loading…"))
                engine, model = None, app.look["speech_model"]  # Let go of the old model first.
                _, engine = speech.load(model, HOME)
            if not app.on.is_set() or app.look["scroll"] == "steady":  # Changed while the model loaded.
                continue
            wanted, mics = app.look["mic"], microphones()
            if wanted != DEFAULT_MIC and wanted not in mics:
                raise ValueError(f"{wanted} is not connected.")
            with sd.RawInputStream(
                RATE, 1600, mics.get(wanted), 1, "float32", callback=lambda d, *_, q=audio: q.put(bytes(d))
            ):
                out.put(("state", ""))
                now = {"mic": wanted, "speech_model": model, "scroll": "voice"}
                while now.items() <= app.look.items() and app.on.is_set():
                    pcm = audio.get(timeout=2)
                    while not audio.empty():
                        pcm += audio.get()
                    out.put(("level", loudness(pcm)))
                    out.put(("words", engine.push(pcm)))
            out.put(("words", []))
            out.put(("level", 0.0))
            continue
        except (sd.PortAudioError, ValueError, queue.Empty) as e:
            out.put(("state", f"No microphone. {e}".strip()))
        except (OSError, RuntimeError) as e:
            out.put(("state", str(e)))
        out.put(("words", []))
        out.put(("level", 0.0))
        time.sleep(1)
        for restart in (sd._terminate, sd._initialize):  # PortAudio only sees a replugged mic after it.
            with contextlib.suppress(sd.PortAudioError):
                restart()


# --- Settings: one catalogue for the page, the commands and the file ---

DEFAULT_MIC = "Windows default"
ELGATO, AUTO, WINDOW = "Elgato Prompter", "Automatic", "Window"
# To support another Prompter model, add the codes that its owner's `cuefollow doctor` prints under `ids`.
PROMPTER_PANELS = {"IDI3311"}
PROMPTER_USB = {"VID_17E9&PID_FF1A"}
SETTINGS: dict[str, dict] = {
    "size": {"label": "Text size", "default": 52, "min": 28, "max": 120, "unit": "px"},
    "width": {"label": "Text width", "default": 92, "min": 30, "max": 100, "unit": "% of the screen"},
    "spacing": {"label": "Line spacing", "default": 140, "min": 100, "max": 220, "unit": "% of text size"},
    "reading_line": {
        "label": "Reading height",
        "default": 36,
        "min": 5,
        "max": 80,
        "unit": "% from the top",
    },
    "font": {"label": "Font", "default": "Segoe UI Semibold"},
    "align": {"label": "Align", "default": "left", "choices": ["left", "center"]},
    "notes": {"label": "Stage notes", "default": "show", "choices": ["show", "hide"]},
    "screen": {"label": "Screen", "default": AUTO},
    "mic": {"label": "Microphone", "default": DEFAULT_MIC},
    "speech_model": {"label": "Speech model", "default": speech.AUTO},
    "time_left": {"label": "Time left", "default": "show", "choices": ["show", "hide"]},
    "last_take": {"label": "Last take", "default": "on", "choices": ["on", "off"]},
    "shortcuts": {"label": "Keyboard shortcuts", "default": "on", "choices": ["on", "off"]},
    "timer": {"label": "Session timer", "default": "hide", "choices": ["show", "hide"]},
    "countdown": {"label": "Countdown seconds", "default": "off", "choices": ["off", "3", "5", "10"]},
    "scroll": {"label": "Scrolling", "default": "voice", "choices": ["voice", "steady"]},
    "speed": {"label": "Steady speed", "default": 150, "min": 40, "max": 300, "unit": "words a minute"},
}


class Refused(Exception):
    """A request that cannot be done: a stable reason, a sentence, and facts to act on."""

    def __init__(self, reason: str, message: str, **facts) -> None:
        super().__init__(message)
        self.answer = {"ok": False, "reason": reason, "message": message, **facts}


def check(name: str, value, choices: list[str] | None = None):
    """The value in its proper type, or Refused. `choices` are what is there now, such as the installed fonts."""
    if name not in SETTINGS:
        near = get_close_matches(name, SETTINGS, 1, 0.4)
        raise Refused("unknown_setting", f"No setting named {name}.", closest=near, valid=list(SETTINGS))
    rule = SETTINGS[name]
    if "min" in rule:
        try:
            number = int(value)
        except TypeError, ValueError:
            number = None
        if number is None or not rule["min"] <= number <= rule["max"]:
            raise Refused(
                "bad_value",
                f"{name} is a whole number from {rule['min']} to {rule['max']} ({rule['unit']}).",
                setting=name,
                got=value,
            )
        return number
    choices = rule.get("choices", choices)
    if choices is None or value == SETTINGS[name]["default"]:
        return str(value)
    by_name = {c.lower(): c for c in choices}
    if str(value).lower() not in by_name:
        near = [by_name[n] for n in get_close_matches(str(value).lower(), by_name, 5, 0.4)]
        raise Refused("bad_value", f"{name} cannot be {value}.", setting=name, got=value, closest=near)
    return by_name[str(value).lower()]


# CUEFOLLOW_TEST is 1, or a port of its own when several copies are tested at once. Tests get their own
# files and an off-screen window, away from a real recording.
TEST = os.environ.get("CUEFOLLOW_TEST")
PORT = max(47801, int(TEST)) if TEST else 47800
# Everything of the user is in one folder that an update never touches.
HOME = (
    Path(tempfile.gettempdir()) / f"cuefollow-test-{PORT}"
    if TEST
    else Path(os.environ.get("CUEFOLLOW_HOME") or Path.home() / "CueFollow")
)
SCRIPTS = HOME / "scripts"
HISTORY = SCRIPTS / ".history"
TAKES = HOME / "takes"
SAVED = HOME / "settings.json"
PHONE = HOME / "phone.json"
LOG = HOME / "cuefollow.log"
PAGE = Path(__file__).with_name("page.html")
WELCOME = Path(__file__).with_name("welcome.md")
URL = f"http://127.0.0.1:{PORT}"


def load_settings() -> dict:
    """Saved values over the defaults. `script` is the name of the script on the prompter."""
    values = {name: rule["default"] for name, rule in SETTINGS.items()} | {"script": ""}
    try:
        saved = json.loads(SAVED.read_text(encoding="utf-8"))
    except OSError, ValueError:
        return values
    for name in SETTINGS.keys() & saved.keys():
        with contextlib.suppress(Refused):
            values[name] = check(name, saved[name])
    values["script"] = str(saved.get("script", ""))
    return values


# --- The scripts: one Markdown file each, in one folder ---------------------


def script_names() -> list[str]:
    return sorted((p.stem for p in SCRIPTS.glob("*.md")), key=str.lower)


def script_file(name: str, *, new: bool = False) -> Path:
    """The file of a script that exists, or with `new` of one that may."""
    if (
        not re.fullmatch(r'[^\\/:*?"<>|\x00-\x1f]{1,80}', name)
        or name != name.strip(" .")
        or name != name.strip()
    ):
        raise Refused("bad_name", 'A name has 1 to 80 characters and none of \\ / : * ? " < > |', script=name)
    names = {n.lower(): n for n in script_names()}
    if name.lower() not in names:
        if new:
            return SCRIPTS / f"{name}.md"
        near = [names[n] for n in get_close_matches(name.lower(), names, 3, 0.4)]
        raise Refused(
            "script_not_found", f"No script is named {name}.", closest=near, scripts=list(names.values())
        )
    return SCRIPTS / f"{names[name.lower()]}.md"


def version(file: Path) -> str:
    return str(file.stat().st_mtime_ns)


def keep_old(file: Path) -> str:
    """Copy a script before it changes. The copy is the undo."""
    HISTORY.mkdir(exist_ok=True)
    copy = HISTORY / f"{file.stem} {time.strftime('%Y%m%d-%H%M%S')}-{time.time_ns() % 1000:03}.md"
    shutil.copy2(file, copy)
    return str(copy)


def read_file(file: Path) -> str:
    try:
        return file.read_text(encoding="utf-8-sig")
    except (OSError, UnicodeDecodeError) as e:
        raise Refused("script_unreadable", f"Cannot read {file}: {e}", file=str(file)) from e


LAST_COPY: dict[str, float] = {}


def write_script(
    name: str, text: str, *, replace: bool, seen: str | None = None, typing: bool = False
) -> dict:
    """Save a script. `seen` is the version the writer started from. `typing` keeps one old copy per 10 minutes."""
    file = script_file(name, new=True)
    result: dict = {}
    if file.exists():
        if seen is not None and seen != version(file):
            raise Refused("changed_elsewhere", f"{file.stem} was changed somewhere else since you opened it.")
        if not replace:
            raise Refused(
                "script_exists",
                f"A script named {file.stem} exists. Replace it, or choose another name.",
                next=[{"run": f'cuefollow save "{file.stem}" FILE --replace', "ready": False}],
            )
        stamp = time.time() - LAST_COPY.get(file.stem, 0)
        if not typing or stamp > 600:
            result["previous"] = keep_old(file)
            LAST_COPY[file.stem] = time.time()
    file.write_text(text, encoding="utf-8", newline="\n")
    return result | {"name": file.stem, "file": str(file), "version": version(file)}


# --- The window -------------------------------------------------------------


Area = tuple[int, int, int, int]


def monitors() -> list[tuple[str, str, Area]]:
    """Windows' number, the panel code and (x, y, width, height) of every screen."""
    user32 = ctypes.windll.user32

    class Info(ctypes.Structure):
        _fields_ = (
            ("size", wintypes.DWORD),
            ("monitor", wintypes.RECT),
            ("work", wintypes.RECT),
            ("flags", wintypes.DWORD),
            ("device", wintypes.WCHAR * 32),
        )

    class Device(ctypes.Structure):
        _fields_ = (
            ("size", wintypes.DWORD),
            ("name", wintypes.WCHAR * 32),
            ("text", wintypes.WCHAR * 128),
            ("flags", wintypes.DWORD),
            ("id", wintypes.WCHAR * 128),
            ("key", wintypes.WCHAR * 128),
        )

    found: list[tuple[str, str, Area]] = []

    @ctypes.WINFUNCTYPE(
        wintypes.BOOL, wintypes.HMONITOR, wintypes.HDC, ctypes.POINTER(wintypes.RECT), wintypes.LPARAM
    )
    def each(monitor, _dc, _rect, _data):
        info, device = Info(ctypes.sizeof(Info)), Device(ctypes.sizeof(Device))
        user32.GetMonitorInfoW(wintypes.HMONITOR(monitor), ctypes.byref(info))
        user32.EnumDisplayDevicesW(info.device, 0, ctypes.byref(device), 0)
        r = info.monitor
        panel = device.id.removeprefix("MONITOR\\").partition("\\")[0]
        number = info.device.removeprefix("\\\\.\\DISPLAY")
        found.append((number, panel, (r.left, r.top, r.right - r.left, r.bottom - r.top)))
        return True

    user32.EnumDisplayMonitors(None, None, each, 0)
    return found


def named_monitors() -> dict[str, tuple[str, Area]]:
    """Name to (panel code, area) of every screen. The Elgato Prompter has its own name."""
    found: dict[str, tuple[str, Area]] = {}
    for number, panel, area in monitors():
        # Windows calls the Elgato Prompter only "Generic PnP Monitor", so go by its panel code.
        elgato = panel in PROMPTER_PANELS and ELGATO not in found
        found[ELGATO if elgato else f"Screen {number} ({area[2]}x{area[3]})"] = panel, area
    return found


def screens() -> dict[str, Area]:
    return {name: area for name, (_, area) in named_monitors().items()}


def usb_ids() -> set[str]:
    """The maker and product codes of every USB device that is plugged in."""
    size, only_present_usb = wintypes.ULONG(), 0x101
    cfg = ctypes.windll.cfgmgr32
    cfg.CM_Get_Device_ID_List_SizeW(ctypes.byref(size), "USB", only_present_usb)
    ids = ctypes.create_unicode_buffer(size.value + 1)
    cfg.CM_Get_Device_ID_ListW("USB", ids, size.value, only_present_usb)
    # A slice of a character buffer is a str; ty only knows it as a list.
    return set(re.findall(r"VID_\w{4}&PID_\w{4}", ids[: size.value]))  # ty: ignore[no-matching-overload]


def elgato_plugged_in() -> bool:
    """Whether Windows sees the Prompter's USB device, even when it is not a screen yet."""
    return not PROMPTER_USB.isdisjoint(usb_ids())


class Prompter:
    EDGE = 40
    # Commands that would disturb someone who is reading.
    CAREFUL = ("on", "off", "go", "back", "pause", "save", "rename", "delete", "quit")

    def __init__(self) -> None:
        first = not SCRIPTS.exists()
        SCRIPTS.mkdir(parents=True, exist_ok=True)
        self.look = load_settings()
        if first:
            shutil.copyfile(WELCOME, SCRIPTS / "Welcome.md")
            self.look["script"] = "Welcome"
        self.root = root = tk.Tk()
        root.withdraw()
        root.title("CueFollow")
        root.protocol("WM_DELETE_WINDOW", self.turn_off)
        self.canvas = tk.Canvas(root, bg="black", highlightthickness=0)
        self.canvas.pack(fill="both", expand=True)
        self.on = threading.Event()
        self.paused, self.state, self.level, self.shown = False, "", 0.0, 0
        self.moved = -math.inf  # When the voice last moved the text.
        self.stale = False  # The look changed and the words need drawing again.
        self.fonts = sorted({f for f in tkfont.families() if not f.startswith("@")}, key=str.lower)
        self.area: Area | None = None
        self.w, self.h = 1024, 600
        self.version = self.text = ""  # Of the script file on show.
        self.parts: list[tuple[str, str]] = []
        self.tracker = Tracker([])
        self.pace = Pace()
        self.set_pace()
        self.then = time.monotonic()  # Of the last tick.
        self.wait = 0.0  # Seconds of the countdown to go.
        self.spent: float | None = None  # Seconds of reading since it was turned on. None: not begun.
        self.spot = 0.0  # Steady scrolling: `tracker.at`, and how much of that word has gone by.
        self.stage: notes.Places = {}
        self.styles: list[style.Paragraph] = []  # One for each of `parts`.
        self.heard: list[str] = []  # Every word of this session so far.
        self.take: Recorder | None = None  # While the prompter is on.
        self.inbox: queue.Queue = queue.Queue()
        self.calls: queue.Queue = queue.Queue()
        self.phone = Phone(self.calls, PHONE, PORT + 100, PAGE)
        for keys, do in (
            ("<space>", self.pause),
            ("<Down>", lambda: self.move_line(1)),
            ("<Up>", lambda: self.move_line(-1)),
            ("<Left>", lambda: self.move_paragraph(-1)),
            ("<Right>", lambda: self.move_paragraph(1)),
            ("<Next>", lambda: self.move_part(1)),
            ("<Prior>", lambda: self.move_part(-1)),
            ("<Home>", lambda: self.go(0)),
            ("<plus>", lambda: self.resize(4)),
            ("<equal>", lambda: self.resize(4)),
            ("<minus>", lambda: self.resize(-4)),
            ("<Escape>", self.turn_off),
        ):
            root.bind(keys, lambda _e, do=do: do())
        root.bind("<MouseWheel>", lambda e: self.move_line(-1 if e.delta > 0 else 1))
        root.bind("<Button-1>", self.click)
        self.place()
        self.watch()
        threading.Thread(target=listen, args=(self,), daemon=True).start()
        self.keys = Shortcuts(self, bool(TEST))
        self.keys.start()
        self.tick()

    def wanted_area(self) -> Area | None:
        """The screen to fill. None is an ordinary window: chosen, or because that screen is not there."""
        wanted = self.look["screen"]
        return None if TEST else screens().get(ELGATO if wanted == AUTO else wanted)

    def place(self) -> None:
        """Fill the chosen screen, or use an ordinary window without it."""
        self.area = self.wanted_area()
        root, shown = self.root, self.on.is_set()
        root.withdraw()
        x, y, self.w, self.h = self.area or ((-9000 if TEST else 120), 120, 1024, 600)
        root.overrideredirect(bool(self.area))
        root.attributes("-topmost", bool(self.area))
        root.resizable(False, False)
        root.geometry(f"{self.w}x{self.h}+{x}+{y}")
        self.canvas.configure(width=self.w, height=self.h)
        self.stale = True
        if shown:
            root.deiconify()

    def watch(self) -> None:
        """Once a second: follow the Elgato being plugged in, and edits to the script's file."""
        if self.wanted_area() != self.area:
            self.place()
        if self.look["script"]:
            with contextlib.suppress(OSError, Refused):
                file = script_file(self.look["script"])
                if version(file) != self.version:
                    self.load(file)
        self.root.after(1000, self.watch)

    def turn_off(self) -> None:
        self.on.clear()
        self.take, self.heard, self.wait = None, [], 0.0
        self.moved = -math.inf
        self.root.withdraw()

    def load(self, file: Path) -> None:
        """Show a script. An edited one keeps the place, by the words around it."""
        self.version, text = version(file), read_file(file)
        self.text = text
        parts, self.stage = read_script(text), notes.find(text, read_script)
        self.styles = style.paragraphs(text)
        tracker = Tracker([w for kind, text in parts if kind == "say" for w in text.split()])
        at = 0
        if self.look["script"] == file.stem and self.tracker.at:
            same = SequenceMatcher(
                None, self.tracker.words, tracker.words, autojunk=False
            ).get_matching_blocks()
            block = next(b for b in same if self.tracker.at <= b.a + b.size or not b.size)
            at = block.b + max(0, self.tracker.at - block.a)
        tracker.heard = self.tracker.heard
        tracker.jump(at)
        self.pace.jump()
        self.parts, self.tracker, self.stale = parts, tracker, True
        self.remember(script=file.stem)
        if self.on.is_set():
            self.new_take()

    def new_take(self) -> None:
        """Start a new record: reading can begin, or the text or `last_take` changed. Nobody listens: no record."""
        self.take = None
        if self.look["last_take"] == "on" and not self.wait and not self.pace.fixed:
            self.take = Recorder(TAKES, self.look["script"], self.text, self.tracker.at, self.heard)
            if self.paused:
                self.take.pause(True)

    def set_pace(self) -> None:
        self.pace.fixed = self.look["speed"] / 60 if self.look["scroll"] == "steady" else None

    def remember(self, **values) -> None:
        self.look.update(values)
        SAVED.write_text(json.dumps(self.look, indent=2, ensure_ascii=False), encoding="utf-8")

    def change(self, wanted: dict) -> dict:
        """Check every value, then apply and save them together. Returns what changed."""
        mics = list(microphones()) if "mic" in wanted else []
        lists = {"font": self.fonts, "mic": mics, "screen": [*screens(), WINDOW]}
        lists["speech_model"] = speech.choices(HOME)
        new = {name: check(name, value, lists.get(name)) for name, value in wanted.items()}
        changed = {n: {"from": self.look[n], "to": v} for n, v in new.items() if self.look[n] != v}
        if changed:
            self.remember(**new)
            # These do not change how the words look, and a redraw would jerk the moving text.
            self.stale |= bool(changed.keys() - {"timer", "countdown", "scroll", "speed"})
            self.set_pace()
        if "scroll" in changed:
            self.state = ""
            self.pace.jump()
        if changed.keys() & {"scroll", "last_take"} and self.on.is_set():
            self.new_take()
        return changed

    def lay_out(self) -> None:
        """Draw every word once. Scrolling only moves the view."""
        c, look = self.canvas, self.look
        c.delete("all")
        size = look["size"]
        fonts = [
            tkfont.Font(
                family=look["font"],
                size=-size,
                weight="bold" if n & style.BOLD else "normal",
                slant="italic" if n & style.ITALIC else "roman",
            )
            for n in range(4)
        ]
        font = fonts[0]
        self.ink = ink = style.Ink(c)
        small = tkfont.Font(family="Segoe UI", size=-max(20, size // 2))
        alert = tkfont.Font(family="Segoe UI", size=-26)
        space, step = font.measure(" "), round(size * look["spacing"] / 100)
        room = self.w * look["width"] // 100
        left, center = (self.w - room) // 2, look["align"] == "center"
        self.step = step
        self.items: list[int] = []  # One for each word; `ink` knows what else belongs to it.
        self.fills: list[str] = []  # Colour of each word before it is said.
        self.lines: list[tuple[int, int]] = []  # (first word, y)
        self.starts: list[tuple[int, str]] = []  # (first word, title) of each part
        self.paragraphs: list[int] = []  # First word of each paragraph
        self.notes = stage = notes.Notes(c, self.stage if look["notes"] == "show" else {}, size, ink)
        lift = font.metrics("ascent") - stage.font.metrics("ascent")  # Same baseline as the words.
        y = 0
        for number, (kind, text) in enumerate(self.parts):
            y = stage.lines(number, len(self.items), y, left, room, center)
            if kind == "heading":
                y += step // 2
                self.starts.append((len(self.items), text))
                ink.draw(self.w // 2 if center else left, y, text, small, "#5fa8ff", center=center)
                y += round(size * 0.9)
                continue
            looks, marker = self.styles[number].looks, self.styles[number].marker
            begin = left + self.styles[number].depth * size
            hang = (
                font.measure(marker) + space if marker else 0
            )  # A list item's later rows line up with its words.
            self.paragraphs.append(len(self.items))
            rows: list[list[tuple[str, int, int, bool]]] = [[]]
            used = 0
            words = [(word, ink.measure(word, fonts[n])) for word, n in zip(text.split(), looks, strict=True)]
            for token in stage.tokens(number, words, space):
                _, width, gap, _ = token
                if rows[-1] and used + width > left + room - begin - hang:
                    rows.append([])
                    used = 0
                rows[-1].append(token)
                used += width + gap
            for row in rows:
                if any(not note for *_, note in row):
                    self.lines.append((len(self.items), y))
                wide = sum(width + gap for _, width, gap, _ in row) - (row[-1][2] if row else 0)
                x = (self.w - wide + hang) // 2 if center else begin + hang
                if marker and row is rows[0]:
                    sign = ink.draw(x - hang, y, marker, font, style.WHITE)
                for word, width, gap, note in row:
                    if note:
                        stage.put(word, x, y + lift, len(self.items))
                    else:
                        n = looks[len(self.items) - self.paragraphs[-1]]
                        self.fills.append(style.STRONG if n & style.BOLD else style.WHITE)
                        self.items.append(ink.draw(x, y, word, fonts[n], self.fills[-1]))
                        if marker and len(self.items) - 1 == self.paragraphs[-1]:
                            ink.join(self.items[-1], sign)
                    x += width + gap
                y += step
            listed = marker and number + 1 < len(self.styles) and self.styles[number + 1].marker
            y += step // 10 if listed else step // 3
        y = stage.lines(len(self.parts), len(self.items), y, left, room, center)
        self.bar = c.create_rectangle(0, 0, 0, 0, fill="#35c46a", width=0)
        self.plate = c.create_rectangle(0, 0, 0, 0, fill="#a01919", width=0, state="hidden")
        self.note = c.create_text(0, 0, text="", font=alert, fill="white", anchor="w")
        self.corner = Corner(c)
        self.countdown = Countdown(c, self.h)
        self.length = y + 2 * self.h
        c.configure(scrollregion=(0, -self.h, self.w, y + self.h))
        self.shown = 0
        self.dim()
        self.y = self.target()

    def line(self, at: float | None = None) -> int:
        at = min(self.tracker.at if at is None else at, len(self.items) - 1)
        return max(0, bisect_right(self.lines, at, key=lambda line: line[0]) - 1)

    def target(self) -> float:
        """Top of the view."""
        if not self.lines:
            return -self.h
        # Steady: the average around the place, so that short lines, headings and notes do not make it lurch.
        near = [self.spot + n for n in range(-6, 7)] if self.pace.fixed else [self.tracker.at]
        return sum(map(self.height, near)) / len(near) - self.h * self.look["reading_line"] / 100

    def height(self, at: float) -> float:
        """Of a place in the text: it glides through a line as its words are said."""
        at = max(0, at)
        i = self.line(at)
        first, y = self.lines[i]
        after, below = self.lines[i + 1] if i + 1 < len(self.lines) else (len(self.items), y + self.step)
        done = (min(at, after) - first) / max(1, after - first)
        return y + (below - y) * done

    def dim(self) -> None:
        at = self.tracker.at
        self.notes.dim(at)
        for i in range(min(at, self.shown), max(at, self.shown)):
            self.ink.paint(self.items[i], style.SAID if i < at else self.fills[i], i < at)
        self.shown = at

    def scroll(self, seconds: float) -> None:
        """Steady scrolling: move on by this much time. A jump since the last call is the new place."""
        if int(self.spot) != self.tracker.at:
            self.spot = self.tracker.at
        if seconds and self.pace.fixed and self.tracker.at < len(self.tracker.words):
            self.spot = min(self.spot + seconds * self.pace.fixed, len(self.tracker.words))
            self.tracker.jump(int(self.spot))
            self.moved = time.monotonic()

    def tick(self) -> None:
        now = time.monotonic()
        step, self.then = now - self.then, now
        smooth = min(step, 0.25)  # After a hitch, go on from the same place.
        heard = None
        while not self.inbox.empty():
            kind, value = self.inbox.get()
            if kind == "words":
                heard = value
            elif kind == "level":
                self.level = value
            else:
                self.state = value
        if self.pace.fixed:  # The last messages of a microphone that is closing.
            heard, self.level, self.state = None, 0.0, ""
        if heard is not None:
            self.heard = heard
            if self.paused or self.wait:
                self.tracker.heard = self.tracker.ignore = len(heard)
            elif self.tracker.at != self.tracker.hear(heard):
                self.moved = time.monotonic()
            if self.take:
                self.take.hear(heard, self.tracker.at)
        if not self.pace.fixed:
            self.pace.hear(self.tracker.at, now)
        while not self.calls.empty():
            request, reply = self.calls.get()
            reply.put(self.answer(request))
        live = self.on.is_set() and not self.paused and not self.state
        if self.wait and live:
            self.wait = max(0.0, self.wait - smooth)
            if not self.wait:
                self.new_take()
        elif self.pace.fixed:
            self.scroll(smooth if live else 0)
        if self.on.is_set() and not self.paused and self.tracker.at < len(self.tracker.words):
            if self.spent is not None:
                self.spent += step
            elif self.moved > -math.inf:
                self.spent = 0.0
        if self.stale:
            self.stale = False
            self.lay_out()
        self.dim()
        gap = self.target() - self.y
        if self.pace.fixed:
            self.y += gap * (1 - math.exp(-smooth / 0.2))  # As below, at any frame rate.
        else:
            self.y += gap * 0.08 if abs(gap) > 0.5 else 0
        c, top = self.canvas, round(self.y)
        c.yview_moveto((top + self.h) / self.length)
        foot = top + self.h
        c.coords(self.bar, 0, foot - 6, self.w * self.level, foot)
        text = self.state or (
            "Paused" if self.paused else "" if self.items else "This script has no words yet"
        )
        c.itemconfigure(self.note, text=text)
        c.coords(self.note, self.EDGE, foot - 32)
        c.coords(self.plate, 0, foot - 58, self.w, foot - 6)
        c.itemconfigure(self.plate, state="normal" if text else "hidden")
        c.tag_raise(self.note)
        # On the half of the screen that the speaker does not read.
        side = 0.25 if self.look["reading_line"] > 50 else 0.75
        self.countdown.show(0 if text else math.ceil(self.wait), self.w // 2, top + round(self.h * side))
        clocks = [clock(self.spent or 0)] if self.look["timer"] == "show" else []
        clocks += [self.time_left()] if self.look["time_left"] == "show" else []
        left = "" if text else " · ".join(filter(None, clocks))
        first = self.lines[self.line()][0] if left else 0
        end = next((i for i, _ in self.lines if i > first), len(self.items))
        self.corner.show(left, self.w, foot - 8, self.items[first:end] if left else [])
        self.root.after(16, self.tick)

    def go(self, word: int) -> None:
        self.tracker.jump(word)
        self.pace.jump()
        if self.take:
            self.take.jump(self.tracker.at)

    def pause(self, paused: bool | None = None) -> None:
        """Pause or go on; without a value, the other of the two. A countdown starts over, as nobody reads yet."""
        self.paused = not self.paused if paused is None else paused
        if self.wait:
            self.start_countdown()
        self.pace.stop()
        if self.take:
            self.take.pause(self.paused)

    def start_countdown(self) -> None:
        length = self.look["countdown"]
        self.wait = 0.0 if length == "off" else float(length)

    def move_line(self, by: int) -> None:
        if self.lines:
            self.go(self.lines[max(0, min(self.line() + by, len(self.lines) - 1))][0])

    def move_part(self, by: int) -> None:
        self.move_among([first for first, _ in self.starts], by)

    def move_paragraph(self, by: int) -> None:
        self.move_among(self.paragraphs, by)

    def move_among(self, starts: list[int], by: int) -> None:
        """To the next start, or back to the start of this one, then of the one before."""
        at, starts = self.tracker.at, starts or [0]
        if by > 0:
            self.go(next((s for s in starts if s > at), starts[-1]))
        else:
            at -= round(2 * (self.pace.fixed or 0))  # The text moved on between two presses.
            self.go(next((s for s in reversed(starts) if s < at), 0))

    def resize(self, by: int) -> None:
        rule = SETTINGS["size"]
        self.change({"size": max(rule["min"], min(self.look["size"] + by, rule["max"]))})

    def click(self, event: tk.Event) -> None:
        self.root.focus_force()
        x, y = self.canvas.canvasx(event.x), self.canvas.canvasy(event.y)
        item = self.ink.owner.get(self.notes.closest(x, y))
        if item in self.items:
            self.go(self.items.index(item))

    # What the page and the commands ask for.

    def part(self) -> int:
        """Number of the part being read, from 1. 0 when the script has no parts."""
        return sum(first <= self.tracker.at for first, _ in self.starts)

    def reading(self) -> bool:
        return time.monotonic() - self.moved < 10

    def time_left(self) -> str:
        return self.pace.label(len(self.tracker.words) - self.tracker.at)

    def status(self) -> dict:
        at, number = self.tracker.at, self.part()
        words = " ".join(text for kind, text in self.parts if kind == "say").split()
        return {
            "on": self.on.is_set(),
            "elgato": {"plugged_in": elgato_plugged_in(), "screen_ready": ELGATO in (there := screens())},
            "shown_on": (
                next((n for n, a in there.items() if a == self.area), WINDOW) if self.on.is_set() else None
            ),
            "script": self.look["script"] or None,
            "part": {"number": number, "of": len(self.starts), "title": self.starts[number - 1][1]}
            if number
            else None,
            "word": at,
            "words": len(words),
            "next_words": " ".join(words[at : at + 8]),
            "seconds_left": round(self.pace.seconds(len(words) - at)) if words else None,
            "left_words": self.time_left(),
            "countdown": math.ceil(self.wait) or None,
            "seconds_read": None if self.spent is None else int(self.spent),
            "speed": self.look["speed"] if self.pace.fixed else None,
            "measured_speed": self.pace.measured(),
            "paused": self.paused,
            "reading_now": self.reading(),
            "mic_level": round(self.level, 2),
            "problem": self.state or None,
            "shortcuts": self.keys.listing(),
            "settings": {name: self.look[name] for name in SETTINGS},
            "phone": self.phone.state(),
        }

    def find(self, target: str) -> int:
        """First word of a part (by number or title words) or of a phrase, the next one after the current place first."""
        if target.isdigit():
            if not 1 <= int(target) <= len(self.starts):
                titles = [title for _, title in self.starts]
                raise Refused("part_not_found", f"There is no part {target}.", parts=titles)
            return self.starts[int(target) - 1][0]
        phrase = [p for w in target.split() if (p := plain(w))]

        def places(words: list[str]) -> list[int]:
            return [i for i in range(len(words)) if phrase and words[i : i + len(phrase)] == phrase]

        titled = [first for first, title in self.starts if places([plain(w) for w in title.split()])]
        found = titled or places(self.tracker.words)
        if not found:
            raise Refused(
                "phrase_not_found",
                "No part title or text has those words in that order. Copy them from the script, or give a part number.",
                phrase=target,
                script=self.look["script"],
            )
        return next((i for i in found if i > self.tracker.at), found[0])

    def answer(self, request: dict) -> dict:
        try:
            return {"ok": True, **self.do(**request)}
        except Refused as e:
            return e.answer
        except (TypeError, KeyError, OSError) as e:
            return {"ok": False, "reason": "failed", "message": f"{type(e).__name__}: {e}"}

    def do(self, command: str, force: bool = False, **given) -> dict:
        """Run one command. Every answer carries the new status, except lists and texts."""
        name = given.get("name")
        other = command in ("save", "rename", "delete") and str(name).lower() != self.look["script"].lower()
        if command in self.CAREFUL and self.reading() and not force and not other:
            raise Refused(
                "reading_now",
                "Someone is reading from the prompter, maybe in a recording. Ask them first, or wait until "
                "reading_now is false.",
                next=[{"run": "cuefollow status", "ready": True}],
            )
        extra: dict = {}
        match command:
            case "status" | "panel":
                pass
            case "settings":
                now = {name: {"now": self.look[name], **rule} for name, rule in SETTINGS.items()}
                now["font"]["choices"] = self.fonts
                now["mic"]["choices"] = [DEFAULT_MIC, *microphones()]
                now["screen"]["choices"] = [AUTO, *screens(), WINDOW]
                now["speech_model"]["choices"] = speech.choices(HOME)
                return {"settings": now}
            case "scripts":
                files = [SCRIPTS / f"{n}.md" for n in script_names()]
                return {
                    "folder": str(SCRIPTS),
                    "scripts": [
                        {
                            "name": f.stem,
                            "words": sum(len(t.split()) for k, t in read_script(read_file(f)) if k == "say"),
                            "changed": time.strftime("%Y-%m-%d %H:%M", time.localtime(f.stat().st_mtime)),
                            "on_prompter": self.on.is_set() and f.stem == self.look["script"],
                            "version": version(f),
                        }
                        for f in files
                    ],
                }
            case "takes" | "report":  # Long work: Door runs these outside the window's thread.
                off = self.look["last_take"] == "off"
                note = "Last take is off, so new readings are not saved. `cuefollow set last_take=on` turns it on."
                extra = {"warnings": [note]} if off else {}
                if command == "takes":
                    return {"takes": report.take_list(TAKES)} | extra
                found = report.take_report(TAKES, given.get("take"))
                if not found:
                    raise Refused(
                        "no_take",
                        note if off else "No such take. A take is kept once someone has read out loud.",
                        next=[{"run": "cuefollow takes"}],
                    )
                return found | extra
            case "read":
                file = script_file(given["name"])
                return {
                    "name": file.stem,
                    "file": str(file),
                    "version": version(file),
                    "text": read_file(file),
                }
            case "save":
                return write_script(
                    given["name"],
                    given["text"],
                    replace=given.get("replace", False),
                    seen=given.get("version"),
                    typing=given.get("typing", False),
                )
            case "rename":
                file, to = script_file(given["name"]), script_file(given["to"], new=True)
                if to.exists() and to != file and to.stem.lower() != file.stem.lower():
                    raise Refused("script_exists", f"A script named {to.stem} exists.")
                to = SCRIPTS / f"{given['to']}.md"
                file.rename(to)
                if self.look["script"] == file.stem:
                    self.remember(script=to.stem)
                return {"name": to.stem, "file": str(to)}
            case "delete":
                file = script_file(given["name"])
                copy = keep_old(file)
                file.unlink()
                if self.look["script"] == file.stem:
                    self.turn_off()
                    self.parts, self.styles, self.tracker, self.stale = [], [], Tracker([]), True
                    self.stage = {}
                    self.remember(script="")
                return {"deleted": file.stem, "previous": copy}
            case "on":
                wanted = given.get("script") or self.look["script"]
                if not wanted:
                    raise Refused("no_script", "Name the script to show.", scripts=script_names())
                file = script_file(wanted)
                if file.stem != self.look["script"] or version(file) != self.version:
                    self.load(file)
                if not self.on.is_set():
                    self.state, self.paused = "" if self.pace.fixed else "Loading…", False
                    self.spent = None
                    if self.pace.fixed and self.tracker.at == len(self.tracker.words):
                        self.tracker.jump(0)  # No voice will bring it back from the end.
                    self.start_countdown()
                    self.on.set()
                    self.new_take()
                    self.root.deiconify()
                if not self.area and self.look["screen"] != WINDOW:
                    extra["warnings"] = [
                        (
                            "That screen is not connected, so this is a window on the main screen. "
                            '`cuefollow settings` lists the screens; choose one with `cuefollow set "screen=NAME"`.'
                        )
                    ]
            case "off":
                self.turn_off()
            case "set":
                extra["changed"] = changed = self.change(given["values"])
                if changed:
                    extra["undo"] = "cuefollow set " + " ".join(
                        f'"{n}={c["from"]}"' for n, c in changed.items()
                    )
            case "speed":
                rule, now, own = SETTINGS["speed"], self.look["speed"], self.pace.measured()
                wanted = {"faster": now + 10, "slower": now - 10, "measured": own}[given["to"]]
                if wanted is None:
                    raise Refused(
                        "not_measured",
                        "Your own speed is not known yet. Read for about half a minute with scroll=voice first.",
                    )
                extra["changed"] = self.change({"speed": max(rule["min"], min(wanted, rule["max"]))})
            case "go":
                self.go(self.find(str(given["target"])))
            case "move":
                {"line": self.move_line, "paragraph": self.move_paragraph, "part": self.move_part}[
                    given["unit"]
                ](given["by"])
            case "back":
                {"paragraph": self.move_paragraph, "part": self.move_part}[given["unit"]](-1)
            case "pause" | "resume":
                self.pause(command == "pause")
            case "phone":
                if given.get("turn") == "on":
                    self.phone.on()
                elif given.get("turn") == "off":
                    self.phone.off()
                return {"phone": self.phone.look()}
            case "quit":
                self.root.after(200, self.root.destroy)
                return {"quit": True}
            case _:
                raise Refused("unknown_command", f"No command is named {command}.")
        return extra | self.status()


# --- The page and the commands: one JSON request each, answered by the window ---


class Door(BaseHTTPRequestHandler):
    app: Prompter

    def answer(self, code: int, body: bytes, kind: str) -> None:
        self.send_response(code)
        self.send_header("Content-Type", kind)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Frame-Options", "DENY")
        self.end_headers()
        self.wfile.write(body)

    def allowed(self) -> bool:
        """Only this PC's page and commands: other websites cannot send these headers."""
        return self.headers.get("Host") == f"127.0.0.1:{PORT}" and self.headers.get("Origin") in (None, URL)

    def do_GET(self) -> None:
        if not self.allowed() or self.path.split("?")[0] != "/":
            return self.answer(404, b"Not found", "text/plain")
        if not PAGE.is_file():
            return self.answer(500, b"The page is not built. Run pnpm build in page/.", "text/plain")
        return self.answer(200, PAGE.read_bytes(), "text/html; charset=utf-8")

    def do_POST(self) -> None:
        size = int(self.headers.get("Content-Length") or 0)
        right = self.headers.get("Content-Type") == "application/json" and size <= 2_000_000
        if not self.allowed() or not right or self.path != "/api":
            return self.answer(403, b"{}", "application/json")
        try:
            request = json.loads(self.rfile.read(size))
            assert isinstance(request, dict)
        except ValueError, AssertionError:
            return self.answer(400, b"{}", "application/json")
        if request.get("command") in ("takes", "report"):
            answer = self.app.answer(request)
        else:
            reply: queue.Queue = queue.Queue()
            self.app.calls.put((request, reply))
            answer = reply.get(timeout=20)
        return self.answer(200, json.dumps(answer).encode(), "application/json")

    def log_message(self, format: str, *args) -> None:
        pass


class Server(ThreadingHTTPServer):
    allow_reuse_address = False  # On Windows, reuse would let two prompters share the port.
    daemon_threads = True


def run() -> None:
    """The background program: window, microphone and page."""
    ctypes.windll.shcore.SetProcessDpiAwareness(2)
    server = Server(("127.0.0.1", PORT), Door)  # Fails when a prompter already runs.
    Door.app = app = Prompter()
    threading.Thread(target=server.serve_forever, daemon=True).start()
    app.root.mainloop()


def ask(command: str, **given) -> dict | None:
    """The background program's answer, or None when it does not run."""
    request = urllib.request.Request(
        f"{URL}/api", json.dumps({"command": command, **given}).encode(), {"Content-Type": "application/json"}
    )
    try:
        with urllib.request.build_opener(urllib.request.ProxyHandler({})).open(request, timeout=25) as reply:
            answer = json.load(reply)
    except TimeoutError as e:
        raise Refused("no_answer", "The prompter runs but did not answer.", log=str(LOG)) from e
    except OSError:
        return None
    if not answer.pop("ok"):
        raise Refused(**answer)
    return {"ok": True, **answer}


def me() -> list[str]:
    """The start of a command line that runs this program."""
    return [sys.executable, "-m", "cuefollow"]


def start() -> None:
    """Run the background program and wait until it answers."""
    HOME.mkdir(parents=True, exist_ok=True)
    with LOG.open("w", encoding="utf-8") as log:
        process = subprocess.Popen(
            [*me(), "run"],
            stdin=subprocess.DEVNULL,
            stdout=log,
            stderr=log,
            cwd=HOME,
            creationflags=subprocess.CREATE_NO_WINDOW | subprocess.CREATE_NEW_PROCESS_GROUP,
        )
    deadline = time.monotonic() + 20
    while time.monotonic() < deadline:
        if ask("status"):
            return
        if process.poll() is not None:
            break
        time.sleep(0.2)
    raise Refused("start_failed", "The prompter did not start. The log has the cause.", log=str(LOG))


def doctor() -> dict:
    """Is everything there to read a script? Listens to the microphone for a second; keeps nothing.

    Steady scrolling needs no speech model and no microphone, so they are not tried then.
    """
    from cuefollow import __version__

    # As in the background program. Without it, a scaled screen gets another size, so a name `set` refuses.
    ctypes.windll.shcore.SetProcessDpiAwareness(2)
    todo: list[str] = []
    look = load_settings()
    steady, model = look["scroll"] == "steady", None
    try:
        if not steady:
            model, engine = speech.load(look["speech_model"], HOME)
            engine.push(bytes(4 * RATE))
    except (OSError, RuntimeError) as e:
        model = None
        todo.append(f"The speech model does not load. {e}")
    mics, there = microphones(), named_monitors()
    level = None
    try:
        if not steady:
            sd = sound()
            try:
                with sd.RawInputStream(RATE, RATE, mics.get(look["mic"]), 1, "float32") as stream:
                    level = round(loudness(bytes(stream.read(RATE)[0])), 2)
            except sd.PortAudioError as e:
                raise ValueError(
                    f"Connect one, or allow it in Windows Settings > Privacy & security. {e}"
                ) from e
            if not level:
                todo.append(
                    "The microphone gives no sound at all. Check its mute button, and Windows Settings > Privacy & "
                    "security > Microphone > Let desktop apps access your microphone."
                )
    except ValueError as e:
        todo.append(f"No microphone. {e}")
    plugged = elgato_plugged_in()
    if ELGATO not in there and look["screen"] in (AUTO, ELGATO):
        todo.append(
            "The Elgato Prompter is plugged in but is not a screen. In Elgato Studio, select the Prompter and "
            "switch it to Display mode. In the older Camera Hub: Prompter > Content > Type > Display. If it is a "
            'screen under another name: `cuefollow set "screen=NAME"`, with that name from `screen.choices`.'
            if plugged
            else "No Elgato Prompter found, so the text opens in a window. For another screen: "
            '`cuefollow set "screen=NAME"`, with a name from `screen.choices`. CueFollow does not recognize a '
            "Prompter XL by itself yet. Switch it to Display mode in Elgato Studio, then choose the 1920x1080 "
            "screen that leaves `screen.choices` when you unplug it. Please send us `ids`, read while it is "
            "plugged in: https://github.com/Today20092/cuefollow/issues"
        )
    return {
        "ok": True,
        "ready": steady or bool(model and level),
        "to_do": todo,
        "version": __version__,
        "model": model,
        "mic": {"now": look["mic"], "level": level, "choices": [DEFAULT_MIC, *mics]},
        "screen": {"now": look["screen"], "choices": [AUTO, *there, WINDOW]},
        "elgato": {"plugged_in": plugged, "screen_ready": ELGATO in there},
        "ids": {
            "screens": {name: panel for name, (panel, _) in there.items()},
            # Made by DisplayLink (17E9), which Prompters use, or by Elgato (0FD9).
            "usb": sorted(i for i in usb_ids() if i.startswith(("VID_17E9", "VID_0FD9"))),
        },
        "folder": str(HOME),
    }


def make_shortcut() -> dict:
    """Icons on the desktop and in the Start menu that open the control page."""
    program, *rest = me()
    quiet = Path(program).with_name("pythonw.exe")  # Without a console window.
    program = str(quiet) if quiet.is_file() else program
    script = (
        "$s = New-Object -ComObject WScript.Shell; 'Desktop', 'Programs' | ForEach-Object { "
        "$l = $s.CreateShortcut((Join-Path $s.SpecialFolders.Item($_) 'CueFollow.lnk')); "
        "$l.TargetPath = $env:CF_PROGRAM; $l.Arguments = $env:CF_ARGS; $l.WindowStyle = 7; $l.Save(); $l.FullName }"
    )
    done = subprocess.run(
        ["powershell", "-NoProfile", "-Command", script],
        check=False,
        capture_output=True,
        text=True,
        timeout=60,
        env=os.environ | {"CF_PROGRAM": program, "CF_ARGS": " ".join([*rest, "panel"])},
        creationflags=subprocess.CREATE_NO_WINDOW,
    )
    if done.returncode or not done.stdout.strip():
        raise Refused("failed", f"Windows did not make the shortcut. {done.stderr.strip()[:300]}")
    return {"ok": True, "shortcuts": done.stdout.split("\n")[:-1]}


def run_command(a: argparse.Namespace) -> dict:
    if a.command == "doctor":
        return doctor()
    if a.command == "shortcut":
        return make_shortcut()
    given = {k: v for k, v in vars(a).items() if k != "command"}
    if a.command == "save":
        file = given.pop("file")
        given["text"] = sys.stdin.buffer.read().decode("utf-8-sig") if str(file) == "-" else read_file(file)
    if a.command == "set":
        values = {}
        for pair in a.values:
            name, equals, value = pair.partition("=")
            if not equals:
                raise Refused("bad_value", f"Write {pair} as name=value, such as size=60.", got=pair)
            values[name] = SETTINGS[name]["default"] if value == "default" and name in SETTINGS else value
        given["values"] = values
    if a.command == "quit":
        return ask("quit", **given) or {"ok": True, "quit": True}
    if not ask("status"):
        start()
    answer = ask(a.command, **given)
    deadline = time.monotonic() + 15
    while a.command == "on" and answer and answer["problem"] == "Loading…" and time.monotonic() < deadline:
        time.sleep(0.2)
        answer |= ask("status") or {}
    if not answer:
        raise Refused("no_answer", "The prompter stopped. The log has the cause.", log=str(LOG))
    if a.command == "settings":
        fonts = answer["settings"]["font"].pop("choices")
        answer["settings"]["font"]["choices"] = (
            f"any of {len(fonts)} installed fonts; a wrong name returns the closest"
        )
    if a.command == "phone" and a.turn == "on":
        deadline = time.monotonic() + 10
        while answer["phone"]["problem"] == "Getting ready…" and time.monotonic() < deadline:
            time.sleep(0.2)
            answer |= ask("phone") or {}
    if a.command == "panel":
        webbrowser.open(URL)
        return {"ok": True, "url": URL}
    return answer


class Parser(argparse.ArgumentParser):
    def error(self, message: str) -> NoReturn:
        raise Refused("usage", message, usage=self.format_usage().strip())


def parser() -> Parser:
    top = Parser(
        prog="cuefollow",
        description='A teleprompter that follows your voice. Example: cuefollow on "My talk"',
        epilog="Each command prints one JSON document: the result on stdout, or an error with a `reason` "
        "on stderr. Exit codes: 0 done, 1 refused, 2 wrong usage. The background program starts by itself.",
    )
    sub = top.add_subparsers(dest="command", required=True, metavar="COMMAND")

    def add(name: str, text: str, careful: bool = False) -> argparse.ArgumentParser:
        p = sub.add_parser(name, help=text, description=text)
        if careful:
            p.add_argument("--force", action="store_true", help="also while someone is reading")
        return p

    add("doctor", "Check the speech model, microphone and screen. `to_do` says what to fix. Start here.")
    add("shortcut", "Put a CueFollow icon on the desktop and in the Start menu.")
    add("status", "On or off, the Elgato, the script and place in it, problems, settings.")
    p = add("on", "Turn the prompter on, with a script. Waits until it listens.", careful=True)
    p.add_argument("script", nargs="?", help="script name (default: the last one)")
    add("off", "Turn the prompter and its microphone off.", careful=True)
    add("scripts", "List the scripts and their folder.")
    add("takes", "List the readings that were recorded, newest first.")
    p = add("report", "What to record again after a reading, sentence by sentence.")
    p.add_argument("take", nargs="?", help="a name from `cuefollow takes` (default: the newest)")
    p = add("read", "Print a script's text.")
    p.add_argument("name")
    p = add("save", "Save a script from a file. Example: cuefollow save Intro intro.md", careful=True)
    p.add_argument("name")
    p.add_argument("file", type=Path, help="a UTF-8 text file, or - for stdin")
    p.add_argument("--replace", action="store_true", help="replace a script that exists; the old one is kept")
    p = add("rename", "Rename a script.", careful=True)
    p.add_argument("name")
    p.add_argument("to")
    p = add("delete", "Delete a script. A copy is kept.", careful=True)
    p.add_argument("name")
    p = add("set", "Change and save settings. Example: cuefollow set size=64 width=70 font=Georgia")
    p.add_argument(
        "values", nargs="+", metavar="NAME=VALUE", help=", ".join(SETTINGS) + "; `default` resets one"
    )
    add("settings", "List every setting with its value, limits, unit and default.")
    p = add(
        "go",
        'Move to a part (number or words of its title) or a phrase. Examples: cuefollow go 3, cuefollow go "favorite part"',
        careful=True,
    )
    p.add_argument("target", help="part number, or words copied from the script")
    p = add("back", "Go back to the start of this paragraph or part, or of the one before.", careful=True)
    p.add_argument("unit", choices=["paragraph", "part"], nargs="?", default="paragraph")
    add("pause", "Stop the text, and a countdown.", careful=True)
    add("resume", "Go on after a pause. A countdown starts over.")
    p = add("speed", "Steady scrolling: 10 words a minute faster or slower, or your own measured speed.")
    p.add_argument("to", choices=["faster", "slower", "measured"])
    add("panel", "Open the control page in the browser.")
    p = add("phone", "Control the prompter from a phone on Tailscale: prints the secret link. `off` ends it.")
    p.add_argument("turn", nargs="?", choices=["on", "off"], default="on", help="off also forgets the key")
    add("quit", "End the background program. `off` is enough after a recording.", careful=True)
    return top


def main() -> int:
    if sys.argv[1:] == ["run"]:
        run()
        return 0
    if isinstance(sys.stdout, io.TextIOWrapper):
        sys.stdout.reconfigure(encoding="utf-8")
    try:
        asked = sys.argv[1:] or ["panel"]  # A double click opens the page.
        print(json.dumps(run_command(parser().parse_args(asked)), ensure_ascii=False))
    except Refused as e:
        print(json.dumps(e.answer), file=sys.stderr)
        return 2 if e.answer["reason"] == "usage" else 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
