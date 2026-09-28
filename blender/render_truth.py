"""kukla — doğruluk videosu: bir Mixamo klibini karakterle kare kare çizer, eklemlerin gerçek konumlarını yazar.

  Blender -b --factory-startup -P blender/render_truth.py -- --char <karakter.fbx> --clip <klip.fbx> --out <klasör>
      [--azim 60] [--res 960]

--azim: kamera açısı, 0 = tam önden, 90 = karakterin sağından tam yandan.
Çıktı: <out>/frames/00001.png ... ve <out>/truth.json (kare başına eklem konumu, metre, Blender dünya ekseni:
ileri -Y, karakterin sağı -X, yukarı +Z; ayrıca kamera matrisi).
"""
import bpy, sys, json, math
from pathlib import Path
from mathutils import Vector
from bpy_extras.object_utils import world_to_camera_view

A = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else []
def arg(k, d=None): return A[A.index(k) + 1] if k in A else d
CHAR, CLIP, OUT = Path(arg('--char')), Path(arg('--clip')), Path(arg('--out'))
AZIM = math.radians(float(arg('--azim', 60)))
RES = int(arg('--res', 960))
OUT.mkdir(parents=True, exist_ok=True)

# Vision eklem adı → Mixamo kemiği (kemiğin başı eklemdir). root ayrıca: iki kalça ekleminin ortası.
JOINTS = {
    'leftShoulder': 'LeftArm', 'leftElbow': 'LeftForeArm', 'leftWrist': 'LeftHand',
    'rightShoulder': 'RightArm', 'rightElbow': 'RightForeArm', 'rightWrist': 'RightHand',
    'leftHip': 'LeftUpLeg', 'leftKnee': 'LeftLeg', 'leftAnkle': 'LeftFoot',
    'rightHip': 'RightUpLeg', 'rightKnee': 'RightLeg', 'rightAnkle': 'RightFoot',
    'spine': 'Spine1', 'centerShoulder': 'Neck', 'centerHead': 'Head',
}

bpy.ops.object.select_all(action='SELECT'); bpy.ops.object.delete(use_global=False)
sc = bpy.context.scene

def import_fbx(path):
    before = set(bpy.data.objects)
    bpy.ops.import_scene.fbx(filepath=str(path), automatic_bone_orientation=False, ignore_leaf_bones=True)
    new = [o for o in bpy.data.objects if o not in before]
    return next(o for o in new if o.type == 'ARMATURE'), new

char, _ = import_fbx(CHAR)
clip, new = import_fbx(CLIP)
act = clip.animation_data.action
char.animation_data_create(); char.animation_data.action = act
if act.slots: char.animation_data.action_slot = act.slots[0]
for o in new: bpy.data.objects.remove(o, do_unlink=True)
f0, f1 = (int(round(v)) for v in act.frame_range)
sc.frame_start, sc.frame_end = f0, f1
sc.render.fps = 30          # Mixamo indirme ayarı

def joints_now():
    mw = char.matrix_world
    pb = lambda n: char.pose.bones['mixamorig:' + n]
    J = {k: mw @ pb(b).head for k, b in JOINTS.items()}
    J['topHead'] = mw @ pb('Head').tail
    J['root'] = (J['leftHip'] + J['rightHip']) / 2
    return J

frames = []
for f in range(f0, f1 + 1):
    sc.frame_set(f)
    frames.append(joints_now())

# ---------------------------------------------------------------- kamera: bütün hareket kadraja girsin
pts = [p for J in frames for p in J.values()]
target = Vector((sum(p.x for p in pts) / len(pts), sum(p.y for p in pts) / len(pts), 0.95))
cam_data = bpy.data.cameras.new('Cam'); cam_data.lens = 50; cam_data.sensor_width = 36
cam = bpy.data.objects.new('Cam', cam_data); sc.collection.objects.link(cam); sc.camera = cam
sc.render.resolution_x = sc.render.resolution_y = RES
# karakterin ortalama önü ve sağı (kalçalardan; klip boyunca gövde dönebilir): ön = yukarı × sağ
right = Vector()
for J in frames:
    r = J['rightHip'] - J['leftHip']; r.z = 0; right += r.normalized()
right.normalize()
forward = Vector((0, 0, 1)).cross(right)
direction = forward * math.cos(AZIM) + right * math.sin(AZIM)   # 0 = önden, 90 = sağdan
def place(d):
    cam.location = target + direction * d + Vector((0, 0, 0.25))
    cam.rotation_euler = (target - cam.location).to_track_quat('-Z', 'Y').to_euler()
    bpy.context.view_layer.update()
d = 3.0
while True:
    place(d)
    uv = [world_to_camera_view(sc, cam, p) for p in pts]
    if all(0.07 < v.x < 0.93 and 0.07 < v.y < 0.93 for v in uv): break
    d += 0.1

# ---------------------------------------------------------------- ışık, zemin, çizim
world = bpy.data.worlds.new('W'); sc.world = world; world.use_nodes = True
world.node_tree.nodes['Background'].inputs[0].default_value = (0.35, 0.37, 0.4, 1)
sun = bpy.data.objects.new('Sun', bpy.data.lights.new('Sun', 'SUN')); sc.collection.objects.link(sun)
sun.data.energy = 3.0; sun.rotation_euler = (math.radians(50), 0, math.radians(30))
bpy.ops.mesh.primitive_plane_add(size=30, location=(target.x, target.y, 0))
floor_mat = bpy.data.materials.new('Floor'); floor_mat.use_nodes = True
floor_mat.node_tree.nodes['Principled BSDF'].inputs['Base Color'].default_value = (0.25, 0.23, 0.2, 1)
bpy.context.active_object.data.materials.append(floor_mat)
sc.render.engine = 'BLENDER_EEVEE'
sc.eevee.taa_render_samples = 16
sc.view_settings.view_transform = 'Standard'
sc.render.image_settings.file_format = 'PNG'
sc.render.filepath = str(OUT / 'frames' / '#####')
bpy.ops.render.render(animation=True)

cam_mat = [list(r) for r in cam.matrix_world]
json.dump({
    'clip': CLIP.name, 'fps': 30, 'azim_deg': math.degrees(AZIM), 'cam_distance_m': round(d, 2),
    'camera_world': cam_mat, 'lens_mm': 50, 'sensor_mm': 36, 'res': RES,
    'frames': [{'frame': f0 + i, 'file': f'{f0 + i:05d}.png', 'joints': {k: list(v) for k, v in J.items()}}
               for i, J in enumerate(frames)],
}, open(OUT / 'truth.json', 'w'), indent=1)
print(f'KUKLA truth: {len(frames)} kare, kamera {d:.1f} m, {OUT}')
