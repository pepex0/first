"""Resev.it Reel 5 – "Shifts without the chaos." (21 s). Same look and pipeline as reel 1.

blender.exe -b -P anim_reel5.py -- --res 540x960 --samples 24 --out renders/r5prev/f_####.png
"""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from anim_lib import *  # noqa: F401,F403
import anim_lib as A

DURATION = 21.0
setup(DURATION)
F = A.F


def label_card(name, w, h, loc, rot, png):
    return glass_card(name, w, h, loc, rot, os.path.join(TEX, png))


def tex_mat(name, png, rough=0.55):
    m = bpy.data.materials.new(name); m.use_nodes = True
    nt = m.node_tree; p = nt.nodes["Principled BSDF"]
    tx = nt.nodes.new("ShaderNodeTexImage"); tx.image = bpy.data.images.load(os.path.join(TEX, png))
    nt.links.new(tx.outputs["Color"], p.inputs["Base Color"])
    nt.links.new(tx.outputs["Color"], p.inputs["Emission Color"]); p.inputs["Emission Strength"].default_value = 0.15
    p.inputs["Roughness"].default_value = rough; p.inputs["Coat Weight"].default_value = 0.3
    return m


def pop(ob, t_in, t_out, s=1.0):
    kf(ob, "scale", [(0, (0, 0, 0)), (t_in, (0, 0, 0)), (t_in + 0.3, (s * 1.15,) * 3), (t_in + 0.45, (s,) * 3), (t_out, (s,) * 3), (t_out + 0.25, (0, 0, 0))], easing="EASE_OUT")
    show_between(ob, t_in, t_out + 0.27)


def crumble(t0, center, color, n=18, size=(0.5, 0.25), seed=1):
    """The prop shatters into small candy cubes that blow away to the right."""
    r = random.Random(seed)
    mat = candy(solid_gradient_material(f"Crumb{seed}", color))
    for i in range(n):
        c = rounded_box(f"PropCrumb{seed}_{i}", 0.032, 0.032, 0.032, 0.009, mat, 2)
        p0 = (center[0] + r.uniform(-size[0], size[0]) / 2, center[1] + r.uniform(-0.03, 0.03), center[2] + r.uniform(-size[1], size[1]) / 2)
        p1 = (p0[0] + r.uniform(0.3, 1.4), p0[1] + r.uniform(-0.6, 0.3), p0[2] + r.uniform(-0.35, 0.12))
        p2 = (p1[0] + r.uniform(0.6, 1.4), p1[1], p1[2] - r.uniform(0.4, 1.0))
        kf(c, "location", [(0, p0), (t0 + r.uniform(0, 0.1), p0), (t0 + 0.4, p1), (t0 + 0.8, p2)], easing="EASE_IN")
        kf(c, "rotation_euler", [(t0, (0, 0, 0)), (t0 + 1.1, (r.uniform(-500, 500), r.uniform(-500, 500), r.uniform(-500, 500)))], interp="LINEAR", deg=True)
        kf(c, "scale", [(t0 + 0.45, (1, 1, 1)), (t0 + 0.8, (0, 0, 0))])
        show_between(c, t0, t0 + 0.82)


# ---------------------------------------------------------------- phone + screen states
ph = phone("lock0", (0, 0, -0.05), (2, 0, -6))
disp = bpy.data.objects["Display"]
states = [("s_r5_plan_0.png", 0, 0, "base")]
states += [(f"s_r5_plan_{n}.png", 2.45 + i * 0.2, 2.45 + i * 0.2, "cut") for i, n in enumerate(range(1, 8))]
states += [("s_r5_pin_0.png", 5.3, 5.75, "slide")]
states += [(f"s_r5_pin_{n}.png", t, t, "cut") for n, t in ((1, 6.1), (2, 6.45), (3, 6.8), (4, 7.15))]
states += [("s_r5_working.png", 7.6, 7.6, "cut"), ("s_r5_hours_0.png", 9.4, 9.9, "slide")]
states += [(f"s_r5_hours_{k}.png", 10.2 + i * 0.32, 10.2 + i * 0.32, "cut") for i, k in enumerate([0.2, 0.4, 0.6, 0.8, 1])]
states += [("s_r5_entries_0.png", 12.9, 13.4, "slide")]
states += [(f"s_r5_entries_{n}.png", 13.6 + i * 0.25, 13.6 + i * 0.25, "cut") for i, n in enumerate(range(1, 6))]
states += [("s_r5_sick_sick.png", 15.9, 16.4, "slide"), ("s_r5_sick_elena.png", 17.0, 17.0, "cut")]
dmat, dp = screen_stack(disp, states)
kf_socket(dmat, dp.inputs["Emission Strength"], [(0, 1.15), (7.5, 1.15), (7.6, 2.6), (7.95, 1.15)], easing="EASE_OUT")

kf(ph, "location", [(0, (0, 0, -0.05)), (17.95, (0, 0, -0.05)), (18.8, (0, 1.2, -3.0))], easing="EASE_IN_OUT")
kf(ph, "rotation_euler", [(0, (2, 0, -6)), (9.3, (2, 0, -6)), (10.0, (2, 0, 16)), (12.8, (2, 0, 16)), (13.5, (2, 0, -18)),
                          (15.8, (2, 0, -18)), (16.4, (0, 0, -4)), (17.95, (0, 0, -4)), (18.8, (-35, 0, 14))], easing="EASE_IN_OUT", deg=True)
noise(ph, "location", 0.025, 60, 0, DURATION, index=2)

# ---------------------------------------------------------------- chaos: chat bubbles, spreadsheet, sticky notes -> crumble (0 - 2.6 s)
wa = candy(solid_gradient_material("BubbleGreen", "#1FA855"))
props = []
for i, (png, loc, rot) in enumerate([("lbl_bubble_a.png", (-0.26, -0.75, 0.3), (4, 0, 8)), ("lbl_bubble_b.png", (0.28, -0.85, 0.05), (4, 0, -8)),
                                     ("lbl_bubble_c.png", (-0.24, -0.95, -0.42), (4, 0, 6))]):
    root = bpy.data.objects.new(f"PropChat{i}", None); sc.collection.objects.link(root)
    b = rounded_box(f"PropChatBody{i}", 0.52, 0.06, 0.16, 0.045, wa, 10); b.parent = root
    tail = rounded_box(f"PropChatTail{i}", 0.08, 0.05, 0.08, 0.02, wa, 4); tail.parent = root; tail.location = (-0.21, 0, -0.085); tail.rotation_euler = (0, D2R(45), 0)
    decal(f"PropChatLbl{i}", os.path.join(TEX, png), 0.49, 0.137, (0, -0.031, 0), root, strength=1.5)
    root.location, root.rotation_euler = loc, tuple(D2R(a) for a in rot)
    props.append((root, "#1FA855", (0.52, 0.16)))
xl = chunky_icon("IconSheet", "#1D6F42", "sheet", (0.4, -0.7, 0.36), (6, -14, -10), size=0.3)
props.append((xl, "#1D6F42", (0.3, 0.3)))
for i, (png, loc, rot) in enumerate([("sticky_a.png", (0.42, -0.6, -0.45), (4, -10, -9)), ("sticky_b.png", (-0.42, -0.6, -0.72), (4, 12, 8))]):
    st = bpy.data.objects.new(f"PropSticky{i}", None); sc.collection.objects.link(st)
    body = rounded_box(f"PropStickyBody{i}", 0.34, 0.012, 0.34, 0.004, candy(solid_gradient_material(f"Sticky{i}", "#FFE680" if i == 0 else "#FFB3C7")), 2)
    body.parent = st
    decal(f"PropStickyLbl{i}", os.path.join(TEX, png), 0.335, 0.335, (0, -0.0075, 0), st, strength=0.9)
    st.location, st.rotation_euler = loc, tuple(D2R(a) for a in rot)
    props.append((st, "#FFE680" if i == 0 else "#FFB3C7", (0.34, 0.34)))
for k, (o, col, sz) in enumerate(props):
    t_in = 0.05 + k * 0.1
    end = tuple(o.location)
    side = (1.6 if end[0] >= 0 else -1.6, end[1], end[2] - 0.15)
    kf(o, "location", [(0, side), (t_in, side), (t_in + 0.45, end)], interp="BACK", easing="EASE_OUT")
    noise(o, "location", 0.05, 2.2, 0.7, 1.45, index=0, blend=0.1)
    noise(o, "rotation_euler", 0.12, 2.0, 0.7, 1.45, index=1, blend=0.1)
    show_between(o, t_in, 1.46)
    crumble(1.45, end, col, n=34, size=sz, seed=50 + k)

# ---------------------------------------------------------------- the week fills itself; shift chips float (2 - 5.3 s)
chips = [chunky_icon("IconCal", "#F07A3F", "calendar", (-0.45, -0.75, 0.4), (6, -14, 10), size=0.28),
         chunky_icon("IconClock", "#8B6CFF", "clock", (0.45, -0.85, -0.45), (-6, 14, -10), size=0.27)]
for i, ic in enumerate(chips):
    end = tuple(ic.location); t0 = 2.3 + i * 0.2
    kf(ic, "location", [(0, (end[0] * 3, end[1], end[2])), (t0, (end[0] * 3, end[1], end[2])), (t0 + 0.5, end), (5.0, end), (5.35, (end[0] * 3, end[1], end[2]))], easing="EASE_OUT")
    noise(ic, "location", 0.025, 45, t0 + 0.5, 5.0, index=2)
    show_between(ic, t0, 5.4)

# ---------------------------------------------------------------- PIN keys + clock-in (5.5 - 9.3 s)
okey = candy(solid_gradient_material("KeyOrange", "#F07A3F"))
for i, (d, t) in enumerate(((1, 6.1), (2, 6.45), (3, 6.8), (4, 7.15))):
    key = bpy.data.objects.new(f"KeyCap{d}", None); sc.collection.objects.link(key)
    body = app_icon_body(f"KeyCapBody{d}", 0.2, 0.07, okey); body.parent = key
    decal(f"KeyCapLbl{d}", os.path.join(TEX, f"lbl_d{d}.png"), 0.13, 0.13, (0, -0.036, 0), key, strength=2.0)
    key.location = (0.44, -0.9, 0.45 - i * 0.24)
    key.rotation_euler = (D2R(4), 0, D2R(-10))
    kf(key, "scale", [(0, (0, 0, 0)), (t - 0.25, (0, 0, 0)), (t - 0.05, (1.1, 1.1, 1.1)), (t, (0.85, 0.85, 0.85)), (t + 0.15, (1, 1, 1)), (7.55, (1, 1, 1)), (7.8, (0, 0, 0))], easing="EASE_OUT")
    kf(key, "location", [(t - 0.05, (0.44, -0.9, 0.45 - i * 0.24)), (t, (0.44, -0.84, 0.45 - i * 0.24)), (t + 0.12, (0.44, -0.9, 0.45 - i * 0.24))])
    show_between(key, t - 0.26, 7.82)
clk = disc_badge("BadgeClockIn", "#2FCB7A", "clock", (-0.4, -0.85, 0.5), r=0.12)
kf(clk, "scale", [(0, (0, 0, 0)), (7.65, (0, 0, 0)), (7.95, (1.2, 1.2, 1.2)), (8.1, (1, 1, 1)), (9.1, (1, 1, 1)), (9.35, (0, 0, 0))], easing="EASE_OUT")
kf(clk, "rotation_euler", [(7.65, (0, 0, -60)), (8.1, (0, 0, 0)), (9.1, (0, 0, 8))], easing="EASE_OUT", deg=True)

# ---------------------------------------------------------------- hours bar fills red -> green (9.5 - 12.8 s)
track = rounded_box("BarTrack", 0.84, 0.09, 0.11, 0.045, candy(solid_gradient_material("TrackDark", "#2a2a30")), 10)
track.location = (0, -0.95, -0.55)
fills = []
for nm, col in (("BarFillRed", "#FF5A5F"), ("BarFillGreen", "#2FCB7A")):
    piv = bpy.data.objects.new(nm + "Pivot", None); sc.collection.objects.link(piv); piv.location = (-0.41, -0.955, -0.55)
    f = rounded_box(nm, 0.82, 0.095, 0.096, 0.045, candy(solid_gradient_material(nm + "Mat", col)), 10); f.parent = piv; f.location = (0.41, 0, 0)
    fills.append(piv)
kf(fills[0], "scale", [(0, (0.05, 1, 1)), (10.2, (0.05, 1, 1)), (11.15, (0.62, 1, 1))], easing="EASE_IN_OUT")
kf(fills[1], "scale", [(11.15, (0.62, 1, 1)), (11.85, (1, 1, 1))], easing="EASE_OUT")
show_between(fills[0], 9.9, 11.16); show_between(fills[1], 11.15, 12.85)
show_between(track, 9.9, 12.85)
kf(track, "scale", [(9.9, (0.3, 1, 1)), (10.2, (1, 1, 1)), (12.6, (1, 1, 1)), (12.85, (0.3, 1, 1))], easing="EASE_OUT")
hc = label_card("CardHours", 0.5, 0.125, (0, -0.95, -0.36), (4, 0, 0), "lbl_empty.png")
number_decals(hc, "lbl_h_", [(9.9, 0), (10.5, 40), (10.85, 80), (11.2, 120), (11.85, 160)], 0.48, 0.12, (0, -0.0195, 0))
pop(hc, 9.9, 12.6)

# ---------------------------------------------------------------- time entries: pay, hours, tips (13 - 15.8 s)
eu = chunky_icon("IconEuro", "#F5C451", "euro", (-0.44, -0.8, 0.45), (6, -14, 10), size=0.28); pop(eu, 13.7, 15.6)
lab = label_card("CardLabor", 0.62, 0.213, (0.12, -0.92, -0.6), (4, 0, -8), "card_r5_labor.png"); pop(lab, 14.8, 15.65)

# ---------------------------------------------------------------- sick note covered (15.9 - 17.9 s)
th = bpy.data.objects.new("PropThermo", None); sc.collection.objects.link(th)
glassw = candy(mat_principled("ThermoGlass", "#F4F4F6"), sss=0.2)
red = candy(solid_gradient_material("ThermoRed", "#FF453A"))
tube = rounded_box("PropThermoTube", 0.09, 0.09, 0.5, 0.044, glassw, 10); tube.parent = th
bpy.ops.mesh.primitive_uv_sphere_add(radius=0.085, segments=48, ring_count=24, location=(0, 0, -0.27))
bulb = bpy.context.active_object; bulb.name = "PropThermoBulb"; bulb.data.materials.append(red); bpy.ops.object.shade_smooth(); bulb.parent = th
fill = rounded_box("PropThermoFill", 0.04, 0.095, 0.3, 0.019, red, 6); fill.parent = th; fill.location = (0, 0, -0.1)
th.location = (-0.42, -0.85, 0.35); th.rotation_euler = (0, D2R(-12), 0)
pop(th, 16.2, 17.75)
kf(th, "rotation_euler", [(16.2, (0, 0, -30)), (16.6, (0, -12, 0)), (17.0, (0, -12, 0)), (17.15, (0, -4, 0)), (17.3, (0, -12, 0))], easing="EASE_OUT", deg=True)
el = label_card("CardElena", 0.62, 0.182, (0.12, -0.95, -0.55), (4, 0, -8), "card_r5_elena.png"); pop(el, 17.05, 17.75)
ck = disc_badge("CheckSick", "#2FCB7A", "check", (0.4, -0.9, 0.45), r=0.1)
kf(ck, "scale", [(0, (0, 0, 0)), (17.15, (0, 0, 0)), (17.4, (1.2, 1.2, 1.2)), (17.55, (1, 1, 1)), (17.75, (1, 1, 1)), (17.95, (0, 0, 0))], easing="EASE_OUT")

# ---------------------------------------------------------------- end card + camera
logo_endcard(18.25)
cam_rig([(0, (0, -7.0, 0.22)), (2.0, (0, -6.5, 0.22)), (5.3, (0, -6.1, 0.2)), (9.3, (0, -5.9, 0.2)),
         (10.0, (-0.40, -5.6, 0.17)), (12.8, (-0.36, -5.45, 0.17)), (13.5, (0.38, -5.6, 0.19)), (15.8, (0.34, -5.45, 0.19)),
         (16.4, (0, -5.9, 0.20)), (17.95, (0, -5.7, 0.20)), (19.0, (0, -6.0, 0.25)), (21, (0, -5.7, 0.25))],
        [(0, (0, 0, 0.22)), (5.3, (0, 0, 0.2)), (10.0, (0, 0, 0.17)), (13.5, (0, 0, 0.19)), (16.4, (0, 0, 0.20)),
         (17.95, (0, 0, 0.20)), (19.0, (0, 0, 0.10)), (21, (0, 0, 0.10))],
        [(0, 6.2), (2.0, 5.8), (5.3, 6.1), (9.3, 5.9), (10.0, 5.6), (16.4, 5.9), (17.95, 5.7), (19.0, 5.9), (21, 5.6)],
        (0, -7.0, 0.22), (0, 0, 0.22))

render()
