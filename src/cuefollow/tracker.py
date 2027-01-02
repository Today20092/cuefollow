"""The words of a script, and where the speaker is in them. No window, no microphone."""

import re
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
    """Where the speaker is in the script. `at` is the next word to say."""

    TAIL = 8

    def __init__(self, words: list[str]) -> None:
        self.words = [plain(w) for w in words]
        self.at = 0
        self.ignore = 0  # Words heard before a manual jump say nothing about the new place.
        self.heard = 0

    def jump(self, at: int) -> None:
        self.at = max(0, min(at, len(self.words)))
        self.ignore = self.heard

    def hear(self, heard: list[str]) -> int:
        """Take every word heard so far (the last ones may still change) and return `at`."""
        self.heard = len(heard)
        self.ignore = min(self.ignore, self.heard)
        tail = [p for w in heard[max(self.ignore, len(heard) - self.TAIL) :] if (p := plain(w))]
        if not tail:
            return self.at
        best, best_at = 0.0, self.at
        # For each script word: (score, telling words) of the best match that ends there.
        above = [(0.0, 0)] * (len(self.words) + 1)
        for i, said in enumerate(tail):  # Local alignment of the last words with the script.
            row = [(0.0, 0)]
            left_out = len(tail) - 1 - i
            for j, word in enumerate(self.words):
                like = likeness(said, word)
                score, telling = above[j]
                match = (score + like, telling + (like > 0 and word not in COMMON))
                cell = max(
                    (0.0, 0),
                    match,
                    (above[j + 1][0] - 1, above[j + 1][1]),
                    (row[j][0] - bool(word), row[j][1]),
                )
                row.append(cell if cell[0] > 0 else (0.0, 0))
                if like > 0 and left_out <= 1:
                    score = match[0] - left_out
                    cost, enough = self._price(j + 1 - self.at, score, match[1], len(tail))
                    if enough and score - cost > best:
                        best, best_at = score - cost, j + 1
            above = row
        if not -3 <= best_at - self.at < 0:  # A step back this small is the model changing its mind.
            self.at = best_at
            while self.at < len(self.words) and not self.words[self.at]:  # An emoji or a dash is not said.
                self.at += 1
        return self.at

    @staticmethod
    def _price(step: int, score: float, telling: int, heard: int) -> tuple[float, bool]:
        """(cost, whether the match is enough) for moving `step` words. A matched word scores 2."""
        if -3 <= step <= 6:
            return 0.0, score >= min(4.0, 2.0 * heard)
        if -NEAR <= step <= 30:  # Saying the last lines again, or skipping one.
            return 1.0, score >= 6 and telling >= 1 or score >= 8
        return 3.0, score >= 8 and telling >= 2 or score >= 10


NEAR = 80
