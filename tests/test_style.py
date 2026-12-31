"""Run: uv run tests/test_style.py"""

import tkinter as tk
import tkinter.font as tkfont

from cuefollow import notes
from cuefollow.prompter import Tracker, read_script
from cuefollow.report import sentences
from cuefollow.style import BOLD, EMOJI, ITALIC, Ink, emphasis, paragraphs, picture

SCRIPT = """Now it's four steps.
1. Import,
2. clean **up**,
  - [Wait.] listen, 🤣
10) export.

2026 was good. - Not a list.
🔥
[the site](https://example.com/a_b) and [a note] more
"""
found = paragraphs(SCRIPT)
assert [(p.marker, p.depth, p.text) for p in found] == [
    ("", 0, "Now it's four steps."),
    ("1.", 0, "Import,"),
    ("2.", 0, "clean up,"),
    ("•", 1, "listen, 🤣"),
    ("10)", 0, "export."),
    ("", 0, "2026 was good. - Not a list."),
    ("", 0, "🔥"),
    ("", 0, "the site and more"),
], found
assert found[2].looks == [0, BOLD]
assert all(len(p.looks) == len(p.text.split()) for p in found)
assert notes.find(SCRIPT, read_script) == {(3, 0): ["[Wait.]"], (7, 3): ["[a note]"]}, notes.find(
    SCRIPT, read_script
)
assert ["1."] not in sentences(SCRIPT)

assert emphasis("a **b c** *d* ***e*** 5 * 3 _f_ `g`") == (
    "a b c d e 5 3 f g",
    [0, BOLD, BOLD, ITALIC, BOLD | ITALIC, 0, 0, ITALIC, 0],
)

# Emoji are found whole, and ordinary symbols are left as text.
assert EMOJI.findall("a🤣b ❤️ 👍🏽 👨‍👩‍👧 ✅ ★ ✓ é — → 1") == ["🤣", "❤️", "👍🏽", "👨‍👩‍👧", "✅"]
assert picture("🤣", 40, False) != picture("🤣", 40, True)

# The voice passes over an emoji, in the middle and at the end.
words = [
    "I",
    "paid",
    "for",
    "it",
    "with",
    "AI.",
    "🤣",
    "Now",
    "the",
    "next",
    "big",
    "step",
    "begins",
    "here",
    "🔥",
]
tracker, heard = Tracker(words), []
for word in ["I", "paid", "for", "it", "with", "AI"]:
    heard.append(word)
    tracker.hear(heard)
assert tracker.at == 7
for word in ["now", "the", "next", "big", "step", "begins", "here"]:
    heard.append(word)
    tracker.hear(heard)
assert tracker.at == len(words)

# One item stands for a word, its emoji and its list number.
root = tk.Tk()
root.withdraw()
ink = Ink(canvas := tk.Canvas(root))
font = tkfont.Font(family="Segoe UI", size=-40)
word, sign = ink.draw(0, 0, "AI.🤣", font, "white"), ink.draw(0, 0, "1.", font, "white")
ink.join(word, sign)
assert len(ink.groups[word]) == 3 and set(ink.owner.values()) == {word}
ink.paint(word, "#6b6b6b", True)
assert canvas.itemcget(sign, "fill") == "#6b6b6b"
root.destroy()
print("ok")
