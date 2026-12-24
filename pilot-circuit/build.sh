#!/bin/sh
# One command: picture (30 fps, 1080x1920) + mix + mux.
# LIB must point at a Lemo-Opuscar checkout; the skill prints it at setup time.
set -e
HERE=$(cd "$(dirname "$0")" && pwd)
LIB=${LIB:-$HOME/lemo-opuscar}
export LIB
[ -f "$LIB/core/render/video.mjs" ] || { echo "set LIB to the Lemo-Opuscar folder"; exit 1; }
PY=${PY:-/home/rohadi/Projects/tts-narasi/.venv/bin/python}

cd "$LIB"
node core/render/video.mjs "$HERE" --fps 30 --workers 4 --size 1080x1920 --out "$HERE/out/video.mp4"
"$PY" "$HERE/mix.py"

# mux and master with the library's own tool: -14 LUFS, true peak under -1 dBTP, no grain (vector style)
cd "$LIB"
sh core/render/mux.sh "$HERE/out/video.mp4" "$HERE/out/mix.wav" "$HERE/one-source-pilot.mp4" 30 0

cd "$HERE"
ffmpeg -y -hide_banner -loglevel error -ss 18.4 -i one-source-pilot.mp4 -frames:v 1 poster.jpg
echo "done: $HERE/one-source-pilot.mp4"
