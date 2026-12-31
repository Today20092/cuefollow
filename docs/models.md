# Use another speech model

Put a file named `engine.py` in your `CueFollow` folder (`cuefollow doctor` prints the path as `folder`). It replaces the built-in model. It needs one class:

```python
class Engine:
    def restart(self) -> None:
        """Forget what was heard. Called each time the prompter turns on again."""

    def push(self, pcm: bytes) -> list[str]:
        """Take new sound: 32-bit float samples, mono, 16 kHz, about 0.1 s at a time.
        Return every word heard since the last restart. The last words may still change."""
```

- `push` must return in well under 0.1 s on average, or the text falls behind. Run a slow model in its own thread and return the newest words.
- Python runs this file with your rights. Use only code you trust.
- CueFollow has its own Python environment. Add packages with `uv tool install --with PACKAGE git+https://github.com/Today20092/cuefollow`, or let `engine.py` talk to a model server on your PC.

Then `cuefollow quit` and `cuefollow doctor`. It says `"model": "your engine.py"`, or what went wrong. Delete the file to go back to TinyASR.

The built-in class `TinyAsr` in [prompter.py](../src/cuefollow/prompter.py) is a working example. TinyASR also has [model files for 75 languages](https://huggingface.co/TelegramMessenger/TinyASR), but CueFollow has been tested only in English.
