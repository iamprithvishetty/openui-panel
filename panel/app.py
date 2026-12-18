"""The companion: listen, ask, draw.

    python -m panel.app --simulate "usb will not enumerate"
    python -m panel.app                 # mic, model, panel

Every answer is OpenUI Lang, streamed into the renderer and painted to the
panel as it arrives, so the screen fills in while the box is still answering.
"""
from __future__ import annotations

import argparse
import sys
import time
from pathlib import Path

from openui_tui.library import load_library
from openui_tui.parser import StreamingParser
from openui_tui.render import Renderer
from openui_tui.stream import StreamRenderer

from .fb import Geometry, paint, read_geometry, save_preview, to_image
from .responder import answer_for

HERE = Path(__file__).resolve().parent
DEFAULT_LIBRARY = HERE.parent / "library" / "panel.json"
DEFAULT_FONT = "/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf"


def system_prompt(library) -> str:
    return library.system_prompt(
        preamble="You are a bench companion with a small screen. Answer in OpenUI "
                 "Lang, short: at most eight statements, one screen, no prose.",
        max_lines=8,
    )


class Panel:
    def __init__(self, cols=44, rows=26, device="/dev/fb0", preview=None,
                 font=DEFAULT_FONT, library=DEFAULT_LIBRARY, size=None):
        self.cols, self.rows = cols, rows
        self.device, self.preview, self.font = device, preview, font
        self.library = load_library(library)
        self.geometry: Geometry = (Geometry(size[0], size[1], 16, size[0] * 2)
                                   if size else read_geometry(device))
        self.stream = StreamRenderer(self.library, width=cols, height=rows)

    def show(self, text: str) -> None:
        frame = self.stream.feed(text)
        img = to_image(frame.canvas, self.geometry, self.font, self.cols, self.rows)
        if self.preview:
            save_preview(img, self.preview)
        if self.device and Path(self.device).exists():
            paint(img, self.geometry, self.device)

    def answer(self, question: str, tokens=None) -> None:
        self.stream = StreamRenderer(self.library, width=self.cols, height=self.rows)
        if tokens is None:
            tokens = (answer_for(question)[i:i + 8] for i in range(0, len(answer_for(question)), 8))
        for chunk in tokens:
            self.show(chunk)


def main(argv=None) -> int:
    p = argparse.ArgumentParser(prog="panel.app", description="OpenUI companion for a small panel.")
    p.add_argument("--simulate", help="answer this text with the built-in answers")
    p.add_argument("--cols", type=int, default=44)
    p.add_argument("--rows", type=int, default=26)
    p.add_argument("--size", help="override the panel size, e.g. 800x800, for the desk simulator")
    p.add_argument("--device", default="/dev/fb0")
    p.add_argument("--preview", help="write each frame as a PNG here")
    p.add_argument("--library", default=str(DEFAULT_LIBRARY))
    args = p.parse_args(argv)

    size = tuple(int(v) for v in args.size.lower().split("x")) if args.size else None
    panel = Panel(args.cols, args.rows, args.device, args.preview,
                  library=args.library, size=size)
    if args.simulate:
        panel.answer(args.simulate)
        return 0

    from . import stt
    from .llm import Config, stream_chat

    recorder = stt.Recorder()
    while True:
        print("listening…", file=sys.stderr)
        wav = recorder.record()
        try:
            question = stt.transcribe(wav)
        except Exception as exc:  # no mic, no model: say so on the panel
            panel.show(f'root = Callout(title: "No microphone", value: "{exc}", tone: "bad")')
            time.sleep(4)
            continue
        print("heard:", question, file=sys.stderr)
        messages = [{"role": "system", "content": system_prompt(panel.library)},
                    {"role": "user", "content": question}]
        try:
            panel.answer(question, stream_chat(messages, Config()))
        except Exception:
            panel.answer(question)  # fall back to the built-in answers
        time.sleep(2)


if __name__ == "__main__":
    raise SystemExit(main())
