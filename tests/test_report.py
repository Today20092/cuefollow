"""Run: uv run tests/test_report.py"""

import tempfile
from pathlib import Path

from cuefollow.report import report, take_list, take_report
from cuefollow.takes import Recorder, read_take

ONE = "Today I will show you the new editing workflow."
TWO = "It saves about three hours on every single video."
THREE = "First you record the podcast with two microphones."
FOUR = "Then the program finds which person is talking."
SCRIPT = f"# T\n\n## Intro\n\n{ONE} {TWO}\n\n[Press 2.]\n\n{THREE}\n{FOUR}\n"


def take(*said: str | int, at: int = 0) -> dict:
    """The report of a take in which these were said, one word per half second. A number is a manual jump."""
    events, heard, t = [], [], 0.0
    for item in said:
        if isinstance(item, int):
            events.append({"t": t, "jump": item})
            continue
        for word in item.split():
            t += 0.5
            events.append({"t": t, "from": len(heard), "words": [word], "at": 0})
            heard.append(word)
    return report({"script": "T", "text": SCRIPT, "started": 1_700_000_000, "at": at}, events)


def kinds(r: dict) -> list[tuple[int, str]]:
    return [(line["sentence"], line["kind"]) for line in r["lines"]]


# A perfect reading, also with words the recogniser only nearly got.
r = take(ONE, TWO, THREE, FOUR)
assert (r["fine"], r["again"], r["lines"]) == (4, 0, [])
r = take(ONE.replace("show", "shows"), TWO.replace("about", "a bout"), THREE.replace("the ", ""), FOUR)
assert r["lines"] == [], r

# Skipped.
r = take(ONE, THREE, FOUR)
assert kinds(r) == [(2, "skipped")] and r["again"] == 1 and r["lines"][0]["text"] == TWO, r

# Changed: other words, with the time it was said.
r = take(ONE, "It saves about ten minutes on every single video.", THREE, FOUR)
assert kinds(r) == [(2, "changed")], r
line = r["lines"][0]
assert line["heard"] == "it saves about ten minutes on every single video", line
assert line["start"]["seconds"] == 5.0 and line["end"]["seconds"] == 9.0, line
assert len(line["start"]["clock"]) == 8

# Added and missing words, also at the end of a line.
assert kinds(take(ONE, TWO, "First you record the whole long podcast with two microphones.", FOUR)) == [
    (3, "changed")
]
assert kinds(take(ONE, TWO, THREE, "Then the program finds which person is.")) == [(4, "changed")]

# Said three times, one cut off: keep the last complete one.
r = take(ONE, TWO, "First you record the", THREE, THREE, FOUR)
assert kinds(r) == [(3, "repeated")] and r["again"] == 0 and r["fine"] == 3, r
tries = r["lines"][0]["attempts"]
assert [(t["complete"], t["keep"]) for t in tries] == [(False, False), (True, False), (True, True)], tries
assert tries[0]["start"]["seconds"] < tries[0]["end"]["seconds"] < tries[1]["start"]["seconds"]

# Stopped early: one entry for the rest.
r = take(ONE, TWO)
assert kinds(r) == [(3, "not_reached")] and r["lines"][0]["left"] == 2 and r["again"] == 0, r

# Talk that is not in the script, between lines and inside one.
aside = "hold on let me drink some water and check that the camera is still running okay"
assert take(ONE, aside, TWO, THREE, "um sorry", FOUR, "that is it")["lines"] == []
assert take("okay are we recording", ONE, TWO, aside, THREE, FOUR)["lines"] == []
assert take(ONE, TWO, "First you record the podcast", aside, "with two microphones.", FOUR)["lines"] == []

# Moved by hand (script word 9 starts the second sentence).
r = take(ONE, TWO, THREE, 9, TWO, THREE, FOUR)
assert kinds(r) == [(2, "repeated"), (3, "repeated")] and r["again"] == 0, r
# A take that began further on does not report the lines before it.
assert take(THREE, FOUR, at=18)["lines"] == []

# The recogniser revises its last words, and starts over when the microphone changes.
text = f"{ONE} {TWO}"
meta = {"script": "T", "text": text, "started": 1_700_000_000, "at": 0}
first = ONE.split()
events = [
    {"t": 1.0, "from": 0, "words": [*first[:4], "shoe", "ewe"], "at": 4},
    {"t": 2.0, "from": 4, "words": first[4:], "at": 9},
    {"t": 3.0, "from": 0, "words": [], "at": 9},
    {"t": 9.0, "from": 0, "words": TWO.split(), "at": 18},
]
r = report(meta, events)
assert (r["fine"], r["lines"], r["seconds"]) == (2, [], 9), r
events[1]["words"] = ["you", "my", "old", "editing", "workflow."]
line = report(meta, events)["lines"][0]
assert line["heard"] == "today i will show you my old editing workflow", line
assert line["start"]["seconds"] == 1.0 and line["end"]["seconds"] == 2.0, line

# The folder: newest take by default, by name, or none.
with tempfile.TemporaryDirectory() as folder:
    assert take_report(Path(folder)) is None and take_list(Path(folder)) == []
    record = Recorder(Path(folder), "My talk", "Hello there.", 0, [])
    record.hear(["hello", "there"], 2)
    name = record.file.stem
    assert [t["name"] for t in take_list(Path(folder))] == [name]
    assert take_report(Path(folder))["fine"] == 1  # ty: ignore[not-subscriptable]
    assert take_report(Path(folder), name.upper())["take"] == name  # ty: ignore[not-subscriptable]
    assert take_report(Path(folder), "../nothing") is None


# The script was edited mid-reading: the new take leaves out what was heard before it, even when that changes late.
with tempfile.TemporaryDirectory() as folder:
    record = Recorder(Path(folder), "My talk", "Hello there my friend.", 0, ["old", "wor"])
    record.hear(["old", "wor"], 0)
    assert not list(Path(folder).iterdir())
    record.hear(["old", "words", "hello", "there", "my", "friend"], 4)
    [file] = Path(folder).iterdir()
    late = report(*read_take(file))
    assert (late["fine"], late["lines"]) == (1, []), late

# Stray words at the microphone make a take, but do not hide the last real one.
with tempfile.TemporaryDirectory() as folder:
    for stamp, at in (("20260101-100000", 4), ("20260101-110000", 0)):
        record = Recorder(Path(folder), "My talk", "Hello there my friend.", 0, [])
        record.file = Path(folder) / f"My talk {stamp}.jsonl"
        record.hear(["hello", "there", "my", "friend"], at)
        record.jump(3)
        record.hear(["hello", "there", "my", "friend", "um"], 3)
    newest = take_report(Path(folder))
    assert newest and newest["take"].endswith("100000")
print("ok")
