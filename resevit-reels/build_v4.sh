#!/usr/bin/env bash
# Build one v4 kinetic reel: 4K frames -> video, synth audio (120 BPM), mux, loudness -14 LUFS.
# usage: ./build_v4.sh 1 [musickey]
set -euo pipefail
cd "$(dirname "$0")"
n=$1; key=${2:-0}
mkdir -p out_v4/tmp
[ "${SKIPRENDER:-0}" = 1 ] || node render.mjs reels_v4/reel$n.html out_v4/tmp/reel$n.mp4 --workers 4 --scale 2
python3 audio.py out_v4/tmp/reel$n.sfx.json out_v4/tmp/reel$n.wav --key $key --bpm 120
M=$(ffmpeg -hide_banner -i out_v4/tmp/reel$n.wav -af loudnorm=I=-14:TP=-1.5:LRA=11:print_format=json -f null - 2>&1 | python3 -c "import sys,json;t=sys.stdin.read();j=json.loads(t[t.rindex('{'):]);print(f\"measured_I={j['input_i']}:measured_TP={j['input_tp']}:measured_LRA={j['input_lra']}:measured_thresh={j['input_thresh']}:offset={j['target_offset']}\")")
D=$(ffprobe -v error -show_entries format=duration -of csv=p=0 out_v4/tmp/reel$n.mp4)
ffmpeg -loglevel error -y -i out_v4/tmp/reel$n.mp4 -i out_v4/tmp/reel$n.wav \
  -af "loudnorm=I=-14:TP=-1.5:LRA=11:$M:linear=true,alimiter=limit=0.82:level=false" -ar 48000 \
  -c:v copy -c:a aac -b:a 192k -t $D -movflags +faststart out_v4/resevit-reel$n.mp4
ffmpeg -hide_banner -nostats -i out_v4/resevit-reel$n.mp4 -af ebur128=peak=true -f null - 2>&1 | grep -E "^\s+(I:|Peak:)" | tr -s ' ' | tr '\n' ' '; echo
ffprobe -v error -show_entries format=duration:stream=width,height,r_frame_rate,codec_name -of csv=p=0 out_v4/resevit-reel$n.mp4
