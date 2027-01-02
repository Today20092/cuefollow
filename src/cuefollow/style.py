"""How a script looks: Markdown lists, **bold**, *italic*, links, and emoji in colour.

`paragraphs` reads the Markdown and `Ink` draws text. List numbers, bullets and emoji are seen, never said.
"""

import base64
import io
import re
import tkinter as tk
import tkinter.font as tkfont
from dataclasses import dataclass, field
from functools import lru_cache

MARK = "\ua717"  # A letter no script uses. It stands for a stage note (see notes.py).
LINK = re.compile(r"\[([^\]]+)\]\([^)\s]+\)")
ITEM = re.compile(rf"((?:{MARK}\s*)*)([-*+•]|\d{{1,2}}[.)])\s+(?=\S)")
# Symbols such as ♥ are emoji only with U+FE0F after them; ✅ and its like always are.
ALWAYS = "⌚⌛⏩-⏬⏰⏳◽◾☔☕♈-♓♿⚓⚡⚪⚫⚽⚾⛄⛅⛎⛔⛪⛲⛳⛵⛺⛽✅✊✋✨❌❎❓-❕❗➕-➗➰➿⬛⬜⭐⭕\U0001f300-\U0001f3fa\U0001f400-\U0001faff"
ONE = rf"(?:[{ALWAYS}]|[\u2000-\u2bff\U0001f000-\U0001f2ff](?=\ufe0f))\ufe0f?[\U0001f3fb-\U0001f3ff]?"
EMOJI = re.compile(rf"({ONE}(?:\u200d{ONE})*)")

WHITE, SAID, STRONG = "white", "#6b6b6b", "#ffe066"
BOLD, ITALIC = 1, 2


@dataclass
class Paragraph:
    kind: str  # "heading" or "say"
    text: str
    marker: str = ""  # "1." or "•" of a list item
    depth: int = 0  # Of a list inside a list
    looks: list[int] = field(default_factory=list)  # BOLD and ITALIC for each word


def unlink(text: str) -> str:
    """[words](address) is a link, not a stage note: keep the words."""
    return LINK.sub(r"\1", text)


def emphasis(line: str) -> tuple[str, list[int]]:
    """The line without its Markdown signs, and the look of each word."""
    looks = [0] * len(line)
    for pattern, look in (
        (r"\*\*(?=\S)(.+?)(?<=\S)\*\*", BOLD),
        (r"__(?=\S)(.+?)(?<=\S)__", BOLD),
        (r"\*(?=\S)(.+?)(?<=\S)\*", ITALIC),
        (r"(?<!\w)_(?=\S)(.+?)(?<=\S)_(?!\w)", ITALIC),
    ):
        for m in re.finditer(pattern, line):
            for i in range(*m.span()):
                looks[i] |= look
            a, b = m.span(1)
            line = line[: m.start()] + "\0" * (a - m.start()) + m[1] + "\0" * (m.end() - b) + line[m.end() :]
    words, found = [], []
    for m in re.finditer(r"\S+", line):
        kept = [i for i in range(*m.span()) if line[i] not in "\0*_`"]
        if kept:
            words.append("".join(line[i] for i in kept))
            found.append(looks[kept[0]])
    return " ".join(words), found


def paragraphs(text: str) -> list[Paragraph]:
    """Every heading and spoken line. [Stage notes] are left out."""
    text = re.sub(r"\[[^\]]*\]", "", unlink(text))
    if re.search(r"^## ", text, re.MULTILINE):  # Then "# Title" names the script, not a part.
        text = re.sub(r"^# .*$", "", text, flags=re.MULTILINE)
    found = []
    for full in text.splitlines():
        line = full.strip()
        if line.startswith("#"):
            found.append(Paragraph("heading", emphasis(line.lstrip("# "))[0]))
        elif re.search(r"\w", line) or EMOJI.search(line):
            marker, depth = "", 0
            if m := ITEM.match(line):
                marker, line = m[2] if m[2][0].isdigit() else "•", m[1] + line[m.end() :]
                depth = min(3, (len(full.expandtabs(4)) - len(full.expandtabs(4).lstrip())) // 2)
            said, looks = emphasis(line)
            found.append(Paragraph("say", said, marker, depth, looks))
    return found


@lru_cache(maxsize=500)
def picture(emoji: str, size: int, said: bool) -> bytes | None:
    """The emoji as a PNG from the Windows emoji font, or None when that fails."""
    # shortcut: Pillow joins no emoji here, so skin tones show yellow and a family shows its first person;
    # draw with DirectWrite when that matters.
    try:
        from PIL import Image, ImageDraw, ImageFont

        font = ImageFont.truetype("seguiemj.ttf", size)
    except ImportError, OSError:
        return None
    left, top, right, bottom = (round(n) for n in font.getbbox(emoji[0]))
    if right <= left or bottom <= top:
        return None
    image = Image.new("RGBA", (right - left, bottom - top))
    ImageDraw.Draw(image).text((-left, -top), emoji[0], font=font, embedded_color=True)
    if said:
        grey = image.convert("LA").convert("RGBA")
        image = Image.blend(Image.new("RGBA", image.size), grey, 0.45)
    out = io.BytesIO()
    image.save(out, "PNG")
    return out.getvalue()


class Ink:
    """Draws text on one canvas. A piece of text can be several items: the first one stands for all."""

    def __init__(self, canvas: tk.Canvas) -> None:
        self.canvas = canvas
        self.groups: dict[int, list[int]] = {}  # First item: all its items
        self.owner: dict[int, int] = {}  # Item: the first of its group
        self.pictures: dict[int, tuple[tk.PhotoImage, tk.PhotoImage]] = {}  # Emoji item: (now, once said)
        self.made: dict[tuple[str, int], tuple[tk.PhotoImage, tk.PhotoImage] | None] = {}

    def emoji(self, emoji: str, font: tkfont.Font) -> tuple[tk.PhotoImage, tk.PhotoImage] | None:
        key = emoji, round(font.metrics("ascent") * 0.85)
        if key not in self.made:
            both = [picture(*key, said) for said in (False, True)]
            self.made[key] = (  # ty: ignore[invalid-assignment]  # `all(both)`: always two.
                tuple(tk.PhotoImage(master=self.canvas, data=base64.b64encode(p)) for p in both if p)
                if all(both)
                else None
            )
        return self.made[key]

    def pieces(self, text: str, font: tkfont.Font):
        """(text, pictures or None, width) for each piece."""
        if text.isascii():
            return [(text, None, font.measure(text))]
        found = []
        for piece in filter(None, EMOJI.split(text)):
            both = self.emoji(piece, font) if EMOJI.fullmatch(piece) else None
            found.append((piece, both, both[0].width() if both else font.measure(piece)))
        return found

    def measure(self, text: str, font: tkfont.Font) -> int:
        return sum(width for *_, width in self.pieces(text, font))

    def draw(
        self, x: int, y: int, text: str, font: tkfont.Font, fill: str, tags: str = "", center: bool = False
    ) -> int:
        """Text with its top left (or top middle) at x, y. Returns the item that stands for it."""
        pieces = self.pieces(text, font)
        if center:
            x -= sum(width for *_, width in pieces) // 2
        items = []
        for piece, both, width in pieces:
            if both:
                # The emoji font sits a little below the line of the letters.
                foot = y + font.metrics("ascent") + font.metrics("descent") // 3
                item = self.canvas.create_image(x, foot, image=both[0], anchor="sw", tags=tags)
                self.pictures[item] = both
            else:
                item = self.canvas.create_text(x, y, text=piece, font=font, fill=fill, anchor="nw", tags=tags)
            items.append(item)
            x += width
        self.groups[items[0]] = items
        self.owner |= dict.fromkeys(items, items[0])
        return items[0]

    def join(self, first: int, other: int) -> None:
        """Let `first` stand for `other` too, such as a word for the list number before it."""
        self.groups[first] += self.groups.pop(other)
        self.owner |= dict.fromkeys(self.groups[first], first)

    def paint(self, first: int, fill: str, said: bool) -> None:
        for item in self.groups[first]:
            if both := self.pictures.get(item):
                self.canvas.itemconfigure(item, image=both[said])
            else:
                self.canvas.itemconfigure(item, fill=fill)
