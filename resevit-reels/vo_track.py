"""Place voice-over lines on a reel timeline.
usage: python3 vo_track.py vo/r1 vo/r1/place.json out.wav DURATION
place.json: [{"i": line index, "t": new onset seconds, "tempo": 1.1}, ...]; lines.json from the split step."""
import json, subprocess, sys, wave, numpy as np
d, place, outp, dur = sys.argv[1], sys.argv[2], sys.argv[3], float(sys.argv[4])
SR = 48000
mix = np.zeros(int((dur + 1) * SR))
cache = {}
for p in json.load(open(place)):
    src = p.get('src', d)
    if src not in cache: cache[src] = json.load(open(f'{src}/lines.json'))
    L = cache[src]; ends = [l['start'] for l in L][1:] + [1e9]
    l = L[p['i']]; a = l['start'] + l['on'] - .03; b = min(l['start'] + l['off'] + .18, ends[p['i']])
    raw = subprocess.run(['ffmpeg', '-loglevel', 'error', '-ss', f'{a:.3f}', '-to', f'{b:.3f}', '-i', f'{src}/full.mp3',
                          '-af', f"atempo={p.get('tempo', 1.1)},afade=t=in:d=0.01",
                          '-ar', str(SR), '-ac', '1', '-f', 's16le', '-'], capture_output=True, check=True).stdout
    x = np.frombuffer(raw, np.int16) / 32768
    k = np.ones_like(x); n = int(.06 * SR); k[-n:] = np.linspace(1, 0, n)
    i0 = int((p['t'] - .03) * SR); mix[i0:i0 + len(x)] += (x * k)[:len(mix) - i0]
mix = mix[:int(dur * SR)]
with wave.open(outp, 'wb') as w:
    w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR); w.writeframes((np.clip(mix, -1, 1) * 32767).astype(np.int16).tobytes())
print('wrote', outp)
