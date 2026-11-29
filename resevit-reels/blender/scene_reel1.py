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
import importlib, iphone as ip
importlib.reload(ip)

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
for look in ("AgX - Medium High Contrast", "Medium High Contrast", "AgX - Base Contrast"):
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
        _mats[kind] = gradient_material(f"Tile_{kind}", grad, rough=0.28) if grad else mat_principled(f"Tile_{kind}", col, rough=0.28, coat=1.0, coat_rough=0.06)
    root = bpy.data.objects.new(f"Tile_{kind}", None)
    sc.collection.objects.link(root)
    body = rounded_box(f"TileBody_{kind}", size, size * 0.26, size, size * 0.24, _mats[kind], 12)
    body.parent = root
    decal(f"TileGlyph_{kind}", os.path.join(TEX, f"glyph_{kind}.png"), size * 0.62, size * 0.62, (0, -size * 0.13 - 0.0015, 0), root, strength=2.2)
    root.location = loc
    root.rotation_euler = tuple(math.radians(a) for a in rot)
    return root


def badge(loc, number, r=0.13):
    root = bpy.data.objects.new("Badge", None)
    sc.collection.objects.link(root)
    m = mat_principled("BadgeRed", "#FF3B30", rough=0.22, coat=1.0, coat_rough=0.03, emit="#FF3B30", emit_strength=0.25)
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
    ip.studio(dark="#060608", key=1.0)
    for ob in bpy.data.objects:
        if ob.type == "LIGHT":
            ob.visible_camera = False
            ob.visible_glossy = True
    # backdrop: large soft wall far behind the phone, warm glow in the middle
    bd = mat_principled("Backdrop", "#0d0d10", rough=0.85, coat=0.0)
    bpy.ops.mesh.primitive_plane_add(size=40, location=(0, 9, 0), rotation=(math.radians(90), 0, 0))
    bpy.context.active_object.data.materials.append(bd)
    bpy.ops.object.light_add(type="AREA", location=(0, 5.5, -0.2), rotation=(math.radians(-90), 0, 0))
    g = bpy.context.active_object
    g.name = "BackGlow"
    g.data.shape, g.data.size, g.data.size_y = "ELLIPSE", 3.2, 4.2
    g.data.energy = 2600 * glow
    g.data.color = lin(glow_hex)[:3]
    g.visible_camera = False
    # orange rim from behind-right for warm edges on glass/titanium
    bpy.ops.object.light_add(type="AREA", location=(2.2, 1.6, 0.8), rotation=(math.radians(-70), 0, math.radians(125)))
    r = bpy.context.active_object
    r.name = "WarmRim"
    r.data.size, r.data.size_y, r.data.energy = 0.6, 3.0, 520 * glow
    r.data.color = lin("#FF9A5C")[:3]
    r.visible_camera = False


def phone(screen, loc=(0, 0, 0), rot=(0, 0, 0), finish="black"):
    root = ip.build_iphone(screen=os.path.join(TEX, f"screen_{screen}.png"), finish=finish)
    root.location = loc
    root.rotation_euler = tuple(math.radians(a) for a in rot)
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
    m = mat_principled(name + "Glass", tint, rough=0.18, coat=1.0, coat_rough=0.02, trans=0.55, ior=1.45)
    body = rounded_box(name + "Body", w, 0.05, h, min(w, h) * 0.18, m, 12)
    body.parent = root
    decal(name + "Label", label_png, w * 0.96, h * 0.96, (0, -0.027, 0), root, strength=1.5)
    root.location = loc
    root.rotation_euler = tuple(math.radians(a) for a in rot)
    return root


# ------------------------------------------------------------------ shots (style frames)
environment()
if SHOT == 1:
    # Hook: lock screen floods with requests from 5 channels; badge shows 41
    ph = phone("lock", (0, 0, -0.05), (4, 0, -9))
    channel_tile("wa", (-0.62, -0.55, 0.62), (8, -14, 18))
    channel_tile("ig", (0.68, -0.75, 0.35), (-6, 12, -16))
    channel_tile("ms", (-0.70, -0.35, -0.42), (12, 20, -10))
    channel_tile("mail", (0.55, -0.95, -0.72), (-10, -18, 12), size=0.34)
    channel_tile("phone", (0.10, -1.25, 1.02), (16, 8, 26), size=0.3)
    channel_tile("wa", (-0.25, -1.6, -1.05), (-20, 30, -24), size=0.28)
    channel_tile("ig", (0.85, 0.6, 0.95), (10, -10, 30), size=0.3)
    badge((0.40, -0.10, 0.80), 41)
    camera((0, -6.3, 0.18), (0, 0, 0.1), focal=85, fstop=2.0, focus=ph)
elif SHOT == 2:
    # One inbox: phone 3/4 close-up, the WhatsApp request floats out of the screen as a glass card
    ph = phone("inbox", (0.08, 0, -0.12), (2, 0, 18))
    glass_card("Bubble", 1.02, 0.42, (-0.32, -0.75, -0.05), (0, 0, 12), os.path.join(TEX, "card_bubble.png"))
    channel_tile("wa", (-0.78, -0.9, 0.42), (6, -12, 14), size=0.26)
    camera((-0.35, -4.6, 0.25), (0.0, 0, 0.05), focal=85, fstop=1.8, focus=ph)
elif SHOT == 3:
    # The AI answers: phone turned the other way, orange voice wave rises beside it
    ph = phone("assistant", (-0.12, 0, -0.1), (2, 0, -20))
    wave = mat_principled("Wave", "#F07A3F", rough=0.15, coat=1.0, emit="#FF7A33", emit_strength=4.0)
    for i in range(26):
        x = -1.15 + i * 0.092
        h = 0.12 + 0.95 * abs(math.sin(i * 0.82) * math.sin(i * 0.31 + 1.0))
        capsule_bar(f"Bar{i}", x, h, 0.55, -0.05, wave)
    glass_card("CallLog", 1.0, 0.3, (0.42, -0.85, -0.62), (0, 0, -10), os.path.join(TEX, "card_calllog.png"))
    camera((0.35, -5.2, 0.2), (0, 0, 0.0), focal=85, fstop=2.0, focus=ph)
elif SHOT == 4:
    # End card: the Resev.it mark as a glossy 3D tile in warm light
    m = mat_principled("LogoTile", "#141417", rough=0.22, coat=1.0, coat_rough=0.02, metallic=0.2)
    root = bpy.data.objects.new("Logo", None)
    sc.collection.objects.link(root)
    body = rounded_box("LogoBody", 1.0, 0.24, 1.0, 0.26, m, 14)
    body.parent = root
    decal("LogoGlyph", os.path.join(TEX, "glyph_logo.png"), 0.82, 0.82, (0, -0.121, 0), root, strength=2.6)
    root.location = (0, 0, 0.35)
    root.rotation_euler = (math.radians(6), 0, math.radians(-14))
    camera((0, -6.0, 0.35), (0, 0, 0.1), focal=85, fstop=2.4, focus=root)

os.makedirs(os.path.dirname(OUT), exist_ok=True)
sc.render.filepath = OUT
bpy.ops.render.render(write_still=True)
print("WROTE", OUT)
