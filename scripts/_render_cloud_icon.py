"""Blender: render the posed Cloud OBJ (Y up, facing -Z... see make_cloud_icons.py) to a transparent portrait and head icon.
Usage: blender -b --factory-startup -P _render_cloud_icon.py -- <posed.obj> <out_prefix>
"""
import bpy, sys, math
from mathutils import Vector

a = sys.argv[sys.argv.index("--") + 1:]
obj, out = a[0], a[1]
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.wm.obj_import(filepath=obj, forward_axis='NEGATIVE_Z', up_axis='Y')
objs = bpy.context.selected_objects
sc = bpy.context.scene
for o in objs:
    for ms in o.material_slots:
        m = ms.material
        if not (m and m.node_tree):
            continue
        nt = m.node_tree
        bsdf = nt.nodes.get("Principled BSDF")
        tex = next((n for n in nt.nodes if n.type == 'TEX_IMAGE'), None)
        if bsdf:
            bsdf.inputs["Roughness"].default_value = 0.9
            if "Specular IOR Level" in bsdf.inputs:
                bsdf.inputs["Specular IOR Level"].default_value = 0.1
        if tex and bsdf:
            tex.interpolation = 'Closest'
            nt.links.new(tex.outputs["Alpha"], bsdf.inputs["Alpha"])
        m.blend_method = 'CLIP' if hasattr(m, "blend_method") else None
        m.alpha_threshold = 0.5 if hasattr(m, "alpha_threshold") else None
mn = Vector((1e9,) * 3); mx = Vector((-1e9,) * 3)
for o in objs:
    for v in o.bound_box:
        w = o.matrix_world @ Vector(v); mn = Vector(map(min, mn, w)); mx = Vector(map(max, mx, w))
print("BOUNDS", tuple(round(x, 1) for x in mn), tuple(round(x, 1) for x in mx))
cam = bpy.data.objects.new("c", bpy.data.cameras.new("c")); sc.collection.objects.link(cam); sc.camera = cam
cam.data.type = 'ORTHO'
key = bpy.data.objects.new("k", bpy.data.lights.new("k", "SUN")); sc.collection.objects.link(key)
key.rotation_euler = (math.radians(55), 0, math.radians(-35)); key.data.energy = 3.2
fill = bpy.data.objects.new("f", bpy.data.lights.new("f", "SUN")); sc.collection.objects.link(fill)
fill.rotation_euler = (math.radians(70), 0, math.radians(140)); fill.data.energy = 1.2
w = bpy.data.worlds.new("w"); sc.world = w; w.color = (0.55, 0.55, 0.6)
sc.render.engine = 'CYCLES'; sc.cycles.device = 'CPU'; sc.cycles.samples = 48; sc.cycles.use_denoising = False
sc.render.film_transparent = True
sc.view_settings.view_transform = 'Standard'


def shot(name, center, scale, yaw, rx, ry):
    sc.render.resolution_x, sc.render.resolution_y = rx, ry
    cam.data.ortho_scale = scale
    r = math.radians(yaw); d = 600
    # model faces -Y in Blender (OBJ -Z forward); camera in front at yaw
    cam.location = Vector(center) + Vector((math.sin(r) * d, -math.cos(r) * d, 0))
    cam.rotation_euler = (math.radians(90), 0, r)
    sc.render.filepath = out + "_" + name + ".png"
    bpy.ops.render.render(write_still=True)
    print("RENDERED", name)


h = mx.z - mn.z
shot("csp", ((mn.x + mx.x) / 2, 0, mn.z + h * 0.5), h * 1.02, 25, 272, 376)
shot("stock", (0, 0, mn.z + h * 0.885), h * 0.22, 15, 96, 96)
