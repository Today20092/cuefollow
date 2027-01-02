# Third-party parts

| Part | License | Where |
|---|---|---|
| [TinyASR](https://github.com/dkaraush/tinyasr) library 0.2.0 and [English model of 2027-01-02](https://huggingface.co/TelegramMessenger/TinyASR/blob/92e3cd22052e233b2eec70f91f5fafb6ceda338b/models/en.tzf.gz) | [Apache 2.0](src/cuefollow/engine/LICENSE) | `src/cuefollow/engine/tinyasr.dll`, `en.tzf` |
| [Silero VAD](https://github.com/snakers4/silero-vad) 6.3 | MIT, below | `src/cuefollow/engine/silero_vad.onnx` |
| [Pillow](https://github.com/python-pillow/Pillow) | MIT-CMU | installed with the program |
| [sounddevice](https://github.com/spatialaudio/python-sounddevice) | MIT | installed with the program |
| [transcribe.cpp](https://github.com/handy-computer/transcribe.cpp) | MIT | not included; installed only with the extra `gguf` |
| [Geist](https://github.com/vercel/geist-font) font | SIL Open Font License 1.1 | inside `page.html` |
| [CodeMirror](https://codemirror.net) 6 (`state`, `view`, `commands`, `search` and what they need) | MIT, below | inside `page.html` |
| [React](https://react.dev), [shadcn/ui](https://ui.shadcn.com), [UI SDK](https://ui-sdk.dev), [Lucide](https://lucide.dev) and the packages in `page/package.json` | their own licenses | inside `page.html` |

`tinyasr.dll` is unchanged TinyASR code, built from commit [`1aeee838`](https://github.com/dkaraush/tinyasr/commit/1aeee83863b9fd795a8b994965d379735dfdab67) with `cargo rustc --release --features c-api --lib --crate-type cdylib`. The model files are revision `92e3cd22`, unpacked.

| File | SHA-256 |
|---|---|
| `tinyasr.dll` | `f0fc7a01942ae13fcddaadb44c008e4238d355287f5e2158a42fcdb626f3192f` |
| `en.tzf` | `23bdcaa1fa8d67162e9445edf5940ab615dd761c69729337292efb5453e732bb` |
| `en.tzf.gz`, as published | `90099a89382206519d84202a902d818cac6779187932e2b1f4571c48ba314574` |
| `silero_vad.onnx` | `f6f4407b41e05e277e7f5cfd9b9ae957b1dfe763c6076a934734c0b448e09b31` |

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
