"""kukla — kuklanın elindeki bıçak: kuklacının el kemiği (ön kolu izler) bıçağı nereye tutuyor, gerçeğe göre.

  Blender -b --factory-startup -P blender/blade_puppet.py -- --char <karakter.fbx> --clip <asıl klip.fbx>
      --truth-src <render_truth --blades klasörü> --dir <ölçüm klasörü: truth.json> --puppet <kukla klasörü> --fps <video fps>

Bıçağın el kemiğine göre duruşu gerçeğin ilk karesinden alınır (render_truth.py bıçağı el kemiğine bağlar); kuklanın
el kemiği her karede bu duruşla bıçak yönüne çevrilir. Kukla dünyası gerçeğin dünyasına eklemlerle tek dönüşle
oturtulur (compare_rot.py gibi). blade3d.py'nin yön hatasıyla aynı karelerde karşılaştırılır: bıçağı videodan izlemek
mi, eli ön kola bağlamak mı gerçeğe yakın.
"""
import bpy, sys, json, math, re
import numpy as np
from pathlib import Path

A = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else []
def arg(k, d=None): return A[A.index(k) + 1] if k in A else d
CHAR, CLIP, SRC, DIR, PUP = (Path(arg(k)) for k in ('--char', '--clip', '--truth-src', '--dir', '--puppet'))
FPS = float(arg('--fps'))
SIDE = {'sag': 'Right', 'sol': 'Left'}
JOINTS = {'leftShoulder': 'LeftArm', 'leftElbow': 'LeftForeArm', 'leftWrist': 'LeftHand', 'rightShoulder': 'RightArm',
          'rightElbow': 'RightForeArm', 'rightWrist': 'RightHand', 'leftHip': 'LeftUpLeg', 'leftKnee': 'LeftLeg',
          'leftAnkle': 'LeftFoot', 'rightHip': 'RightUpLeg', 'rightKnee': 'RightLeg', 'rightAnkle': 'RightFoot'}

bpy.ops.object.select_all(action='SELECT'); bpy.ops.object.delete(use_global=False)
sc = bpy.context.scene
def import_fbx(path):
    before = set(bpy.data.objects)
    bpy.ops.import_scene.fbx(filepath=str(path), automatic_bone_orientation=False, ignore_leaf_bones=True)
    new = [o for o in bpy.data.objects if o not in before]
    return next(o for o in new if o.type == 'ARMATURE'), new
def fcurves(act):
    if hasattr(act, 'layers') and act.layers:
        for layer in act.layers:
            for strip in layer.strips:
                for cb in strip.channelbags: yield from cb.fcurves
    else: yield from act.fcurves
def hand_rot(arm, side):
    m = np.array(arm.matrix_world) @ np.array(arm.pose.bones[f'mixamorig:{side}Hand'].matrix)
    r = m[:3, :3]; return r / np.linalg.norm(r, axis=0)

# 1. bıçağın el kemiğine göre yönü: gerçeğin ilk karesi (render_truth.py ile aynı kurulum)
char, _ = import_fbx(CHAR)
clip, new = import_fbx(CLIP)
act = clip.animation_data.action
char.animation_data_create(); char.animation_data.action = act
if act.slots: char.animation_data.action_slot = act.slots[0]
for o in new: bpy.data.objects.remove(o, do_unlink=True)
t0 = json.load(open(SRC / 'truth.json'))['frames'][0]
sc.frame_set(t0['frame'])
local = {}
for name, side in SIDE.items():
    b = t0['blades'][side.lower()]; d = np.array(b['tip']) - np.array(b['base']); d /= np.linalg.norm(d)
    local[name] = hand_rot(char, side).T @ d
bpy.data.objects.remove(char, do_unlink=True)

# 2. kukla: karakter, kukla klibinin iskeletini dünya uzayında kopyalar; ilk anahtar = ilk kukla karesi
char, _ = import_fbx(CHAR)
pup, new = import_fbx(PUP / 'kukla.fbx')
for o in new:
    if o is not pup: bpy.data.objects.remove(o, do_unlink=True)
act = pup.animation_data.action
keys = [k.co.x for fc in fcurves(act) for k in fc.keyframe_points]
shift = 1 - min(keys)
for fc in fcurves(act):
    for k in fc.keyframe_points: k.co.x += shift; k.handle_left.x += shift; k.handle_right.x += shift
for pb in char.pose.bones:
    if pb.name in pup.pose.bones:
        c = pb.constraints.new('COPY_TRANSFORMS'); c.target = pup; c.subtarget = pb.name
kframes = json.load(open(PUP / 'kukla.json'))['frames']
files = [f['file'] for f in kframes]
def frame_num(name, fallback):
    m = re.search(r'(\d+)$', Path(name).stem)
    return int(m.group(1)) if m else fallback
if kframes and all('time_s' in f for f in kframes):
    T = np.array([float(f['time_s']) for f in kframes])
else:
    T = np.array([(frame_num(f, i + 1) - 1) / FPS for i, f in enumerate(files)])
truth = {f['file']: f for f in json.load(open(DIR / 'truth.json'))['frames']}
PJ, TJ, PB, TB = [], [], {n: [] for n in SIDE}, {n: [] for n in SIDE}
used = []
for f, t in zip(files, T):
    if f not in truth: continue
    fr = 1 + (t - T[0]) * 30
    sc.frame_set(int(fr), subframe=fr - int(fr))
    mw = np.array(char.matrix_world)
    pj = np.array([(mw @ np.r_[np.array(char.pose.bones['mixamorig:' + b].head), 1])[:3] for b in JOINTS.values()])
    tj = np.array([truth[f]['joints'][j] for j in JOINTS])
    PJ.append(pj - pj[[6, 9]].mean(0)); TJ.append(tj - tj[[6, 9]].mean(0))
    for name, side in SIDE.items():
        PB[name].append(hand_rot(char, side) @ local[name])
        tb = truth[f]['blades'][side.lower()]; d = np.array(tb['tip']) - np.array(tb['base']); TB[name].append(d / np.linalg.norm(d))
    used.append(f)
X, Y = np.concatenate(PJ), np.concatenate(TJ)
U, S, Wt = np.linalg.svd(X.T @ Y); G = Wt.T @ np.diag([1, 1, np.sign(np.linalg.det(Wt.T @ U.T))]) @ U.T
print(f"KUKLA kuklanın bıçağı: {len(used)} kare, {PUP}")
for name in SIDE:
    e = np.degrees(np.arccos(np.clip((np.array(PB[name]) @ G.T * np.array(TB[name])).sum(1), -1, 1)))
    print(f"  {name}: el ön kolu izlerken bıçak yön hatası ort {e.mean():.1f}° medyan {np.median(e):.1f}° %90 {np.percentile(e, 90):.1f}°")
