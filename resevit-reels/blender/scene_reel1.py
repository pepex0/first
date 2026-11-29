"""Resev.it Reel 1 – Blender style frames (and later the full take).

Run (Windows, from the repo's resevit-reels/blender folder):
  "C:\\Program Files\\Blender Foundation\\Blender 5.2\\blender.exe" -b -P scene_reel1.py -- --shot 1 --res 2160x3840 --samples 160 --out renders/sf1.png

Units: 1 BU = 100 mm (see iphone.py). Display faces -Y, camera looks along +Y.
Captions/brand text are composited later as 2D overlays, so nothing here renders text except UI textures.
"""
import bpy, bmesh, sys, os, math
from mathutils import Vector

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import importlib, iphone as ip, glyph3d
importlib.reload(ip); importlib.reload(glyph3d)

argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
def arg(k, d=None):
    return argv[argv.index(k) + 1] if k in argv else d
SHOT = int(arg("--shot", "1"))
RES = [int(v) for v in arg("--res", "2160x3840").split("x")]
SAMPLES = int(arg("--samples", "160"))
OUT = os.path.join(HERE, arg("--out", f"renders/sf{SHOT}.png"))
TEX = os.path.join(HERE, "tex")
lin = ip.lin

# ------------------------------------------------------------------ scene + render setup
bpy.ops.wm.read_factory_settings(use_empty=True)
sc = bpy.context.scene
sc.render.engine = "CYCLES"
try:
    prefs = bpy.context.preferences.addons["cycles"].preferences
    for dev in ("OPTIX", "CUDA"):
        try:
            prefs.compute_device_type = dev
            prefs.get_devices()
            if any(d.type == dev for d in prefs.devices):
                for d in prefs.devices:
                    d.use = d.type == dev
                break
        except Exception:
            pass
    sc.cycles.device = "GPU"
except Exception as e:
    print("GPU setup failed, CPU fallback:", e)
sc.cycles.samples = SAMPLES
sc.cycles.use_denoising = True
try:
    sc.cycles.denoiser = "OPTIX"
except Exception:
    pass
sc.cycles.max_bounces = 10
sc.cycles.transmission_bounces = 10
sc.cycles.glossy_bounces = 6
sc.render.resolution_x, sc.render.resolution_y = RES
sc.render.resolution_percentage = 100
sc.render.film_transparent = False
sc.render.image_settings.file_format = "PNG"
sc.render.image_settings.color_depth = "16"
sc.view_settings.view_transform = "AgX"
for look in ("AgX - Punchy", "Punchy", "AgX - Medium High Contrast", "Medium High Contrast"):
    try:
        sc.view_settings.look = look
        break
    except Exception:
        pass
sc.render.fps = 30

# ------------------------------------------------------------------ helpers
def mat_principled(name, hexc, rough=0.3, coat=1.0, coat_rough=0.04, metallic=0.0, emit=None, emit_strength=0.0, trans=0.0, ior=1.45):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    p = m.node_tree.nodes["Principled BSDF"]
    p.inputs["Base Color"].default_value = lin(hexc)
    p.inputs["Roughness"].default_value = rough
    p.inputs["Metallic"].default_value = metallic
    p.inputs["Coat Weight"].default_value = coat
    p.inputs["Coat Roughness"].default_value = coat_rough
    p.inputs["IOR"].default_value = ior
    p.inputs["Transmission Weight"].default_value = trans
    if emit:
        p.inputs["Emission Color"].default_value = lin(emit)
        p.inputs["Emission Strength"].default_value = emit_strength
    return m


def gradient_material(name, stops, rough=0.3):
    """Diagonal colour gradient in object space (for Instagram / Messenger style tiles)."""
    m = mat_principled(name, stops[0][1], rough=rough)
    nt = m.node_tree
    p = nt.nodes["Principled BSDF"]
    tc = nt.nodes.new("ShaderNodeTexCoord")
    sep = nt.nodes.new("ShaderNodeSeparateXYZ")
    add = nt.nodes.new("ShaderNodeMath"); add.operation = "ADD"
    mul = nt.nodes.new("ShaderNodeMath"); mul.operation = "MULTIPLY_ADD"
    mul.inputs[1].default_value = 1.4; mul.inputs[2].default_value = 0.5
    ramp = nt.nodes.new("ShaderNodeValToRGB")
    els = ramp.color_ramp.elements
    els[0].position, els[0].color = stops[0][0], lin(stops[0][1])
    els[1].position, els[1].color = stops[-1][0], lin(stops[-1][1])
    for pos, hexc in stops[1:-1]:
        e = els.new(pos); e.color = lin(hexc)
    nt.links.new(tc.outputs["Object"], sep.inputs[0])
    nt.links.new(sep.outputs["X"], add.inputs[0])
    nt.links.new(sep.outputs["Z"], add.inputs[1])
    nt.links.new(add.outputs[0], mul.inputs[0])
    nt.links.new(mul.outputs[0], ramp.inputs["Fac"])
    nt.links.new(ramp.outputs["Color"], p.inputs["Base Color"])
    return m


def decal_material(name, png, strength=1.6, hexc="#ffffff"):
    """Emissive image decal with alpha (glyphs, numbers, labels)."""
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    tex = nt.nodes.new("ShaderNodeTexImage")
    tex.image = bpy.data.images.load(png)
    tex.interpolation = "Cubic"
    em = nt.nodes.new("ShaderNodeEmission")
    em.inputs["Strength"].default_value = strength
    em.inputs["Color"].default_value = lin(hexc)
    tr = nt.nodes.new("ShaderNodeBsdfTransparent")
    mix = nt.nodes.new("ShaderNodeMixShader")
    nt.links.new(tex.outputs["Color"], em.inputs["Color"])
    nt.links.new(tex.outputs["Alpha"], mix.inputs["Fac"])
    nt.links.new(tr.outputs[0], mix.inputs[1])
    nt.links.new(em.outputs[0], mix.inputs[2])
    nt.links.new(mix.outputs[0], out.inputs["Surface"])
    return m


def rounded_box(name, sx, sy, sz, bevel, mat, segs=10):
    bpy.ops.mesh.primitive_cube_add(size=1)
    ob = bpy.context.active_object
    ob.name = name
    ob.scale = (sx, sy, sz)
    bpy.ops.object.transform_apply(scale=True)
    b = ob.modifiers.new("Bevel", "BEVEL")
    b.width, b.segments, b.limit_method = bevel, segs, "NONE"
    b.harden_normals = False
    ob.data.materials.append(mat)
    bpy.ops.object.shade_smooth()
    return ob


def decal(name, png, w, h, loc, parent, mat=None, strength=1.6):
    bpy.ops.mesh.primitive_plane_add(size=1, location=loc, rotation=(math.radians(90), 0, 0))
    ob = bpy.context.active_object
    ob.name = name
    ob.scale = (w, h, 1)
    ob.data.materials.append(mat or decal_material(name + "Mat", png, strength))
    ob.parent = parent
    return ob


def superellipse(half, n=5.0, count=192):
    """iOS app-icon outline: superellipse |x|^n + |z|^n = 1 (continuous-curvature corners)."""
    pts = []
    for i in range(count):
        t = 2 * math.pi * i / count
        c, sn = math.cos(t), math.sin(t)
        pts.append((half * math.copysign(abs(c) ** (2 / n), c), half * math.copysign(abs(sn) ** (2 / n), sn)))
    return pts


def app_icon_body(name, size, depth, mat):
    """Thin app-icon slab in the squircle shape, with a soft rounded rim."""
    ob = ip.prism(name, superellipse(size / 2), -depth / 2, depth / 2, (mat, mat, mat), rim_bevel=depth * 0.47)
    bv = ob.modifiers.get("Rim")
    if bv:
        bv.segments = 12
    for poly in ob.data.polygons:
        poly.use_smooth = True
    return ob


def candy(m, sss=0.18):
    """Premium finish: clear-coat over a satin base with a touch of subsurface glow."""
    p = m.node_tree.nodes["Principled BSDF"]
    p.inputs["Roughness"].default_value = 0.3
    p.inputs["Coat Weight"].default_value = 1.0
    p.inputs["Coat Roughness"].default_value = 0.045
    p.inputs["Coat IOR"].default_value = 1.5
    p.inputs["Subsurface Weight"].default_value = sss
    p.inputs["Subsurface Scale"].default_value = 0.015
    p.inputs["Specular IOR Level"].default_value = 0.55
    return m


def _shade(hexc, f):
    h = hexc.lstrip("#")
    c = [int(h[i:i + 2], 16) for i in (0, 2, 4)]
    c = [min(255, int(v + (255 - v) * f)) if f > 0 else int(v * (1 + f)) for v in c]
    return "#%02x%02x%02x" % tuple(c)


def solid_gradient_material(name, hexc):
    """One colour, lit from within: lighter at the top, deeper at the bottom (object-space Z)."""
    m = mat_principled(name, hexc)
    nt = m.node_tree
    p = nt.nodes["Principled BSDF"]
    tc = nt.nodes.new("ShaderNodeTexCoord")
    sep = nt.nodes.new("ShaderNodeSeparateXYZ")
    mad = nt.nodes.new("ShaderNodeMath"); mad.operation = "MULTIPLY_ADD"
    mad.inputs[1].default_value = 2.6; mad.inputs[2].default_value = 0.5
    ramp = nt.nodes.new("ShaderNodeValToRGB")
    e = ramp.color_ramp.elements
    e[0].position, e[0].color = 0.0, lin(_shade(hexc, -0.28))
    e[1].position, e[1].color = 1.0, lin(_shade(hexc, 0.22))
    mid = e.new(0.55); mid.color = lin(hexc)
    nt.links.new(tc.outputs["Object"], sep.inputs[0])
    nt.links.new(sep.outputs["Z"], mad.inputs[0])
    nt.links.new(mad.outputs[0], ramp.inputs["Fac"])
    nt.links.new(ramp.outputs["Color"], p.inputs["Base Color"])
    p.inputs["Subsurface Radius"].default_value = (0.9, 0.9, 0.9)
    return m


CHAN = {
    "phone": ("#22C55E", None),
    "wa": ("#25D366", None),
    "ig": (None, [(0.0, "#F58529"), (0.4, "#DD2A7B"), (0.72, "#8134AF"), (1.0, "#515BD4")]),
    "ms": (None, [(0.0, "#00B2FF"), (1.0, "#A033FF")]),
    "mail": ("#4F8BFF", None),
}
_mats = {}
def channel_tile(kind, loc, rot, size=0.36):
    """Soft, glossy app-style tile with an emissive glyph."""
    col, grad = CHAN[kind]
    if kind not in _mats:
        _mats[kind] = candy(gradient_material(f"Tile_{kind}", grad) if grad else solid_gradient_material(f"Tile_{kind}", col))
    root = bpy.data.objects.new(f"Tile_{kind}", None)
    sc.collection.objects.link(root)
    # chunky "3D app icon" look: thick pillow slab + raised white glyph
    depth = size * 0.30
    body = app_icon_body(f"TileBody_{kind}", size, depth, _mats[kind])
    body.parent = root
    if "GlyphWhite" not in _mats:
        # glossy porcelain: AgX compresses diffuse white to grey, so lift it with a soft self-glow
        gm = candy(mat_principled("GlyphWhite", "#FFFFFF", emit="#FFFFFF", emit_strength=0.65), sss=0.04)
        gp = gm.node_tree.nodes["Principled BSDF"]
        gp.inputs["Roughness"].default_value = 0.12
        gp.inputs["Coat Roughness"].default_value = 0.02
        _mats["GlyphWhite"] = gm
    g = glyph3d.build_glyph(f"TileGlyph_{kind}", kind, size * 0.64, -depth / 2 + size * 0.004, _mats["GlyphWhite"], stroke=1.3)
    g.parent = root
    root.location = loc
    root.rotation_euler = tuple(math.radians(a) for a in rot)
    return root


def badge(loc, number, r=0.13):
    root = bpy.data.objects.new("Badge", None)
    sc.collection.objects.link(root)
    m = mat_principled("BadgeRed", "#E3241B", rough=0.3, coat=0.5, coat_rough=0.08)
    bpy.ops.mesh.primitive_cylinder_add(radius=r, depth=r * 0.42, vertices=96, rotation=(math.radians(90), 0, 0))
    disc = bpy.context.active_object
    disc.name = "BadgeDisc"
    b = disc.modifiers.new("Bevel", "BEVEL"); b.width, b.segments = r * 0.18, 10
    disc.data.materials.append(m)
    bpy.ops.object.shade_smooth()
    disc.parent = root
    decal("BadgeNum", os.path.join(TEX, f"badge_{number}.png"), r * 1.6, r * 1.6, (0, -r * 0.21 - 0.002, 0), root, strength=2.4)
    root.location = loc
    return root


def camera(loc, target, focal=85, fstop=2.2, focus=None):
    cam_data = bpy.data.cameras.new("Cam")
    cam_data.lens = focal
    cam_data.sensor_fit = "VERTICAL"
    cam_data.sensor_height = 36
    cam_data.dof.use_dof = True
    cam_data.dof.aperture_fstop = fstop
    cam = bpy.data.objects.new("Cam", cam_data)
    sc.collection.objects.link(cam)
    cam.location = loc
    tgt = bpy.data.objects.new("CamTarget", None)
    sc.collection.objects.link(tgt)
    tgt.location = target
    c = cam.constraints.new("TRACK_TO")
    c.target, c.track_axis, c.up_axis = tgt, "TRACK_NEGATIVE_Z", "UP_Y"
    cam_data.dof.focus_object = focus or tgt
    sc.camera = cam
    return cam


def environment(glow_hex="#F07A3F", glow=1.0):
    ip.studio(dark="#050506", key=0.75)
    for ob in bpy.data.objects:
        if ob.type == "LIGHT":
            ob.visible_camera = False
            if ob.name == "Top":
                ob.data.energy *= 0.35      # avoids a hot streak across the display
    # backdrop: emissive radial gradient = soft warm halo behind the subject, charcoal edges
    m = bpy.data.materials.new("Backdrop")
    m.use_nodes = True
    nt = m.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    em = nt.nodes.new("ShaderNodeEmission")
    tc = nt.nodes.new("ShaderNodeTexCoord")
    mp = nt.nodes.new("ShaderNodeMapping")
    mp.inputs["Scale"].default_value = (0.11, 0.085, 1.0)
    gr = nt.nodes.new("ShaderNodeTexGradient"); gr.gradient_type = "SPHERICAL"
    ramp = nt.nodes.new("ShaderNodeValToRGB")
    e = ramp.color_ramp.elements
    e[0].position, e[0].color = 0.0, lin("#060607")
    e[1].position, e[1].color = 0.62, lin("#1f1209")
    mid = e.new(0.88); mid.color = lin("#4f2a16")
    e2 = e.new(1.0); e2.color = lin("#5e3219")
    nt.links.new(tc.outputs["Object"], mp.inputs["Vector"])
    nt.links.new(mp.outputs["Vector"], gr.inputs["Vector"])
    nt.links.new(gr.outputs["Fac"], ramp.inputs["Fac"])
    nt.links.new(ramp.outputs["Color"], em.inputs["Color"])
    em.inputs["Strength"].default_value = 0.55 * glow
    nt.links.new(em.outputs[0], out.inputs["Surface"])
    bpy.ops.mesh.primitive_plane_add(size=40, location=(0, 9, -0.2), rotation=(math.radians(90), 0, 0))
    bpy.context.active_object.data.materials.append(m)
    # warm rim from behind-right for orange edges on glass/titanium
    bpy.ops.object.light_add(type="AREA", location=(2.2, 1.6, 0.8), rotation=(math.radians(-70), 0, math.radians(125)))
    r = bpy.context.active_object
    r.name = "WarmRim"
    r.data.size, r.data.size_y, r.data.energy = 0.6, 3.0, 520 * glow
    r.data.color = lin("#FF9A5C")[:3]
    r.visible_camera = False
    bpy.ops.object.light_add(type="AREA", location=(-2.4, 1.2, -0.6), rotation=(math.radians(-80), 0, math.radians(-120)))
    r2 = bpy.context.active_object
    r2.name = "WarmRimL"
    r2.data.size, r2.data.size_y, r2.data.energy = 0.5, 2.5, 260 * glow
    r2.data.color = lin("#FF8A45")[:3]
    r2.visible_camera = False


def phone(screen, loc=(0, 0, 0), rot=(0, 0, 0), finish="black"):
    root = ip.build_iphone(screen=os.path.join(TEX, f"screen_{screen}.png"), finish=finish)
    root.location = loc
    root.rotation_euler = tuple(math.radians(a) for a in rot)
    d = bpy.data.materials.get("Display")
    if d:   # softer cover-glass reflection so the UI stays readable
        p = d.node_tree.nodes["Principled BSDF"]
        p.inputs["Coat Weight"].default_value = 0.16
        p.inputs["Coat Roughness"].default_value = 0.08
        p.inputs["Roughness"].default_value = 0.18
        p.inputs["Specular IOR Level"].default_value = 0.12
    return root


def capsule_bar(name, x, h, y, z, mat, r=0.035):
    bpy.ops.mesh.primitive_cylinder_add(radius=r, depth=max(0.01, h - 2 * r), vertices=48, location=(x, y, z))
    ob = bpy.context.active_object
    ob.name = name
    b = ob.modifiers.new("Bevel", "BEVEL"); b.width, b.segments, b.limit_method = r * 0.98, 12, "NONE"
    ob.data.materials.append(mat)
    bpy.ops.object.shade_smooth()
    return ob


def glass_card(name, w, h, loc, rot, label_png, tint="#1c1f24"):
    root = bpy.data.objects.new(name, None)
    sc.collection.objects.link(root)
    m = mat_principled(name + "Glass", tint, rough=0.35, coat=0.8, coat_rough=0.05)
    body = rounded_box(name + "Body", w, 0.035, h, min(w, h) * 0.2, m, 12)
    body.parent = root
    decal(name + "Label", label_png, w * 0.94, h * 0.94, (0, -0.019, 0), root, strength=1.4)
    root.location = loc
    root.rotation_euler = tuple(math.radians(a) for a in rot)
    return root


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
