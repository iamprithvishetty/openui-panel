# OpenUI panel companion

A box on the bench you talk to. It listens, thinks, and answers by drawing an
interface on a small DSI panel, streaming the screen in as the answer arrives.

```
you:  "board will not enumerate over usb"
box:  [ draws a titled screen with three checks, a warning callout and a table ]
```

OpenUI Lang is the wire format between the model and the glass. The model does
not return prose to be read aloud; it returns an interface, and the renderer
paints it. That is the whole idea of this build, in one object.

## What is on the device

| Part | Role |
| --- | --- |
| `panel/app.py` | listen, ask, draw: the loop |
| `panel/fb.py` | framebuffer backend: cell grid to pixels, RGB565 to `/dev/fb0` |
| `panel/stt.py` | recording and whisper.cpp transcription, on the device |
| `panel/llm.py` | a streaming client for any OpenAI-compatible endpoint |
| `panel/responder.py` | built-in answers, so the box still works with no key and no wifi |
| `library/panel.json` | the component library the model is allowed to use |

The renderer is [openui-tui](https://github.com/iamprithvishetty/openui-tui):
the same streaming parser and layout engine, with a framebuffer surface added
for the panel.

## Build it on a Raspberry Pi CM5

Hardware: CM5 on its carrier board, a DSI panel, a USB microphone, power.

```bash
git clone https://github.com/iamprithvishetty/openui-panel
cd openui-panel
./install.sh                     # apt deps, whisper.cpp + model, font, python deps
export OPENUI_API_KEY=...        # or leave it empty and the box uses built-in answers
python -m panel.app
```

`install.sh` builds whisper.cpp with `cmake` and fetches the small English
model (about 150 MB). Nothing else needs compiling.

### Without the hardware

The same code runs on a laptop and writes PNG frames instead of pixels, which
is how the demo clip is made:

```bash
python -m panel.app --simulate "brownout when the radio transmits" --preview out.png
```

## The panel this was built against

Raspberry Pi Compute Module 5 Rev 1.0, Debian 13 (trixie) aarch64, 8 GB, with
a 3.4-inch Waveshare DSI panel at 800x800 (capacitive touch) and the
VoiceHAT sound card for mic and speaker.

Consequences that are already handled:

- **Round, not square.** The glass is a circle inscribed in 800x800, so the
  renderer centres the whole block on the axis, keeps one horizontal offset for
  every row (so borders and columns stay aligned), picks the largest font whose
  longest line still fits the chord it has to cross, and never draws into a
  corner. The grid defaults to 34x26; the geometry still comes from the kernel,
  so a rectangular panel works with no code change.
- **Touch, not a keyboard.** `panel/touch.py` reads evdev directly: a tap
  starts a listen, a tap on a row selects it. No extra packages.
- **VoiceHAT audio.** `MIC_DEVICE` selects the capture device; `arecord -l`
  shows it as the voicehat card. `panel.stt.beep()` uses the same card for a
  short acknowledgement tone.
- **Debian 13.** The install script uses a virtualenv, which is required on
  trixie because system Python refuses pip installs. `python3-pil` is only
  there for system tools; the app gets Pillow inside the venv.

## Panel geometry

The panel size is read from the kernel at startup (`FBIOGET_VSCREENINFO`), and
the character grid and font are fitted to it, so the same code drives a
800x480 five-inch panel and a 720x720 square one. If the panel is not at
`/dev/fb0`, pass `--device`.

## Tests

```bash
python3 -m unittest discover -s tests -v
```

## Licence

MIT.
