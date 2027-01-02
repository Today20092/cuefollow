# Third-party parts

| Part | License | Where |
|---|---|---|
| [TinyASR](https://github.com/dkaraush/tinyasr) library and [English, Spanish, Italian and Portuguese model](https://huggingface.co/TelegramMessenger/TinyASR) | [Apache 2.0](src/cuefollow/engine/LICENSE) | `src/cuefollow/engine/tinyasr.dll`, `en-es-it-pt.tzf` |
| [Silero VAD](https://github.com/snakers4/silero-vad) 6.3 | MIT, below | `src/cuefollow/engine/silero_vad.onnx` |
| [Pillow](https://github.com/python-pillow/Pillow) | MIT-CMU | installed with the program |
| [sounddevice](https://github.com/spatialaudio/python-sounddevice) | MIT | installed with the program |
| [transcribe.cpp](https://github.com/handy-computer/transcribe.cpp) | MIT | not included; installed only with the extra `gguf` |
| [Geist](https://github.com/vercel/geist-font) font | SIL Open Font License 1.1 | inside `page.html` |
| [CodeMirror](https://codemirror.net) 6 (`state`, `view`, `commands`, `search` and what they need) | MIT, below | inside `page.html` |
| [React](https://react.dev), [shadcn/ui](https://ui.shadcn.com), [UI SDK](https://ui-sdk.dev), [Lucide](https://lucide.dev) and the packages in `page/package.json` | their own licenses | inside `page.html` |

`tinyasr.dll` is unchanged TinyASR code, built from commit `c2e03f26` with `cargo rustc --release --features c-api --lib --crate-type cdylib`. The model files are revision `0b8ad96c`.

## Silero VAD

```text
MIT License

Copyright (c) 2020-present Silero Team

Permission is hereby granted, free of charge, to any person obtaining a copy
of this software and associated documentation files (the "Software"), to deal
in the Software without restriction, including without limitation the rights
to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
copies of the Software, and to permit persons to whom the Software is
furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in all
copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
SOFTWARE.
```

## CodeMirror

```text
MIT License

Copyright (C) 2018-2021 by Marijn Haverbeke <marijn@haverbeke.berlin> and others

Permission is hereby granted, free of charge, to any person obtaining a copy
of this software and associated documentation files (the "Software"), to deal
in the Software without restriction, including without limitation the rights
to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
copies of the Software, and to permit persons to whom the Software is
furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in
all copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN
THE SOFTWARE.
```
