"""The words of a script, and where the speaker is in them. No window, no microphone."""

import math
import re
from collections import Counter
from collections.abc import Iterator
from difflib import SequenceMatcher
from functools import lru_cache

from cuefollow import style


def read_script(text: str) -> list[tuple[str, str]]:
    """Return ("heading" | "say", text) paragraphs. [Stage notes] are left out; notes.py shows them."""
    return [(p.kind, p.text) for p in style.paragraphs(text)]


def plain(word: str) -> str:
    return re.sub(r"[^\w]", "", word.lower())


@lru_cache(maxsize=100_000)
def likeness(a: str, b: str) -> float:
    if a == b:
        return 2.0
    if min(len(a), len(b)) >= 4 and SequenceMatcher(None, a, b).ratio() >= 0.75:
        return 1.5
    return -1.0


# Words that come up in any sentence, so they say little about the place in the script.
COMMON = frozenset(
    [
        "a",
        "about",
        "all",
        "also",
        "am",
        "an",
        "and",
        "any",
        "are",
        "as",
        "at",
        "be",
        "because",
        "been",
        "but",
        "by",
        "can",
        "come",
        "could",
        "did",
        "do",
        "does",
        "dont",
        "for",
        "from",
        "get",
        "go",
        "going",
        "gonna",
        "got",
        "had",
        "has",
        "have",
        "he",
        "her",
        "here",
        "him",
        "his",
        "how",
        "i",
        "if",
        "ill",
        "im",
        "in",
        "is",
        "it",
        "its",
        "just",
        "know",
        "like",
        "lets",
        "make",
        "me",
        "my",
        "need",
        "no",
        "not",
        "now",
        "of",
        "ok",
        "on",
        "one",
        "or",
        "our",
        "out",
        "really",
        "right",
        "say",
        "see",
        "she",
        "should",
        "so",
        "some",
        "something",
        "that",
        "thats",
        "the",
        "their",
        "them",
        "then",
        "there",
        "theres",
        "these",
        "they",
        "thing",
        "this",
        "those",
        "to",
        "too",
        "two",
        "up",
        "us",
        "very",
        "want",
        "was",
        "way",
        "we",
        "well",
        "were",
        "what",
        "when",
        "where",
        "which",
        "who",
        "why",
        "will",
        "with",
        "would",
        "yeah",
        "yes",
        "you",
        "your",
        "youre",
    ]
)


class Tracker:
    """Where the speaker is in the script. `at` is the next word to say.

    Reading on needs little proof. A jump needs more the further it goes, and only words heard since the
    last one that was read here can prove it: a passage that looks like this one is no reason to go there.
    """

    TAIL = 12  # Heard words that count.
    STEP = 6  # Words ahead that are still reading on, after a few that were missed.
    NEAR = 80  # Words back that are the last lines.
    BACK = 3  # A step back this small is the model changing its mind.

    def __init__(self, words: list[str]) -> None:
        self.words = [plain(w) for w in words]
        count = Counter(self.words)
        # How much a word tells about the place. One that comes again tells half as much.
        self.telling = [0.0 if w in COMMON or not w else 1.0 if count[w] == 1 else 0.5 for w in self.words]
        self.at = 0
        self.ignore = 0  # Words heard before a manual jump say nothing about the new place.
        self.read = 0  # Words heard up to the last one that was read here.
        self.heard = 0

    def jump(self, at: int) -> None:
        self.at = max(0, min(at, len(self.words)))
        self.ignore = self.heard

    def hear(self, heard: list[str]) -> int:
        """Take every word heard so far (the last ones may still change) and return `at`."""
        self.heard = len(heard)
        self.ignore = min(self.ignore, self.heard)
        self.read = min(self.read, self.heard)
        first = max(self.ignore, self.heard - self.TAIL)
        tail = [p for w in heard[first:] if (p := plain(w))]
        new = [p for w in heard[max(first, self.read) :] if (p := plain(w))]
        back, ahead = self.at - self.BACK, self.at + self.STEP
        # The place with the most score to spare wins.
        best, best_at = -1.0, None
        for end, score, _ in self._matches(tail, max(0, back - self.TAIL), ahead):
            spare = score - min(4.0, 2.0 * len(tail))
            if end >= back and spare >= 0 and spare > best:
                best, best_at = spare, end
        # Fewer than three words are never enough for a jump.
        jumps = list(self._matches(new, 0, len(self.words))) if len(new) >= 3 else []
        for end, score, telling in jumps:
            step = end - self.at
            if -self.BACK <= step <= self.STEP:
                continue
            need = self._need(step)
            spare = score - need
            if spare < 0 or spare <= best or telling < need / 6:
                continue
            # Saying the last lines again means the nearest place. Further away, when the words fit another
            # place as well, wait: the next words will tell.
            again = -self.NEAR <= step < 0
            if again or all(s <= score - 2 or abs(e - end) <= self.TAIL for e, s, _ in jumps):
                best, best_at = spare, end
        if best_at is None:
            return self.at
        leap = not -self.BACK <= best_at - self.at <= self.STEP
        # One word that is also here does not use up the proof for a jump: most of the new ones must fit.
        fits = max((score for _, score, _ in self._matches(new, max(0, back), ahead)), default=0)
        if leap or fits >= len(new):
            self.read = self.heard
        if leap or best_at >= self.at:
            self.at = best_at
            while self.at < len(self.words) and not self.words[self.at]:  # An emoji or a dash is not said.
                self.at += 1
        return self.at

    @staticmethod
    def _need(step: int) -> float:
        """The score for a jump of `step` words: about 4 matched words for a line back, 7 for a thousand words."""
        return 3 + math.log2(-step) if step < 0 else 4 + math.log2(step) / 2

    def _matches(self, said: list[str], first: int, last: int) -> Iterator[tuple[int, float, float]]:
        """(end, score, how telling) of each match that ends with the last said word, or the one before.

        Local alignment with script words `first` to `last`: a matched word scores 2, a wrong, extra or
        missing one costs 1.
        """
        nothing = (0.0, 0.0)
        words = self.words[first:last]
        above = [nothing] * (len(words) + 1)
        for i, word in enumerate(said):
            row = [cell := nothing]
            left_out = len(said) - 1 - i
            for j, other in enumerate(words):
                like = likeness(word, other)
                if like < 0 and above[j] is above[j + 1] is cell is nothing:  # Most of the script.
                    row.append(nothing)
                    continue
                score, telling = above[j]
                match = (score + like, telling + (self.telling[first + j] if like > 0 else 0))
                cell = max(match, (above[j + 1][0] - 1, above[j + 1][1]), (cell[0] - bool(other), cell[1]))
                if cell[0] <= 0:
                    cell = nothing
                row.append(cell)
                if like > 0 and left_out <= 1:
                    yield first + j + 1, match[0] - left_out, match[1]
            above = row
