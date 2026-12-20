"""kukla — doğruluk videosu: bir Mixamo klibini karakterle kare kare çizer, eklemlerin gerçek konumlarını yazar.

  Blender -b --factory-startup -P blender/render_truth.py -- --char <karakter.fbx> --clip <klip.fbx> --out <klasör>
      [--azim 60] [--res 960] [--blades]

--azim: kamera açısı, 0 = tam önden, 90 = karakterin sağından tam yandan.
--blades: iki ele renkli bıçak (sağ elde 80 cm eflatun, sol elde 32 cm yeşil; düz tutuş, bıçak başparmak tarafından
çıkar). truth.json'a kare başına bıçak dibi, ucu ve ön kol kemiğinin dönüşü yazılır (bıçak takibi ölçümü).
Çıktı: <out>/frames/00001.png ... ve <out>/truth.json (kare başına eklem konumu, metre, Blender dünya ekseni:
ileri -Y, karakterin sağı -X, yukarı +Z; ayrıca kamera matrisi).
"""
import bpy, sys, json, math
from pathlib import Path
from mathutils import Vector, Matrix
from bpy_extras.object_utils import world_to_camera_view

A = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else []
def arg(k, d=None): return A[A.index(k) + 1] if k in A else d
CHAR, CLIP, OUT = Path(arg('--char')), Path(arg('--clip')), Path(arg('--out'))
AZIM = math.radians(float(arg('--azim', 60)))
RES = int(arg('--res', 960))
BLADES = [('right', 'Right', 0.80, (1.0, 0.0, 1.0)), ('left', 'Left', 0.32, (0.0, 1.0, 0.0))] if '--blades' in A else []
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

def attach_blade(side, L, rgb):
    """Bıçağı ilk karedeki elin parmak köklerine göre yerleştirip el kemiğine bağlar."""
    pb = lambda n: char.pose.bones['mixamorig:' + side + n]
    mw = char.matrix_world
    I, Pk, W, M = (mw @ pb(n).head for n in ('HandIndex1', 'HandPinky1', 'Hand', 'HandMiddle1'))
    a = (I - Pk).normalized()                                  # tutuş ekseni, serçe parmaktan işaret parmağına
    base = (I + Pk) / 2 + (M - W) * 0.4 + a * 0.06              # yumruğun başparmak tarafı
    x = a.cross(M - W).normalized(); z = x.cross(a)
    bpy.ops.mesh.primitive_cube_add(size=1)
    ob = bpy.context.active_object; ob.name = f'Blade_{side}'
    mat = bpy.data.materials.new(ob.name); mat.use_nodes = True
    bsdf = mat.node_tree.nodes['Principled BSDF']
    bsdf.inputs['Base Color'].default_value = (*rgb, 1); bsdf.inputs['Roughness'].default_value = 0.5
    ob.data.materials.append(mat)
    ob.parent = char; ob.parent_type = 'BONE'; ob.parent_bone = 'mixamorig:' + side + 'Hand'
    bpy.context.view_layer.update()
    R = Matrix((x, a, z)).transposed()
    ob.matrix_world = Matrix.Translation(base + a * (L / 2)) @ R.to_4x4() @ Matrix.Diagonal((0.035, L, 0.008, 1))
    return ob
sc.frame_set(f0)
blade_obs = [(key, attach_blade(side, L, rgb)) for key, side, L, rgb in BLADES]
def blades_now():
    out = {}
    for key, ob in blade_obs:
        m = ob.matrix_world
        fa = char.matrix_world @ char.pose.bones['mixamorig:' + key.capitalize() + 'ForeArm'].matrix
        r = fa.to_3x3(); r = Matrix([c.normalized() for c in r.col]).transposed()
        out[key] = {'base': list(m @ Vector((0, -0.5, 0))), 'tip': list(m @ Vector((0, 0.5, 0))),
                    'forearm_rot': [list(row) for row in r]}
    return out

frames, blade_truth = [], []
for f in range(f0, f1 + 1):
    sc.frame_set(f)
    frames.append(joints_now())
    blade_truth.append(blades_now())

# ---------------------------------------------------------------- kamera: bütün hareket kadraja girsin
pts = [p for J in frames for p in J.values()] + [Vector(b[k]) for B in blade_truth for b in B.values() for k in ('tip',)]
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
while d < 100.0:
    place(d)
    uv = [world_to_camera_view(sc, cam, p) for p in pts]
    if all(v.z > 0 and 0.07 < v.x < 0.93 and 0.07 < v.y < 0.93 for v in uv): break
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
    'frames': [{'frame': f0 + i, 'file': f'{f0 + i:05d}.png', 'joints': {k: list(v) for k, v in J.items()},
                **({'blades': blade_truth[i]} if BLADES else {})} for i, J in enumerate(frames)],
}, open(OUT / 'truth.json', 'w'), indent=1)
print(f'KUKLA truth: {len(frames)} kare, kamera {d:.1f} m, {OUT}')
