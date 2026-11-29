#!/usr/bin/env bash
# Build one reel: frames -> video, synth audio, mux, loudness -14 LUFS.
# usage: ./build.sh 3 [musickey]
set -euo pipefail
cd "$(dirname "$0")"
n=$1; key=${2:-0}
mkdir -p out/tmp
node render.mjs reels/reel$n.html out/tmp/reel$n.mp4 --workers 4
python3 audio.py out/tmp/reel$n.sfx.json out/tmp/reel$n.wav --key $key
ffmpeg -loglevel error -y -i out/tmp/reel$n.mp4 -i out/tmp/reel$n.wav \
  -af "loudnorm=I=-14:TP=-1.5:LRA=11,alimiter=limit=0.84:level=false" -ar 48000 \
  -c:v copy -c:a aac -b:a 192k -shortest -movflags +faststart out/resevit-reel$n.mp4
ffmpeg -hide_banner -nostats -i out/resevit-reel$n.mp4 -af ebur128=peak=true -f null - 2>&1 | grep -E "^\s+(I:|Peak:)" | tr -s ' ' | tr '\n' ' '; echo
ffprobe -v error -show_entries format=duration:stream=width,height,r_frame_rate,codec_name -of csv=p=0 out/resevit-reel$n.mp4
