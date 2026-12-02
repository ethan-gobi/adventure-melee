import bpy, sys, math
from mathutils import Vector
a = sys.argv[sys.argv.index("--")+1:]
obj, out = a[0], a[1]
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.wm.obj_import(filepath=obj)
objs = bpy.context.selected_objects
sc = bpy.context.scene
for o in objs:
    for ms in o.material_slots:
        if ms.material and ms.material.node_tree:
            bsdf = ms.material.node_tree.nodes.get("Principled BSDF")
            if bsdf: bsdf.inputs["Roughness"].default_value = 1
import mathutils
mn = Vector((1e9,)*3); mx = Vector((-1e9,)*3)
for o in objs:
    for v in o.bound_box:
        w = o.matrix_world @ Vector(v); mn = Vector(map(min, mn, w)); mx = Vector(map(max, mx, w))
c = (mn + mx) / 2; size = max(mx - mn)
print("BOUNDS", tuple(round(x,1) for x in mn), tuple(round(x,1) for x in mx))
cam = bpy.data.objects.new("c", bpy.data.cameras.new("c")); sc.collection.objects.link(cam); sc.camera = cam
cam.data.type='ORTHO'; cam.data.ortho_scale=size*1.05
sun = bpy.data.objects.new("s", bpy.data.lights.new("s","SUN")); sc.collection.objects.link(sun); sun.rotation_euler=(0.8,0.2,0.6); sun.data.energy=3
w = bpy.data.worlds.new("w"); sc.world = w; w.color=(0.8,0.8,0.8)
sc.render.engine='BLENDER_EEVEE_NEXT' if hasattr(bpy.types,'EEVEE_NEXT') else 'CYCLES'
sc.render.engine='CYCLES'; sc.cycles.device='CPU'; sc.cycles.samples=16; sc.cycles.use_denoising=False
sc.render.resolution_x=700; sc.render.resolution_y=700
for name, ang in (("front", 0), ("side", 90), ("back", 180)):
    r = math.radians(ang); d = size*3
    cam.location = c + Vector((math.sin(r)*d, -math.cos(r)*d, 0)); cam.rotation_euler=(math.radians(90),0,r)
    sc.render.filepath = out + f"_{name}.png"; bpy.ops.render.render(write_still=True); print("RENDERED", name)
