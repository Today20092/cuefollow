# CueFollow

**A free teleprompter that follows your voice, for the Elgato Prompter on Windows.**

[Set it up](#set-it-up) · [Use it](#use-it) · [How it works](docs/how-it-works.md) · [Use another speech model](docs/models.md)

> The Elgato Prompter application sucks, and the voice thing never has worked for me. I bought this two years ago, really excited about the teleprompter and being able to use it with my voice and have it track my words. But they never ended up making it good for Windows.
>
> So this is now using any model you'd like, extremely fast, very light, very friendly, and it works on Windows. And it was made in less than a few hours.
>
> Ayoub

*AI wrote the code and everything below this line.*

---

<img src="docs/images/prompter.png" alt="The prompter screen: a numbered list with bold words and emoji, a stage note in orange, and the time left" width="720" height="422">

Read out loud and the text keeps up. Stop, talk about something else, or go back three paragraphs and start again: it finds you.

- **Fast and light.** A 37 MB speech model runs on your processor, so the graphics card stays free for OBS.
- **Private.** It works offline. It saves the words it heard on your PC, never the sound.
- **No Elgato needed.** Any second screen works, or a window.

> [!NOTE]
> This is a work in progress that gets little maintenance. It has been tested on one PC, in English.

## Set it up

Paste this into your coding agent (Claude Code, Codex, Cursor or another):

```text
Set up CueFollow from https://github.com/Today20092/cuefollow on this PC and read its skill.
```

Or do it yourself, with [uv](https://docs.astral.sh/uv/getting-started/installation/) and Git installed:

```powershell
uv tool install git+https://github.com/Today20092/cuefollow
cuefollow doctor     # checks the speech model, microphone and screen
cuefollow shortcut   # puts an icon on your desktop
cuefollow            # opens the control page
```

For the Elgato Prompter, open [Elgato Studio](https://www.elgato.com/us/en/explorer/products/capture/elgato-studio-software-overview/), select your Prompter in the list on the left and switch it to **Display** mode. Windows then uses it as an extra monitor.

- **Still on Camera Hub?** Set **Prompter > Content > Type** to **Display**. Elgato Studio needs Windows 11, so Windows 10 stays on Camera Hub.
- **Prompter XL?** Not tested, and not recognized by itself yet. Switch it to Display mode, then choose its 1920x1080 screen under **Screen** on the control page. Please [open an issue](https://github.com/Today20092/cuefollow/issues) with the `ids` part of `cuefollow doctor`, so that the next version finds it.

## Use it

Press **Turn on** and read. A short welcome script is there to try.

<img src="docs/images/page.png" alt="The control page during a take: the text as the prompter shows it, whether it follows your voice, and buttons to pause and move" width="720" height="433">

| You want to | Do this |
|---|---|
| Go back | Start reading from there, or press **Ctrl+Alt+←** |
| Pause | **Ctrl+Alt+Space**, also while OBS is in front |
| Restart the part | **Ctrl+Alt+↑** |
| Give yourself a note | Write it in `[square brackets]`. It shows in orange and is not read. |
| Format the text | The editor shows it as you type: **Live**, **Source** or **Preview**. Use `1.` or `-` for lists, `**bold**`, `*italic*` and emoji 🎉. Numbers and emoji are not read. |
| Know what to record again | Turn it off. The page lists the lines you skipped or changed. **Record again** takes you back to one. |
| Turn off what you do not use | **Settings**: last take, time left, stage notes and keyboard shortcuts |
| Get ready first | `cuefollow set countdown=5` counts down on the prompter each time you turn it on. `timer=show` shows how long you have been reading |
| Scroll without your voice | `cuefollow set scroll=steady speed=140`, in words a minute. It uses no microphone, and keeps no list of lines to record again. `scroll=voice` goes back |
| Use your phone as a remote | Press **Use your phone**. Both devices need [Tailscale](https://tailscale.com). |

Your scripts are plain text files in `CueFollow\scripts` in your user folder.

## For agents

Every action on the page is also a command that prints JSON. Errors say what to do next.

```sh
cuefollow save "My talk" talk.md     # "## Title" starts a part, [notes] are not read
cuefollow on "My talk"
cuefollow set size=64 font=Georgia
cuefollow go "my favorite part"
cuefollow report                     # what to record again
```

- [The skill](skills/cuefollow/SKILL.md) covers setup and daily use. Install it with `npx skills add Today20092/cuefollow`.
- [AGENTS.md](AGENTS.md) is for changing the code.

## Built with

| Job | Made by others |
|---|---|
| Turns speech into words | [TinyASR](https://github.com/dkaraush/tinyasr) |
| Runs other speech models, if you add them | [transcribe.cpp](https://github.com/handy-computer/transcribe.cpp), from the makers of [Handy](https://handy.computer) |
| Hears when someone speaks | [Silero VAD](https://github.com/snakers4/silero-vad) 6.3 |
| Microphone and color emoji | [sounddevice](https://github.com/spatialaudio/python-sounddevice), [Pillow](https://github.com/python-pillow/Pillow) |
| Control page | [shadcn/ui](https://ui.shadcn.com) on [UI SDK](https://ui-sdk.dev), [React](https://react.dev), [Tailwind CSS](https://tailwindcss.com) |
| Icons and font | [Lucide](https://lucide.dev), [Geist](https://github.com/vercel/geist-font) |
| QR code for the phone | [uqr](https://github.com/unjs/uqr) |
| Install and build | [uv](https://docs.astral.sh/uv/), [Vite](https://vite.dev) |

Thank you to the people who make them.

## Update or remove

`cuefollow quit`, then `uv tool upgrade cuefollow` or `uv tool uninstall cuefollow`. Your scripts stay.

## License

[MIT](LICENSE). The parts above keep [their own licenses](THIRD_PARTY.md). This project is not connected to Elgato or Corsair.
