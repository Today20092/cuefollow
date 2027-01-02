"""Run: uv run tests/test_steady.py

The countdown, the session timer and steady scrolling, in the real window, with a clock the test moves.
"""

import ctypes
import itertools
import json
import os
import queue
import shutil
import sys
import threading
import time
from types import SimpleNamespace
from unittest import mock

os.environ["CUEFOLLOW_TEST"] = "47921"
from cuefollow import prompter
from cuefollow.pace import Pace, clock
from cuefollow.prompter import Prompter
from cuefollow.remote import ALLOWED, SHOWN
from cuefollow.replay import simulate
from cuefollow.takes import read_take, take_files

shutil.rmtree(prompter.HOME, ignore_errors=True)
prompter.SCRIPTS.mkdir(parents=True)
TEXT = (
    "## One\n\n[Smile]\n\n" + "These are words to say slowly and clearly. " * 10 + "\n\n"
    "Yes.\n\n## Two\n\n[Look up] " + "More words [breathe] for the second part. " * 10 + "\n\nBye now.\n"
)
(prompter.SCRIPTS / "Talk.md").write_text(TEXT, encoding="utf-8")
SAY = TEXT.replace("[Smile]", "").replace("[Look up]", "").replace("[breathe]", "")
COUNT = len([w for line in SAY.splitlines() if not line.startswith("#") for w in line.split()])

clock_now = 1000.0
mic_opened: list[str] = []
real_listen, real_microphones = prompter.listen, prompter.microphones


class Mic:
    """Fails the test when anything opens it."""

    PortAudioError = OSError

    def RawInputStream(self, *_, **__):
        mic_opened.append("mic")
        raise OSError("no microphone here")


def no_model(*_):
    mic_opened.append("model")
    raise RuntimeError("no model here")


for patch in (
    mock.patch.object(ctypes, "windll", mock.MagicMock(), create=True),
    mock.patch.object(prompter, "screens", dict),
    mock.patch.object(prompter, "elgato_plugged_in", lambda: False),
    mock.patch.object(prompter, "microphones", dict),
    mock.patch.object(prompter, "listen", lambda _app: None),
    mock.patch.object(prompter, "Shortcuts", lambda *_: SimpleNamespace(start=lambda: None, listing=list)),
    mock.patch.object(prompter.speech, "load", no_model),
    mock.patch.dict(sys.modules, sounddevice=Mic()),
    mock.patch.object(prompter.time, "monotonic", lambda: clock_now),
):
    patch.start()

app = Prompter()
mock.patch.object(app.root, "after").start()  # The test does every tick.


def run(seconds: float, frame: float = 1 / 64) -> None:
    """Let the time go by, one tick for each frame."""
    global clock_now
    for _ in range(round(seconds / frame)):
        clock_now += frame
        app.tick()


def do(command: str, **given) -> dict:
    """As the page does it."""
    answer = app.answer({"command": command, "force": True, **given})
    assert answer["ok"], answer
    return answer


def at() -> int:
    return app.tracker.at


def takes() -> int:
    return len(list(prompter.TAKES.glob("*.jsonl")))


def near(a: float, b: float, by: float) -> bool:
    return abs(a - b) <= by


def number() -> str:
    """The countdown on the window."""
    c = app.canvas
    hidden = c.itemcget(app.countdown.text, "state") == "hidden"
    return "" if hidden else c.itemcget(app.countdown.text, "text")


def corner() -> str:
    c = app.canvas
    return "" if c.itemcget(app.corner.text, "state") == "hidden" else c.itemcget(app.corner.text, "text")


# As before for who changes nothing: voice, no countdown, no timer.
new = {name: prompter.SETTINGS[name]["default"] for name in ("countdown", "timer", "scroll", "speed")}
assert new == {"countdown": "off", "timer": "hide", "scroll": "voice", "speed": 150}
now = do("on", script="Talk")
assert now["problem"] == "Loading…" and now["countdown"] is None and now["seconds_read"] is None
assert now["speed"] is None and now["measured_speed"] is None
app.inbox.put(("state", ""))
run(5)
assert at() == 0 and do("status")["seconds_read"] is None, "nobody has read yet"
app.inbox.put(("words", ["These", "are", "words", "to", "say"]))
run(3)
assert at() == 5 and do("status")["seconds_read"] == 2 and takes() == 1
do("off")

# Countdown before the voice: it waits for the microphone, and words said during it do not count.
do("set", values={"countdown": "3", "timer": "show"})
assert do("on")["countdown"] == 3
do("go", target="1")
run(2)
assert do("status")["countdown"] == 3 and number() == "", "still loading"
app.inbox.put(("state", ""))
run(1.5)
assert do("status")["countdown"] == 2 and number() == "2" and not app.reading()
app.inbox.put(("words", ["These", "are", "words", "to", "say"]))
run(0.5)
assert at() == 0 and app.take is None
run(1.5)
assert do("status")["countdown"] is None and number() == "" and at() == 0
assert app.take is not None, "the countdown is over, so the reading is recorded"
app.inbox.put(("words", ["These", "are", "words", "to", "say", "These", "are", "words"]))
run(0.1)
assert at() == 3
# Continue has no countdown.
do("pause")
assert do("resume")["countdown"] is None
do("off")

# Pause in the countdown stops it, and Continue starts it over. Off ends it. Neither needs --force.
do("set", values={"scroll": "steady", "speed": 120})
kept = takes()
assert do("on")["problem"] is None, "nothing to load"
do("go", target="1")
run(2)
assert app.answer({"command": "pause"})["countdown"] == 3
run(10)
assert at() == 0 and number() == ""
do("resume")
run(1)
assert number() in ("2", "3") and at() == 0
assert app.answer({"command": "off"})["countdown"] is None
run(5)
assert at() == 0 and do("status")["seconds_read"] is None
do("on")
do("set", values={"scroll": "voice"})
run(1)
do("set", values={"scroll": "steady"})
run(3)
assert at() in (1, 2), at()
do("off")

# The speed is the same at any frame rate, and so is the height of the text.
do("set", values={"countdown": "off"})
heights = []
for frame in (1 / 144, 1 / 60, 1 / 20):
    do("on")
    do("go", target="1")
    run(0.1, frame)
    do("go", target="1")
    app.spot = 0.0
    run(20, frame)
    assert near(app.spot, 40, 0.2), (frame, app.spot)
    heights.append(app.y)
    do("off")
assert max(heights) - min(heights) < 3, heights

# Smooth: always forward and never a lurch, over short lines, headings and notes.
do("on")
do("go", target="1")
run(2)
ys = [app.y]
while at() < COUNT - 1:
    run(1 / 64)
    ys.append(app.y)
steps = [(b - a) * 64 for a, b in itertools.pairwise(ys)]
usual = sum(steps) / len(steps)
assert min(steps) >= 0 and max(steps) < 4 * usual, (min(steps), usual, max(steps))
assert max(abs(b - a) for a, b in itertools.pairwise(steps)) < usual / 2

# The end of the script: it stops there, so does the timer, and the prompter is free again.
run(3)
assert at() == COUNT == len(app.tracker.words) and do("status")["left_words"] == ""
spent = do("status")["seconds_read"]
y = app.y
run(20)
assert do("status")["seconds_read"] == spent and near(app.y, y, 1) and not app.reading()
assert corner() == clock(spent)
do("move", unit="line", by=-10_000)
run(5)
assert near(app.spot, 10, 0.2), "start over goes on from the top"
assert near(do("status")["seconds_read"], spent + 5, 1)
do("off")
assert do("status")["seconds_read"] >= spent, "it stays until the next start"
do("on")
do("go", target="Bye now")
run(5)
assert at() == COUNT
do("off")
assert do("on")["word"] == 0, "turned on at the end, it starts from the top"
do("off")

# Pause, continue, jumps and speed.
do("on")
assert do("status")["seconds_read"] is None
run(10)
assert near(app.spot, at(), 1) and near(do("status")["seconds_read"], 10, 1)
assert app.answer({"command": "off"})["reason"] == "reading_now"
do("pause")
spot, y = app.spot, None
run(30)
assert app.spot == spot and near(do("status")["seconds_read"], 10, 1)
do("resume")
run(5)
assert near(app.spot, spot + 10, 0.2) and near(do("status")["seconds_read"], 15, 1)
two = app.starts[1][0]
do("go", target="Two")
assert at() == two
run(3)
assert near(app.spot, two + 6, 0.2)
do("back", unit="part")
assert at() == two
run(1)
do("back", unit="part")
assert at() == 0, "a second press goes to the part before, although the text moved on"
do("go", target="Two")
run(1)
assert do("speed", to="faster")["speed"] == 130 and not app.stale, "no redraw under a reader"
spot = app.spot
run(6)
assert near(app.spot, spot + 13, 0.3)
assert do("speed", to="slower")["changed"] == {"speed": {"from": 130, "to": 120}}
do("set", values={"speed": 295})
assert do("speed", to="faster")["speed"] == 300 and not do("speed", to="faster")["changed"]
do("set", values={"speed": 120})
assert near(do("status")["seconds_left"], (COUNT - at()) / 2, 1)
# A hitch of the computer does not skip text, and an edit keeps the place.
spot = app.spot
run(30, 30)
assert app.spot - spot < 1
(prompter.SCRIPTS / "Talk.md").write_text("New first words.\n\n" + TEXT, encoding="utf-8")
before = at()
app.load(prompter.SCRIPTS / "Talk.md")
run(1)
assert near(at(), before + 3 + 2, 1)

# No take, no report and no measured speed come from it.
assert app.take is None and takes() == kept and app.pace.measured() is None and app.pace.words < 20
assert app.answer({"command": "speed", "to": "measured"})["reason"] == "not_measured"
app.pace.words, app.pace.time = 100, 40.0
assert do("status")["measured_speed"] == 150 and do("speed", to="measured")["speed"] == 150
# Back to the voice: a new take begins.
assert do("set", values={"scroll": "voice"})["speed"] is None and app.take
assert not any("paused" in e for e in app.take.waiting)
do("set", values={"scroll": "steady"})
do("pause")
do("set", values={"scroll": "voice"})
assert app.take.waiting[-1]["paused"], "words said during the pause stay out of the report"
do("off")

# The timer stands beside the time left; each can be hidden.
do("set", values={"scroll": "steady", "speed": 60})
do("on")
do("go", target="1")
run(65.5)
assert corner() == "1:05 · about 1 min left", corner()
do("set", values={"timer": "hide"})
run(0.1)
assert corner() == "about 1 min left"
do("off")

# The jump rules of the tracker, with the countdown, steady scrolling and the Last take switch.
LINES = (
    "Spread the legs wide, lock every clamp, and hang a sandbag from the middle hook.",
    "Trim the wick with scissors, pour paraffin slowly, and wipe away each spill.",
    "Write one honest sentence each morning, then draw a small square beside it.",
    "Oil the chain after rain, pump both tyres, and tighten the loose saddle bolt.",
    "Rub old newspaper over the glass until the last streak has disappeared.",
    "Plant garlic along the fence because the rabbits cannot stand its smell.",
)
ends = list(itertools.accumulate(len(line.split()) for line in LINES))
said: list[str] = []


def say(words: str) -> None:
    for word in words.split():
        said.append(word)
        app.inbox.put(("words", list(said)))
        run(1 / 64)


do("set", values={"scroll": "voice", "countdown": "3"})
do("save", name="Lines", text="\n\n".join(LINES))
do("on", script="Lines")
app.inbox.put(("state", ""))
run(1)
say(LINES[5].rsplit(" ", 1)[0])
run(3)
say("smell.")
assert at() == 0, "words of the countdown prove no jump"
say(LINES[0])
assert at() == ends[0]
say(LINES[5])
assert at() == ends[5]
# Steady and back: the new words start from nothing, while the tracker has counted more.
do("set", values={"scroll": "steady"})
do("go", target="Spread the legs")
run(1)
do("set", values={"scroll": "voice"})
app.inbox.put(("state", ""))
said.clear()
do("go", target="Trim the wick")
say(LINES[1])
assert at() == ends[1]
say(LINES[4])
assert at() == ends[4]
# The switch changes what is saved, not where the text goes. A take from the middle replays the same.
do("set", values={"last_take": "off"})
say(LINES[0])
assert at() == ends[0] and app.take is None
time.sleep(1.1)  # A take is named after its second.
do("set", values={"last_take": "on"})
say(f"{LINES[1]} {LINES[5]}")
assert at() == ends[5]
header, events = read_take(take_files(prompter.TAKES, "Lines")[0])
assert simulate(header, events)[1].at == at()
do("off")
do("set", values={"scroll": "steady", "countdown": "off"})

# A script without words, and a deleted one.
do("save", name="Empty", text="[only a note]")
do("on", script="Empty")
run(1)
assert at() == 0 and do("status")["seconds_read"] is None
do("delete", name="Empty")
run(1)

# The microphone thread leaves the microphone and the model alone, also when doctor looks.
mock.patch.stopall()
with (
    mock.patch.object(prompter.speech, "load", no_model),
    mock.patch.object(prompter, "microphones", dict),
    mock.patch.object(prompter, "named_monitors", dict),
    mock.patch.object(prompter, "usb_ids", set),
    mock.patch.object(ctypes, "windll", mock.MagicMock(), create=True),
    mock.patch.dict(sys.modules, sounddevice=Mic()),
):
    fake = SimpleNamespace(on=threading.Event(), inbox=queue.Queue(), look=dict(app.look))
    fake.on.set()
    threading.Thread(target=real_listen, args=(fake,), daemon=True).start()
    time.sleep(0.3)
    assert json.loads(prompter.SAVED.read_text(encoding="utf-8"))["scroll"] == "steady"
    assert prompter.doctor()["ready"]
    assert mic_opened == [] and fake.inbox.empty()

    # Sound that does not start: the import of sounddevice fails, with an error of its own.
    broken = prompter.HOME / "broken"
    broken.mkdir()
    (broken / "sounddevice.py").write_text(
        "class PortAudioError(Exception): ...\nraise PortAudioError('host error')", encoding="utf-8"
    )
    del sys.modules["sounddevice"]
    sys.path.insert(0, str(broken))
    mock.patch.object(prompter, "microphones", real_microphones).start()
    assert app.answer({"command": "settings"})["settings"]["mic"]["choices"] == [prompter.DEFAULT_MIC]
    assert prompter.doctor()["ready"], "steady scrolling needs no sound"
    time.sleep(0.2)
    assert fake.inbox.empty()
    fake.look["scroll"] = "voice"
    kind, problem = fake.inbox.get(timeout=2)
    assert kind == "state" and problem.startswith("No microphone.") and "host error" in problem
    prompter.SAVED.write_text('{"scroll": "voice"}', encoding="utf-8")
    checked = prompter.doctor()
    assert not checked["ready"] and any("host error" in todo for todo in checked["to_do"])

    # It works again, and then breaks while the prompter listens: each time it tries once more.
    class Flaky(Mic):
        class PortAudioError(Exception): ...

        def fail(self, *_, **__):
            raise self.PortAudioError("gone")

        query_devices = RawInputStream = _terminate = _initialize = fail

    sys.path.remove(str(broken))
    sys.modules["sounddevice"] = Flaky()
    mock.patch.object(prompter.speech, "load", lambda *_: ("", mock.MagicMock())).start()
    for _ in range(2):
        while fake.inbox.get(timeout=4) != ("state", "No microphone. gone"):
            pass
    fake.on.clear()

p = Pace()
p.fixed = 2.0
assert p.label(600) == "about 5 min left" and p.measured() is None
assert clock(0) == "0:00" and clock(3725.9) == "62:05"
assert ALLOWED["speed"] == [{"to": "faster"}, {"to": "slower"}] and "speed" in SHOWN
app.root.destroy()
shutil.rmtree(prompter.HOME, ignore_errors=True)
print("ok")
