"""What was heard during each reading, so it can be reported and replayed. Words only, never sound.

A take is one JSON Lines file. The first line is {"script", "text", "started" (Unix time), "at"}, and "heard" and
"ignore" (how many of those words) when the text was edited mid-reading: words from before this take. Then, with
"t" in seconds since the start:
  {"t", "from", "words", "at"}  the heard words from index `from` on are now `words`; the text stood at `at` after it
  {"t", "jump"}                 moved by hand to that script word
  {"t", "paused"}               true or false
"""

import json
import re
import time
from pathlib import Path


class Recorder:
    """Writes one take. The file appears with the first heard word, so an empty reading leaves nothing."""

    def __init__(self, folder: Path, script: str, text: str, at: int, heard: list[str]) -> None:
        self.start = time.time()
        stamp = time.strftime("%Y%m%d-%H%M%S", time.localtime(self.start))
        self.file = folder / f"{script} {stamp}.jsonl"
        self.waiting: list[dict] = [
            {"script": script, "text": text, "started": round(self.start, 3), "at": at}
        ]
        self.heard, self.begun = list(heard), False
        if heard:
            self.waiting[0] |= {"heard": self.heard, "ignore": len(heard)}

    def _add(self, **event) -> None:
        self.waiting.append({"t": round(time.time() - self.start, 2), **event})
        if self.begun:
            self.file.parent.mkdir(exist_ok=True)
            with self.file.open("a", encoding="utf-8", newline="\n") as f:
                f.writelines(json.dumps(e, ensure_ascii=False) + "\n" for e in self.waiting)
            self.waiting.clear()

    def hear(self, heard: list[str], at: int) -> None:
        if heard == self.heard:
            return
        same = next(
            (i for i, (a, b) in enumerate(zip(self.heard, heard)) if a != b), min(len(self.heard), len(heard))
        )
        self.heard = list(heard)
        self.begun |= bool(heard)
        self._add(**{"from": same, "words": heard[same:], "at": at})

    def jump(self, at: int) -> None:
        self._add(jump=at)

    def pause(self, paused: bool) -> None:
        self._add(paused=paused)


def read_take(file: Path) -> tuple[dict, list[dict]]:
    """(first line, events). A line cut short by a crash is left out."""
    lines = []
    for line in file.read_text(encoding="utf-8").splitlines():
        try:
            lines.append(json.loads(line))
        except ValueError:
            break
    return lines[0], lines[1:]


def take_files(folder: Path, script: str | None = None) -> list[Path]:
    """Newest first."""
    found = [f for f in folder.glob("*.jsonl") if re.search(r" \d{8}-\d{6}$", f.stem)]
    return sorted(
        (f for f in found if script is None or f.stem[:-16] == script),
        key=lambda f: f.stem[-15:],
        reverse=True,
    )
