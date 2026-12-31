"""Run: uv run tests/test_pace.py"""

import tkinter as tk

from cuefollow.pace import Corner, Pace
from cuefollow.prompter import check


def read(p: Pace, at: int, words: int, wpm: int, now: float) -> tuple[int, float]:
    """Read `words` words at a steady speed, one at a time. Returns the new place and time."""
    for _ in range(words):
        at, now = at + 1, now + 60 / wpm
        p.hear(at, now)
    return at, now


def speed(p: Pace) -> float:
    """Words a minute the estimate uses."""
    return 60_000 / p.seconds(1000)


# Starts at 150, and moves to the real speed. The first words do not give silly numbers.
assert round(speed(Pace())) == 150
for wpm in (120, 180):
    p = Pace()
    p.hear(0, 0)
    read(p, 0, 3, 600, 0)
    assert 140 < speed(p) < 175
    p = Pace()
    p.hear(0, 0)
    read(p, 0, wpm * 5, wpm, 0)
    assert abs(speed(p) - wpm) < 3, speed(p)

# A long pause, off-script talk (the place stands still) and a pause by button are left out.
p = Pace()
p.hear(0, 0)
at, now = read(p, 0, 300, 180, 0)
steady = speed(p)
for t in range(600):
    p.hear(at, now + t / 10)  # A minute of other talk.
at, now = read(p, at, 300, 180, now + 60)
assert speed(p) >= steady - 0.5, speed(p)
before = (p.words, p.time)
p.stop()
p.hear(at + 4, now + 1)
assert (p.words, p.time) == before

# Jumps back and forward do not count, and the estimate is right for the new place at once.
for to in (10, at + 500):
    p.hear(to, now + 0.5)
    assert (p.words, p.time) == before
assert p.label(1800) == "about 10 min left"
p.jump()
assert p.label(360) == "about 2 min left"
p.hear(2000, now + 1)
assert (p.words, p.time) == before

# The words, from minutes to nothing at the end.
p = Pace()  # 2.5 words a second.
assert [p.label(n) for n in (750, 300, 150, 100, 0)] == [
    "about 5 min left",
    "about 2 min left",
    "about 1 min left",
    "under 1 min left",
    "",
]

# No flicker around a boundary, in either direction.
for edge, first, then in ((150, "under 1", "about 1"), (225, "about 1", "about 2")):
    p = Pace()
    assert p.label(edge - 10).startswith(first)
    assert all(p.label(edge + d).startswith(first) for d in (10, -10, 10, -10))
    assert p.label(edge + 40).startswith(then)
    assert all(p.label(edge + d).startswith(then) for d in (-10, 10, -10))

assert check("time_left", "Hide") == "hide"

# The corner label hides rather than cover a word being read, and when there is nothing to say.
root = tk.Tk()
root.withdraw()
canvas = tk.Canvas(root, width=1024, height=600)
far, near = canvas.create_text(100, 100, text="far"), canvas.create_text(950, 580, text="near")
corner = Corner(canvas)
for text, reading, state in (
    ("about 2 min left", [far], "normal"),
    ("about 2 min left", [near], "hidden"),
    ("", [far], "hidden"),
):
    corner.show(text, 1024, 592, reading)
    assert canvas.itemcget(corner.text, "state") == canvas.itemcget(corner.plate, "state") == state
root.destroy()
print("ok")
