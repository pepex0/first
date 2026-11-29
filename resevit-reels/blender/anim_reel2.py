"""Resev.it Reel 2 – "Table booked in 3 seconds." (20 s). Same look and pipeline as reel 1.

blender.exe -b -P anim_reel2.py -- --res 540x960 --samples 24 --out renders/r2prev/f_####.png
"""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from anim_lib import *  # noqa: F401,F403
import anim_lib as A

DURATION = 20.0
setup(DURATION)
F = A.F


def label_card(name, w, h, loc, rot, png):
    return glass_card(name, w, h, loc, rot, os.path.join(TEX, png))


def table_tile(name, label, loc, rot, green=False, size=0.3):
    t = chunky_icon(name, None, None, loc, rot, size=size,
                    grad=[(0.0, "#2FCB7A"), (1.0, "#61E3A0")] if green else [(0.0, "#6D5DF6"), (1.0, "#A79BFF")])
    decal(name + "Lbl", os.path.join(TEX, label), size * 0.7, size * 0.35, (0, -size * 0.15 - 0.003, 0), t, strength=2.2)
    return t


def ring(name, r, thick, mat, loc, rot=(90, 0, 0), full=False):
    cu = bpy.data.curves.new(name, "CURVE")
    cu.dimensions = "3D"
    cu.bevel_depth = thick
    cu.bevel_resolution = 6
    sp = cu.splines.new("POLY")
    n = 160
    sp.points.add(n)
    for i, p in enumerate(sp.points):
        a = math.radians(90 - 360 * i / n)
        p.co = (r * math.cos(a), r * math.sin(a), 0, 1)
    sp.use_smooth = True
    ob = bpy.data.objects.new(name, cu)
    sc.collection.objects.link(ob)
    cu.materials.append(mat)
    ob.location = loc
    ob.rotation_euler = tuple(D2R(a) for a in rot)
    if not full:
        cu.bevel_factor_end = 0.0
    return ob, cu


# ---------------------------------------------------------------- phone + screen states
ph = phone("lock0", (0, 0, -0.05), (4, 0, -8))
disp = bpy.data.objects["Display"]
resv_steps = [(11.75, 0), (11.95, 104), (12.15, 236), (12.35, 331), (12.55, 389), (12.75, 407), (12.95, 412)]
states = [("s_r2_floor_empty.png", 0, 0, "base"), ("s_r2_floor_t1.png", 5.55, 5.55, "cut"),
          ("s_r2_floor_full.png", 7.7, 8.0, "fade"), ("s_r2_room2.png", 8.7, 9.15, "slide"), ("s_r2_terrace.png", 9.75, 10.2, "slide"),
          ("s_r2_resv_0.png", 11.1, 11.6, "slide")]
states += [(f"s_r2_resv_{v}.png", t, t, "cut") for t, v in resv_steps[1:]]
states += [("s_r2_noshow.png", 14.6, 15.1, "slide")]
dmat, dp = screen_stack(disp, states)
kf_socket(dmat, dp.inputs["Emission Strength"], [(0, 1.15), (5.45, 1.15), (5.55, 2.6), (5.9, 1.15)], easing="EASE_OUT")

kf(ph, "location", [(0, (0, 0, -0.05)), (16.95, (0, 0, -0.05)), (17.8, (0, 1.2, -3.0))], easing="EASE_IN_OUT")
kf(ph, "rotation_euler", [(0, (4, 0, -8)), (7.4, (4, 0, -8)), (8.3, (2, 0, 16)), (11.0, (2, 0, 16)), (11.7, (2, 0, -18)),
                          (14.5, (2, 0, -18)), (15.2, (0, 0, -4)), (16.95, (0, 0, -4)), (17.8, (-35, 0, 14))], easing="EASE_IN_OUT", deg=True)
noise(ph, "location", 0.025, 60, 0, DURATION, index=2)

# ---------------------------------------------------------------- empty tables float in (0 - 2 s)
tabs = [table_tile("TileT1", "lbl_t04.png", (-0.47, -0.55, 0.32), (8, -16, 12)),
        table_tile("TileT2", "lbl_t06.png", (0.47, -0.7, 0.05), (-6, 14, -10)),
        table_tile("TileT3", "lbl_t04.png", (-0.42, -0.85, -0.7), (12, 20, -8), size=0.27)]
for i, t in enumerate(tabs):
    end = tuple(t.location)
    start = (end[0] * 3.2, end[1] - 0.6, end[2] + 0.4)
    kf(t, "location", [(0, start), (0.1 + i * 0.18, start), (0.65 + i * 0.18, end), (7.2, end), (7.6, (end[0] * 3.2, end[1], end[2]))], easing="EASE_OUT")
    kf(t, "scale", [(0, (0.4, 0.4, 0.4)), (0.1 + i * 0.18, (0.4, 0.4, 0.4)), (0.65 + i * 0.18, (1, 1, 1))], interp="BACK", easing="EASE_OUT")
    for k in range(3):
        noise(t, "location", 0.03, 45, 0.8, 7.2, index=k)
    noise(t, "rotation_euler", 0.08, 50, 0.8, 7.2, index=2)
    show_between(t, 0, 7.65)
# table 1 turns green when booked
g1 = table_tile("TileT1g", "lbl_t44.png", tuple(tabs[0].location), (8, -16, 12))
kf(g1, "location", [(5.55, tuple(tabs[0].location)), (7.2, tuple(tabs[0].location)), (7.6, (-1.5, -0.55, 0.32))], easing="EASE_OUT")
kf(g1, "scale", [(5.55, (0.6, 0.6, 0.6)), (5.75, (1.15, 1.15, 1.15)), (5.95, (1, 1, 1))], easing="EASE_OUT")
show_between(g1, 5.55, 7.65)
show_between(tabs[0], 0, 5.56)

# ---------------------------------------------------------------- the new booking drops in, then flies onto table 1
card = label_card("CardResv", 0.74, 0.254, (0, -0.9, 0.55), (4, 0, -4), "card_r2_resv.png")
drop_end = (0.0, -0.9, 0.55)
table_on_screen = (-0.15, -0.07, 0.18)
kf(card, "location", [(0, (0, -0.9, 2.6)), (2.05, (0, -0.9, 2.6)), (2.6, drop_end), (4.6, drop_end), (5.5, table_on_screen)], interp="BACK", easing="EASE_OUT")
_set = A._set_interp
kf(card, "location", [(4.6, drop_end), (5.5, table_on_screen)], easing="EASE_IN_OUT")
kf(card, "scale", [(0, (1, 1, 1)), (4.6, (1, 1, 1)), (5.5, (0.14, 0.14, 0.14))], easing="EASE_IN")
kf(card, "rotation_euler", [(2.05, (20, 0, -15)), (2.6, (4, 0, -4)), (4.6, (4, 0, -4)), (5.0, (4, 0, 12)), (5.5, (0, 0, -8))], easing="EASE_OUT", deg=True)
noise(card, "location", 0.015, 40, 2.7, 4.5, index=2)
show_between(card, 2.0, 5.52)
# orange glow under the card while it waits
bpy.ops.object.light_add(type="AREA", location=(0, -0.55, 0.3), rotation=(D2R(-75), 0, 0))
glow = bpy.context.active_object
glow.name = "CardGlow"
glow.data.size, glow.data.color = 0.9, lin("#F07A3F")[:3]
glow.visible_camera = False
for t, e in ((0, 0), (2.3, 0), (2.7, 160), (4.5, 160), (5.0, 0)):
    glow.data.energy = e
    glow.data.keyframe_insert("energy", frame=F(t))

# ---------------------------------------------------------------- stopwatch + "x.x sec"
sw = disc_badge("BadgeClock", "#F07A3F", "clock", (0.44, -0.35, 0.62), r=0.11)
kf(sw, "scale", [(0, (0, 0, 0)), (4.5, (0, 0, 0)), (4.75, (1.2, 1.2, 1.2)), (4.9, (1, 1, 1)), (7.1, (1, 1, 1)), (7.4, (0, 0, 0))], easing="EASE_OUT")
kf(sw, "rotation_euler", [(4.5, (0, 0, 40)), (4.9, (0, 0, 0)), (5.55, (0, 0, 0)), (5.7, (0, 0, -12)), (5.9, (0, 0, 0))], easing="EASE_OUT", deg=True)
sec = label_card("CardSec", 0.46, 0.175, (0.24, -0.95, 0.38), (4, 0, -6), "lbl_empty.png")
number_decals(sec, "lbl_sec_", [(4.6, "0.5"), (4.78, "1.0"), (4.96, "1.5"), (5.14, "2.0"), (5.32, "2.5"), (5.5, "3.0")], 0.43, 0.162, (0, -0.0195, 0))
kf(sec, "scale", [(0, (0, 0, 0)), (4.5, (0, 0, 0)), (4.75, (1, 1, 1)), (7.1, (1, 1, 1)), (7.4, (0, 0, 0))], interp="BACK", easing="EASE_OUT")
kf(sec, "scale", [(5.5, (1, 1, 1)), (5.62, (1.12, 1.12, 1.12)), (5.8, (1, 1, 1))], easing="EASE_OUT")
show_between(sec, 4.5, 7.45)
confetti(5.58, (-0.2, -0.3, 0.3), n=30, seed=21)

# ---------------------------------------------------------------- occupancy ring behind the phone + card (8 - 11 s)
track = mat_principled("RingTrack", "#26262c", rough=0.5, coat=0.2)
orange = mat_principled("RingOrange", "#F07A3F", rough=0.25, coat=0.6, emit="#F2702E", emit_strength=1.3)
tr, _ = ring("RingTrackO", 0.98, 0.03, track, (0, 0.45, -0.05), full=True)
ro, rc = ring("RingOcc", 0.98, 0.038, orange, (0, 0.449, -0.05))
for t, v in ((0, 0.0), (8.1, 0.0), (10.7, 0.86)):
    rc.bevel_factor_end = v
    rc.keyframe_insert("bevel_factor_end", frame=F(t))
for o in (tr, ro):
    kf(o, "scale", [(0, (0.6, 0.6, 0.6)), (7.7, (0.6, 0.6, 0.6)), (8.2, (1, 1, 1)), (10.95, (1, 1, 1)), (11.3, (0.6, 0.6, 0.6))], easing="EASE_OUT")
    show_between(o, 7.7, 11.3)
occ = label_card("CardOcc", 0.5, 0.29, (0.22, -0.85, -0.6), (4, 0, -8), "lbl_empty.png")
decal("OccCap", os.path.join(TEX, "lbl_occ_cap.png"), 0.42, 0.07, (0, -0.0195, 0.095), occ, strength=1.6)
number_decals(occ, "lbl_occ_", [(8.1, 0), (8.45, 15), (8.8, 30), (9.2, 45), (9.6, 60), (10.1, 75), (10.7, 86)], 0.4, 0.2, (0, -0.0195, -0.03))
kf(occ, "location", [(0, (1.9, -0.85, -0.6)), (7.9, (1.9, -0.85, -0.6)), (8.35, (0.22, -0.85, -0.6)), (10.85, (0.22, -0.85, -0.6)), (11.2, (1.9, -0.85, -0.5))], easing="EASE_OUT")
show_between(occ, 7.9, 11.25)

# ---------------------------------------------------------------- 412 reservations card (12.9 s)
c412 = label_card("Card412", 0.72, 0.247, (-0.12, -0.85, -0.6), (4, 0, 8), "card_r2_412.png")
kf(c412, "scale", [(0, (0, 0, 0)), (12.9, (0, 0, 0)), (13.25, (1.12, 1.12, 1.12)), (13.45, (1, 1, 1)), (14.4, (1, 1, 1)), (14.7, (0, 0, 0))], easing="EASE_OUT")
show_between(c412, 12.9, 14.72)

# ---------------------------------------------------------------- no-show ring (green) + card + confetti (14.6 - 17 s)
green = mat_principled("RingGreen", "#2FCB7A", rough=0.25, coat=0.6, emit="#35D481", emit_strength=1.2)
tr2, _ = ring("RingTrackG", 0.98, 0.03, track, (0, 0.45, -0.05), full=True)
rg, gc = ring("RingNoShow", 0.98, 0.038, green, (0, 0.449, -0.05))
for t, v in ((0, 0.0), (15.0, 0.0), (16.3, 0.982)):
    gc.bevel_factor_end = v
    gc.keyframe_insert("bevel_factor_end", frame=F(t))
for o in (tr2, rg):
    kf(o, "scale", [(0, (0.6, 0.6, 0.6)), (14.7, (0.6, 0.6, 0.6)), (15.1, (1, 1, 1)), (16.9, (1, 1, 1)), (17.2, (0.6, 0.6, 0.6))], easing="EASE_OUT")
    show_between(o, 14.7, 17.2)
ns = label_card("CardNoShow", 0.46, 0.23, (0.2, -0.85, -0.62), (4, 0, -6), "lbl_noshow.png")
kf(ns, "scale", [(0, (0, 0, 0)), (15.25, (0, 0, 0)), (15.6, (1.12, 1.12, 1.12)), (15.8, (1, 1, 1)), (16.9, (1, 1, 1)), (17.15, (0, 0, 0))], easing="EASE_OUT")
show_between(ns, 15.25, 17.17)
confetti(16.3, (0.0, -0.3, 0.45), n=34, seed=22)

# ---------------------------------------------------------------- end card
logo_endcard(17.25)

# ---------------------------------------------------------------- camera
cam_rig([(0, (0, -7.2, 0.23)), (2.0, (0, -6.7, 0.23)), (4.6, (0, -6.3, 0.2)), (5.5, (0, -5.9, 0.16)), (7.4, (0, -6.1, 0.2)),
         (8.3, (-0.40, -5.6, 0.17)), (11.0, (-0.36, -5.45, 0.17)), (11.7, (0.38, -5.6, 0.19)), (14.5, (0.34, -5.45, 0.19)),
         (15.2, (0, -5.9, 0.20)), (16.95, (0, -5.7, 0.20)), (18.0, (0, -6.0, 0.25)), (20, (0, -5.7, 0.25))],
        [(0, (0, 0, 0.23)), (5.5, (0, 0, 0.16)), (7.4, (0, 0, 0.2)), (8.3, (0, 0, 0.17)), (11.7, (0, 0, 0.19)), (15.2, (0, 0, 0.20)),
         (16.95, (0, 0, 0.20)), (18.0, (0, 0, 0.10)), (20, (0, 0, 0.10))],
        [(0, 7.2), (5.5, 5.9), (7.4, 6.1), (8.3, 5.6), (15.2, 5.9), (16.95, 5.7), (18.0, 5.9), (20, 5.6)],
        (0, -7.2, 0.23), (0, 0, 0.23))

render()
