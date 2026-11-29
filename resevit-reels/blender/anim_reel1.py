"""Resev.it Reel 1 – the full continuous Blender take (22 s, 30 fps, 660 frames).

Run (Windows, in resevit-reels/blender):
  blender.exe -b -P anim_reel1.py -- --res 540x960 --samples 24 --frames 1-660 --out renders/prev/f_####.png
  blender.exe -b -P anim_reel1.py -- --res 2160x3840 --samples 128 --frames 1-660 --out renders/anim4k/f_####.png
  (--still 5.2 renders one frame at t = 5.2 s, handy for checks)

Captions, end-card text and sound are a separate overlay (overlay/), composited with ffmpeg afterwards.
"""
import os, sys, math, random
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from reel1_lib import *  # noqa: F401,F403
import reel1_lib

FPS = 30
DUR = 22.0
def F(t):
    return int(round(t * FPS)) + 1

FRAMES = arg("--frames", "1-660")
F0, F1 = [int(v) for v in FRAMES.split("-")]
STILL = arg("--still", None)
sc.frame_start, sc.frame_end = 1, F(DUR) - 1
sc.render.use_persistent_data = True
sc.render.use_motion_blur = True
sc.render.motion_blur_shutter = 0.45
rng = random.Random(7)
D2R = math.radians

# ------------------------------------------------------------------ animation helpers
def _fcurves(idblock):
    ad = idblock.animation_data
    if not ad or not ad.action:
        return []
    act = ad.action
    try:
        return list(act.fcurves)
    except Exception:
        pass
    try:
        from bpy_extras import anim_utils
        cb = anim_utils.action_get_channelbag_for_slot(act, ad.action_slot)
        return list(cb.fcurves) if cb else []
    except Exception:
        out = []
        for layer in act.layers:
            for strip in layer.strips:
                cb = strip.channelbag(ad.action_slot)
                if cb:
                    out += list(cb.fcurves)
        return out


def _set_interp(idblock, path, frame, interp, easing):
    for fc in _fcurves(idblock):
        if fc.data_path == path:
            for kp in fc.keyframe_points:
                if abs(kp.co.x - frame) < 0.5:
                    kp.interpolation = interp
                    if easing:
                        kp.easing = easing


def kf(ob, path, keys, interp="BEZIER", easing=None, deg=False):
    """keys: [(seconds, value)]; the interpolation applies to the segment that starts at each key."""
    for t, v in keys:
        if deg:
            v = tuple(D2R(a) for a in v)
        setattr(ob, path, v)
        ob.keyframe_insert(data_path=path, frame=F(t))
        _set_interp(ob, path, F(t), interp, easing)


def kf_socket(owner, sock, keys, interp="BEZIER", easing=None):
    """Keyframe a node socket default_value (owner = material or node tree id)."""
    for t, v in keys:
        sock.default_value = v
        sock.keyframe_insert("default_value", frame=F(t))
    nt = owner.node_tree if hasattr(owner, "node_tree") else owner
    for fc in _fcurves(nt):
        for kp in fc.keyframe_points:
            if any(abs(kp.co.x - F(t)) < 0.5 for t, _ in keys) and sock.path_from_id() in fc.data_path:
                kp.interpolation = interp
                if easing:
                    kp.easing = easing


def noise(idblock, path, strength, scale, t0, t1, phase=None, blend=0.4, index=None):
    for fc in _fcurves(idblock):
        if fc.data_path == path and (index is None or fc.array_index == index):
            m = fc.modifiers.new("NOISE")
            m.strength, m.scale = strength, scale
            m.phase = phase if phase is not None else rng.uniform(0, 100)
            m.use_restricted_range = True
            m.frame_start, m.frame_end = F(t0), F(t1)
            m.blend_in = m.blend_out = blend * FPS


def show_between(ob, t0, t1):
    """Visible only in [t0, t1) (renders and children follow via hide_render keys)."""
    for o in [ob] + list(ob.children_recursive):
        for t, v in ((0, True), (t0, False), (t1, True)):
            o.hide_render = v
            o.keyframe_insert("hide_render", frame=max(1, F(t)))


def sock(node, ident):
    for s in list(node.inputs) + list(node.outputs):
        if s.identifier == ident:
            return s
    raise KeyError(ident)


# ------------------------------------------------------------------ screen with animated UI states
def screen_stack(display_obj, states):
    """states: [(png, t0, t1, mode)] with mode 'base' | 'cut' | 'fade' | 'slide'. Builds one emissive display material."""
    m = bpy.data.materials.new("DisplayAnim")
    m.use_nodes = True
    nt = m.node_tree
    p = nt.nodes["Principled BSDF"]
    p.inputs["Base Color"].default_value = (0, 0, 0, 1)
    p.inputs["Roughness"].default_value = 0.18
    p.inputs["Specular IOR Level"].default_value = 0.12
    p.inputs["Coat Weight"].default_value = 0.16
    p.inputs["Coat Roughness"].default_value = 0.08
    p.inputs["Emission Strength"].default_value = 1.15
    uv = nt.nodes.new("ShaderNodeTexCoord")
    result, maps = None, []
    for k, (png, t0, t1, mode) in enumerate(states):
        mp = nt.nodes.new("ShaderNodeMapping")
        tx = nt.nodes.new("ShaderNodeTexImage")
        tx.image = bpy.data.images.load(os.path.join(TEX, png))
        tx.extension = "CLIP"
        tx.interpolation = "Cubic"
        nt.links.new(uv.outputs["UV"], mp.inputs["Vector"])
        nt.links.new(mp.outputs["Vector"], tx.inputs["Vector"])
        maps.append(mp)
        if result is None:
            result = tx.outputs["Color"]
            continue
        mix = nt.nodes.new("ShaderNodeMix")
        mix.data_type = "RGBA"
        nt.links.new(result, sock(mix, "A_Color"))
        nt.links.new(tx.outputs["Color"], sock(mix, "B_Color"))
        fac = sock(mix, "Factor_Float")
        if mode == "slide":
            nt.links.new(tx.outputs["Alpha"], fac)
            loc_new, loc_old = mp.inputs["Location"], maps[k - 1].inputs["Location"]
            kf_socket(m, loc_new, [(0, (-1, 0, 0)), (t0, (-1, 0, 0)), (t1, (0, 0, 0))], easing="EASE_IN_OUT")
            kf_socket(m, loc_old, [(t0, (0, 0, 0)), (t1, (1, 0, 0))], easing="EASE_IN_OUT")
        elif mode == "cut":
            kf_socket(m, fac, [(0, 0.0), (t0, 1.0)], interp="CONSTANT")
        else:
            kf_socket(m, fac, [(0, 0.0), (t0, 0.0), (t1, 1.0)], easing="EASE_IN_OUT")
        result = sock(mix, "Result_Color")
    nt.links.new(result, p.inputs["Emission Color"])
    display_obj.data.materials.clear()
    display_obj.data.materials.append(m)
    return m, p


# ================================================================== SCENE
environment()
TL = {}  # timeline notes for the overlay/audio

# ---- phone
ph = phone("lock0", (0, 0, -0.05), (4, 0, -8))
disp = bpy.data.objects["Display"]
lock_t = [0.35, 0.65, 0.95, 1.25, 1.55, 1.85]
states = [("screen_lock0.png", 0, 0, "base")]
states += [(f"screen_lock{i + 1}.png", t, t + 0.12, "fade") for i, t in enumerate(lock_t)]
states += [("screen_logo.png", 5.85, 6.05, "fade"),
           ("screen_inbox.png", 7.02, 7.02, "cut"),
           ("screen_assistant.png", 11.05, 11.6, "slide"),
           ("screen_calendar.png", 15.05, 15.6, "slide")]
dmat, dp = screen_stack(disp, states)
# display flash when everything lands in the phone
kf_socket(dmat, dp.inputs["Emission Strength"], [(0, 1.15), (5.8, 1.15), (5.95, 3.2), (6.4, 1.15), (6.9, 1.15), (7.02, 3.4), (7.4, 1.15)], easing="EASE_OUT")

kf(ph, "location", [(0, (0, 0, -0.05)), (4.5, (0, 0, -0.05)), (6.2, (0, 0, -0.05)), (18.45, (0, 0, -0.05)), (19.3, (0, 1.2, -3.0))], easing="EASE_IN_OUT")
kf(ph, "rotation_euler", [(0, (4, 0, -8)), (6.2, (4, 0, -8)), (6.9, (0, 0, 0)), (7.35, (0, 0, 0)), (8.4, (2, 0, 18)),
                          (11.0, (2, 0, 18)), (11.7, (2, 0, -20)), (15.0, (2, 0, -20)), (15.7, (0, 0, -4)),
                          (18.45, (0, 0, -4)), (19.3, (-35, 0, 14))], easing="EASE_IN_OUT", deg=True)
# vibration while the requests pour in
noise(ph, "rotation_euler", 0.045, 2.2, 0.1, 4.5, index=1)
noise(ph, "rotation_euler", 0.03, 2.6, 0.1, 4.5, index=0)
# gentle float the whole time
noise(ph, "location", 0.025, 60, 0, 22, index=2)

# ---- app icons: wave 1 (big, front) and wave 2 (smaller, around)
wave1 = [("wa", (-0.60, -0.55, 0.42), (8, -16, 16), 0.30, 0.15),
         ("ig", (0.60, -0.75, 0.18), (-6, 14, -14), 0.30, 0.45),
         ("ms", (-0.62, -0.5, -0.52), (12, 22, -10), 0.28, 0.75),
         ("mail", (0.55, -0.95, -0.72), (-10, -18, 12), 0.30, 1.05),
         ("phone", (-0.06, -1.15, -0.95), (14, 10, 20), 0.24, 1.35)]
wave2 = [("wa", (0.62, 1.1, -0.35), (-8, 20, -20), 0.24, 2.05),
         ("ig", (-0.75, 0.6, 0.05), (10, -12, 26), 0.22, 2.3),
         ("mail", (0.85, 0.3, 0.62), (-12, 16, -18), 0.22, 2.55),
         ("ms", (0.35, -1.6, 0.75), (16, -10, 10), 0.18, 2.8),
         ("phone", (-0.85, 0.9, -0.85), (-6, 20, 30), 0.2, 3.05),
         ("wa", (0.1, 1.4, 0.95), (12, -8, -16), 0.2, 3.3)]
icons = []
hits = []
for kind, loc, rot, size, t in wave1 + wave2:
    ic = channel_tile(kind, loc, rot, size=size)
    start = (loc[0] * 0.6, loc[1], loc[2] + 3.4)
    spin = (rot[0] + rng.uniform(-60, 60), rot[1] + rng.uniform(-60, 60), rot[2] + rng.uniform(-90, 90))
    kf(ic, "location", [(0, start), (t, start), (t + 0.55, loc)], interp="BOUNCE", easing="EASE_OUT")
    kf(ic, "rotation_euler", [(0, spin), (t, spin), (t + 0.6, rot)], easing="EASE_OUT", deg=True)
    kf(ic, "scale", [(0, (1, 1, 1))])
    icons.append(ic)
    hits.append(t + 0.33)
# idle drift after landing
for ic in icons:
    for i in range(3):
        noise(ic, "location", 0.03, 45, 0.9, 4.7, index=i)
    noise(ic, "rotation_euler", 0.08, 50, 0.9, 4.7, index=2)

# ---- red badge counting 3 -> 12 -> 27 -> 41
bd = badge((0.33, -0.12, 0.64), 41, r=0.11)
num41 = bpy.data.objects["BadgeNum"]
nums = {}
for n in (3, 12, 27):
    o = num41.copy()
    o.data = num41.data.copy()
    o.data.materials.clear()
    o.data.materials.append(decal_material(f"BadgeNum{n}", os.path.join(TEX, f"badge_{n}.png"), 2.4))
    sc.collection.objects.link(o)
    o.parent = bd
    nums[n] = o
nums[41] = num41
count_t = [(2.2, 3), (2.8, 12), (3.4, 27), (4.0, 41)]
for i, (t, n) in enumerate(count_t):
    t1 = count_t[i + 1][0] if i + 1 < len(count_t) else 99
    for o in [nums[n]]:
        for tt, v in ((0, True), (t, False), (t1, True)):
            o.hide_render = v
            o.keyframe_insert("hide_render", frame=max(1, F(tt)))
kf(bd, "scale", [(0, (0, 0, 0)), (2.1, (0, 0, 0)), (2.35, (1.15, 1.15, 1.15)), (2.5, (1, 1, 1))], easing="EASE_OUT")
for t, n in count_t[1:]:
    kf(bd, "scale", [(t - 0.01, (1, 1, 1)), (t + 0.08, (1.18, 1.18, 1.18)), (t + 0.25, (1, 1, 1))], easing="EASE_OUT")

# ---- everything gets pulled into the screen (4.7 – 5.9 s)
sink = (0.0, -0.05, -0.02)
for i, ic in enumerate(icons + [bd]):
    t0 = 4.75 + i * 0.05
    cur_loc = tuple(ic.location)
    kf(ic, "location", [(t0, cur_loc), (t0 + 0.55, sink)], interp="EXPO", easing="EASE_IN")
    kf(ic, "scale", [(t0, tuple(ic.scale)), (t0 + 0.55, (0.02, 0.02, 0.02))], interp="EXPO", easing="EASE_IN")
    show_between(ic, 0, t0 + 0.56)

# ---- the request lifts out of the screen as a smoked-glass card (8.9 s), leaves at 10.9 s
bub = glass_card("Bubble", 0.70, 0.29, (-0.14, -0.72, -0.40), (4, 0, 10), os.path.join(TEX, "card_bubble.png"))
kf(bub, "location", [(0, (-0.05, -0.08, -0.45)), (8.9, (-0.05, -0.08, -0.45)), (9.45, (-0.14, -0.72, -0.40)),
                     (10.75, (-0.14, -0.72, -0.40)), (11.15, (-1.6, -0.9, -0.2))], easing="EASE_OUT")
kf(bub, "scale", [(0, (0.3, 0.3, 0.3)), (8.9, (0.3, 0.3, 0.3)), (9.45, (1, 1, 1))], easing="EASE_OUT")
kf(bub, "rotation_euler", [(8.9, (0, 0, 18)), (9.45, (4, 0, 10)), (10.75, (4, 0, 10)), (11.15, (10, 0, -25))], easing="EASE_OUT", deg=True)
noise(bub, "location", 0.012, 40, 9.5, 10.7, index=2)
show_between(bub, 8.9, 11.2)

# ---- voice wave behind the phone (11.3 – 15.1 s)
wave_mat = mat_principled("Wave", "#E8621F", rough=0.25, coat=0.6, emit="#F06A25", emit_strength=1.4)
n = 44
for i in range(n):
    x = -1.05 + i * (2.1 / (n - 1))
    env = math.exp(-(x / 0.8) ** 2)
    h = 0.06 + 0.9 * env * (0.35 + 0.65 * abs(math.sin(i * 0.9) * math.sin(i * 0.37 + 1.0)))
    bar = capsule_bar(f"Bar{i}", x, h, 0.42, -0.08, wave_mat, r=0.017)
    t0 = 11.3 + abs(x) * 0.25
    kf(bar, "scale", [(0, (1, 1, 0.12)), (t0, (1, 1, 0.12)), (t0 + 0.35, (1, 1, 1)), (14.8, (1, 1, 1)), (15.08, (1, 1, 0.12))], easing="EASE_OUT")
    noise(bar, "scale", 0.55, 4.0, t0 + 0.35, 14.8, index=2, blend=0.2)
    show_between(bar, t0, 15.08)

# ---- call log card slides in from the right (13.6 s)
cl = glass_card("CallLog", 0.72, 0.22, (0.14, -0.8, -0.62), (4, 0, -8), os.path.join(TEX, "card_calllog.png"))
kf(cl, "location", [(0, (1.9, -0.8, -0.62)), (13.6, (1.9, -0.8, -0.62)), (14.1, (0.14, -0.8, -0.62)), (14.85, (0.14, -0.8, -0.62)), (15.2, (1.9, -0.8, -0.5))], easing="EASE_OUT")
show_between(cl, 13.6, 15.25)

# ---- booking confirmation flies into Saturday, check pops, confetti (15.7 – 18.3 s)
cf = glass_card("Confirm", 0.74, 0.276, (0.0, -0.95, 0.30), (4, 0, -4), os.path.join(TEX, "card_confirm.png"))
kf(cf, "location", [(0, (1.8, -0.95, 0.9)), (15.75, (1.8, -0.95, 0.9)), (16.25, (0.0, -0.95, 0.30)),
                    (16.75, (0.0, -0.95, 0.30)), (17.1, (0.17, -0.06, 0.46))], easing="EASE_IN_OUT")
kf(cf, "scale", [(16.75, (1, 1, 1)), (17.1, (0.12, 0.12, 0.12))], easing="EASE_IN")
kf(cf, "rotation_euler", [(15.75, (10, 0, -20)), (16.25, (4, 0, -4)), (16.75, (4, 0, -4)), (17.1, (0, 0, -4))], easing="EASE_OUT", deg=True)
show_between(cf, 15.75, 17.12)

ck_mat = candy(solid_gradient_material("CheckGreen", "#2FCB7A"))
ckr = bpy.data.objects.new("Check", None)
sc.collection.objects.link(ckr)
bpy.ops.mesh.primitive_cylinder_add(radius=0.12, depth=0.06, vertices=96, rotation=(D2R(90), 0, 0))
disc = bpy.context.active_object
disc.name = "CheckDisc"
b = disc.modifiers.new("Bevel", "BEVEL"); b.width, b.segments = 0.025, 10
disc.data.materials.append(ck_mat)
bpy.ops.object.shade_smooth()
disc.parent = ckr
g = glyph3d.build_glyph("CheckGlyph", "check", 0.17, -0.031, reel1_lib._mats.get("GlyphWhite") or candy(mat_principled("GlyphWhite", "#FFFFFF", emit="#FFFFFF", emit_strength=0.65), sss=0.04), stroke=1.6)
g.parent = ckr
ckr.location = (0.33, -0.12, 0.62)
kf(ckr, "scale", [(0, (0, 0, 0)), (17.05, (0, 0, 0)), (17.35, (1.2, 1.2, 1.2)), (17.55, (1, 1, 1)), (18.15, (1, 1, 1)), (18.4, (0, 0, 0))], easing="EASE_OUT")
kf(ckr, "rotation_euler", [(17.05, (0, 0, -40)), (17.55, (0, 0, 0))], easing="EASE_OUT", deg=True)

conf_cols = ["#F07A3F", "#3DD68C", "#F5C451", "#8B6CFF", "#FFFFFF", "#4F8BFF"]
conf_mats = [candy(mat_principled(f"Conf{i}", c)) for i, c in enumerate(conf_cols)]
origin = (0.25, -0.25, 0.5)
for i in range(34):
    piece = rounded_box(f"Conf{i}", 0.05, 0.012, 0.028, 0.006, conf_mats[i % len(conf_mats)], 3)
    a = rng.uniform(0, 2 * math.pi)
    sp = rng.uniform(0.6, 1.4)
    dx, dz = math.cos(a) * sp, abs(math.sin(a)) * sp + 0.3
    dy = rng.uniform(-0.9, -0.1)
    p0 = origin
    p1 = (origin[0] + dx * 0.55, origin[1] + dy * 0.5, origin[2] + dz * 0.55)
    p2 = (origin[0] + dx * 0.95, origin[1] + dy, origin[2] + dz * 0.3 - 1.0)
    kf(piece, "location", [(0, p0), (17.05, p0), (17.4, p1), (18.3, p2)], easing="EASE_OUT")
    r0 = (rng.uniform(0, 360), rng.uniform(0, 360), rng.uniform(0, 360))
    kf(piece, "rotation_euler", [(17.05, r0), (18.3, tuple(v + rng.uniform(300, 700) for v in r0))], interp="LINEAR", deg=True)
    kf(piece, "scale", [(17.05, (1, 1, 1)), (17.9, (1, 1, 1)), (18.3, (0, 0, 0))])
    show_between(piece, 17.05, 18.32)

# ---- end card: the 3D logo tile rises (18.8 s)
lm = mat_principled("LogoTile", "#121215", rough=0.28, coat=0.9, coat_rough=0.06, metallic=0.1)
logo = bpy.data.objects.new("Logo", None)
sc.collection.objects.link(logo)
lb = rounded_box("LogoBody", 0.9, 0.22, 0.9, 0.24, lm, 14)
lb.parent = logo
decal("LogoGlyph", os.path.join(TEX, "glyph_logo.png"), 0.74, 0.74, (0, -0.111, 0), logo, strength=2.4)
kf(logo, "location", [(0, (0, 0.4, -3.2)), (18.7, (0, 0.4, -3.2)), (19.5, (0, 0, 0.42))], interp="BACK", easing="EASE_OUT")
kf(logo, "rotation_euler", [(18.7, (40, 0, -30)), (19.5, (4, 0, -8)), (22, (2, 0, 4))], easing="EASE_OUT", deg=True)
show_between(logo, 18.6, 30)

# ---- camera: push in, fly into the screen, pull back to 3/4, swing to the other side, front, end card
cam = camera((0, -7.4, 0.23), (0, 0, 0.23), focal=85, fstop=2.0, focus=ph)
tgt = bpy.data.objects["CamTarget"]
kf(cam, "location", [(0, (0, -7.4, 0.23)), (4.5, (0, -6.5, 0.23)), (6.2, (0, -5.6, 0.12)), (7.0, (0, -1.55, -0.02)),
                     (7.35, (0, -1.55, -0.02)), (8.4, (-0.40, -5.5, 0.17)), (11.0, (-0.36, -5.35, 0.17)),
                     (11.7, (0.38, -5.5, 0.19)), (15.0, (0.34, -5.35, 0.19)), (15.7, (0, -5.9, 0.20)),
                     (18.45, (0, -5.7, 0.20)), (19.5, (0, -6.0, 0.25)), (22, (0, -5.7, 0.25))], easing="EASE_IN_OUT")
kf(tgt, "location", [(0, (0, 0, 0.23)), (4.5, (0, 0, 0.23)), (6.2, (0, 0, 0.12)), (7.0, (0, 0, -0.02)),
                     (7.35, (0, 0, -0.02)), (8.4, (0, 0, 0.17)), (11.0, (0, 0, 0.17)), (11.7, (0, 0, 0.19)),
                     (15.7, (0, 0, 0.20)), (18.45, (0, 0, 0.20)), (19.5, (0, 0, 0.10)), (22, (0, 0, 0.10))], easing="EASE_IN_OUT")
# hand-held feel during the flood + gentle breathing throughout
noise(cam, "location", 0.02, 3.0, 2.0, 4.6, index=0)
noise(cam, "location", 0.015, 3.4, 2.0, 4.6, index=2)
cam.data.dof.focus_object = None
for t, v in [(0, 7.4), (4.5, 6.5), (6.2, 5.6), (7.0, 1.55), (7.35, 1.55), (8.4, 5.5), (15.7, 5.9), (18.45, 5.7), (19.5, 5.9), (22, 5.6)]:
    cam.data.dof.focus_distance = v
    cam.data.keyframe_insert("dof.focus_distance", frame=F(t))

# keep floating props out of the display's reflections
for ob in bpy.data.objects:
    if any(ob.name.startswith(k) for k in ("Tile", "Badge", "Bar", "Bubble", "CallLog", "Confirm", "Conf", "Check")):
        ob.visible_glossy = False

# ------------------------------------------------------------------ render
os.makedirs(os.path.dirname(OUT), exist_ok=True)
if STILL is not None:
    sc.frame_set(F(float(STILL)))
    sc.render.filepath = OUT
    bpy.ops.render.render(write_still=True)
else:
    sc.frame_start, sc.frame_end = F0, F1
    sc.render.filepath = OUT.replace("####.png", "").replace("####", "")
    bpy.ops.render.render(animation=True)
print("DONE", OUT)
