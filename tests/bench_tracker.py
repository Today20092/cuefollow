"""How fast the tracker follows a restart, and how often an echo, a slip or free talk fools it.

Run: uv run tests/bench_tracker.py "scripts/My talk.md" [free talk .txt]
"""

import random
import statistics
import sys
import time
from pathlib import Path

from cuefollow.tracker import Tracker, read_script

paras = [t.split() for k, t in read_script(Path(sys.argv[1]).read_text(encoding="utf-8")) if k == "say"]
words = [w for p in paras for w in p]
starts = [sum(len(p) for p in paras[:i]) for i in range(len(paras))]
sentences = [0] + [i + 1 for i, w in enumerate(words[:-1]) if w[-1] in ".?!"]
rnd = random.Random(1)
TRIALS = 60


def misheard(run: list[str]) -> list[str]:
    """5% of the words come out wrong and 3% are lost, as a speech model does."""
    return [
        rnd.choice(["orange", "the", "seven"]) if rnd.random() < 0.05 else w
        for w in run
        if rnd.random() > 0.03
    ]


def leapt(was: int, now: int) -> bool:
    return not -3 <= now - was <= 6


def reading(at: int) -> tuple[Tracker, list[str]]:
    """Someone who has just read the 12 words before `at`."""
    t, heard = Tracker(words), []
    t.jump(max(0, at - 12))
    for word in misheard(words[max(0, at - 12) : at]):
        heard.append(word)
        t.hear(heard)
    t.at = at
    return t, heard


for title, places, near in (
    ("the same or last paragraph", starts, True),
    ("any earlier sentence", sentences, False),
    ("any later sentence", sentences, None),
    ("the first half, from the last tenth", [s for s in sentences if s < len(words) // 2], False),
):
    took, lost, wrong = [], 0, 0
    for _ in range(TRIALS):
        low = len(words) * 9 // 10 if "tenth" in title else 30
        at = rnd.randrange(min(low, len(words) - 31), len(words) - 30)
        back = [s for s in places if s < at - 3]
        to = rnd.choice(
            back[-2:] if near else [s for s in places if s > at + 10] or [at] if near is None else back
        )
        t, heard = reading(at)
        astray = False
        for n, word in enumerate(words[to : to + 15], 1):
            heard.append(word if rnd.random() > 0.05 else "orange")
            was = t.at
            if abs(t.hear(heard) - (to + n)) <= 1:
                took.append(n)
                break
            astray |= leapt(was, t.at)
        else:
            lost += 1
        wrong += astray
    took.sort()
    print(
        f"Restart at {title}: found after {statistics.median(took):.0f} words, 9 in 10 within {took[int(len(took) * 0.9)]}, lost {lost} of {TRIALS}, {wrong} went elsewhere first"
    )

# Reading on, with slips, and with half words that the model corrects with the next answer.
t, heard, back, on, spent = Tracker(words), [], 0, 0, []
first = max(0, len(words) - 500)  # The end of a long script has the most text above it.
t.jump(first)
for i, word in enumerate(words[first:], first):
    for said in ([word[: len(word) // 2 + 1]], misheard([word])):
        was, start = t.at, time.perf_counter()
        t.hear(heard + said)
        spent.append(time.perf_counter() - start)
        back, on = back + (t.at < was - 3), on + (t.at > was + 6)
    heard += said
    if abs(t.at - i) > 6 and leapt(was, t.at):
        t.jump(i + 1)
print(f"Reading {len(words) - first} words: {back} leaps back, {on} leaps ahead")
print(f"Time for each answer of the model: {statistics.median(spent) * 1000:.1f} ms")

# Near the end, free words around a few words that are also far above.
ASIDE = ["um", "hold", "on", "let", "me", "think", "about", "that", "for", "a", "second", "okay"]
for size in (3, 4, 5, 6, 8):
    fooled = 0
    for _ in range(TRIALS):
        at = rnd.randrange(len(words) * 9 // 10, len(words) + 1)
        echo = rnd.randrange(0, max(1, at - 200 - size))
        t, heard = reading(at)
        for word in ASIDE[:6] + words[echo : echo + size] + ASIDE[6:]:
            heard.append(word)
            was = t.at
            if leapt(was, t.hear(heard)):
                fooled += 1
                break
    print(f"An echo of {size} words from far above: {fooled} of {TRIALS} leap")

if len(sys.argv) > 2:
    talk = Path(sys.argv[2]).read_text(encoding="utf-8").split()[:800]
    for home in (min(400, len(words) // 2), len(words) - 10):
        t, heard, back, on = Tracker(words), [], 0, 0
        t.jump(home)
        for word in talk:
            heard.append(word)
            was = t.at
            if leapt(was, t.hear(heard)):
                back, on = back + (t.at < was), on + (t.at > was)
                print("  fooled by:", " ".join(heard[-8:]), was, "->", t.at)
                t.jump(home)
        print(f"Free talk at word {home}: {back} leaps back, {on} ahead in {len(talk)} words")
