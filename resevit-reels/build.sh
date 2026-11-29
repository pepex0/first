#!/usr/bin/env bash
# Build one reel: frames -> video, synth audio, mux, loudness -14 LUFS.
# usage: ./build.sh 3 [musickey]
set -euo pipefail
cd "$(dirname "$0")"
n=$1; key=${2:-0}
mkdir -p out/tmp
[ "${SKIPRENDER:-0}" = 1 ] || node render.mjs reels/reel$n.html out/tmp/reel$n.mp4 --workers 4
python3 audio.py out/tmp/reel$n.sfx.json out/tmp/reel$n.wav --key $key
# two-pass loudness normalisation to -14 LUFS / -1.5 dBTP
M=$(ffmpeg -hide_banner -i out/tmp/reel$n.wav -af loudnorm=I=-14:TP=-1.5:LRA=11:print_format=json -f null - 2>&1 | python3 -c "import sys,json;t=sys.stdin.read();j=json.loads(t[t.rindex('{'):]);print(f\"measured_I={j['input_i']}:measured_TP={j['input_tp']}:measured_LRA={j['input_lra']}:measured_thresh={j['input_thresh']}:offset={j['target_offset']}\")")
ffmpeg -loglevel error -y -i out/tmp/reel$n.mp4 -i out/tmp/reel$n.wav \
  -af "loudnorm=I=-14:TP=-1.5:LRA=11:$M:linear=true,alimiter=limit=0.82:level=false" -ar 48000 \
  -c:v copy -c:a aac -b:a 192k -shortest -movflags +faststart out/resevit-reel$n.mp4
ffmpeg -hide_banner -nostats -i out/resevit-reel$n.mp4 -af ebur128=peak=true -f null - 2>&1 | grep -E "^\s+(I:|Peak:)" | tr -s ' ' | tr '\n' ' '; echo
ffprobe -v error -show_entries format=duration:stream=width,height,r_frame_rate,codec_name -of csv=p=0 out/resevit-reel$n.mp4
