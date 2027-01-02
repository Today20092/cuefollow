"""Run: uv run tests/test_prompter.py"""

import tempfile
import tkinter as tk
from pathlib import Path
from types import SimpleNamespace

from cuefollow import style
from cuefollow.prompter import SETTINGS, Prompter
from cuefollow.takes import Recorder, read_take, take_files
from cuefollow.tracker import Tracker, read_script

SCRIPT = [
    "This",
    "is",
    "my",
    "favorite",
    "part.",
    "Before,",
    "I",
    "had",
    "to",
    "go",
    "through",
    "the",
    "podcast",
    "by",
    "hand.",
    "Each",
    "one",
    "is",
    "a",
    "moment",
    "where",
    "it",
    "thinks",
    "only",
    "one",
    "person",
    "is",
    "talking.",
    "It",
    "listens",
    "to",
    "moments",
    "where",
    "only",
    "one",
    "person",
    "is",
    "talking,",
    "and",
    "it",
    "learns",
    "how",
    "that",
    "voice",
    "lands.",
    "If",
    "the",
    "sound",
    "on",
    "your",
    "mic",
    "fits",
    "that,",
    "it's",
    "just",
    "bleed.",
]


def say(tracker: Tracker, heard: list[str], words: str) -> int:
    for word in words.split():
        heard.append(word)
        tracker.hear(heard)
    return tracker.at


def after(phrase: str) -> int:
    n = len(phrase.split())
    return next(i + n for i in range(len(SCRIPT)) if " ".join(SCRIPT[i : i + n]) == phrase)


# Word for word, then a misheard word, then talk that is not in the script.
t, h = Tracker(SCRIPT), []
assert say(t, h, "This is my favorite part.") == 5
assert say(t, h, "before I had to go threw the podcasts by hand") == 15
assert say(t, h, "um hold on let me drink some water") == 15
assert say(t, h, "each one is a moment where it thinks only one person is talking") == 28

# The same phrase comes twice: stay with the near one.
assert say(t, h, "it listens to moments where only one person is talking") == after(
    "It listens to moments where only one person is talking,"
)

# Saying a line again goes back. Skipping ahead goes forward.
assert say(t, h, "before I had to go through the podcast by hand") == 15
assert say(t, h, "if the sound on your mic fits that") == after("If the sound on your mic fits that,")

# After a manual jump, earlier words do not pull the text back.
t.jump(5)
assert t.hear(h) == 5
assert say(t, h, "before I had") == 8

parts = read_script("# T\n\nBuilt from x.\n\n## 1. Go\n\nHello *there*.\n\n[Press 2.]\n\nBye.\n")
assert parts == [("say", "Built from x."), ("heading", "1. Go"), ("say", "Hello there."), ("say", "Bye.")]
assert read_script("Just text.") == [("say", "Just text.")]

# A part title wins over the same word in the text.
place = SimpleNamespace(
    starts=[(0, "Intro"), (4, "The habit")], tracker=Tracker(["one", "habit", "is", "good", "now", "go"])
)
assert Prompter.find(place, "habit") == 4  # ty: ignore[invalid-argument-type]  # stands in for the window
assert Prompter.find(place, "good now") == 3  # ty: ignore[invalid-argument-type]

# The warning at the bottom keeps its own large font after the words are drawn.
root = tk.Tk()
root.withdraw()
window = SimpleNamespace(
    canvas=tk.Canvas(root),
    look={name: rule["default"] for name, rule in SETTINGS.items()},
    w=1024,
    h=600,
    parts=read_script("Hello there."),
    styles=style.paragraphs("Hello there."),
    stage={},
    dim=lambda: None,
    target=lambda: 0,
)
Prompter.lay_out(window)  # ty: ignore[invalid-argument-type]  # stands in for the window
assert window.canvas.itemcget(window.note, "font").startswith("font")  # a named font, not "0"
root.destroy()

# A take keeps only what changed, and nothing before the first word.
with tempfile.TemporaryDirectory() as folder:
    take = Recorder(Path(folder), "My talk", "Hello there.", 0, [])
    take.hear([], 0)
    assert not take_files(Path(folder))
    take.hear(["hello", "the"], 1)
    take.hear(["hello", "there"], 2)
    take.jump(0)
    [file] = take_files(Path(folder), "My talk")
    first, events = read_take(file)
    assert (first["script"], first["at"]) == ("My talk", 0)
    assert [(e["from"], e["words"], e["at"]) for e in events[-3:-1]] == [
        (0, ["hello", "the"], 1),
        (1, ["there"], 2),
    ]
    assert events[-1]["jump"] == 0
print("ok")
