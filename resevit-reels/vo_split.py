"""Measure each voice-over line (speech onset/offset and word groups) from the joined MP3.
usage: python3 vo_split.py vo/b2 starts.json   (starts.json: {"start": [...], "text": [...]})"""
import json, subprocess, sys, numpy as np
d = sys.argv[1]; S = json.load(open(sys.argv[2])); SR = 48000
x = np.frombuffer(subprocess.run(['ffmpeg', '-loglevel', 'error', '-i', f'{d}/full.mp3', '-ac', '1', '-ar', str(SR), '-f', 's16le', '-'], capture_output=True).stdout, np.int16) / 32768
st = S['start'] + [len(x) / SR]; out = []
for i, txt in enumerate(S['text']):
    seg = x[int(st[i] * SR):int(st[i + 1] * SR)]; fr = int(.01 * SR)
    e = np.array([np.sqrt(np.mean(seg[j:j + fr] ** 2)) for j in range(0, len(seg) - fr, fr)])
    on = np.where(e > .012)[0]; a, b = on[0] * .01, (on[-1] + 1) * .01
    # word groups: speech runs separated by >= 0.12 s of quiet
    runs, cur, quiet = [], None, 0
    for k, v in enumerate(e):
        if v > .02:
            if cur is None: cur = [k, k]
            cur[1] = k; quiet = 0
        elif cur is not None:
            quiet += 1
            if quiet >= 12: runs.append(cur); cur = None
    if cur: runs.append(cur)
    out.append(dict(i=i, t=txt, start=st[i], on=round(a, 3), off=round(b, 3), speech=round(b - a, 3), groups=[[round(r[0] * .01 - a, 2), round(r[1] * .01 - a, 2)] for r in runs]))
    print(i, f'{b - a:5.2f}', txt, out[-1]['groups'])
json.dump(out, open(f'{d}/lines.json', 'w'), indent=1)
