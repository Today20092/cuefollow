# How it works

1. **Listen.** The microphone goes to [TinyASR](https://github.com/dkaraush/tinyasr), a small speech model on the processor. It returns words while you speak and corrects the last ones as it hears more. Other programs, such as OBS, can use the same microphone.
2. **Find the place.** The last 8 words are compared with the whole script. A small step needs little proof. A jump needs more matching words, and common words such as "the" do not count as proof. That is why it waits while you talk about something else.
3. **Move.** The text glides to the word you say next.

## Without your voice

With `scroll=steady` the text moves at `speed` words a minute, and the microphone and the speech model stay off. Short lines and headings are evened out, so it does not lurch. At the end it stops.

- Nobody listens, so there is no take, no report and no measurement of your speed. Switch to steady in the middle of a reading and its take ends there.
- `cuefollow speed measured` sets the speed to your own, from what you read by voice since the program started. It needs 20 seconds of reading.
- The countdown runs each time the prompter is turned on, once the microphone is ready. **Record again** turns the prompter on when it is off, so it gets the countdown too. **Continue** after a pause does not: you are already in front of the camera. Pausing in the countdown stops it, and Continue starts it over.
- The session timer starts when the text first moves by voice or by itself. It stands still during a pause and at the end of the script, and starts at 0 the next time you turn the prompter on.

## Measured on one PC, 2026-12-31

On 150 seconds of real talk, with 10% of the script words changed or removed:

| | |
|---|---|
| Typical delay after a word | 0.20 s |
| Delay for 9 of 10 words | 0.58 s |
| Text within 4 words of the voice | 98% |

The times leave out the microphone's own delay.

In a simulation with 5% of the words misheard, 250 restarts each, going back to an earlier sentence took 4 words, and to one of the last paragraphs 3 words. During 3,924 words of free talk on the same subject it jumped 7 times, mostly on phrases that are also in the script. Pause before a long aside.

## When it loses you

Each reading is kept in `CueFollow/takes`: the words heard, never the sound. With **Last take** off in the settings (`cuefollow set last_take=off`), new readings are not saved and old ones stay. In a copy of this repository:

```sh
uv run python -m cuefollow.replay latest
uv run python -m cuefollow.replay TAKE --keep NAME --expect "last words said" --from 10 --to 25
```

The first lists where the text probably went wrong. The second saves that moment in `tests/takes/` as a test. It holds your words, so read it before you share it.

## What is on your network

The control page answers only on this PC. The phone remote is off until you turn it on. Then it listens on your Tailscale address only, and every request needs the secret key from the link. Anyone with the link can move, pause and turn the prompter on or off, and see the current script name and the next words. Turning it off cancels the link.
