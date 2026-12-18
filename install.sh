#!/usr/bin/env bash
# Install the companion on a Raspberry Pi running Bookworm 64-bit.
set -euo pipefail

echo "== packages"
sudo apt-get update -qq
sudo apt-get install -y --no-install-recommends \
  python3-pip python3-venv python3-pil git cmake build-essential \
  alsa-utils fonts-dejavu-core

echo "== whisper.cpp"
if [ ! -d "$HOME/whisper.cpp" ]; then
  git clone --depth 1 https://github.com/ggml-org/whisper.cpp "$HOME/whisper.cpp"
fi
cmake -S "$HOME/whisper.cpp" -B "$HOME/whisper.cpp/build" -DCMAKE_BUILD_TYPE=Release >/dev/null
cmake --build "$HOME/whisper.cpp/build" -j"$(nproc)" --target whisper-cli >/dev/null

echo "== model"
mkdir -p "$HOME/.cache/whisper"
if [ ! -f "$HOME/.cache/whisper/ggml-base.en.bin" ]; then
  curl -L --fail -o "$HOME/.cache/whisper/ggml-base.en.bin" \
    https://huggingface.co/ggerganov/whisper.cpp/resolve/main/ggml-base.en.bin
fi

echo "== python"
python3 -m venv .venv
. .venv/bin/activate
pip install --quiet --upgrade pip
pip install --quiet -e .
pip install --quiet "git+https://github.com/iamprithvishetty/openui-tui"

echo
echo "Done. Set a key if you have one, then run the box:"
echo "  export OPENUI_API_KEY=..."
echo "  python -m panel.app"
