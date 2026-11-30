"""Synthesize SFX + an upbeat 115 BPM bed and mix them on the cue list a reel exports.
usage: python3 audio.py out/reel3.sfx.json out/reel3.wav [--key 0]
All sounds are generated here (no samples), so the result is royalty-free."""
import json, sys, wave
import numpy as np

SR = 44100
rs = np.random.default_rng(7)


def t_(dur):
    return np.arange(int(dur * SR)) / SR


def env(n, a=0.002, d=0.1, shape=1.0):
    t = np.arange(n) / SR
    e = np.minimum(1, t / max(a, 1e-4)) * np.exp(-np.maximum(0, t - a) / d) ** shape
    return e


def fft_filter(x, lo=None, hi=None):
    X = np.fft.rfft(x)
    f = np.fft.rfftfreq(len(x), 1 / SR)
    m = np.ones_like(f)
    if lo: m *= 1 / np.sqrt(1 + (lo / np.maximum(f, 1)) ** 4)
    if hi: m *= 1 / np.sqrt(1 + (f / hi) ** 4)
    return np.fft.irfft(X * m, len(x))


def noise(dur):
    return rs.standard_normal(int(dur * SR))


def sine_sweep(f0, f1, dur, curve=3.0):
    t = t_(dur)
    f = f1 + (f0 - f1) * np.exp(-t * curve / dur * 3)
    return np.sin(2 * np.pi * np.cumsum(f) / SR)


def add(out, o, x, g=1.0):
    if o >= len(out) or o < 0: return
    n = min(len(x), len(out) - o)
    out[o:o + n] += x[:n] * g


def norm(x, peak=0.9):
    m = np.max(np.abs(x)) or 1
    return x / m * peak


# ---------------- SFX library ----------------
def s_pop():
    x = sine_sweep(1100, 380, 0.09, 2.5) * env(int(.09 * SR), .001, .03)
    return norm(x, .8)

def s_tick():
    n = int(.03 * SR)
    x = np.sin(2 * np.pi * 2600 * t_(.03)) * env(n, .0005, .006) + fft_filter(noise(.03), 3000) * env(n, .0003, .003) * .3
    return norm(x, .6)

def s_type():
    n = int(.04 * SR)
    x = fft_filter(noise(.04), 1800, 7000) * env(n, .0005, .008) + np.sin(2 * np.pi * 900 * t_(.04)) * env(n, .0005, .01) * .4
    return norm(x, .5)

def s_whoosh(dur=.5):
    n = int(dur * SR)
    t = t_(dur)
    e = np.sin(np.pi * np.clip(t / dur, 0, 1)) ** 2
    lo = fft_filter(noise(dur), 300, 1500)
    hi = fft_filter(noise(dur), 1500, 6000)
    mix = t / dur
    x = (lo * (1 - mix) + hi * mix * .6) * e
    return norm(x, .7)

def s_ping():
    t = t_(.9)
    x = (np.sin(2 * np.pi * 1760 * t) + .5 * np.sin(2 * np.pi * 2637 * t) + .25 * np.sin(2 * np.pi * 3520 * t)) * env(len(t), .002, .22)
    return norm(x, .6)

def s_cash():
    t = t_(1.0)
    bell = (np.sin(2 * np.pi * 2093 * t) + .6 * np.sin(2 * np.pi * 3136 * t) + .4 * np.sin(2 * np.pi * 4186 * t)) * env(len(t), .002, .25)
    bell2 = np.zeros_like(bell); off = int(.07 * SR)
    bell2[off:] = bell[:-off] * .8
    clk = np.zeros_like(bell); c = fft_filter(noise(.05), 1500) * env(int(.05 * SR), .001, .01)
    clk[:len(c)] = c
    return norm(bell * .6 + bell2 + clk * .8, .7)

def s_buzz():
    t = t_(.55)
    x = np.sign(np.sin(2 * np.pi * 150 * t)) * .5 + np.sin(2 * np.pi * 300 * t) * .5
    gate = ((t % .27) < .2).astype(float)
    x = fft_filter(x, None, 1200) * gate * env(len(t), .005, .5)
    return norm(x, .7)

def s_rise(dur=1.4):
    t = t_(dur)
    f = 220 * 2 ** (t / dur * 2)
    ph = 2 * np.pi * np.cumsum(f) / SR
    x = (np.sin(ph) + .5 * np.sin(ph * 2.01) + .3 * np.sin(ph * 3.0)) * (t / dur) ** 1.5
    x += fft_filter(noise(dur), 2000, 9000) * (t / dur) ** 2 * .25
    return norm(x * np.minimum(1, (dur - t) / .03), .5)

def s_beep():
    t = t_(.14)
    x = np.sign(np.sin(2 * np.pi * 1250 * t)) * env(len(t), .002, .2) * (t < .12)
    return norm(fft_filter(x, None, 5000), .45)

def s_paper(dur=.7):
    n = int(dur * SR)
    x = fft_filter(noise(dur), 1200, 8000)
    mod = np.abs(fft_filter(noise(dur), None, 30)); mod /= mod.max()
    t = t_(dur)
    return norm(x * mod ** 2 * np.sin(np.pi * t / dur), .55)

def s_thud():
    t = t_(.35)
    x = sine_sweep(140, 55, .35, 2) * env(len(t), .001, .09) + fft_filter(noise(.35), None, 900) * env(len(t), .001, .02) * .5
    return norm(x, .9)

def s_shuffle():
    out = np.zeros(int(.8 * SR))
    for i in range(9):
        s = s_paper(.07) * (.6 + .4 * rs.random())
        o = int((i * .08 + rs.random() * .02) * SR)
        out[o:o + len(s)] += s[:len(out) - o]
    return norm(out, .55)

def s_key():
    t = t_(.09)
    x = (np.sin(2 * np.pi * 770 * t) + np.sin(2 * np.pi * 1336 * t)) * env(len(t), .002, .05)
    return norm(x, .4)

def s_crumple():
    dur = .8
    x = np.zeros(int(dur * SR))
    for i in range(70):
        o = int(rs.random() * (dur - .02) * SR)
        c = fft_filter(noise(.012), 2000) * env(int(.012 * SR), .0003, .003) * rs.random()
        x[o:o + len(c)] += c
    return norm(x + s_paper(dur) * .3, .6)

def s_sweep():
    dur = .8
    t = t_(dur)
    x = fft_filter(noise(dur), 600, 4000) * np.sin(np.pi * t / dur) ** 2
    ph = 2 * np.pi * np.cumsum(500 + 900 * t / dur) / SR
    return norm(x * .5 + np.sin(ph) * np.sin(np.pi * t / dur) ** 2 * .3, .45)

def s_confetti():
    dur = .7
    x = np.zeros(int(dur * SR))
    for i in range(14):
        f = 2500 + rs.random() * 3500
        tt = t_(.08)
        c = np.sin(2 * np.pi * f * tt) * env(len(tt), .001, .02) * rs.random()
        o = int(rs.random() * (dur - .1) * SR)
        x[o:o + len(c)] += c
    return norm(x, .4)

def s_logo():
    t = t_(1.4)
    chord = [523.25, 659.25, 783.99, 1046.5]
    x = sum(np.sin(2 * np.pi * f * t) * (1 / (i + 1)) for i, f in enumerate(chord)) * env(len(t), .01, .45)
    x += s_whoosh(1.4)[:len(t)] * .15
    return norm(x, .6)

def s_glitch():
    dur = .25
    x = np.sign(np.sin(2 * np.pi * 90 * t_(dur))) * ((t_(dur) * 40 % 1) < .5)
    return norm(fft_filter(x, 200, 3000), .35)

def s_stopwatch():
    t = t_(.08)
    x = np.sin(2 * np.pi * 1800 * t) * env(len(t), .0005, .012) + np.sin(2 * np.pi * 900 * t) * env(len(t), .0005, .02) * .5
    return norm(x, .7)

def s_stamp():
    return norm(s_thud() + np.pad(s_tick(), (0, len(s_thud()) - len(s_tick()))) * .3, .9)

def s_hit():
    t = t_(.25)
    x = sine_sweep(220, 70, .25, 2) * env(len(t), .001, .06)
    return norm(x, .8)

LIB = {k[2:]: v for k, v in globals().items() if k.startswith('s_')}


# ---------------- music bed: 115 BPM, A minor house ----------------
def kick():
    t = t_(.4)
    return sine_sweep(160, 48, .4, 2.2) * env(len(t), .001, .12)

def hat():
    n = int(.05 * SR)
    return fft_filter(noise(.05), 7000) * env(n, .0005, .012)

def clap():
    n = int(.2 * SR)
    x = fft_filter(noise(.2), 900, 5000) * env(n, .001, .05)
    return x

def saw(f, dur):
    t = t_(dur)
    ph = (f * t) % 1
    return 2 * ph - 1

def music(duration, bpm=115, key=0):
    n = int(duration * SR)
    out = np.zeros(n + SR * 2)
    beat = 60 / bpm
    # Am F C G (roots in Hz, transposed by key semitones)
    prog = [[220.0, 261.63, 329.63], [174.61, 220.0, 261.63], [261.63, 329.63, 392.0], [196.0, 246.94, 293.66]]
    k = 2 ** (key / 12)
    K, H, C = kick(), hat(), clap()
    side = np.ones_like(out)
    bars = int(duration / (beat * 4)) + 2
    for b in range(bars):
        chord = [f * k for f in prog[b % 4]]
        bar0 = b * beat * 4
        # pad
        dur = beat * 4
        pad = sum(saw(f, dur) + saw(f * 1.004, dur) for f in chord)
        pad = fft_filter(pad, 200, 1400) * .05
        o = int(bar0 * SR)
        add(out, o, pad)
        for q in range(4):
            tq = bar0 + q * beat
            o = int(tq * SR)
            add(out, o, K, .9)
            dk = np.minimum(1, np.arange(int(beat * SR)) / (beat * SR * .55)) ** 1.5
            if o < len(side):
                m = min(len(dk), len(side) - o)
                side[o:o + m] = np.minimum(side[o:o + m], .35 + .65 * dk[:m])
            oh = int((tq + beat / 2) * SR)
            add(out, oh, H, .25)
            if q in (1, 3):
                add(out, o, C, .18)
            # offbeat bass
            bb = saw(chord[0] / 2, beat / 2) * env(int(beat / 2 * SR), .005, .18)
            bb = fft_filter(bb, 40, 600) * .35
            add(out, oh, bb)
    # duck everything except kick slightly via side (approximation: apply to whole bed then re-add kick body)
    out = out * (0.55 + 0.45 * side)
    out = out[:n]
    # fades
    fi = int(.15 * SR); fo = int(1.6 * SR)
    out[:fi] *= np.linspace(0, 1, fi)
    out[-fo:] *= np.linspace(1, 0, fo) ** 2
    return norm(out, .5)


def main():
    cues = json.load(open(sys.argv[1]))
    outp = sys.argv[2]
    key = int(sys.argv[sys.argv.index('--key') + 1]) if '--key' in sys.argv else 0
    dur = cues['duration']
    n = int(dur * SR)
    fx = np.zeros(n + SR * 2)
    cache = {}
    for c in cues['sfx']:
        name = c['name']
        if name not in LIB:
            print('unknown sfx', name); continue
        if name not in cache: cache[name] = LIB[name]()
        s = cache[name] * c.get('gain', 1)
        add(fx, int(c['t'] * SR), s)
    fx = fx[:n]
    bpm = float(sys.argv[sys.argv.index('--bpm') + 1]) if '--bpm' in sys.argv else 115
    bed = music(dur, bpm=bpm, key=key)
    mix = fx * .75 + bed * .55
    mix = np.tanh(mix * 1.2) / 1.2  # soft clip
    st = np.stack([mix, mix], 1)
    pcm = (np.clip(st, -1, 1) * 32767).astype(np.int16)
    with wave.open(outp, 'wb') as w:
        w.setnchannels(2); w.setsampwidth(2); w.setframerate(SR); w.writeframes(pcm.tobytes())
    print('wrote', outp, f'{dur:.1f}s', len(cues['sfx']), 'cues')


if __name__ == '__main__':
    main()
