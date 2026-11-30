"""Resev.it Reel 1 v3 – one continuous shot: the phone, a seamless dolly INTO the display, the app in motion
(inbox -> chat -> phone assistant -> calendar, from tex/ui_reel1.mp4), then out again to the phone and the end card.
No flying props: simple, centred, always moving.

blender.exe -b -P anim_reel1_v3.py -- --res 540x960 --samples 24 --out renders/r1v3prev/f_####.png
"""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from anim_lib import *  # noqa: F401,F403
import anim_lib as A
import iphone as ip

DURATION = 22.0
setup(DURATION)
F = A.F
sc.render.use_motion_blur = True
sc.render.motion_blur_shutter = 0.35

# ---------------------------------------------------------------- phone with the app movie as its display
ph = phone("lock0", (0, 0, -0.05), (2, 0, -10))
disp = bpy.data.objects["Display"]
m = bpy.data.materials.new("DisplayMovie")
m.use_nodes = True
nt = m.node_tree
p = nt.nodes["Principled BSDF"]
p.inputs["Base Color"].default_value = (0, 0, 0, 1)
p.inputs["Roughness"].default_value = 0.3
p.inputs["Specular IOR Level"].default_value = 0.0      # pure screen: no reflections over the UI when we are inside it
p.inputs["Coat Weight"].default_value = 0.0
p.inputs["Emission Strength"].default_value = 1.1
tx = nt.nodes.new("ShaderNodeTexImage")
img = bpy.data.images.load(os.path.join(TEX, "ui_reel1.mp4"))
img.source = "MOVIE"
tx.image = img
tx.image_user.frame_duration = 660
tx.image_user.frame_start = 1
tx.image_user.frame_offset = 0
tx.image_user.use_auto_refresh = True
tx.interpolation = "Cubic"
nt.links.new(tx.outputs["Color"], p.inputs["Emission Color"])
disp.data.materials.clear()
disp.data.materials.append(m)

# phone: turns to face us while we push in, holds still while we are inside, turns away elegantly afterwards
kf(ph, "location", [(0, (0, 0, -0.05)), (18.3, (0, 0, -0.05)), (19.2, (0, 0.9, -2.9))], easing="EASE_IN_OUT")
kf(ph, "rotation_euler", [(0, (3, 0, -12)), (3.1, (0, 0, 0)), (15.6, (0, 0, 0)), (17.0, (2, 0, 14)), (18.3, (2, 0, 18)), (19.2, (-30, 0, 24))], easing="EASE_IN_OUT", deg=True)

# ---------------------------------------------------------------- camera: one continuous move
# Inside the display: the display (width W - 2*BEZEL = 0.684) exactly fills the frame width at distance 2.872;
# we sit at 2.80 -> 2.74 so the bezel never shows, and keep creeping in for constant motion.
Y_DISP = -ip.D / 2 - 0.0003
ZC = -0.05
inside = lambda d, x=0.0, z=0.0: (x, Y_DISP - d, ZC + z)
cam_rig([(0, (0.35, -6.8, 0.18)), (2.4, (0.06, -4.6, 0.02)), (3.25, inside(2.80)), (9.0, inside(2.77, 0.004, 0.006)),
         (15.5, inside(2.74, -0.004, -0.004)), (16.9, (-0.36, -5.2, 0.15)), (18.3, (-0.30, -5.6, 0.17)), (19.4, (0, -6.0, 0.25)), (22, (0, -5.7, 0.25))],
        [(0, (0, 0, 0.05)), (2.4, (0, 0, -0.02)), (3.25, (0, 0, ZC)), (9.0, (0.004, 0, ZC + 0.006)), (15.5, (-0.004, 0, ZC - 0.004)),
         (16.9, (0, 0, 0.12)), (18.3, (0, 0, 0.14)), (19.4, (0, 0, 0.10)), (22, (0, 0, 0.10))],
        [(0, 6.8), (2.4, 4.6), (3.25, 2.80), (15.5, 2.74), (16.9, 5.2), (18.3, 5.6), (19.4, 5.9), (22, 5.6)],
        (0.35, -6.8, 0.18), (0, 0, 0.05))
cam = bpy.data.objects["Cam"]
cam.data.dof.aperture_fstop = 4.0
# no motion blur smear on the UI while we are inside the screen
for t, v in ((0, 0.35), (3.1, 0.35), (3.3, 0.0), (15.45, 0.0), (15.6, 0.35)):
    sc.render.motion_blur_shutter = v
    sc.keyframe_insert("render.motion_blur_shutter", frame=F(t))

# ---------------------------------------------------------------- end card
logo_endcard(18.6)

render()
