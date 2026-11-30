"""Shared animation helpers for the Resev.it Blender reels (2-5 import this; reel 1 has its own copy).

Usage in a reel script:
    from anim_lib import *
    setup(duration=20.0)
    ... build + animate ...
    render()
"""
import os, sys, math, random
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from reel1_lib import *  # noqa: F401,F403
import reel1_lib

FPS = 30
DUR = 22.0
def F(t):
    return int(round(t * FPS)) + 1

FRAMES = arg("--frames", None)
STILL = arg("--still", None)
rng = random.Random(7)
D2R = math.radians


def setup(duration):
    global DUR
    DUR = duration
    sc.frame_start, sc.frame_end = 1, F(DUR) - 1
    sc.render.use_persistent_data = True
    sc.render.use_motion_blur = True
    sc.render.motion_blur_shutter = 0.45
    environment()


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



# ------------------------------------------------------------------ reusable props
def white_glyph_mat():
    m = reel1_lib._mats.get("GlyphWhite")
    if not m:
        m = candy(mat_principled("GlyphWhite", "#FFFFFF", emit="#FFFFFF", emit_strength=0.65), sss=0.04)
        p = m.node_tree.nodes["Principled BSDF"]
        p.inputs["Roughness"].default_value = 0.12
        p.inputs["Coat Roughness"].default_value = 0.02
        reel1_lib._mats["GlyphWhite"] = m
    return m


def chunky_icon(name, hexc, glyph, loc, rot=(0, 0, 0), size=0.32, grad=None):
    """Chunky candy app-icon (same style as reel 1) with a raised white 3D glyph from glyph3d.GLYPHS."""
    mat = candy(gradient_material(name + "Mat", grad) if grad else solid_gradient_material(name + "Mat", hexc))
    root = bpy.data.objects.new(name, None)
    sc.collection.objects.link(root)
    depth = size * 0.30
    body = app_icon_body(name + "Body", size, depth, mat)
    body.parent = root
    if glyph:
        g = glyph3d.build_glyph(name + "Glyph", glyph, size * 0.64, -depth / 2 + size * 0.004, white_glyph_mat(), stroke=1.3)
        g.parent = root
    root.location = loc
    root.rotation_euler = tuple(D2R(a) for a in rot)
    return root


def disc_badge(name, hexc, glyph, loc, r=0.12):
    """Round candy badge (check, clock ...) with a raised white glyph."""
    root = bpy.data.objects.new(name, None)
    sc.collection.objects.link(root)
    bpy.ops.mesh.primitive_cylinder_add(radius=r, depth=r * 0.5, vertices=96, rotation=(D2R(90), 0, 0))
    d = bpy.context.active_object
    d.name = name + "Disc"
    b = d.modifiers.new("Bevel", "BEVEL"); b.width, b.segments = r * 0.2, 10
    d.data.materials.append(candy(solid_gradient_material(name + "Mat", hexc)))
    bpy.ops.object.shade_smooth()
    d.parent = root
    if glyph:
        g = glyph3d.build_glyph(name + "Glyph", glyph, r * 1.45, -r * 0.25 - 0.001, white_glyph_mat(), stroke=1.6)
        g.parent = root
    root.location = loc
    return root


def number_decals(parent, prefix, keys, w, h, loc, strength=2.2):
    """Swap between pre-rendered number/label PNGs (tex/<prefix><value>.png) at given times: keys=[(t, value)]."""
    objs = []
    for i, (t, v) in enumerate(keys):
        o = decal(f"{prefix}{v}", os.path.join(TEX, f"{prefix}{v}.png"), w, h, loc, parent, strength=strength)
        t1 = keys[i + 1][0] if i + 1 < len(keys) else 999
        for tt, vis in ((0, True), (t, False), (t1, True)):
            o.hide_render = vis
            o.keyframe_insert("hide_render", frame=max(1, F(tt)))
        objs.append(o)
    return objs


def confetti(t0, origin, n=34, spread=1.0, seed=3):
    r = random.Random(seed)
    cols = ["#F07A3F", "#3DD68C", "#F5C451", "#8B6CFF", "#FFFFFF", "#4F8BFF"]
    mats = [candy(mat_principled(f"Conf{seed}_{i}", c)) for i, c in enumerate(cols)]
    for i in range(n):
        piece = rounded_box(f"Conf{seed}_{i}", 0.05, 0.012, 0.028, 0.006, mats[i % len(mats)], 3)
        a = r.uniform(0, 2 * math.pi)
        sp = r.uniform(0.6, 1.4) * spread
        dx, dz = math.cos(a) * sp * 1.15, abs(math.sin(a)) * sp * 0.4 + 0.08   # sideways + down: stays out of the caption zone
        dy = r.uniform(-0.9, -0.1)
        p1 = (origin[0] + dx * 0.55, origin[1] + dy * 0.5, origin[2] + dz * 0.55)
        p2 = (origin[0] + dx * 0.95, origin[1] + dy, origin[2] + dz * 0.3 - 1.0)
        kf(piece, "location", [(0, origin), (t0, origin), (t0 + 0.35, p1), (t0 + 1.25, p2)], easing="EASE_OUT")
        r0 = (r.uniform(0, 360), r.uniform(0, 360), r.uniform(0, 360))
        kf(piece, "rotation_euler", [(t0, r0), (t0 + 1.25, tuple(v + r.uniform(300, 700) for v in r0))], interp="LINEAR", deg=True)
        kf(piece, "scale", [(t0, (1, 1, 1)), (t0 + 0.85, (1, 1, 1)), (t0 + 1.25, (0, 0, 0))])
        show_between(piece, t0, t0 + 1.27)


def logo_endcard(t_in):
    """The Resev.it 3D logo tile rises into the end card at t_in (text comes from the overlay)."""
    lm = mat_principled("LogoTile", "#121215", rough=0.28, coat=0.9, coat_rough=0.06, metallic=0.1)
    logo = bpy.data.objects.new("Logo", None)
    sc.collection.objects.link(logo)
    lb = rounded_box("LogoBody", 0.9, 0.22, 0.9, 0.24, lm, 14)
    lb.parent = logo
    decal("LogoGlyph", os.path.join(TEX, "glyph_logo.png"), 0.74, 0.74, (0, -0.111, 0), logo, strength=2.4)
    kf(logo, "location", [(0, (0, 0.4, -3.2)), (t_in, (0, 0.4, -3.2)), (t_in + 0.8, (0, 0, 0.42))], interp="BACK", easing="EASE_OUT")
    kf(logo, "rotation_euler", [(t_in, (40, 0, -30)), (t_in + 0.8, (4, 0, -8)), (DUR, (2, 0, 4))], easing="EASE_OUT", deg=True)
    show_between(logo, t_in - 0.1, 99)
    return logo


def cam_rig(keys_loc, keys_tgt, keys_focus, start_loc, start_tgt):
    cam = camera(start_loc, start_tgt, focal=85, fstop=2.0)
    tgt = bpy.data.objects["CamTarget"]
    kf(cam, "location", keys_loc, easing="EASE_IN_OUT")
    kf(tgt, "location", keys_tgt, easing="EASE_IN_OUT")
    cam.data.dof.focus_object = None
    for t, v in keys_focus:
        cam.data.dof.focus_distance = v
        cam.data.keyframe_insert("dof.focus_distance", frame=F(t))
    return cam


def render(no_reflect=("Tile", "Badge", "Bar", "Card", "Conf", "Check", "Icon", "Prop", "Paper", "Key")):
    for ob in bpy.data.objects:
        if any(ob.name.startswith(k) for k in no_reflect):
            ob.visible_glossy = False
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    if STILL is not None:
        sc.frame_set(F(float(STILL)))
        sc.render.filepath = OUT
        bpy.ops.render.render(write_still=True)
    else:
        f0, f1 = [int(v) for v in (FRAMES or f"1-{F(DUR) - 1}").split("-")]
        sc.frame_start, sc.frame_end = f0, f1
        sc.render.filepath = OUT.replace("####.png", "").replace("####", "")
        bpy.ops.render.render(animation=True)
    print("DONE", OUT)
