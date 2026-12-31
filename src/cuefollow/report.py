"""What to record again, from one take: the script compared with what was heard, sentence by sentence.

`report` is a pure function of a take (see takes.py). `take_list` and `take_report` read the takes folder.

The heard words are lined up with the script by the best path through it (Viterbi): read on, leave a word
out, talk off the script and come back, or (at a cost) jump to another place, which is how a line said again
shows up.
"""

import re
import time
from bisect import bisect_left
from difflib import SequenceMatcher
from itertools import pairwise
from pathlib import Path

from cuefollow.prompter import likeness, plain, read_script
from cuefollow.takes import read_take, take_files

JUMP = 4.0  # Cost to move elsewhere in the script; 1 less to the start of a sentence.
OFF = 0.01  # Cost per off-script word: nearly free, but a match wins a tie.
ASIDE = 6  # More unmatched words in a row than this are talk, not a changed line.
SMALL = frozenset(["a", "an", "the", "um", "uh", "erm", "hmm", "mm", "ah"])  # Never a difference.


def heard_words(events: list[dict], before: list[str]) -> list[tuple[str, float, int | None]]:
    """(word, seconds when first heard in its place, script word jumped to by hand just before it)."""
    done: list[list] = []
    # Words from before this take count as paused, so they are left out.
    now: list[list] = [
        [w, 0.0, None, True] for w in before
    ]  # [word, t, jump, paused] of the recogniser's current list
    paused, jump = False, None
    for e in events:
        if "jump" in e:
            jump = e["jump"]
        elif "paused" in e:
            paused = e["paused"]
        elif "words" in e:
            start, words = e["from"], e["words"]
            if not start and not words:  # The recogniser started over (another microphone).
                done, now = done + now, []
                continue
            old, now = now[start:], now[:start]
            for k, word in enumerate(words):
                if k < len(old):
                    now.append([word, *old[k][1:]])
                else:
                    now.append([word, e["t"], jump, paused])
                    jump = None
    return [(p, t, j) for word, t, j, off in done + now if not off and (p := plain(word))]


def near(a: str, b: str) -> float:
    """likeness(), asking only when enough letters are shared for it to say yes. Most pairs are not."""
    if 8 * sum(c in b for c in a) < 3 * (len(a) + len(b)):
        return -1.0
    return likeness(a, b)


def align(script: list[str], starts: set[int], heard: list[tuple], at: int) -> list[tuple[int, int]]:
    """(heard index, script index) for every heard word that matches its place."""
    n, low = len(script), -1e9
    scores: dict[str, list[float]] = {}
    best = [-JUMP] * (n + 1)  # Best score at each position after the words so far.
    best[at] = 0.0
    off_kind = bytearray(n + 1)  # 1 where `best` is the off-script state.
    columns = []
    distinct = set(script)
    for word, _, jump in heard:
        if (like := scores.get(word)) is None:
            known = {w: near(word, w) for w in distinct}
            like = scores[word] = [known[w] for w in script]
        top = max(best)
        source = best.index(top)
        source = (source, off_kind[source])
        if jump is not None:
            jump = max(0, min(jump, n))
            best[jump] = top
        # code: 0 read on, 1 jumped here, 2 left this script word out.
        code, kinds = bytearray(n + 1), bytearray(n + 1)
        row = [best[0] - OFF]
        kinds[0] = 1
        left = low  # Best "on the script" score one position back, in this column.
        for j in range(1, n + 1):
            s = like[j - 1]
            on = best[j - 1] + s
            if s > 0 and (jumped := top - (JUMP - (j - 1 in starts)) + s) > on:
                on, code[j] = jumped, 1
            if left - 1 > on:
                on, code[j] = left - 1, 2
            left = on
            off = best[j] - OFF
            if off > on:
                row.append(off)
                kinds[j] = 1
            else:
                row.append(on)
        columns.append((code, kinds, off_kind, source, jump))
        best, off_kind = row, kinds
    pairs: list[tuple[int, int]] = []
    j = best.index(max(best))
    off = off_kind[j]
    for i in range(len(heard) - 1, -1, -1):
        code, _, before, source, jump = columns[i]
        if not off:
            while code[j] == 2:
                j -= 1
            if scores[heard[i][0]][j - 1] > 0:
                pairs.append((i, j - 1))
            if code[j] == 1:
                j, off = source
                continue
            j -= 1
        if j == jump:
            j, off = source
        else:
            off = before[j]
    return pairs[::-1]


def sentences(text: str) -> list[list[str]]:
    """The script's sentences, as their words. Headings and stage notes are not read."""
    found: list[list[str]] = []
    for kind, paragraph in read_script(text):
        if kind != "say":
            continue
        current: list[str] = []
        for word in paragraph.split():
            current.append(word)
            if re.search(r"[.!?…][\"'”’)]*$", word):
                found.append(current)
                current = []
        if current:
            found.append(current)
    return found


def same_enough(missing: list[str], added: list[str]) -> bool:
    """A word or two the recogniser probably misheard, such as "threw" for "through"."""
    missing = [w for w in missing if w not in SMALL]
    added = [w for w in added if w not in SMALL]
    if not missing and not added:
        return True
    if not (0 < len(missing) <= 2 and 0 < len(added) <= 2):
        return False
    return SequenceMatcher(None, "".join(missing), "".join(added)).ratio() >= 0.5


def report(meta: dict, events: list[dict]) -> dict:
    """The sentences that need attention, and a count of the fine ones. Times are when words were recognised."""
    lines = sentences(meta["text"])
    words: list[str] = []  # Script words that can be heard, plain.
    where: list[tuple[int, int]] = []  # For each: (sentence, place in it)
    index: list[int] = []  # Its number among all words, as the prompter counts them.
    count = 0
    plains: list[list[str]] = []
    for s, line in enumerate(lines):
        plains.append([p for w in line if (p := plain(w))])
        place = 0
        for w in line:
            if p := plain(w):
                words.append(p)
                where.append((s, place))
                index.append(count)
                place += 1
            count += 1
    heard = [
        (w, t, None if j is None else bisect_left(index, j))
        for w, t, j in heard_words(events, meta.get("heard", []))
    ]
    at = bisect_left(index, meta.get("at", 0))
    starts = {i for i, (_, place) in enumerate(where) if not place}
    pairs = align(words, starts, heard, at) if words else []

    groups: list[tuple[int, list[tuple[int, int]]]] = []  # (sentence, [(heard index, place)])
    for i, j in pairs:
        s, place = where[j]
        if groups and groups[-1][0] == s and place > groups[-1][1][-1][1]:
            groups[-1][1].append((i, place))
        else:
            groups.append((s, [(i, place)]))
    # One stray word is no attempt.
    groups = [(s, g) for s, g in groups if len(g) >= min(2, len(plains[s]))]
    used = {i for _, g in groups for i, _ in g}

    def moment(t: float) -> dict:
        return {
            "seconds": round(t, 1),
            "clock": time.strftime("%H:%M:%S", time.localtime(meta["started"] + t)),
        }

    def attempt(s: int, anchors: list[tuple[int, int]]) -> dict:
        size = len(plains[s])
        (first, lead), (last, tail) = anchors[0], anchors[-1]
        a, b = first, last
        # A misheard first or last word sits just outside the matches.
        while first - a < lead and a and a - 1 not in used and heard[first][1] - heard[a - 1][1] < 3:
            a -= 1
        while b - last < size - 1 - tail and b + 1 < len(heard) and b + 1 not in used:
            if heard[b + 1][1] - heard[last][1] >= 3:
                break
            b += 1
        said: list[str] = []
        differs = False
        marks = [(a - 1, -1), *anchors, (b + 1, size)]
        for (i, p), (k, q) in pairwise(marks):
            added = [w for w, _, _ in heard[i + 1 : k]]
            if len(added) > ASIDE:
                added = []
            differs |= not same_enough(plains[s][p + 1 : q], added)
            said += added + ([heard[k][0]] if k <= b else [])
        complete = lead <= 1 and tail >= size - 2 and len(anchors) >= (0.7 if size > 3 else 0.5) * size
        return {
            "start": moment(heard[a][1]),
            "end": moment(heard[b][1]),
            "complete": complete,
            "heard": " ".join(said),
            "differs": differs,
            "places": {p for _, p in anchors},
        }

    tries: list[list[dict]] = [[] for _ in lines]
    for s, anchors in groups:
        tries[s].append(attempt(s, anchors))
    reached = max((s for s, t in enumerate(tries) if t), default=-1)

    out: list[dict] = []
    fine = 0
    for s, line in enumerate(lines):
        if not plains[s]:
            continue
        said = tries[s]
        if not said and at < len(where) and s < where[at][0]:
            continue  # The take began further on.
        entry: dict = {"sentence": s + 1, "text": " ".join(line)}
        if s > reached:
            left = sum(bool(p) for p in plains[s:])
            out.append(entry | {"kind": "not_reached", "again": False, "left": left})
            break
        covered = set().union(*(t["places"] for t in said))
        if len(covered) < 0.5 * len(plains[s]):
            entry |= {"kind": "skipped", "again": True}
            if said:
                entry |= {k: said[-1][k] for k in ("heard", "start", "end")}
            out.append(entry)
            continue
        keep = next((t for t in reversed(said) if t["complete"]), None)
        best = keep or said[-1]
        if len(said) > 1:
            entry |= {
                "kind": "repeated",
                "again": not keep or keep["differs"],
                "attempts": [
                    {k: t[k] for k in ("start", "end", "complete")} | {"keep": t is keep} for t in said
                ],
            }
            if keep and keep["differs"]:
                entry["heard"] = keep["heard"]
        elif best["differs"]:
            entry |= {"kind": "changed", "again": True} | {k: best[k] for k in ("heard", "start", "end")}
        else:
            fine += 1
            continue
        out.append(entry)
    return {
        "script": meta["script"],
        "date": time.strftime("%Y-%m-%d %H:%M", time.localtime(meta["started"])),
        "started": moment(0)["clock"],
        "seconds": round(events[-1]["t"]) if events else 0,
        "fine": fine,
        "again": sum(e["again"] for e in out),
        "lines": out,
    }


def take_list(folder: Path) -> list[dict]:
    """Every take, newest first."""
    found = []
    for file in take_files(folder):
        try:
            meta, events = read_take(file)
            found.append(
                {
                    "name": file.stem,
                    "script": meta["script"],
                    "date": time.strftime("%Y-%m-%d %H:%M", time.localtime(meta["started"])),
                    "seconds": round(events[-1]["t"]) if events else 0,
                }
            )
        except OSError, ValueError, LookupError:  # A damaged file is not a take.
            continue
    return found


def followed(meta: dict, events: list[dict]) -> bool:
    """Whether the voice moved the text by 2 words or more. Moves by hand do not count."""
    at, moved = meta["at"], 0
    for e in events:
        if "words" in e:
            moved += abs(e["at"] - at)
        at = e.get("at", e.get("jump", at))
    return moved >= 2


def take_report(folder: Path, name: str | None = None) -> dict | None:
    """The report of the named take, or of the newest one that followed the script. None without one."""
    for take in take_list(folder):
        meta, events = read_take(folder / f"{take['name']}.jsonl")
        if take["name"].lower() == name.lower() if name is not None else followed(meta, events):
            return {"take": take["name"]} | report(meta, events)
    return None
