"""Speech to text on the device.

whisper.cpp, built locally, with a small model. No network, no key, and fast
enough on a CM5 that the answer starts before the panel has finished waking.
"""
from __future__ import annotations

import os
import shutil
import subprocess
import tempfile
import wave
from dataclasses import dataclass


@dataclass
class Recorder:
    device: str = os.environ.get("MIC_DEVICE", "default")
    seconds: float = 6.0
    rate: int = 16000

    def record(self) -> str:
        """Record a clip with arecord and return the wav path."""
        path = tempfile.mktemp(suffix=".wav")
        cmd = ["arecord", "-q", "-D", self.device, "-f", "S16_LE",
               "-r", str(self.rate), "-c", "1", "-d", str(int(self.seconds)), path]
        subprocess.run(cmd, check=True)
        return path


def wav_seconds(path: str) -> float:
    with wave.open(path, "rb") as w:
        return w.getnframes() / float(w.getframerate() or 1)


def transcribe(path: str, binary: str | None = None, model: str | None = None) -> str:
    """Run whisper.cpp over a wav file and return the text."""
    binary = binary or os.environ.get("WHISPER_BIN", shutil.which("whisper-cli") or "whisper-cli")
    model = model or os.environ.get("WHISPER_MODEL", os.path.expanduser("~/.cache/whisper/ggml-base.en.bin"))
    if not os.path.exists(model):
        raise FileNotFoundError(f"no whisper model at {model}")
    out = subprocess.run([binary, "-m", model, "-f", path, "-nt", "-otxt"],
                         capture_output=True, text=True, check=True)
    text = (out.stdout or "").strip()
    if not text:
        txt_path = path + ".txt"
        if os.path.exists(txt_path):
            text = open(txt_path).read().strip()
    return " ".join(text.split())
