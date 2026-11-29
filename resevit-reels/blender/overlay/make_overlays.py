"""Builds overlay_reelN.html (captions, end-card text, SFX cues) from short specs. Reel 1 has its own overlay.html."""
import re, sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from _template import HEAD, END, TAIL

def make(n, dur, caps, end_t, sfx, extra=""):
    h = HEAD.replace("RV.Reel({ duration: 22 })", f"RV.Reel({{ duration: {dur} }})")
    body = "R.brand(.1, 2.0);\n" + "\n".join(f"R.caption({c!r}, {a}, {b}{', true' if big else ''});" for c, a, b, big in caps) + "\n"
    shift = end_t - 19.45
    e = re.sub(r"(?<=\}, )(\d+\.\d+)(?=\))", lambda m: f"{float(m.group(1)) + shift:.2f}", END)
    e = re.sub(r"19\.9(?= \+ i)", f"{19.9 + shift:.2f}", e)
    e = e.replace("R.sfx(21.0, 'pop', .8);", f"R.sfx({21.0 + shift:.2f}, 'pop', .8);")
    s = h + body + e + "\n" + "\n".join(f"R.sfx({round(t, 3)}, {k!r}, {g});" for t, k, g in sfx) + "\n" + extra + TAIL
    open(os.path.join(os.path.dirname(os.path.abspath(__file__)), f"overlay_reel{n}.html"), "w").write(s)
