"""Replay a recorded take through today's Tracker, so a bad reading becomes a test. For developers.

  uv run python -m cuefollow.replay TAKE        (a file, or `latest`) prints one JSON report
  ... replay.py TAKE --keep NAME --expect "phrase" [--from SECONDS] [--to SECONDS]
                                                          saves tests/takes/NAME.jsonl for test_replay.py

`--expect` is the last words that should be behind the text at the end. The report compares with what the
recording says the text did; trouble spots also come from the recording. takes.py owns the format of a take.
A kept take adds to its first line: "expect" (script word) and "expect_words", and when it was cut, "t",
"heard", "ignore", "read" and "paused" (what the tracker had at the cut).
"""

import argparse
import json
import sys
from pathlib import Path

from cuefollow.prompter import TAKES
from cuefollow.takes import read_take, take_files
from cuefollow.tracker import COMMON, Tracker, plain, read_script

KEPT = Path("tests/takes")  # Run it from the repository.
# The speech model answers every 0.1 s, but a take only records changes. A longer gap means the program
# handled the same words again at least once, which can move the text once more.
QUIET = 0.15


def script_words(header: dict) -> list[str]:
    return [w for kind, text in read_script(header["text"]) if kind == "say" for w in text.split()]


def simulate(header: dict, events: list[dict]) -> tuple[list[dict], Tracker, list[str], bool, float]:
    """Feed the events as `Prompter.tick`, `go` and `pause` do. Returns (steps, tracker, heard, paused, t)."""
    tracker = Tracker(script_words(header))
    heard = list(header.get("heard", []))
    tracker.at, tracker.ignore, tracker.read, tracker.heard = (
        header["at"],
        header.get("ignore", 0),
        header.get("read", 0),
        len(heard),
    )
    paused, last, recorded = (
        header.get("paused", False),
        header.get("t", 0.0),
        header["at"],
    )
    steps: list[dict] = []

    def feed() -> None:  # Copied from Prompter.tick.
        if paused:
            tracker.heard = tracker.ignore = len(heard)
        else:
            tracker.hear(heard)

    for event in events:
        if event["t"] - last > QUIET:
            feed()
        last, before = event["t"], recorded
        if "words" in event:
            heard[event["from"] :] = event["words"]
            feed()
            kind, recorded = "words", event["at"]
        elif "jump" in event:
            tracker.jump(event["jump"])
            kind, recorded = "jump", event["jump"]
        else:
            kind, paused = "pause", event["paused"]
        steps.append(
            {
                "t": last,
                "kind": kind,
                "before": before,
                "recorded": recorded,
                "replayed": tracker.at,
                "paused": paused,
                "count": len(heard),
                "words": heard[-40:],
            }
        )
    return steps, tracker, heard, paused, last


def matching_run(said: list[str], script: list[str]) -> list[str]:
    """The longest run of heard words that is in the script, word for word and in order."""
    # shortcut: one misheard word splits a run; match loosely (likeness) if real stalls are missed.
    best: list[str] = []
    above = [0] * (len(script) + 1)
    for i, word in enumerate(said):
        row = [0] * (len(script) + 1)
        for j, other in enumerate(script):
            if word == other:
                row[j + 1] = above[j] + 1
                if row[j + 1] > len(best):
                    best = said[i + 1 - row[j + 1] : i + 1]
        above = row
    return best


def trouble(steps: list[dict], words: list[str], heard_before: int) -> list[dict]:
    """Places where the reading probably went wrong, judged from the recording."""
    script = [plain(w) for w in words]
    spots: list[dict] = []

    def spot(kind: str, t: float, was: int, to: int, **more) -> None:
        around = [s["words"] for s in steps if s["t"] <= t + 3]
        spots.append(
            {"kind": kind, "t": t, "from_word": was, "to_word": to}
            | {"script_there": " ".join(words[was : was + 8])}
            | more
            | {"heard": " ".join(around[-1][-16:]) if around else ""}
        )

    spoke = jumped = -100.0
    moved_at = heard_before  # How many words had been heard when the text last moved.
    stalled = False
    for n, step in enumerate(steps):
        t, was, to = step["t"], step["before"], step["recorded"]
        if was != to or step["kind"] == "pause" or step["paused"]:
            moved_at, stalled = step["count"], False
        if step["kind"] == "jump":
            if t - jumped <= 3:
                spots[-1]["to_word"] = to  # Several presses in a row are one correction.
                jumped = t
            elif t - spoke <= 3 and not step["paused"]:
                spot("correction", t, was, to)
                jumped = t
        elif step["kind"] == "words":
            spoke, jumped = t, -100.0
            if not -3 <= to - was <= 6:
                for later in steps[n + 1 :]:
                    if later["t"] - t > 10:
                        break
                    x = later["recorded"]
                    back = later["kind"] == "jump" or not -3 <= x - later["before"] <= 6  # Not by reading on.
                    if back and abs(x - to) > 6 and abs(x - was) < abs(x - to):
                        spot(
                            "leap_undone",
                            t,
                            was,
                            to,
                            undone_t=later["t"],
                            undone_word=x,
                        )
                        break
            moved_at = min(moved_at, step["count"])
            new = step["count"] - moved_at
            if not stalled and not step["paused"] and new >= 5:
                said = [p for w in step["words"][-new:] if (p := plain(w))]
                run = matching_run(said, script)
                if len(run) >= 5 and any(w not in COMMON for w in run):
                    stalled = True
                    spot("stalled", t, to, to, matching=" ".join(run))
    return spots


def report(header: dict, events: list[dict]) -> dict:
    words = script_words(header)
    steps, tracker, *_ = simulate(header, events)
    recorded = steps[-1]["recorded"] if steps else header["at"]
    first = next((s for s in steps if s["recorded"] != s["replayed"]), None)
    if first:
        first = {k: first[k] for k in ("t", "kind", "recorded", "replayed")} | {
            "heard": " ".join(first["words"][-16:])
        }
    result = {
        "script": header["script"],
        "end_matches": tracker.at == recorded,
        "end": {"recorded": recorded, "replayed": tracker.at},
        "first_difference": first,
        "trouble": trouble(steps, words, len(header.get("heard", []))),
    }
    if "expect" in header:
        result["expect"] = {
            "word": header["expect"],
            "ok": tracker.at == header["expect"],
        }
    return result


def place_after(words: list[str], phrase: str) -> int:
    """The script word that follows the phrase."""
    script, wanted = (
        [plain(w) for w in words],
        [p for w in phrase.split() if (p := plain(w))],
    )
    n = len(wanted)
    found = [i + n for i in range(len(script)) if n and script[i : i + n] == wanted]
    if len(found) != 1:
        how = "not in the script" if not found else f"in the script {len(found)} times: give more words"
        raise ValueError(f'"{phrase}" is {how}.')
    return found[0]


def cut(header: dict, events: list[dict], start: float, end: float, expect: str) -> tuple[dict, list[dict]]:
    """The take between two times, with what the tracker had heard and where it stood at the first."""
    first = next((i for i, e in enumerate(events) if e["t"] >= start), len(events))
    kept = [e for e in events[first:] if e["t"] <= end]
    if not kept:
        raise ValueError(f"Nothing was recorded from {start} to {end} seconds.")
    header = header | {
        "expect": place_after(script_words(header), expect),
        "expect_words": expect,
    }
    if not first:
        return header, kept
    steps, tracker, heard, paused, last = simulate(header, events[:first])
    # Drop the words no later event can reach, and count the rest from the new start.
    drop = max(0, min([len(heard), *(e["from"] for e in kept if "words" in e)]) - Tracker.TAIL)
    state = {
        "t": last,
        "at": steps[-1]["recorded"],
        "heard": heard[drop:],
        "ignore": max(0, tracker.ignore - drop),
        "read": max(0, tracker.read - drop),
        "paused": paused,
    }
    return header | state, [e | {"from": e["from"] - drop} if "words" in e else e for e in kept]


def main() -> None:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument("take", help="a take file, or latest")
    parser.add_argument("--keep", metavar="NAME", help="save it as tests/takes/NAME.jsonl")
    parser.add_argument("--expect", metavar="PHRASE", help="words the text should end just after")
    parser.add_argument("--from", dest="start", type=float, metavar="SECONDS")
    parser.add_argument("--to", dest="end", type=float, metavar="SECONDS")
    args = parser.parse_args()
    if args.keep is None and (args.expect, args.start, args.end) != (None, None, None):
        parser.error("--expect, --from and --to go with --keep.")
    if args.keep is not None and (args.expect is None or Path(args.keep).name != args.keep):
        parser.error("--keep takes a plain name, and needs --expect.")

    found = take_files(TAKES) if args.take == "latest" else [Path(args.take)]
    if not found:
        sys.exit(f"No takes in {TAKES}.")
    file = found[0]
    try:
        header, events = read_take(file)
        out = {"take": str(file)}
        if args.keep is not None:
            start = 0.0 if args.start is None else args.start
            end = float("inf") if args.end is None else args.end
            header, events = cut(header, events, start, end, args.expect)
            KEPT.mkdir(exist_ok=True)
            kept = KEPT / f"{args.keep}.jsonl"
            with kept.open("x", encoding="utf-8", newline="\n") as f:  # "x": never write over a kept take.
                f.writelines(json.dumps(line, ensure_ascii=False) + "\n" for line in (header, *events))
            out = {"kept": str(kept)}
        out |= report(header, events)
    except (OSError, ValueError, KeyError, IndexError) as e:
        sys.exit(f"{type(e).__name__}: {e}")
    print(json.dumps(out, indent=2))  # Plain ASCII, so any console takes it.


if __name__ == "__main__":
    main()
