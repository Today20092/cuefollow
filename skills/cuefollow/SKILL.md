---
name: cuefollow
description: >-
  Sets up and runs CueFollow, a voice-following teleprompter for the Elgato
  Prompter or any second screen on Windows, with the `cuefollow` command. Use to
  install or fix it, put a script on the teleprompter, turn it on or off, change
  its text size, font, screen or microphone, move to a part, see what to record
  again after a reading, or control it from a phone.
---

# CueFollow

`cuefollow` shows a script on a screen and scrolls it by listening to the user. Windows only. Each command prints one JSON document; an error has a `reason` and a `message`, and often `next` or `closest`. `cuefollow --help` lists every command.

## Set it up

1. Run `uv --version` and `git --version`. For a missing one: `winget install --id astral-sh.uv -e` or `winget install --id Git.Git -e`, then open a new shell.
2. `uv tool install git+https://github.com/Today20092/cuefollow`. It brings its own Python. If `cuefollow` is not found afterwards, run `uv tool update-shell` and open a new shell.
3. `cuefollow doctor`. It listens to the microphone for one second and keeps nothing. Work through `to_do`, and run it again after each fix. Steps in Windows Settings, Elgato Studio or the older Camera Hub are the user's: give them the words of `to_do`, and do not invent menu names.
4. `cuefollow shortcut` puts an icon on the desktop.
5. `cuefollow on Welcome`, and ask the user to read the first lines out loud. Setup is done when `cuefollow status` shows `word` above 0 and `problem: null`.

If the user has no Elgato Prompter, ask which screen to use and set it: `cuefollow set "screen=NAME"`, with a name from doctor's `screen.choices`. `Window` is an ordinary window.

A Prompter XL is not recognized by itself yet. Once it is in Display mode, run `cuefollow doctor` with it plugged in and again unplugged: the name that leaves `screen.choices` is the XL. Plug it in again, set that name, and ask the user to send the `ids` of the plugged-in run to https://github.com/Today20092/cuefollow/issues.

## The user may be recording

Commands that would disturb a reading fail with `reading_now`. Ask the user, or wait until `cuefollow status` says `reading_now: false`. Use `--force` only when they tell you to do it now. `set` always works.

## Put a script on the screen

1. Write a text file with only the words to say. `## Title` starts a part, a blank line ends a paragraph, and `[a note]` shows in orange and is never counted as words. Lists (`1.` or `-`), `**bold**`, `*italic*`, links and emoji show as such; list numbers and emoji are never words to say.
2. `cuefollow save "My talk" talk.md`. When the name exists, read it first (`cuefollow read "My talk"`), because users edit scripts by hand, then add `--replace`. The reply's `previous` is a copy of the old text.
3. `cuefollow on "My talk"` when they want to read. Done when the reply has `on: true` and `problem: null`.

Editing a file in the scripts folder also works: the screen follows within a second.

## Other jobs

| The user says | Run |
|---|---|
| "Bigger", "narrower", "another font" | `cuefollow set size=64 width=70 font=Georgia`. `cuefollow settings` gives limits. Unless they say how much, change by about 10 |
| "Go back", "start that part again" | `cuefollow back`, `cuefollow back part` |
| "Go to part 5", "to the ending" | `cuefollow go 5`, `cuefollow go "words of a title or of the text"`. Check `part.title` in the reply |
| "What do I record again?" | `cuefollow report`; `cuefollow takes` lists older readings. With `warnings` in the answer, Last take is off: these are old takes, not the last reading. Say so, and ask before you turn it on. |
| "Turn off the last take / the keyboard shortcuts" | `cuefollow set last_take=off` (new readings are not saved, old ones stay) or `cuefollow set shortcuts=off` (`shortcuts` in `status` is then empty) |
| "Count down before I start", "show how long I have been going" | `cuefollow set countdown=5`, `cuefollow set timer=show` |
| "Scroll by itself", "I have no microphone" | `cuefollow set scroll=steady speed=140` (words a minute); `scroll=voice` follows the voice again. `cuefollow speed faster`, `slower`, or `measured` for their own speed. It makes no take, so there is no report |
| "Use my phone" | `cuefollow panel`, then **Use your phone**. Needs Tailscale on both devices. `cuefollow phone` prints the same link, which holds a secret key: show it to the user only |
| "What are the shortcuts?" | `cuefollow status`, field `shortcuts` |
| "Use another speech model" | Read https://github.com/Today20092/cuefollow/blob/main/docs/models.md |
| "Turn it off" | `cuefollow off`, which also releases the microphone |
| "Update it" | `cuefollow quit`, then `uv tool upgrade cuefollow` |
