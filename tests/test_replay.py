"""Run: uv run tests/test_replay.py

Replays every take in tests/takes/ and fails when the text ends somewhere else than expected.
"""

import math
import queue
import tempfile
from pathlib import Path
from unittest import mock

from cuefollow.prompter import Prompter
from cuefollow.replay import KEPT, cut, report, script_words, simulate
from cuefollow.takes import Recorder, read_take
from cuefollow.tracker import Tracker

# The copy of Prompter.tick in replay.py gives the same places as the real tick, go and pause.
TEXT: str = (
    "Red foxes sleep under the old wooden bridge. Every morning the baker counts his loaves twice. "
    "Nobody remembers who painted the lighthouse green. My sister keeps seventeen postcards in a tin box."
)
clock = [1000.0]
with (
    tempfile.TemporaryDirectory() as folder,
    mock.patch("cuefollow.takes.time.time", lambda: clock[0]),
):
    app = mock.MagicMock(paused=False, stale=False, y=0.0, length=1, h=600, w=1024, level=0.0, state="")
    app.inbox, app.calls = queue.Queue(), queue.Queue()
    app.target.return_value = 0.0
    app.then, app.wait, app.spent, app.pace.fixed = 0.0, 0.0, 0.0, None  # Voice, without a countdown.
    app.look = {"reading_line": 36, "timer": "hide", "time_left": "hide"}
    app.tracker = Tracker([str(w) for w in TEXT.split()])
    app.take = Recorder(Path(folder), "Fox", TEXT, 0, [])
    heard: list[str] = []

    def talk(words: str) -> None:
        for word in words.split():
            heard.append(word)
            for _ in range(3):  # The model answers more often than the words change.
                clock[0] += 0.1
                app.inbox.put(("words", list(heard)))
                Prompter.tick(app)

    talk("red foxes sleep under the old wooden bridge every morning")
    Prompter.pause(app, True)
    talk("wait the kettle is boiling")
    Prompter.pause(app, False)
    talk("the baker counts his loaves twice")
    Prompter.go(app, 24)
    talk("nobody remembers who painted the lighthouse")
    header, events = read_take(app.take.file)
    result = report(header, events)
    assert result["first_difference"] is None and result["end_matches"], result
    assert [s["kind"] for s in result["trouble"]] == ["correction"], result

    # A cut from any moment replays like the whole take.
    whole = [s["replayed"] for s in simulate(header, events)[0]]
    for first, event in enumerate(events):
        part = cut(header, events, event["t"], math.inf, "painted the lighthouse")
        assert [s["replayed"] for s in simulate(*part)[0]] == whole[first:], f"cut at {event['t']}"

# Trouble spots, on made-up recordings: a leap that is soon undone, and a text that stands still.
head = {"script": "Fox", "text": TEXT, "at": 0}


def heard_at(t: float, start: int, words: str, at: int) -> dict:
    return {"t": t, "from": start, "words": words.split(), "at": at}


leap = [
    heard_at(1, 0, "red foxes sleep", 3),
    heard_at(2, 3, "um", 20),
    heard_at(3, 4, "under the", 5),
]
assert [(s["kind"], s["to_word"]) for s in report(head, leap)["trouble"]] == [("leap_undone", 20)]
stuck = [heard_at(1, 0, "nobody remembers who painted the lighthouse green", 0)]
assert [s["kind"] for s in report(head, stuck)["trouble"]] == ["stalled"]
on = [
    heard_at(1, 0, "red", 20),
    heard_at(2, 1, "um", 3),
    heard_at(3, 2, "under", 9),
    heard_at(4, 3, "the", 13),
]
assert [s["t"] for s in report(head, on)["trouble"]] == [1], "reading on after a leap back does not undo it"

# The kept takes.
failed = []
takes = sorted(KEPT.glob("*.jsonl"))
assert takes, f"No takes in {KEPT}"
for file in takes:
    header, events = read_take(file)
    result, words = report(header, events), script_words(header)
    if not result.get("expect", {}).get("ok"):
        got, differs = result["end"]["replayed"], result["first_difference"]
        failed.append(
            f'{file.name}: the text ends at word {got}, before "{" ".join(words[got : got + 5])}". '
            f'Expected word {header.get("expect")}, just after "{header.get("expect_words")}".'
            + (f" First differs from the recording at {differs['t']} s." if differs else "")
        )
assert not failed, "\n".join(failed)
print(f"ok, {len(takes)} takes")
