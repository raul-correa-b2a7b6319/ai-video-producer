#!/usr/bin/env bash
# Gets a clean machine ready: Python packages, the free voice, ffmpeg check. Safe to run again.
set -euo pipefail
cd "$(dirname "$0")"
command -v ffmpeg >/dev/null || { echo "ffmpeg is missing. On a Mac: brew install ffmpeg. On Ubuntu: sudo apt-get install -y ffmpeg"; exit 1; }
python3 -m pip install -q --disable-pip-version-check numpy pillow soundfile kokoro-onnx requests
T="${AUTOPILOT_TTS:-$HOME/tts}"
mkdir -p "$T"
R=https://github.com/thewh1teagle/kokoro-onnx/releases/download/model-files-v1.0
for f in kokoro-v1.0.onnx:7d5df8ecf7d4b1878015a32686053fd0eebe2bc377234608764cc0ef3636a6c5 voices-v1.0.bin:bca610b8308e8d99f32e6fe4197e7ec01679264efed0cac9140fe9c29f1fbf7d; do
  n="${f%%:*}"; want="${f##*:}"
  sum() { python3 -c 'import hashlib,sys;print(hashlib.sha256(open(sys.argv[1],"rb").read()).hexdigest())' "$1" 2>/dev/null || true; }
  [ "$(sum "$T/$n")" = "$want" ] && continue
  if [ -f "models/$n" ]; then cp "models/$n" "$T/$n"; else curl -fsSL "$R/$n" -o "$T/$n"; fi
  [ "$(sum "$T/$n")" = "$want" ] || { echo "The voice file $n is damaged. Delete it and run setup.sh again."; exit 1; }
done
echo "Ready."
