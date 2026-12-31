"""How fast the tracker follows a restart, and how often free talk fools it.

Run: uv run tests/bench_tracker.py "scripts/My talk.md" [free talk .txt]
"""

import random
import statistics
import sys
from pathlib import Path

from cuefollow.prompter import Tracker, read_script

paras = [t.split() for k, t in read_script(Path(sys.argv[1]).read_text(encoding="utf-8")) if k == "say"]
words = [w for p in paras for w in p]
starts = [sum(len(p) for p in paras[:i]) for i in range(len(paras))]
sentences = [0] + [i + 1 for i, w in enumerate(words[:-1]) if w[-1] in ".?!"]
rnd = random.Random(1)


def misheard(run: list[str]) -> list[str]:
    """5% of the words come out wrong and 3% are lost, as a speech model does."""
    return [
        rnd.choice(["orange", "the", "seven"]) if rnd.random() < 0.05 else w
        for w in run
        if rnd.random() > 0.03
    ]


for title, places, near in (
    ("the same or last paragraph", starts, True),
    ("any earlier sentence", sentences, False),
    ("any later sentence", sentences, None),
):
    took, lost = [], 0
    for _ in range(250):
        at = rnd.randrange(30, len(words) - 30)
        back = [s for s in places if s < at - 3]
        to = rnd.choice(
            back[-2:] if near else [s for s in places if s > at + 10] or [at] if near is None else back
        )
        t = Tracker(words)
        t.jump(at)
        heard = misheard(words[max(0, at - 12) : at])
        t.heard = t.ignore = 0
        t.hear(heard)
        for n, word in enumerate(words[to : to + 15], 1):
            heard.append(word if rnd.random() > 0.05 else "orange")
            if abs(t.hear(heard) - (to + n)) <= 1:
                took.append(n)
                break
        else:
            lost += 1
    took.sort()
    print(
        f"Restart at {title}: found after {statistics.median(took):.0f} words, 9 in 10 within {took[int(len(took) * 0.9)]}, lost {lost} of 250"
    )

if len(sys.argv) > 2:
    talk, jumps = Path(sys.argv[2]).read_text(encoding="utf-8").split(), 0
    t, heard = Tracker(words), []
    t.jump(400)
    for word in talk:
        heard.append(word)
        was = t.at
        if not -3 <= t.hear(heard) - was <= 6:
            jumps += 1
            print("  fooled by:", " ".join(heard[-6:]), was, "->", t.at)
            t.jump(400)
    print(f"Free talk: {jumps} false jumps in {len(talk)} words")
