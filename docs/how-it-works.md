# How it works

1. **Listen.** The microphone goes to [TinyASR](https://github.com/dkaraush/tinyasr), a small speech model on the processor. It returns words while you speak and corrects the last ones as it hears more. Other programs, such as OBS, can use the same microphone.
2. **Find the place.** The last 12 words are compared with the script. A small step needs little proof. A jump needs more matching words the further it goes, and most going back: about 4 for the last line, 7 for a thousand words back. Common words such as "the" do not count as proof, words that come again count half, and words you already read here count for nothing. When the words fit several places, it goes to the nearest one in the last 80 words, or waits for the next words. That is why it waits while you talk about something else.
3. **Move.** The text glides to the word you say next.

## Measured on one PC, 2026-12-31

On 150 seconds of real talk, with 10% of the script words changed or removed:

| | |
|---|---|
| Typical delay after a word | 0.20 s |
| Delay for 9 of 10 words | 0.58 s |
| Text within 4 words of the voice | 98% |

The times leave out the microphone's own delay.

In a simulation on a speech of 5,022 words, with 5% of the words misheard and 60 restarts each, going back to an earlier sentence took 8 words, and to one of the last paragraphs 5 words. Near the end, 3 to 5 words that are also far above never moved the text; 8 words did in 38 of 60 tries. During 800 words of another speech on the same subject it jumped once. Pause before a long aside.

## When it loses you

Each reading is kept in `CueFollow/takes`: the words heard, never the sound. In a copy of this repository:

```sh
uv run python -m cuefollow.replay latest
uv run python -m cuefollow.replay TAKE --keep NAME --expect "last words said" --from 10 --to 25
```

The first lists where the text probably went wrong. The second saves that moment in `tests/takes/` as a test. It holds your words, so read it before you share it.

## What is on your network

The control page answers only on this PC. The phone remote is off until you turn it on. Then it listens on your Tailscale address only, and every request needs the secret key from the link. Anyone with the link can move, pause and turn the prompter on or off, and see the current script name and the next words. Turning it off cancels the link.
