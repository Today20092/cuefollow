"""Run: uv run tests/test_tracker.py

The text stays when words from far away in the script are said here, and still follows a real jump.
"""

from cuefollow.tracker import Tracker

# A made-up script: every part has its own text and the same closing lines.
TOPICS = (
    ("tripod", "Spread the legs wide, lock every clamp, and hang a sandbag from the middle hook."),
    ("camera", "Put the camera and its charger on the shelf before the battery runs flat."),
    ("lantern", "Trim the wick with scissors, pour paraffin slowly, and wipe away each spill."),
    ("notebook", "Write one honest sentence each morning, then draw a small square beside it."),
    ("kettle", "Boil vinegar inside it twice a year and the chalk comes off like paper."),
    ("bicycle", "Oil the chain after rain, pump both tyres, and tighten the loose saddle bolt."),
    ("window", "Rub old newspaper over the glass until the last streak has disappeared."),
    ("garden", "Plant garlic along the fence because the rabbits cannot stand its smell."),
)
CLOSE = "If this helped you, the full list is in the description down below."
TOLD = ("Nobody told me that.", "It took me years.")  # Every other part.
SCRIPT = " ".join(
    f"Now we look at the {name}. {text} {CLOSE} {TOLD[i % 2]} See you soon."
    for i, (name, text) in enumerate(TOPICS)
).split()
ASIDE = "um hold on let me drink some water"


def after(phrase: str, last: bool = False) -> int:
    n = len(phrase.split())
    found = [i + n for i in range(len(SCRIPT)) if SCRIPT[i : i + n] == phrase.split()]
    assert found, phrase
    return found[-1 if last else 0]


def reading(at: int) -> tuple[Tracker, list[str]]:
    """Someone who has just read up to `at`."""
    t, heard = Tracker(SCRIPT), []
    t.jump(max(0, at - 20))
    say(t, heard, " ".join(SCRIPT[max(0, at - 20) : at]))
    assert t.at == at
    return t, heard


def say(t: Tracker, heard: list[str], words: str) -> list[int]:
    """Every place the text was at while these words were said."""
    places = []
    for word in words.split():
        heard.append(word)
        places.append(t.hear(heard))
    return places


def stays(at: int, words: str) -> None:
    t, heard = reading(at)
    places = say(t, heard, words)
    assert all(-3 <= place - at <= 12 for place in places), f"{words!r} moved {at} to {places}"


END = len(SCRIPT)

# A few words from far above, said near the end.
for echo in ("the camera and", "lock every clamp, and", "Trim the wick with scissors,"):
    stays(END, f"{ASIDE} {echo} or whatever you call it")
# Three words from a few lines back.
stays(after("Now we look at the notebook.") - 9, "the camera and")
stays(after("Boil vinegar inside it twice a year"), "one honest sentence")
# The closing lines are almost the same in every part, and "hold" sounds like "told", which is above.
for stop in ("the description down", "the description down below."):
    stays(after(stop, last=True), ASIDE)
# The model hears half words first, and then corrects them.
t, heard = reading(after("Rub old newspaper"))
for word in SCRIPT[t.at : END - 4]:
    was = t.at
    for guess in (word[:2], "told", word):
        assert -3 <= t.hear([*heard, guess]) - was <= 6, f"{guess} moved {was} to {t.at}"
    heard.append(word)
assert t.at == END - 4


def follows(at: int, start: int, within: int, before: str = "") -> None:
    """The text finds someone who goes on from `start`, after at most `within` words."""
    t, heard = reading(at)
    say(t, heard, before)
    places = say(t, heard, " ".join(SCRIPT[start : start + within]))
    assert places[-1] == start + within, f"from {at} to {start}: {places}"


line = after("Rub old newspaper") - 3
follows(line + 11, line, 4)  # The last line again.
follows(END, after("Now we look at the garden.") - 5, 8)  # The last paragraph again.
follows(END, after("Trim the wick") - 3, 8)  # Far back.
follows(END, after("Trim the wick") - 3, 9, ASIDE)  # Far back, after other talk.
follows(20, after("Plant garlic along") - 3, 6)  # Far ahead.
follows(line, line, 3, f"{ASIDE} and call my sister")  # On from the same place, after other talk.

# The same line in two far places does not tell which one is meant. The words after it do.
twice = "Measure the plank twice before you saw it, then sand the"
t, heard = (
    Tracker(f"{twice} rough edges. {' '.join(SCRIPT)} {twice} curved handle. {' '.join(SCRIPT)}".split()),
    [],
)
t.jump(end := len(t.words))
assert set(say(t, heard, twice)) == {end}
assert say(t, heard, "rough edges.")[-1] == len(twice.split()) + 2

# After a manual jump, what was heard before does not count.
t, heard = reading(END)
say(t, heard, "Trim the wick with scissors,")
t.jump(line)
assert say(t, heard, " ".join(SCRIPT[line : line + 3])) == [line + 1, line + 2, line + 3]
print("ok")
