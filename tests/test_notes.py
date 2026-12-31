"""Run: uv run tests/test_notes.py"""

import tkinter as tk

from cuefollow.notes import COLOUR, DONE, Notes, find
from cuefollow.prompter import read_script
from cuefollow.style import Ink


def places(text: str) -> dict:
    return find(text, read_script)


# On its own line, in a line, at a line's end.
assert places("One.\n\n[Press 2.]\n\nTwo [look up] three. [Stop.]\n") == {
    (1, -1): ["[Press 2.]"],
    (1, 1): ["[look up]"],
    (1, 2): ["[Stop.]"],
}
# Over several lines: on its own, and inside a sentence that it joins.
assert places("[A long\n**note**]\nOne two [wait\nhere] three.") == {
    (0, -1): ["[A long note]"],
    (0, 2): ["[wait here]"],
}
# Headings, a title line, a note before a heading marker, and the end of the script.
assert places("# T [a]\n[b] ## Part [c]\nGo.\n## End\n- [d]\n") == {
    (0, -1): ["[a]", "[b]"],
    (1, -1): ["[c]"],
    (3, -1): ["[d]"],
}
# A note glued to words does not split them, and an unclosed bracket is no note.
assert places("foo[x]bar baz [y") == {(0, 0): ["[x]"]}
assert places("___\n[x]\nHi.") == {(1, -1): ["[x]"]}

# A note turns dim once the word after it is said, and a click next to it picks a word, not the note.
root = tk.Tk()
root.withdraw()
canvas = tk.Canvas(root)
word = canvas.create_text(0, 100, text="word")
drawn = Notes(canvas, {}, 40, Ink(canvas))
drawn.put("[note]", 0, 0, 1)
[(_, note)] = drawn.drawn
assert drawn.closest(0, 0) == word and canvas.itemcget(note, "state") == "normal"
drawn.dim(1)
assert canvas.itemcget(note, "fill") == COLOUR
drawn.dim(2)
assert canvas.itemcget(note, "fill") == DONE
root.destroy()
print("ok")
