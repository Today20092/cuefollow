"""Time left in a script, from the speaker's own reading speed or a steady one, and the clocks on the window."""

import tkinter as tk
import tkinter.font as tkfont

START = 150 / 60  # Words a second, until there is evidence.
TRUST = 20.0  # Seconds of reading that the starting speed counts for.
STILL = 3.0  # The place standing still longer than this is a pause or other talk, not reading.
JUMP = 15  # More words than this at once is a jump, not reading.


class Pace:
    """Told the place in the script and the time, gives the time left. Only time spent reading counts."""

    def __init__(self) -> None:
        self.words, self.time = 0, 0.0  # The evidence. It lasts as long as the program runs.
        self.fixed: float | None = None  # Words a second of steady scrolling. It is no evidence.
        self.jump()

    def stop(self) -> None:
        """Do not measure up to the next movement."""
        self.when: float | None = None

    def jump(self) -> None:
        """The place was moved by hand, or the text changed."""
        self.stop()
        self.at: int | None = None
        self.shown: int | None = None  # Minutes in `label`; 0 is under 1.

    def hear(self, at: int, now: float) -> None:
        """Take the place (`Tracker.at`) as often as you like."""
        if self.at is None:
            self.at = at
        if at == self.at:
            return
        step = at - self.at
        if not 0 < step <= JUMP:
            self.shown = None
        elif self.when is not None and now - self.when <= STILL:
            self.words += step
            self.time += now - self.when
        self.at, self.when = at, now

    def measured(self) -> int | None:
        """The speaker's own words a minute, once there is enough evidence."""
        return round(60 * self.words / self.time) if self.time >= TRUST else None

    def seconds(self, words_left: int) -> float:
        if self.fixed:
            return words_left / self.fixed
        return words_left * (self.time + TRUST) / (self.words + START * TRUST)

    def label(self, words_left: int) -> str:
        """Such as "about 2 min left". Empty at the end. It holds on a little past each boundary."""
        if words_left <= 0:
            self.shown = None
            return ""
        s, n = self.seconds(words_left), self.shown
        if n is not None:
            low = 0 if n == 0 else 60 if n == 1 else n * 60 - 30
            high = 60 if n == 0 else n * 60 + 30
            slack = max(10.0, s / 20)
            if not low - slack <= s <= high + slack:
                n = None
        if n is None:
            n = self.shown = 0 if s < 60 else int(s / 60 + 0.5)
        return f"about {n} min left" if n else "under 1 min left"


def clock(seconds: float) -> str:
    return f"{int(seconds) // 60}:{int(seconds) % 60:02}"


class Countdown:
    """The seconds to go, large, on a black plate over the text."""

    def __init__(self, canvas: tk.Canvas, height: int) -> None:
        """Make it after the words, so it lies over them."""
        self.canvas, self.half = canvas, height // 6
        self.plate = canvas.create_rectangle(0, 0, 0, 0, fill="black", outline="#ffa94d", width=4)
        font = tkfont.Font(family="Segoe UI Semibold", size=-height // 4)
        self.text = canvas.create_text(0, 0, font=font, fill="white")

    def show(self, seconds: int, x: int, y: int) -> None:
        """Centered at x, y. 0 hides it."""
        c, half = self.canvas, self.half
        c.coords(self.plate, x - half, y - half, x + half, y + half)
        c.coords(self.text, x, y)
        c.itemconfigure(self.text, text=seconds)
        for item in (self.plate, self.text):
            c.itemconfigure(item, state="normal" if seconds else "hidden")


class Corner:
    """The label at the bottom right of the window, on a black plate over the scrolling text."""

    def __init__(self, canvas: tk.Canvas) -> None:
        """Make it after the words, so it lies over them."""
        self.canvas = canvas
        self.plate = canvas.create_rectangle(0, 0, 0, 0, fill="black", width=0)
        font = tkfont.Font(family="Segoe UI", size=-22)
        self.text = canvas.create_text(0, 0, font=font, fill="#8a8a8a", anchor="se")

    def show(self, text: str, right: int, bottom: int, reading: list[int]) -> None:
        """Empty `text` hides it. So does any of the `reading` items being under it."""
        c = self.canvas
        c.itemconfigure(self.text, text=text, state="normal")
        c.coords(self.text, right - 12, bottom - 2)
        if text:
            x1, y1, x2, y2 = c.bbox(self.text)
            box = (x1 - 10, y1, x2 + 12, y2 + 2)
            c.coords(self.plate, *box)
            if set(reading) & set(c.find_overlapping(*box)):
                text = ""
        for item in (self.plate, self.text):
            c.itemconfigure(item, state="normal" if text else "hidden")
