# CueFollow, for agents that change the code

To install or use it, read [the skill](skills/cuefollow/SKILL.md) instead.

One background program (`cuefollow run`, in `src/cuefollow/prompter.py`) owns the window, the microphone, the scripts and the settings. The control page and the `cuefollow` command both send it JSON at `POST http://127.0.0.1:47800/api`. Add an action once, in `Prompter.do`.

| File in `src/cuefollow` | Owns |
|---|---|
| `prompter.py` | Window, microphone, settings (`SETTINGS`), commands |
| `speech.py` | The speech models: `load`, `choices` and one class for each kind. Nothing else knows which one runs |
| `tracker.py` | The words of a script and the place in them (`read_script`, `Tracker`) |
| `takes.py`, `report.py`, `replay.py` | The record of each reading, what to record again, bad takes as tests |
| `style.py` | Markdown, emoji, and all drawing of script text |
| `notes.py`, `pace.py`, `shortcuts.py` | Stage notes, time left and the clocks, keys that work in any program |
| `remote.py` | The phone server: Tailscale address, port + 100, a secret key and a short list of commands |
| `page.html` | Built from `page/` (React, shadcn on UI SDK). Never edit it by hand |

- **Set `CUEFOLLOW_TEST=1` for every test run of the program.** It uses its own port, files in the temp folder and an off-screen window. Without it you act on the user's real prompter, maybe in a recording. Several copies at once: use port numbers above 47801 instead of 1.
- Run from source: `uv run cuefollow status`. After a code change, `uv run cuefollow quit` first.
- Checks: `uv run scripts/check.py` runs all of them, as GitHub does: Ruff, ty, the page (`pnpm check`, and whether `page.html` is a fresh build) and each `tests/test_*.py`. It needs Node and pnpm, prints the output of what failed, and ends with exit code 1 then. On Linux: `xvfb-run -a uv run scripts/check.py`; it names the tests that only Windows can run.
- After a change in `page/`: `pnpm build` there, and commit the new `page.html`.
- After a change to `Tracker`: `uv run tests/bench_tracker.py SCRIPT.md`, before and after.
- Test shortcuts by posting `WM_HOTKEY` to the thread (see `tests/test_shortcuts.py`), never with real key presses.
- The Elgato Prompter is found by panel code `IDI3311` (screen) and USB `17E9:FF1A` (cable). Both were seen on one device; if yours differs, please open an issue with the `ids` from `cuefollow doctor`. Another model, such as the Prompter XL (codes not known yet): add its codes to `PROMPTER_PANELS` and `PROMPTER_USB` in `prompter.py`, nothing else. Never guess them.
- User files live in `~/CueFollow` (or `CUEFOLLOW_HOME`). Never commit scripts, takes or `phone.json`.
