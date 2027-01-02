# Use another speech model

The setting `speech_model` chooses what turns your voice into words:

| Value | Model |
|---|---|
| `Automatic` (default) | Your own `engine.py` when there is one, otherwise TinyASR |
| `TinyASR` | The built-in model |
| A file name, such as `moonshine-streaming-tiny-Q8_0.gguf` | That file in the `models` folder |

`cuefollow settings` lists the values you can use now, as `speech_model.choices`.

## Use a model from Handy

[Handy](https://handy.computer) is a free dictation app. CueFollow can run the same live model files, with the same library, [transcribe.cpp](https://github.com/handy-computer/transcribe.cpp). You do not need Handy itself.

1. Add the library (about 20 MB to download):

   ```sh
   cuefollow quit
   uv tool install --force "cuefollow[gguf] @ git+https://github.com/Today20092/cuefollow"
   ```

2. Make a folder `models` in your `CueFollow` folder (`cuefollow doctor` prints the path as `folder`). Put a model in it, such as [moonshine-streaming-tiny-Q8_0.gguf](https://huggingface.co/handy-computer/moonshine-streaming-tiny-gguf/blob/main/moonshine-streaming-tiny-Q8_0.gguf) (50 MB, English, MIT license).
3. Choose it on the control page, at the top under **Speech model**, or with a command. Then check it:

   ```sh
   cuefollow set speech_model=moonshine-streaming-tiny-Q8_0.gguf
   cuefollow doctor
   ```

`cuefollow set speech_model=default` goes back.

- **Choose a model with "streaming" in its [description](https://github.com/handy-computer/transcribe.cpp#readme).** Whisper and most Parakeet models give their words only after you stop, so CueFollow refuses them.
- It runs on the processor, so the graphics card stays free. Larger models are more accurate and slower. If the text falls behind your voice, use a smaller one.
- Only `moonshine-streaming-tiny` was tested, on Linux with a recorded speech. On a busy 4-core PC from 2014 it needed 0.6 to 0.9 s of work for each second of talk. It was usually 0.1 s behind, but up to 6 s behind when the speaker did not pause for 23 s. TinyASR was the better choice on a slow PC, measured with its model before the one of 2027-01-02.

## Use any other model

Put a file named `engine.py` in your `CueFollow` folder (`cuefollow doctor` prints the path as `folder`). While the setting is `Automatic`, it replaces the built-in model. It needs one class:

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

The built-in class `TinyAsr` in [speech.py](../src/cuefollow/speech.py) is a working example. TinyASR also has [model files for 75 languages](https://huggingface.co/TelegramMessenger/TinyASR), but CueFollow has been tested only in English.
