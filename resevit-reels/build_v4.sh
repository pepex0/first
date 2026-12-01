#!/usr/bin/env bash
# Build one v4 kinetic reel: 4K frames -> video, synth audio (120 BPM), mux, loudness -14 LUFS.
# usage: ./build_v4.sh 1 [musickey]
set -euo pipefail
cd "$(dirname "$0")"
n=$1; key=${2:-0}
mkdir -p out_v4/tmp
PAGE=${PAGE:-reels_v4/reel$n.html}
[ "${SKIPRENDER:-0}" = 1 ] || node render.mjs $PAGE out_v4/tmp/reel$n.mp4 --workers 4 --scale 2 ${RENDER_ARGS:-}
python3 audio.py out_v4/tmp/reel$n.sfx.json out_v4/tmp/reel$n.bed.wav --key $key --bpm 120
D=$(ffprobe -v error -show_entries format=duration -of csv=p=0 out_v4/tmp/reel$n.mp4)
VOSRC=vo/r$n; PLACE=vo/r$n/place.json
if python3 -c "import json,sys;sys.exit(0 if json.load(open('out_v4/tmp/reel$n.sfx.json')).get('vo') else 1)"; then
  # voice-over cues declared in the reel itself (shared batch vo/b2)
  VOSRC=vo/b2; PLACE=out_v4/tmp/reel$n.place.json
  python3 -c "import json;json.dump(json.load(open('out_v4/tmp/reel$n.sfx.json'))['vo'],open('$PLACE','w'))"
fi
if [ -f $PLACE ]; then
  # voice-over: placed lines, music + sfx ducked under the voice
  python3 vo_track.py $VOSRC $PLACE out_v4/tmp/reel$n.vo.wav $D
  # bring every voice to the same loudness (-16.5 LUFS) before it is mixed over the music
  VI=$(ffmpeg -hide_banner -nostats -i out_v4/tmp/reel$n.vo.wav -af ebur128 -f null - 2>&1 | grep -E "^\s+I:" | tail -1 | awk '{print $2}')
  ffmpeg -loglevel error -y -i out_v4/tmp/reel$n.vo.wav -af "volume=$(python3 -c "print(round(-16.5 - ($VI), 2))")dB" out_v4/tmp/reel$n.vo_n.wav && mv out_v4/tmp/reel$n.vo_n.wav out_v4/tmp/reel$n.vo.wav
  ffmpeg -loglevel error -y -i out_v4/tmp/reel$n.bed.wav -i out_v4/tmp/reel$n.vo.wav -filter_complex \
    "[1:a]aformat=channel_layouts=stereo,highpass=f=80,acompressor=threshold=0.1:ratio=3:attack=5:release=80:makeup=1.6,asplit[v1][v2];[0:a][v1]sidechaincompress=threshold=0.02:ratio=6:attack=8:release=280[duck];[duck][v2]amix=inputs=2:normalize=0:weights='0.75 1.0'[m]" \
    -map "[m]" -ar 48000 out_v4/tmp/reel$n.wav
else
  cp out_v4/tmp/reel$n.bed.wav out_v4/tmp/reel$n.wav
fi
M=$(ffmpeg -hide_banner -i out_v4/tmp/reel$n.wav -af loudnorm=I=-14:TP=-1.5:LRA=11:print_format=json -f null - 2>&1 | python3 -c "import sys,json;t=sys.stdin.read();j=json.loads(t[t.rindex('{'):]);print(f\"measured_I={j['input_i']}:measured_TP={j['input_tp']}:measured_LRA={j['input_lra']}:measured_thresh={j['input_thresh']}:offset={j['target_offset']}\")")
ffmpeg -loglevel error -y -i out_v4/tmp/reel$n.mp4 -i out_v4/tmp/reel$n.wav \
  -af "loudnorm=I=-14:TP=-1.5:LRA=11:$M:linear=true,alimiter=limit=0.82:level=false" -ar 48000 \
  -c:v copy -c:a aac -b:a 192k -t $D -movflags +faststart out_v4/resevit-reel$n.mp4
ffmpeg -hide_banner -nostats -i out_v4/resevit-reel$n.mp4 -af ebur128=peak=true -f null - 2>&1 | grep -E "^\s+(I:|Peak:)" | tr -s ' ' | tr '\n' ' '; echo
ffprobe -v error -show_entries format=duration:stream=width,height,r_frame_rate,codec_name -of csv=p=0 out_v4/resevit-reel$n.mp4
