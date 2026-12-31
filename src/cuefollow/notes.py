"""Stage notes: [text in square brackets] is shown to the speaker, small and warm, and never said.

`find` says where each note belongs among the paragraphs of the script, and `Notes` draws them. The words,
their wrapping and their numbers stay those of `read_script`, which leaves every note out.
"""

import re
import tkinter as tk
import tkinter.font as tkfont
from collections.abc import Callable

COLOUR, DONE = "#ffa94d", "#7a5530"  # 11:1 on black; dim once passed.
NOTE = re.compile(r"\[[^\]]*\]")
MARK = "\ua717"  # A letter no script uses. It stands for a note, so read_script keeps its place.

Places = dict[tuple[int, int], list[str]]


def find(text: str, read: Callable[[str], list[tuple[str, str]]]) -> Places:
    """{(paragraph number, words of it before the note): notes}. -1 words: on a line before that paragraph.

    `read` is read_script. Paragraph number len(read(text)) is the end of the script.
    """
    found = iter(" ".join(re.sub(r"[*_`]", "", note).split()) for note in NOTE.findall(text))
    marked = NOTE.sub(MARK, text)
    marked = re.sub(rf"(?m)^([ \t]*{MARK}[ \t{MARK}]*)(?=#)", "\\1\n", marked)  # "[note] ## Title"
    # A heading takes no notes: they go on the next line.
    marked = re.sub(
        r"(?m)^[ \t]*#.*$", lambda m: m[0].replace(MARK, "") + ("\n" + MARK) * m[0].count(MARK), marked
    )
    real, number, places = read(text), 0, {}
    for kind, line in read(marked):
        words = line.split()
        said = [w for word in words if (w := word.replace(MARK, ""))]
        spoken = number < len(real) and (real[number][0], real[number][1].split()) == (kind, said)
        before = 0 if spoken else -1
        for word in words:
            for _ in range(word.count(MARK)):
                places.setdefault((number, before), []).append(next(found))
            if spoken and word.replace(MARK, ""):
                before += 1
        number += spoken
    return places


class Notes:
    """The notes of one drawing of the canvas."""

    def __init__(self, canvas: tk.Canvas, places: Places, size: int) -> None:
        self.canvas, self.places = canvas, places
        self.font = tkfont.Font(family="Segoe UI", size=-max(20, size // 2), slant="italic")
        self.space = self.font.measure(" ")
        self.drawn: list[tuple[int, int]] = []  # (script word it comes before, canvas item)
        self.shown = 0

    def tokens(
        self, number: int, words: list[tuple[str, int]], space: int
    ) -> list[tuple[str, int, int, bool]]:
        """The paragraph's (word, width) with its notes among them, as (text, width, gap after, is a note)."""
        tokens = []
        for i in range(len(words) + 1):
            for note in self.places.get((number, i), []):
                parts = note.split()
                tokens += [(w, self.font.measure(w), self.space, True) for w in parts[:-1]]
                tokens.append((parts[-1], self.font.measure(parts[-1]), space, True))
            if i < len(words):
                tokens.append((*words[i], space, False))
        return tokens

    def put(self, text: str, x: int, y: int, word: int, anchor: str = "nw") -> None:
        item = self.canvas.create_text(
            x, y, text=text, font=self.font, fill=COLOUR, anchor=anchor, tags="note"
        )
        self.drawn.append((word, item))

    def lines(self, number: int, word: int, y: int, left: int, room: int, center: bool) -> int:
        """Draw the notes on lines of their own before paragraph `number`. Returns the next free y."""
        for note in self.places.get((number, -1), []):
            rows = [""]
            for part in note.split():
                longer = f"{rows[-1]} {part}".lstrip()
                if rows[-1] and self.font.measure(longer) > room:
                    rows.append(part)
                else:
                    rows[-1] = longer
            for row in rows:
                self.put(row, left + room // 2 if center else left, y, word, "n" if center else "nw")
                y += self.font.metrics("linespace")
            y += self.space
        return y

    def dim(self, at: int) -> None:
        """A note turns dim once the word after it is said."""
        if at != self.shown:
            for word, item in self.drawn:
                self.canvas.itemconfigure(item, fill=DONE if word < at else COLOUR)
            self.shown = at

    def closest(self, x: float, y: float) -> int:
        """The canvas item nearest a click, notes left out: they are not places to start from."""
        self.canvas.itemconfigure("note", state="hidden")
        item = self.canvas.find_closest(x, y)[0]
        self.canvas.itemconfigure("note", state="normal")
        return item
