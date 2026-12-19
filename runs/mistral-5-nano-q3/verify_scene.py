import bpy
import os
import struct
from mathutils import Vector
from bpy_extras.object_utils import world_to_camera_view

out = '/home/andrew/.t3/projects/the-dragon-test/runs/mistral-5-nano-q3'
scene = bpy.context.scene
assert scene.camera is not None
assert scene.render.engine == 'CYCLES'
assert (scene.render.resolution_x, scene.render.resolution_y) == (1600, 900)
col = bpy.data.collections.get('VEYRA — dragon asset')
assert col is not None
objects = [o for o in col.objects if o.type in {'MESH', 'CURVE'}]
assert len(objects) >= 150
assert all(len(o.data.materials) > 0 for o in objects)
coords = []
for obj in objects:
    for corner in obj.bound_box:
        coords.append(obj.matrix_world @ Vector(corner))
projected = [world_to_camera_view(scene, scene.camera, p) for p in coords]
bounds = (min(p.x for p in projected), max(p.x for p in projected),
          min(p.y for p in projected), max(p.y for p in projected))
print('CAMERA_BOUNDS', bounds)
assert bounds[0] > 0.05 and bounds[1] < 0.95
assert bounds[2] > 0.05 and bounds[3] < 0.95
png = os.path.join(out, 'veyra_emberwing_hero.png')
with open(png, 'rb') as f:
    header = f.read(24)
assert header[:8] == b'\x89PNG\r\n\x1a\n'
w, h = struct.unpack('>II', header[16:24])
assert (w, h) == (1600, 900)
assert os.path.getsize(png) > 100000
blend = os.path.join(out, 'veyra_emberwing.blend')
assert os.path.getsize(blend) > 100000
print('DRAGON_OBJECTS', len(objects))
print('MESH_OBJECTS', sum(o.type == 'MESH' for o in objects))
print('CURVE_OBJECTS', sum(o.type == 'CURVE' for o in objects))
print('MATERIALS', len(bpy.data.materials))
print('PNG', w, h, os.path.getsize(png))
print('BLEND', os.path.getsize(blend))
print('VERIFY_PASS')
