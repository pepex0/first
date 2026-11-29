"""Resev.it Reel 1 – Blender style frames.

Run: blender.exe -b -P scene_reel1.py -- --shot 1 --res 2160x3840 --samples 192 --out renders/sf1.png
"""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from reel1_lib import *  # noqa: F401,F403  (scene setup + helpers)

# ------------------------------------------------------------------ shots (style frames)
environment()
if SHOT == 1:
    # Hook: lock screen floods with requests from 5 channels; badge shows 41
    ph = phone("lock", (0, 0, -0.05), (4, 0, -8))
    channel_tile("wa", (-0.60, -0.55, 0.42), (8, -16, 16), size=0.30)
    channel_tile("ig", (0.60, -0.75, 0.18), (-6, 14, -14), size=0.30)
    channel_tile("ms", (-0.62, -0.5, -0.52), (12, 22, -10), size=0.28)
    channel_tile("mail", (0.55, -0.95, -0.72), (-10, -18, 12), size=0.30)
    channel_tile("phone", (-0.42, -2.3, -0.95), (16, 8, 26), size=0.22)
    channel_tile("wa", (0.62, 1.1, -0.35), (-8, 20, -20), size=0.24)
    badge((0.33, -0.12, 0.64), 41, r=0.11)
    camera((0, -6.8, 0.23), (0, 0, 0.23), focal=85, fstop=2.0, focus=ph)
elif SHOT == 2:
    # One inbox: phone 3/4 close-up, the WhatsApp request floats out of the screen as a smoked-glass card
    ph = phone("inbox", (0.08, 0, -0.12), (2, 0, 18))
    glass_card("Bubble", 0.70, 0.29, (-0.14, -0.72, -0.40), (4, 0, 10), os.path.join(TEX, "card_bubble.png"))
    camera((-0.42, -6.0, 0.20), (0.0, 0, 0.20), focal=85, fstop=2.0, focus=ph)
elif SHOT == 3:
    # The AI answers: phone turned the other way, an orange voice wave pulses behind it
    ph = phone("assistant", (-0.08, 0, -0.1), (2, 0, -20))
    wave = mat_principled("Wave", "#E8621F", rough=0.25, coat=0.6, emit="#F06A25", emit_strength=1.4)
    n = 44
    for i in range(n):
        x = -1.05 + i * (2.1 / (n - 1))
        env = math.exp(-(x / 0.8) ** 2)
        h = 0.06 + 0.9 * env * (0.35 + 0.65 * abs(math.sin(i * 0.9) * math.sin(i * 0.37 + 1.0)))
        capsule_bar(f"Bar{i}", x, h, 0.42, -0.08, wave, r=0.017)
    glass_card("CallLog", 0.72, 0.22, (0.14, -0.8, -0.62), (4, 0, -8), os.path.join(TEX, "card_calllog.png"))
    camera((0.40, -6.0, 0.22), (0, 0, 0.22), focal=85, fstop=2.0, focus=ph)
elif SHOT == 4:
    # End card: the Resev.it mark as a glossy 3D tile in warm light
    m = mat_principled("LogoTile", "#121215", rough=0.28, coat=0.9, coat_rough=0.06, metallic=0.1)
    root = bpy.data.objects.new("Logo", None)
    sc.collection.objects.link(root)
    body = rounded_box("LogoBody", 0.9, 0.22, 0.9, 0.24, m, 14)
    body.parent = root
    decal("LogoGlyph", os.path.join(TEX, "glyph_logo.png"), 0.74, 0.74, (0, -0.111, 0), root, strength=2.4)
    root.location = (0, 0, 0.42)
    root.rotation_euler = (math.radians(4), 0, math.radians(-8))
    camera((0, -6.0, 0.25), (0, 0, 0.1), focal=85, fstop=2.4, focus=root)

for ob in bpy.data.objects:
    if any(ob.name.startswith(k) for k in ("Tile", "Badge", "Bar", "Bubble", "CallLog")):
        ob.visible_glossy = False
os.makedirs(os.path.dirname(OUT), exist_ok=True)
sc.render.filepath = OUT
bpy.ops.render.render(write_still=True)
print("WROTE", OUT)
