"""iPhone (16-Pro-Proportionen) 1:1 als Blender-Modell, rein prozedural.

Einheiten: 1 Blender-Einheit = 100 mm. Das Handy steht aufrecht:
X = Breite, Z = Höhe, Y = Tiefe. Das Display zeigt nach -Y, die Rückseite nach +Y.
Kein Apple-Logo (Marke).

build_iphone(screen=...) gibt das Root-Empty zurück. Alle Teile hängen daran.
screen: Pfad zu einem Bild ODER zum ersten Bild einer Sequenz (dann sequence_frames angeben).
"""
import bpy, bmesh, math, os
from mathutils import Vector, Matrix

MM = 0.01
W, H, D = 71.5 * MM, 149.6 * MM, 8.25 * MM
CORNER = 12.0 * MM          # Eckradius des Gehäuses
BEZEL = 1.55 * MM           # schwarzer Rand ums Display
SQUIRCLE = 4.2              # >2 = weichere "kontinuierliche" Apple-Ecken


def lin(hexstr):
    h = hexstr.lstrip("#")
    c = [int(h[i:i + 2], 16) / 255 for i in (0, 2, 4)]
    return tuple(x / 12.92 if x <= 0.04045 else ((x + 0.055) / 1.055) ** 2.4 for x in c) + (1.0,)


# ---------------------------------------------------------------- Umriss
def outline(w, h, r, n_corner=28, expo=SQUIRCLE):
    """Abgerundetes Rechteck mit Squircle-Ecken, gegen den Uhrzeigersinn, in (x, z)."""
    pts = []
    corners = [(w / 2 - r, h / 2 - r, 0), (-w / 2 + r, h / 2 - r, 90), (-w / 2 + r, -h / 2 + r, 180), (w / 2 - r, -h / 2 + r, 270)]
    for cx, cz, a0 in corners:
        for i in range(n_corner + 1):
            a = math.radians(a0 + 90 * i / n_corner)
            c, s = math.cos(a), math.sin(a)
            x = math.copysign(abs(c) ** (2 / expo), c) * r
            z = math.copysign(abs(s) ** (2 / expo), s) * r
            pts.append((cx + x, cz + z))
    return pts


def prism(name, pts, y0, y1, mats, rim_bevel=0.0):
    """Extrudiert einen 2D-Umriss (x,z) entlang Y. mats = (front, back, side)."""
    me = bpy.data.meshes.new(name)
    bm = bmesh.new()
    f_verts = [bm.verts.new((x, y0, z)) for x, z in pts]
    b_verts = [bm.verts.new((x, y1, z)) for x, z in pts]
    front = bm.faces.new(list(reversed(f_verts)))
    back = bm.faces.new(b_verts)
    front.material_index, back.material_index = 0, 1
    n = len(pts)
    for i in range(n):
        j = (i + 1) % n
        f = bm.faces.new((f_verts[i], f_verts[j], b_verts[j], b_verts[i]))
        f.material_index = 2
        f.smooth = True
    bm.normal_update()
    bm.to_mesh(me)
    bm.free()
    ob = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(ob)
    for m in mats:
        me.materials.append(m)
    if rim_bevel > 0:
        bv = ob.modifiers.new("Rim", "BEVEL")
        bv.width, bv.segments = rim_bevel, 5
        bv.limit_method = "ANGLE"
        bv.angle_limit = math.radians(40)
        bv.harden_normals = True
    return ob


def plane_outline(name, pts, y, mat, uv_bounds=None):
    """Flache Fläche mit Umriss (für Display, Insel). UVs aus den Bounds."""
    me = bpy.data.meshes.new(name)
    bm = bmesh.new()
    vs = [bm.verts.new((x, y, z)) for x, z in pts]
    face = bm.faces.new(list(reversed(vs)))
    uv = bm.loops.layers.uv.new("UVMap")
    xs, zs = [p[0] for p in pts], [p[1] for p in pts]
    x0, x1, z0, z1 = uv_bounds or (min(xs), max(xs), min(zs), max(zs))
    for loop in face.loops:
        co = loop.vert.co
        loop[uv].uv = ((co.x - x0) / (x1 - x0), (co.z - z0) / (z1 - z0))
    bm.to_mesh(me)
    bm.free()
    ob = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(ob)
    me.materials.append(mat)
    return ob


def cyl(name, r, depth, loc, rot, mat, verts=64, bevel=0.0):
    bpy.ops.mesh.primitive_cylinder_add(radius=r, depth=depth, vertices=verts, location=loc, rotation=rot)
    ob = bpy.context.active_object
    ob.name = name
    ob.data.materials.append(mat)
    bpy.ops.object.shade_smooth()
    if bevel:
        b = ob.modifiers.new("B", "BEVEL")
        b.width, b.segments, b.limit_method = bevel, 4, "ANGLE"
        b.harden_normals = True
    return ob


def rbox(name, size, loc, mat, bevel):
    bpy.ops.mesh.primitive_cube_add(size=1, location=loc)
    ob = bpy.context.active_object
    ob.name = name
    ob.scale = size
    bpy.ops.object.transform_apply(scale=True)
    b = ob.modifiers.new("B", "BEVEL")
    b.width, b.segments, b.limit_method = bevel, 6, "NONE"
    ob.data.materials.append(mat)
    bpy.ops.object.shade_smooth()
    return ob


# ---------------------------------------------------------------- Materialien
def principled(name, base, metallic=0.0, rough=0.5, coat=0.0, coat_rough=0.03, aniso=0.0, thin_film=0.0, ior=1.5):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    p = m.node_tree.nodes["Principled BSDF"]
    p.inputs["Base Color"].default_value = lin(base)
    p.inputs["Metallic"].default_value = metallic
    p.inputs["Roughness"].default_value = rough
    p.inputs["Coat Weight"].default_value = coat
    p.inputs["Coat Roughness"].default_value = coat_rough
    p.inputs["IOR"].default_value = ior
    if aniso:
        p.inputs["Anisotropic"].default_value = aniso
    if thin_film and "Thin Film Thickness" in p.inputs:
        p.inputs["Thin Film Thickness"].default_value = thin_film
        p.inputs["Thin Film IOR"].default_value = 1.38
    return m


def add_micro_bump(m, scale=900.0, strength=0.06):
    """Feine Struktur (gebürstetes Titan / mattiertes Glas)."""
    nt = m.node_tree
    p = nt.nodes["Principled BSDF"]
    noise = nt.nodes.new("ShaderNodeTexNoise")
    noise.inputs["Scale"].default_value = scale
    noise.inputs["Detail"].default_value = 6
    bump = nt.nodes.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value = strength
    nt.links.new(noise.outputs["Fac"], bump.inputs["Height"])
    nt.links.new(bump.outputs["Normal"], p.inputs["Normal"])
    return m


def screen_material(path, sequence_frames=0, strength=1.15):
    m = bpy.data.materials.new("Display")
    m.use_nodes = True
    nt = m.node_tree
    p = nt.nodes["Principled BSDF"]
    p.inputs["Base Color"].default_value = (0.0, 0.0, 0.0, 1)
    p.inputs["Roughness"].default_value = 0.04
    p.inputs["Coat Weight"].default_value = 1.0          # Deckglas spiegelt
    p.inputs["Coat Roughness"].default_value = 0.015
    p.inputs["Emission Strength"].default_value = strength
    if path and os.path.exists(path):
        tex = nt.nodes.new("ShaderNodeTexImage")
        img = bpy.data.images.load(path)
        if sequence_frames:
            img.source = "SEQUENCE"
            tex.image_user.frame_duration = sequence_frames
            tex.image_user.frame_start = 1
            tex.image_user.use_auto_refresh = True
        tex.image = img
        tex.interpolation = "Cubic"
        nt.links.new(tex.outputs["Color"], p.inputs["Emission Color"])
    else:
        p.inputs["Emission Color"].default_value = lin("#1b1b24")
    return m


# ---------------------------------------------------------------- Aufbau
def build_iphone(screen=None, sequence_frames=0, finish="natural"):
    sc = bpy.context.scene
    root = bpy.data.objects.new("iPhone", None)
    sc.collection.objects.link(root)

    tones = {"natural": ("#8e8a84", "#7f7b75"), "black": ("#3a3a3c", "#2b2b2e"), "desert": ("#b49b84", "#d4bfa9")}
    frame_hex, back_hex = tones.get(finish, tones["natural"])
    titan = add_micro_bump(principled("Titanium", frame_hex, metallic=1.0, rough=0.3, aniso=0.55), scale=1400, strength=0.04)
    front_glass = principled("FrontGlass", "#030304", rough=0.03, coat=1.0, coat_rough=0.01)
    back_glass = add_micro_bump(principled("BackGlassMatte", back_hex, rough=0.52, coat=0.3, coat_rough=0.35), scale=2600, strength=0.03)
    plateau_glass = principled("PlateauGlass", back_hex, rough=0.07, coat=1.0, coat_rough=0.02)
    black_gloss = principled("BlackGloss", "#050506", rough=0.08, coat=1.0)
    black_matte = principled("BlackMatte", "#08080a", rough=0.6)
    lens_glass = principled("LensGlass", "#020205", rough=0.02, coat=1.0, coat_rough=0.0, thin_film=420.0)
    lens_inner = principled("LensInner", "#10142a", metallic=0.85, rough=0.06, thin_film=520.0)
    titan_dark = principled("TitanDark", "#4a4844", metallic=1.0, rough=0.35)
    sapphire_clear = bpy.data.materials.new("SapphireClear")
    sapphire_clear.use_nodes = True
    sp = sapphire_clear.node_tree.nodes["Principled BSDF"]
    sp.inputs["Base Color"].default_value = (1, 1, 1, 1)
    sp.inputs["Transmission Weight"].default_value = 1.0
    sp.inputs["Roughness"].default_value = 0.0
    sp.inputs["IOR"].default_value = 1.76
    if "Thin Film Thickness" in sp.inputs:
        sp.inputs["Thin Film Thickness"].default_value = 160.0
    antenna = principled("Antenna", "#5d5a56", rough=0.45)
    flash_m = add_micro_bump(principled("Flash", "#e6d6ad", rough=0.35, coat=1.0), scale=3000, strength=0.25)
    sapphire = principled("Sapphire", "#1a1c22", rough=0.05, coat=1.0, thin_film=300.0)

    parts = []
    body_pts = outline(W, H, CORNER)
    # Gehäuse: Titanrahmen als Mantel; Front und Rückseite als Materialzonen
    body = prism("Body", body_pts, -D / 2, D / 2, (front_glass, back_glass, titan), rim_bevel=0.75 * MM)
    parts.append(body)

    # Display (unter Deckglas) mit Rand
    disp_pts = outline(W - 2 * BEZEL, H - 2 * BEZEL, CORNER - BEZEL * 0.9)
    disp = plane_outline("Display", disp_pts, -D / 2 - 0.03 * MM, screen_material(screen, sequence_frames))
    parts.append(disp)

    # Dynamic Island (20.5 x 6.2 mm, 11 mm unter der Oberkante)
    isl_pts = outline(20.5 * MM, 6.2 * MM, 3.1 * MM, n_corner=16, expo=2.0)
    isl_pts = [(x, z + H / 2 - 11.5 * MM) for x, z in isl_pts]
    isl = plane_outline("DynamicIsland", isl_pts, -D / 2 - 0.06 * MM, black_gloss)
    parts.append(isl)
    # Frontkamera-Linse in der Insel (rechts) - kaum sichtbar, wie echt
    parts.append(cyl("FrontCam", 1.6 * MM, 0.05 * MM, (6.2 * MM, -D / 2 - 0.09 * MM, H / 2 - 11.5 * MM), (math.radians(90), 0, 0), lens_glass, 32))

    # Seitentasten: -X = links (von vorn gesehen), +X = rechts
    def side_button(name, side, z_top_mm, length_mm, mat=titan, depth_mm=2.6, protrude_mm=0.6):
        x = side * (W / 2 + protrude_mm * MM / 2 - 0.2 * MM)
        z = H / 2 - (z_top_mm + length_mm / 2) * MM
        return rbox(name, (protrude_mm * MM + 0.4 * MM, depth_mm * MM, length_mm * MM), (x, 0, z), mat, 0.5 * MM)
    parts.append(side_button("ActionButton", -1, 26.0, 7.0))
    parts.append(side_button("VolumeUp", -1, 40.0, 11.5))
    parts.append(side_button("VolumeDown", -1, 55.0, 11.5))
    parts.append(side_button("SideButton", +1, 42.0, 18.0))
    # Kamerasteuerung: Saphir-Fläche mit Titanring, fast bündig
    parts.append(side_button("CameraControlRing", +1, 98.0, 17.0, titan, 4.0, 0.25))
    parts.append(side_button("CameraControl", +1, 98.6, 15.8, sapphire, 3.0, 0.32))

    # Antennenstreifen (Kunststoff-Fugen im Rahmen)
    def band(name, x, z, along_x):
        s = (1.0 * MM, D * 0.86, 0.9 * MM) if not along_x else (0.9 * MM, D * 0.86, 1.0 * MM)
        return rbox(name, s, (x, 0, z), antenna, 0.2 * MM)
    for i, (x, z, ax) in enumerate([
        (-W / 2 + 0.42 * MM, H / 2 - 17 * MM, False), (W / 2 - 0.42 * MM, H / 2 - 17 * MM, False),
        (-W / 2 + 0.42 * MM, -H / 2 + 17 * MM, False), (W / 2 - 0.42 * MM, -H / 2 + 17 * MM, False),
        (W / 2 - 22 * MM, H / 2 - 0.42 * MM, True), (-W / 2 + 26 * MM, -H / 2 + 0.42 * MM, True),
    ]):
        o = band(f"Antenna{i}", x, z, ax)
        parts.append(o)

    # Unterseite: USB-C + Lautsprecher-/Mikrofonlöcher
    parts.append(rbox("USBC", (9.0 * MM, 3.2 * MM, 1.2 * MM), (0, 0, -H / 2), black_matte, 1.4 * MM))
    for k in range(6):
        for side in (-1, 1):
            x = side * (9.5 + k * 1.9) * MM
            parts.append(cyl(f"Grill{side}_{k}", 0.55 * MM, 1.4 * MM, (x, 0, -H / 2), (0, 0, 0), black_matte, 16))

    # ---- Kamera-Plateau (Rückseite, von hinten oben links = +X)
    pw = 38.0 * MM
    pcx, pcz = W / 2 - 4.2 * MM - pw / 2, H / 2 - 4.2 * MM - pw / 2
    plat_pts = [(x + pcx, z + pcz) for x, z in outline(pw, pw, 9.5 * MM, n_corner=20)]
    plateau = prism("CameraPlateau", plat_pts, D / 2 - 0.1 * MM, D / 2 + 1.25 * MM, (plateau_glass, plateau_glass, plateau_glass), rim_bevel=0.9 * MM)
    parts.append(plateau)
    py = D / 2 + 1.25 * MM
    # Objektive (von hinten gesehen: u nach rechts = -X)
    def lens(name, u, v, r_outer=7.8 * MM):
        x, z = pcx - u, pcz + v
        rot = (math.radians(90), 0, 0)
        ring = cyl(name + "Ring", r_outer, 2.4 * MM, (x, py + 1.2 * MM, z), rot, titan, 96, bevel=0.5 * MM)
        well = cyl(name + "Well", r_outer - 1.25 * MM, 0.12 * MM, (x, py + 2.43 * MM, z), rot, black_matte, 96)
        tube = cyl(name + "Tube", r_outer - 2.6 * MM, 0.1 * MM, (x, py + 2.5 * MM, z), rot, black_gloss, 96)
        bpy.ops.mesh.primitive_uv_sphere_add(radius=3.9 * MM, segments=64, ring_count=32, location=(x, py + 2.45 * MM, z))
        dome = bpy.context.active_object
        dome.name = name + "Element"
        dome.scale = (1, 0.32, 1)
        dome.data.materials.append(lens_inner)
        bpy.ops.object.shade_smooth()
        bpy.ops.mesh.primitive_torus_add(major_radius=r_outer - 2.9 * MM, minor_radius=0.18 * MM, location=(x, py + 2.56 * MM, z), rotation=rot)
        lip = bpy.context.active_object
        lip.name = name + "Lip"
        lip.data.materials.append(titan_dark)
        bpy.ops.object.shade_smooth()
        glass = cyl(name + "Sapphire", r_outer - 0.55 * MM, 0.35 * MM, (x, py + 2.95 * MM, z), rot, sapphire_clear, 128, bevel=0.12 * MM)
        return [ring, well, tube, dome, lip, glass]
    parts += lens("LensWide", -9.2 * MM, 9.2 * MM)
    parts += lens("LensUltra", -9.2 * MM, -9.2 * MM)
    parts += lens("LensTele", 9.4 * MM, 0.0)
    # Blitz, LiDAR, Mikrofon
    parts.append(cyl("Flash", 2.9 * MM, 0.4 * MM, (pcx - 11.8 * MM, py + 0.2 * MM, pcz + 12.4 * MM), (math.radians(90), 0, 0), flash_m, 48, bevel=0.3 * MM))
    parts.append(cyl("LiDAR", 2.4 * MM, 0.4 * MM, (pcx - 11.8 * MM, py + 0.2 * MM, pcz - 12.4 * MM), (math.radians(90), 0, 0), black_gloss, 48, bevel=0.3 * MM))
    parts.append(cyl("Mic", 0.5 * MM, 0.3 * MM, (pcx - 1.5 * MM, py + 0.12 * MM, pcz + 14.6 * MM), (math.radians(90), 0, 0), black_matte, 16))

    for p in parts:
        p.parent = root
    return root


def studio(dark="#07080b", key=1.0):
    """Studio-Licht mit großen Softboxen (spiegeln sich in Glas und Titan)."""
    sc = bpy.context.scene
    world = bpy.data.worlds.new("Studio")
    sc.world = world
    world.use_nodes = True
    world.node_tree.nodes["Background"].inputs[0].default_value = lin(dark)
    world.node_tree.nodes["Background"].inputs[1].default_value = 1.0
    lights = []
    def soft(name, loc, rot, size, energy, hexc="#ffffff", shape="RECTANGLE", size_y=None):
        bpy.ops.object.light_add(type="AREA", location=loc, rotation=tuple(math.radians(a) for a in rot))
        l = bpy.context.active_object
        l.name = name
        l.data.shape, l.data.size, l.data.energy = shape, size, energy * key
        if size_y:
            l.data.size_y = size_y
        l.data.color = lin(hexc)[:3]
        lights.append(l)
        return l
    soft("Key", (-1.6, -2.2, 1.6), (55, 0, -35), 1.6, 420, "#fff6ec", size_y=2.4)
    soft("Strip", (2.0, -0.6, 0.4), (90, 0, 72), 0.25, 320, "#eaf2ff", size_y=3.0)
    soft("Rim", (0.8, 2.2, 1.2), (-60, 0, 150), 1.2, 380, "#ffd9a8", size_y=2.0)
    soft("BackFill", (-1.4, 2.6, 0.6), (-70, 0, -150), 1.8, 110, "#f4f6fa", size_y=2.6)
    soft("Top", (0, 0, 2.6), (0, 0, 0), 2.0, 160, "#ffffff")
    return lights
