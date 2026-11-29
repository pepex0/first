"""Resev.it Reel 3 – "The Chef's View." (23 s). Same look and pipeline as reel 1.

blender.exe -b -P anim_reel3.py -- --res 540x960 --samples 24 --out renders/r3prev/f_####.png
"""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from anim_lib import *  # noqa: F401,F403
import anim_lib as A

DURATION = 23.0
setup(DURATION)
F = A.F


def label_card(name, w, h, loc, rot, png):
    return glass_card(name, w, h, loc, rot, os.path.join(TEX, png))


def pop_in_out(ob, t_in, t_out, s=1.0):
    kf(ob, "scale", [(0, (0, 0, 0)), (t_in, (0, 0, 0)), (t_in + 0.3, (s * 1.12,) * 3), (t_in + 0.48, (s,) * 3), (t_out, (s,) * 3), (t_out + 0.28, (0, 0, 0))], easing="EASE_OUT")
    show_between(ob, t_in, t_out + 0.3)


# ---------------------------------------------------------------- phone + screen states
ph = phone("lock0", (0, 0, -0.05), (2, 0, -6))
disp = bpy.data.objects["Display"]
today = [0, .15, .3, .45, .6, .75, .9, 1]
summ = [0, .2, .4, .6, .8, 1]
states = [("s_r3_today_0.png", 0, 0, "base")]
states += [(f"s_r3_today_{k}.png", 2.45 + i * 0.2, 2.45 + i * 0.2, "cut") for i, k in enumerate(today[1:])]
states += [("s_r3_chart.png", 10.0, 10.5, "slide"), ("s_r3_summary_0.png", 14.0, 14.5, "slide")]
states += [(f"s_r3_summary_{k}.png", 14.6 + i * 0.2, 14.6 + i * 0.2, "cut") for i, k in enumerate(summ[1:])]
states += [("s_r3_result_0.png", 17.5, 18.0, "slide")]
states += [(f"s_r3_result_{k}.png", 18.1 + i * 0.22, 18.1 + i * 0.22, "cut") for i, k in enumerate(summ[1:])]
dmat, dp = screen_stack(disp, states)

kf(ph, "location", [(0, (0, 0.6, -0.05)), (1.8, (0, 0.6, -0.05)), (2.3, (0, 0, -0.05)), (19.95, (0, 0, -0.05)), (20.8, (0, 1.2, -3.0))], easing="EASE_IN_OUT")
kf(ph, "rotation_euler", [(0, (2, 0, -6)), (5.9, (2, 0, -6)), (6.7, (2, 0, 16)), (9.9, (2, 0, 16)), (10.6, (2, 0, -18)),
                          (13.9, (2, 0, -18)), (14.6, (0, 0, -4)), (19.95, (0, 0, -4)), (20.8, (-35, 0, 14))], easing="EASE_IN_OUT", deg=True)
noise(ph, "location", 0.025, 60, 0, DURATION, index=2)

# ---------------------------------------------------------------- hook: a premium 3D stopwatch ticks once (0 - 2 s)
sw = bpy.data.objects.new("PropWatch", None)
sc.collection.objects.link(sw)
dark = candy(solid_gradient_material("WatchBody", "#26262c"))
face = candy(mat_principled("WatchFace", "#F4F2EE"), sss=0.1)
orange = candy(solid_gradient_material("WatchOrange", "#F07A3F"))
bpy.ops.mesh.primitive_cylinder_add(radius=0.46, depth=0.16, vertices=128, rotation=(D2R(90), 0, 0))
b = bpy.context.active_object; b.name = "PropWatchBody"
m = b.modifiers.new("Bevel", "BEVEL"); m.width, m.segments = 0.06, 12
b.data.materials.append(dark); bpy.ops.object.shade_smooth(); b.parent = sw
bpy.ops.mesh.primitive_cylinder_add(radius=0.38, depth=0.02, vertices=128, location=(0, -0.075, 0), rotation=(D2R(90), 0, 0))
f = bpy.context.active_object; f.name = "PropWatchFace"; f.data.materials.append(face); bpy.ops.object.shade_smooth(); f.parent = sw
for i in range(12):
    a = D2R(i * 30)
    tk = rounded_box(f"PropTick{i}", 0.014 if i % 3 else 0.022, 0.01, 0.06 if i % 3 else 0.09, 0.005, dark, 3)
    tk.location = (0.31 * math.sin(a), -0.09, 0.31 * math.cos(a))
    tk.rotation_euler = (0, a, 0)
    tk.parent = sw
crown = rounded_box("PropWatchCrown", 0.12, 0.09, 0.09, 0.03, orange, 6); crown.location = (0, 0, 0.53); crown.parent = sw
stem = rounded_box("PropWatchStem", 0.05, 0.05, 0.08, 0.015, dark, 4); stem.location = (0, 0, 0.47); stem.parent = sw
hand_pivot = bpy.data.objects.new("PropHandPivot", None); sc.collection.objects.link(hand_pivot)
hand_pivot.location = (0, -0.1, 0); hand_pivot.parent = sw
hand = rounded_box("PropHand", 0.024, 0.012, 0.3, 0.01, orange, 4); hand.location = (0, 0, 0.13); hand.parent = hand_pivot
hub = disc_badge("PropHub", "#F07A3F", None, (0, -0.105, 0), r=0.035); hub.parent = sw
sw.location = (0, -1.6, -0.12)
kf(sw, "location", [(0, (0, -1.6, -0.12)), (1.75, (0, -1.6, -0.12)), (2.1, (0, -5.3, 0.15))], interp="EXPO", easing="EASE_IN")
kf(sw, "scale", [(0, (0.4, 0.4, 0.4)), (0.4, (1.05, 1.05, 1.05)), (0.6, (1, 1, 1)), (1.75, (1.06, 1.06, 1.06))], easing="EASE_OUT")
kf(sw, "rotation_euler", [(0, (8, 0, -20)), (0.6, (4, 0, -6)), (1.75, (2, 0, 4))], easing="EASE_OUT", deg=True)
kf(hand_pivot, "rotation_euler", [(0, (0, 0, 0)), (0.55, (0, 0, 0)), (0.68, (0, 6, 0))], interp="BACK", easing="EASE_OUT", deg=True)
show_between(sw, 0, 2.1)
show_between(ph, 1.75, 99)

# ---------------------------------------------------------------- today: KPI glass cards pop out of the screen (2.3 - 6 s)
kpis = [("CardRev", "card_r3_rev.png", (-0.3, -0.85, 0.44), (4, 0, 10)), ("CardStaff", "card_r3_staff.png", (0.3, -0.9, 0.2), (4, 0, -10)),
        ("CardGuests", "card_r3_guests.png", (-0.3, -0.95, -0.28), (4, 0, 10)), ("CardOcc", "card_r3_occ.png", (0.3, -1.0, -0.55), (4, 0, -10))]
for i, (n, png, loc, rot) in enumerate(kpis):
    c = label_card(n, 0.5, 0.172, loc, rot, png)
    t0 = 2.4 + i * 0.2
    kf(c, "location", [(0, (loc[0] * 0.2, -0.1, loc[2] * 0.5)), (t0, (loc[0] * 0.2, -0.1, loc[2] * 0.5)), (t0 + 0.45, loc), (5.7, loc), (6.05, (loc[0] * 3.2, loc[1], loc[2]))], easing="EASE_OUT")
    kf(c, "scale", [(t0, (0.2, 0.2, 0.2)), (t0 + 0.45, (1, 1, 1))], easing="EASE_OUT")
    noise(c, "location", 0.012, 40, t0 + 0.5, 5.6, index=2)
    show_between(c, t0, 6.1)

# ---------------------------------------------------------------- month: occupancy ring behind the phone (6 - 10 s)
track = mat_principled("RingTrack", "#26262c", rough=0.5, coat=0.2)
yellow = mat_principled("RingYellow", "#F5C451", rough=0.25, coat=0.6, emit="#F5C451", emit_strength=1.1)


def ring(name, r, thick, mat, loc, full=False):
    cu = bpy.data.curves.new(name, "CURVE"); cu.dimensions = "3D"; cu.bevel_depth = thick; cu.bevel_resolution = 6
    sp = cu.splines.new("POLY"); n = 160; sp.points.add(n)
    for i, p in enumerate(sp.points):
        a = math.radians(90 - 360 * i / n); p.co = (r * math.cos(a), r * math.sin(a), 0, 1)
    ob = bpy.data.objects.new(name, cu); sc.collection.objects.link(ob); cu.materials.append(mat)
    ob.location = loc; ob.rotation_euler = (D2R(90), 0, 0)
    if not full:
        cu.bevel_factor_end = 0.0
    return ob, cu


tr, _ = ring("RingTrackY", 0.8, 0.03, track, (0, 0.45, -0.16), full=True)
ry, yc = ring("RingMonth", 0.8, 0.038, yellow, (0, 0.449, -0.16))
for t, v in ((0, 0.0), (6.5, 0.0), (8.4, 0.81)):
    yc.bevel_factor_end = v; yc.keyframe_insert("bevel_factor_end", frame=F(t))
for o in (tr, ry):
    kf(o, "scale", [(0, (0.6,) * 3), (6.1, (0.6,) * 3), (6.6, (1,) * 3), (9.85, (1,) * 3), (10.2, (0.6,) * 3)], easing="EASE_OUT")
    show_between(o, 6.1, 10.2)
mc = label_card("CardMonth", 0.46, 0.23, (0.22, -0.85, -0.6), (4, 0, -8), "lbl_month.png")
kf(mc, "location", [(0, (1.9, -0.85, -0.6)), (7.0, (1.9, -0.85, -0.6)), (7.45, (0.22, -0.85, -0.6)), (9.8, (0.22, -0.85, -0.6)), (10.15, (1.9, -0.85, -0.5))], easing="EASE_OUT")
show_between(mc, 7.0, 10.2)

# ---------------------------------------------------------------- chart: 3D bars grow behind the phone (10 - 14 s)
staff = [520, 270, 410, 420, 480, 760, 950, 570, 320, 400, 440, 490, 750, 810, 510, 310, 430, 440, 520, 750, 830, 550, 310, 420, 470, 470, 790, 812, 550, 280]
weekend = {5, 6, 12, 13, 19, 20, 26, 27}
gmat = candy(solid_gradient_material("BarGreen", "#2FCB7A"))
omat = candy(solid_gradient_material("BarOrange", "#F07A3F"))
for i, v in enumerate(staff):
    x = -1.12 + i * (2.24 / 29)
    h = 0.15 + v / 950 * 0.95
    bar = rounded_box(f"Bar{i}", 0.052, 0.052, h, 0.024, omat if i in weekend else gmat, 6)
    bar.location = (x, 0.5, -0.62 + h / 2)
    for mmod in bar.modifiers:
        pass
    piv = bpy.data.objects.new(f"BarPivot{i}", None); sc.collection.objects.link(piv)
    piv.location = (x, 0.5, -0.62); bar.parent = piv; bar.location = (0, 0, h / 2)
    t0 = 10.4 + i * 0.035
    kf(piv, "scale", [(0, (1, 1, 0.02)), (t0, (1, 1, 0.02)), (t0 + 0.4, (1, 1, 1)), (13.8, (1, 1, 1)), (14.1, (1, 1, 0.02))], interp="BACK", easing="EASE_OUT")
    show_between(piv, t0, 14.08)

# ---------------------------------------------------------------- summary: gold coins stack up, two cards (14 - 17.5 s)
gold = bpy.data.materials.new("Gold"); gold.use_nodes = True
gp = gold.node_tree.nodes["Principled BSDF"]
gp.inputs["Base Color"].default_value = lin("#E9B949"); gp.inputs["Metallic"].default_value = 1.0
gp.inputs["Roughness"].default_value = 0.22; gp.inputs["Coat Weight"].default_value = 0.6; gp.inputs["Coat Roughness"].default_value = 0.05
for i in range(9):
    bpy.ops.mesh.primitive_cylinder_add(radius=0.13, depth=0.034, vertices=96)
    c = bpy.context.active_object; c.name = f"PropCoin{i}"
    bm = c.modifiers.new("Bevel", "BEVEL"); bm.width, bm.segments = 0.008, 4
    c.data.materials.append(gold); bpy.ops.object.shade_smooth()
    rest = (-0.44 + (i % 2) * 0.012, -0.75, -0.78 + i * 0.036)
    t0 = 14.6 + i * 0.12
    kf(c, "location", [(0, (rest[0], rest[1], 2.2)), (t0, (rest[0], rest[1], 2.2)), (t0 + 0.38, rest), (17.3, rest), (17.6, (rest[0] - 1.6, rest[1], rest[2]))], interp="BOUNCE", easing="EASE_OUT")
    kf(c, "rotation_euler", [(t0, (40, 20, 0)), (t0 + 0.38, (0, 0, i * 25))], easing="EASE_OUT", deg=True)
    show_between(c, t0, 17.62)
ct = label_card("CardTotal", 0.5, 0.172, (0.27, -0.9, 0.36), (4, 0, -10), "card_r3_total.png"); pop_in_out(ct, 15.3, 17.25)
cti = label_card("CardTips", 0.5, 0.172, (0.27, -0.95, -0.15), (4, 0, -10), "card_r3_tips.png"); pop_in_out(cti, 15.8, 17.25)

# ---------------------------------------------------------------- result: green 3D trend arrow + card + confetti (17.5 - 20 s)
cu = bpy.data.curves.new("PropArrow", "CURVE"); cu.dimensions = "3D"; cu.bevel_depth = 0.045; cu.bevel_resolution = 8
pts = [(-0.75, -0.55), (-0.38, -0.12), (-0.12, -0.32), (0.25, 0.1), (0.62, 0.48)]
sp = cu.splines.new("POLY"); sp.points.add(len(pts) - 1)
for p, (x, z) in zip(sp.points, pts):
    p.co = (x, 0, z, 1)
arrow = bpy.data.objects.new("PropArrow", cu); sc.collection.objects.link(arrow)
arrow_mat = candy(solid_gradient_material("ArrowGreen", "#2FCB7A")); cu.materials.append(arrow_mat)
arrow.location = (0.36, -0.8, -0.42)
arrow.scale = (0.62, 0.62, 0.62)
cu.bevel_factor_end = 0.0
for t, v in ((0, 0.0), (18.1, 0.0), (19.1, 1.0)):
    cu.bevel_factor_end = v; cu.keyframe_insert("bevel_factor_end", frame=F(t))
bpy.ops.mesh.primitive_cone_add(radius1=0.11, depth=0.2, vertices=64)
head = bpy.context.active_object; head.name = "PropArrowHead"; head.data.materials.append(arrow_mat); bpy.ops.object.shade_smooth()
ang = math.atan2(0.48 - 0.1, 0.62 - 0.25)
head.parent = arrow
head.location = (0.62 + 0.06 * math.cos(ang), 0, 0.48 + 0.06 * math.sin(ang))
head.rotation_euler = (0, D2R(90) - ang, 0)
kf(head, "scale", [(0, (0, 0, 0)), (19.05, (0, 0, 0)), (19.3, (1.25, 1.25, 1.25)), (19.45, (1, 1, 1))], easing="EASE_OUT")
show_between(arrow, 18.0, 20.0); show_between(head, 19.0, 20.0)
cr = label_card("CardResult", 0.5, 0.172, (-0.22, -0.95, -0.62), (4, 0, 8), "card_r3_result.png"); pop_in_out(cr, 18.9, 19.85)
confetti(19.25, (0.4, -0.6, 0.2), n=34, seed=31)

# ---------------------------------------------------------------- end card + camera
logo_endcard(20.25)
cam_rig([(0, (0, -7.0, 0.22)), (1.75, (0, -6.6, 0.22)), (2.3, (0, -6.2, 0.2)), (5.9, (0, -5.9, 0.2)),
         (6.7, (-0.40, -5.6, 0.17)), (9.9, (-0.36, -5.45, 0.17)), (10.6, (0.38, -5.6, 0.19)), (13.9, (0.34, -5.45, 0.19)),
         (14.6, (0, -5.9, 0.20)), (19.95, (0, -5.6, 0.20)), (21.0, (0, -6.0, 0.25)), (23, (0, -5.7, 0.25))],
        [(0, (0, 0, 0.22)), (2.3, (0, 0, 0.2)), (6.7, (0, 0, 0.17)), (10.6, (0, 0, 0.19)), (14.6, (0, 0, 0.20)),
         (19.95, (0, 0, 0.20)), (21.0, (0, 0, 0.10)), (23, (0, 0, 0.10))],
        [(0, 5.4), (1.75, 5.0), (2.3, 6.2), (5.9, 5.9), (6.7, 5.6), (14.6, 5.9), (19.95, 5.6), (21.0, 5.9), (23, 5.6)],
        (0, -7.0, 0.22), (0, 0, 0.22))

render()
