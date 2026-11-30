"""Resev.it Reel 4 – "Bookkeeping? Done." (22 s). Same look and pipeline as reel 1.

blender.exe -b -P anim_reel4.py -- --res 540x960 --samples 24 --out renders/r4prev/f_####.png
"""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from anim_lib import *  # noqa: F401,F403
import anim_lib as A

DURATION = 22.0
setup(DURATION)
F = A.F
_pm = {}


def paper_mat(png):
    if png in _pm:
        return _pm[png]
    m = bpy.data.materials.new("Paper_" + png)
    m.use_nodes = True
    nt = m.node_tree
    p = nt.nodes["Principled BSDF"]
    tx = nt.nodes.new("ShaderNodeTexImage")
    tx.image = bpy.data.images.load(os.path.join(TEX, png))
    tx.interpolation = "Cubic"
    nt.links.new(tx.outputs["Color"], p.inputs["Base Color"])
    p.inputs["Roughness"].default_value = 0.62
    p.inputs["Subsurface Weight"].default_value = 0.12
    p.inputs["Subsurface Scale"].default_value = 0.01
    p.inputs["Emission Color"].default_value = (1, 1, 1, 1)
    nt.links.new(tx.outputs["Color"], p.inputs["Emission Color"])
    p.inputs["Emission Strength"].default_value = 0.18
    _pm[png] = m
    return m


def paper(name, png, w=0.42, h=0.56, bend=0.3, loc=(0, 0, 0), rot=(0, 0, 0)):
    bpy.ops.mesh.primitive_plane_add(size=1, rotation=(D2R(90), 0, 0))
    ob = bpy.context.active_object
    ob.name = name
    ob.scale = (w, h, 1)
    bpy.ops.object.transform_apply(scale=True, rotation=True)
    ob.data.materials.append(paper_mat(png))
    sub = ob.modifiers.new("Sub", "SUBSURF"); sub.subdivision_type = "SIMPLE"; sub.levels = sub.render_levels = 4
    sd = ob.modifiers.new("Bend", "SIMPLE_DEFORM"); sd.deform_method = "BEND"; sd.deform_axis = "Z"; sd.angle = bend
    sol = ob.modifiers.new("Thick", "SOLIDIFY"); sol.thickness = 0.003
    bpy.ops.object.shade_smooth()
    ob.location = loc
    ob.rotation_euler = tuple(D2R(a) for a in rot)
    return ob


def label_card(name, w, h, loc, rot, png):
    return glass_card(name, w, h, loc, rot, os.path.join(TEX, png))


# ---------------------------------------------------------------- phone + screen states
ph = phone("lock0", (0, 0, -0.05), (2, 0, -6))
disp = bpy.data.objects["Display"]
states = [("s_r4_scan.png", 0, 0, "base"), ("s_r4_finance_0.png", 6.0, 6.45, "slide")]
states += [(f"s_r4_finance_{k}.png", 6.7 + i * 0.25, 6.7 + i * 0.25, "cut") for i, k in enumerate([0.33, 0.66, 1])]
states += [("s_r4_closings_21.png", 9.4, 9.9, "slide")]
states += [(f"s_r4_closings_{n}.png", 11.88 + i * 0.07, 11.88 + i * 0.07, "cut") for i, n in enumerate([16, 11, 6, 2, 0])]
states += [("s_r4_payroll_0.png", 13.0, 13.5, "slide")]
states += [(f"s_r4_payroll_{n}.png", 14.35 + i * 0.4, 14.35 + i * 0.4, "cut") for i, n in enumerate([2, 4, 6, 8])]
dmat, dp = screen_stack(disp, states)

kf(ph, "location", [(0, (0, 0, -0.05)), (18.95, (0, 0, -0.05)), (19.8, (0, 1.2, -3.0))], easing="EASE_IN_OUT")
kf(ph, "rotation_euler", [(0, (2, 0, -6)), (9.3, (2, 0, -6)), (10.0, (2, 0, 16)), (12.9, (2, 0, 16)), (13.6, (2, 0, -18)),
                          (16.8, (2, 0, -18)), (17.3, (0, 0, 0)), (18.95, (0, 0, 0)), (19.8, (-35, 0, 14))], easing="EASE_IN_OUT", deg=True)
noise(ph, "location", 0.025, 60, 0, DURATION, index=2)
noise(ph, "rotation_euler", 0.03, 2.4, 0, 2.0, index=1)

# ---------------------------------------------------------------- hook: papers swirl around the phone (0 - 2.2 s)
swirl = bpy.data.objects.new("PaperSwirl", None)
sc.collection.objects.link(swirl)
swirl.location = (0, 0, -0.05)
kinds = ["paper_invoice.png", "paper_receipt.png", "paper_payslip.png", "paper_delivery.png"]
rr = random.Random(4)
for i in range(16):
    a = 2 * math.pi * i / 16
    rad = rr.uniform(0.75, 1.15)
    pp = paper(f"PaperS{i}", kinds[i % 4], bend=rr.uniform(0.2, 0.6),
               loc=(rad * math.cos(a), rad * math.sin(a), rr.uniform(-0.75, 0.75)), rot=(rr.uniform(-25, 25), rr.uniform(-40, 40), math.degrees(a) + 90 + rr.uniform(-30, 30)))
    pp.parent = swirl
    kf(pp, "rotation_euler", [(0, tuple(pp.rotation_euler)), (2.2, tuple(v + rr.uniform(-1.5, 1.5) for v in pp.rotation_euler))], interp="LINEAR")
kf(swirl, "rotation_euler", [(0, (0, 0, 0)), (2.25, (0, 0, 520))], interp="LINEAR", deg=True)
kf(swirl, "scale", [(0, (0.6, 0.6, 0.6)), (0.4, (1, 1, 1)), (1.85, (1, 1, 1)), (2.25, (3.0, 3.0, 1.6))], easing="EASE_IN")
show_between(swirl, 0, 2.25)
for k, t in enumerate((0.65, 1.3)):     # papers that slap onto the camera
    sl = paper(f"PaperSlap{k}", kinds[k * 2], loc=(0, -0.6, 0.1), rot=(0, 0, 0), bend=0.25)
    kf(sl, "location", [(0, (0.2 - 0.4 * k, -0.6, 0.1)), (t, (0.2 - 0.4 * k, -0.6, 0.1)), (t + 0.35, (0, -6.0, 0.2))], interp="EXPO", easing="EASE_IN")
    kf(sl, "rotation_euler", [(t, (10, 0, 30 - 60 * k)), (t + 0.35, (0, 0, 8 - 16 * k))], deg=True)
    show_between(sl, t, t + 0.34)

# ---------------------------------------------------------------- the invoice lands, gets scanned (2 - 6 s)
inv = paper("PaperInvoice", "paper_invoice.png", w=0.66, h=0.88, bend=0.12)
inv_rest = (0.0, -0.95, 0.0)
kf(inv, "location", [(0, (0, -0.95, 2.6)), (2.05, (0, -0.95, 2.6)), (2.55, inv_rest), (4.35, inv_rest), (4.85, (0, -0.4, -2.4))], interp="BACK", easing="EASE_OUT")
kf(inv, "rotation_euler", [(2.05, (-30, 10, 18)), (2.55, (6, 0, -3)), (4.35, (6, 0, -3)), (4.85, (70, 0, 10))], easing="EASE_OUT", deg=True)
show_between(inv, 2.0, 4.9)
scan_mat = mat_principled("ScanLine", "#F07A3F", rough=0.2, coat=0.0, emit="#FF7A33", emit_strength=8.0)
scan = rounded_box("PropScanLine", 0.74, 0.01, 0.012, 0.004, scan_mat, 3)
scan.parent = inv
kf(scan, "location", [(0, (0, -0.03, 0.46)), (2.7, (0, -0.03, 0.46)), (4.0, (0, -0.03, -0.46))], interp="LINEAR")
show_between(scan, 2.7, 4.02)


def frame_rect(name, cx, cz, w, h, t):
    cu = bpy.data.curves.new(name, "CURVE"); cu.dimensions = "3D"; cu.bevel_depth = 0.004; cu.bevel_resolution = 4
    sp = cu.splines.new("POLY"); sp.points.add(3)
    for p, (x, z) in zip(sp.points, [(-w / 2, -h / 2), (w / 2, -h / 2), (w / 2, h / 2), (-w / 2, h / 2)]):
        p.co = (x, 0, z, 1)
    sp.use_cyclic_u = True
    ob = bpy.data.objects.new(name, cu); sc.collection.objects.link(ob); cu.materials.append(scan_mat)
    ob.parent = inv; ob.location = (cx, -0.02, cz)
    kf(ob, "scale", [(0, (0, 0, 0)), (t, (1.3, 1.3, 1.3)), (t + 0.2, (1, 1, 1))], interp="BACK", easing="EASE_OUT")
    show_between(ob, t, 4.9)


px = lambda x, y: ((x / 1320 - 0.5) * 0.66, (0.5 - y / 1760) * 0.88)
frame_rect("PropHlSupplier", *px(480, 125), 0.44, 0.08, 2.9)
frame_rect("PropHlDate", *px(470, 205), 0.4, 0.05, 3.25)
frame_rect("PropHlTotal", *px(1000, 1590), 0.3, 0.09, 3.9)
data = label_card("CardData", 0.7, 0.309, (0, -0.9, 0.15), (4, 0, -4), "card_r4_data.png")
kf(data, "location", [(0, (0, -0.95, -0.4)), (4.4, (0, -0.95, -0.4)), (4.9, (0, -0.9, 0.15)), (5.85, (0, -0.9, 0.15)), (6.35, (0.0, -0.06, 0.25))], easing="EASE_IN_OUT")
kf(data, "scale", [(4.4, (0.3, 0.3, 0.3)), (4.9, (1, 1, 1)), (5.85, (1, 1, 1)), (6.35, (0.12, 0.12, 0.12))], easing="EASE_OUT")
show_between(data, 4.4, 6.37)
fi = chunky_icon("IconFile", "#F5C451", "file", (-0.46, -0.75, 0.42), (6, -14, 12), size=0.28)
ci = chunky_icon("IconEuro", "#2FCB7A", "euro", (0.46, -0.85, -0.5), (-6, 14, -12), size=0.26)
for ic, t0 in ((fi, 6.4), (ci, 6.6)):
    end = tuple(ic.location)
    kf(ic, "location", [(0, (end[0] * 3, end[1], end[2])), (t0, (end[0] * 3, end[1], end[2])), (t0 + 0.5, end), (9.0, end), (9.35, (end[0] * 3, end[1], end[2]))], easing="EASE_OUT")
    noise(ic, "location", 0.025, 45, t0 + 0.5, 9.0, index=2)
    show_between(ic, t0, 9.4)

# ---------------------------------------------------------------- daily closings: yellow pill flips to green (9.5 - 13 s)
def pill(name, hexc, png):
    root = bpy.data.objects.new(name, None); sc.collection.objects.link(root)
    body = rounded_box(name + "Body", 0.86, 0.11, 0.19, 0.052, candy(solid_gradient_material(name + "Mat", hexc)), 12)
    body.parent = root
    decal(name + "Lbl", os.path.join(TEX, png), 0.81, 0.176, (0, -0.0565, 0), root, strength=1.4)
    return root


yp = pill("PropPillY", "#F5C451", "lbl_warn.png")
gpill = pill("PropPillG", "#3DD68C", "lbl_ok.png")
for o in (yp, gpill):
    o.location = (0, -0.95, 0.5)
kf(yp, "scale", [(0, (0, 0, 0)), (9.9, (0, 0, 0)), (10.25, (1.08, 1.08, 1.08)), (10.4, (1, 1, 1))], easing="EASE_OUT")
kf(yp, "rotation_euler", [(9.9, (0, 0, 0)), (11.85, (0, 0, 0)), (12.05, (90, 0, 0))], easing="EASE_IN", deg=True)
noise(yp, "location", 0.06, 3, 10.4, 10.9, index=0, blend=0.1)
show_between(yp, 9.9, 12.06)
kf(gpill, "rotation_euler", [(0, (-90, 0, 0)), (12.05, (-90, 0, 0)), (12.35, (0, 0, 0))], interp="BACK", easing="EASE_OUT", deg=True)
kf(gpill, "location", [(12.05, (0, -0.95, 0.5)), (12.75, (0, -0.95, 0.5)), (13.05, (0, -0.95, 2.4))], easing="EASE_IN")
show_between(gpill, 12.05, 13.06)

# ---------------------------------------------------------------- payroll: a PDF splits, payslips fly into the phone (13 - 16.8 s)
pdf = paper("PaperPDF", "paper_payslip.png", w=0.5, h=0.66, bend=0.1)
kf(pdf, "location", [(0, (0.15, -0.95, 2.6)), (13.3, (0.15, -0.95, 2.6)), (13.75, (0.15, -0.95, 0.1)), (14.0, (0.15, -0.95, 0.1))], interp="BACK", easing="EASE_OUT")
kf(pdf, "rotation_euler", [(13.3, (-20, 0, 20)), (13.75, (4, 0, -6))], easing="EASE_OUT", deg=True)
show_between(pdf, 13.3, 14.05)
for i in range(8):
    sl = paper(f"PaperSlip{i}", "paper_payslip.png", w=0.5, h=0.66, bend=0.15)
    t0 = 14.05 + i * 0.4 * 0.5
    fan = (0.15 + (i - 3.5) * 0.09, -0.95 - i * 0.004, 0.1 + abs(i - 3.5) * -0.02)
    kf(sl, "location", [(0, (0.15, -0.95, 0.1)), (14.0, (0.15, -0.95, 0.1)), (14.25, fan), (t0 + 0.3, fan), (t0 + 0.75, (0.0, -0.05, 0.0))], easing="EASE_IN_OUT")
    kf(sl, "rotation_euler", [(14.0, (4, 0, -6)), (14.25, (4, 0, (i - 3.5) * 7)), (t0 + 0.75, (0, 0, -18))], easing="EASE_OUT", deg=True)
    kf(sl, "scale", [(t0 + 0.3, (1, 1, 1)), (t0 + 0.75, (0.1, 0.1, 0.1))], easing="EASE_IN")
    show_between(sl, 14.0, t0 + 0.76)

# ---------------------------------------------------------------- the folder closes: ready for the accountant (17 - 19 s)
fold = bpy.data.objects.new("PropFolder", None); sc.collection.objects.link(fold)
fmat = candy(solid_gradient_material("FolderOrange", "#F07A3F"))
fdark = candy(solid_gradient_material("FolderBack", "#C9622F"))
back = rounded_box("PropFolderBack", 0.86, 0.05, 0.62, 0.03, fdark, 6); back.location = (0, 0.04, 0); back.parent = fold
tab = rounded_box("PropFolderTab", 0.32, 0.05, 0.12, 0.03, fdark, 6); tab.location = (-0.24, 0.04, 0.34); tab.parent = fold
for k in range(3):
    pk = paper(f"PaperIn{k}", kinds[k], w=0.36, h=0.48, bend=0.1, loc=(-0.2 + k * 0.2, 0.0, 0.1), rot=(0, 0, (k - 1) * 6))
    pk.parent = fold
    show_between(pk, 17.2 + k * 0.1, 99)
    kf(pk, "location", [(0, (-0.2 + k * 0.2, 0.0, 0.62)), (17.2 + k * 0.1, (-0.2 + k * 0.2, 0.0, 0.62)), (17.5 + k * 0.1, (-0.2 + k * 0.2, 0.0, 0.12))], easing="EASE_IN")
hinge = bpy.data.objects.new("PropFolderHinge", None); sc.collection.objects.link(hinge)
hinge.parent = fold; hinge.location = (0, -0.05, -0.31)
flap = rounded_box("PropFolderFlap", 0.86, 0.04, 0.5, 0.025, fmat, 6); flap.parent = hinge; flap.location = (0, 0, 0.25)
decal("PropFolderLbl", os.path.join(TEX, "lbl_folder.png"), 0.7, 0.22, (0, -0.0215, 0.02), flap, strength=1.5)
kf(hinge, "rotation_euler", [(0, (-78, 0, 0)), (17.8, (-78, 0, 0)), (18.15, (0, 0, 0))], interp="BACK", easing="EASE_OUT", deg=True)
fold.location = (0, -1.0, -0.1)
kf(fold, "location", [(0, (0, -1.0, -2.6)), (16.95, (0, -1.0, -2.6)), (17.35, (0, -1.0, -0.1)), (18.9, (0, -1.0, -0.1)), (19.3, (0, -0.4, -2.8))], interp="BACK", easing="EASE_OUT")
kf(fold, "rotation_euler", [(16.95, (-30, 0, 10)), (17.35, (6, 0, -4)), (18.9, (6, 0, 4))], easing="EASE_OUT", deg=True)
show_between(fold, 16.95, 19.32)
ck = disc_badge("CheckFolder", "#2FCB7A", "check", (0.42, -1.12, 0.22), r=0.1)
kf(ck, "scale", [(0, (0, 0, 0)), (18.2, (0, 0, 0)), (18.45, (1.25, 1.25, 1.25)), (18.6, (1, 1, 1)), (18.9, (1, 1, 1)), (19.15, (0, 0, 0))], easing="EASE_OUT")
confetti(18.25, (0.2, -1.0, -0.1), n=26, seed=41)

# ---------------------------------------------------------------- end card + camera
logo_endcard(19.25)
cam_rig([(0, (0, -7.0, 0.22)), (2.0, (0, -6.5, 0.22)), (4.4, (0, -6.1, 0.18)), (6.4, (0, -6.0, 0.2)), (9.3, (0, -5.9, 0.2)),
         (10.0, (-0.40, -5.6, 0.17)), (12.9, (-0.36, -5.45, 0.17)), (13.6, (0.38, -5.6, 0.19)), (16.8, (0.34, -5.45, 0.19)),
         (17.3, (0, -6.0, 0.15)), (18.95, (0, -5.8, 0.15)), (20.0, (0, -6.0, 0.25)), (22, (0, -5.7, 0.25))],
        [(0, (0, 0, 0.22)), (4.4, (0, 0, 0.18)), (6.4, (0, 0, 0.2)), (10.0, (0, 0, 0.17)), (13.6, (0, 0, 0.19)), (17.3, (0, 0, 0.15)),
         (18.95, (0, 0, 0.15)), (20.0, (0, 0, 0.10)), (22, (0, 0, 0.10))],
        [(0, 7.0), (2.0, 6.5), (2.55, 5.2), (4.4, 5.2), (6.4, 6.0), (10.0, 5.6), (17.3, 5.0), (18.95, 4.8), (20.0, 5.9), (22, 5.6)],
        (0, -7.0, 0.22), (0, 0, 0.22))

render()
