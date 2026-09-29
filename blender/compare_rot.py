"""kukla — iki klibin kemik dönüşlerini karşılaştırır: yön ve kemiğin kendi ekseni etrafındaki dönüş (burulma).

  Blender -b --factory-startup -P blender/compare_rot.py -- --char <karakter.fbx> --a <asıl.fbx> --b <kukla.fbx>

compare.py yalnız eklem konumlarından kemik yönünü ölçer; burulmayı görmez. Burada iki klip de karaktere giydirilir
(karakterin kemikleri klibin kendi iskeletini dünya uzayında kopyalar; render_compare.py ile aynı), ilk anahtarları
hizalanır, tek bir genel dönüşle (Umeyama, kemik başları) üst üste getirilir ve kemik başına fark ölçülür.
"""
import bpy, sys, math
import numpy as np
from pathlib import Path

A = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else []
def arg(k, d=None): return A[A.index(k) + 1] if k in A else d
CHAR, CA, CB = Path(arg('--char')), Path(arg('--a')), Path(arg('--b'))
BONES = ['Hips', 'Spine2', 'Head', 'LeftArm', 'LeftForeArm', 'LeftHand', 'RightArm', 'RightForeArm', 'RightHand',
         'LeftUpLeg', 'LeftLeg', 'LeftFoot', 'RightUpLeg', 'RightLeg', 'RightFoot']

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
def dress(clip_path):
    char, _ = import_fbx(CHAR)
    clip, new = import_fbx(clip_path)
    for o in new:
        if o is not clip: bpy.data.objects.remove(o, do_unlink=True)
    act = clip.animation_data.action
    keys = [k.co.x for fc in fcurves(act) for k in fc.keyframe_points]
    shift = 1 - min(keys)
    for fc in fcurves(act):
        for k in fc.keyframe_points:
            k.co.x += shift; k.handle_left.x += shift; k.handle_right.x += shift
    for pb in char.pose.bones:
        if pb.name in clip.pose.bones:
            c = pb.constraints.new('COPY_TRANSFORMS'); c.target = clip; c.subtarget = pb.name
    return char, int(round(max(keys) - min(keys))) + 1
(ca, na), (cb, nb) = dress(CA), dress(CB)
def grab(arm):
    R, P = [], []
    for b in BONES:
        m = np.array(arm.matrix_world) @ np.array(arm.pose.bones['mixamorig:' + b].matrix)
        r = m[:3, :3]; R.append(r / np.linalg.norm(r, axis=0)); P.append(m[:3, 3])
    return np.array(R), np.array(P)
RA, PA, RB, PB = [], [], [], []
for f in range(1, min(na, nb) + 1):
    sc.frame_set(f)
    r, p = grab(ca); RA.append(r); PA.append(p)
    r, p = grab(cb); RB.append(r); PB.append(p)
RA, PA, RB, PB = map(np.array, (RA, PA, RB, PB))
X = (PA - PA[:, :1]).reshape(-1, 3); Y = (PB - PB[:, :1]).reshape(-1, 3)
U, S, Wt = np.linalg.svd(X.T @ Y); D = np.diag([1, 1, np.sign(np.linalg.det(Wt.T @ U.T))]); G = Wt.T @ D @ U.T   # Y ≈ G X
print(f"KUKLA dönüş karşılaştırması: {min(na, nb)} kare (A {na}, B {nb})")
print(f"{'kemik':<14}{'toplam ort':>11}{'medyan':>8}{'yön ort':>9}{'burulma ort':>13}{'medyan':>8}")
for i, b in enumerate(BONES):
    Ra, Rb = G @ RA[:, i], RB[:, i]
    d = np.swapaxes(Ra, -1, -2) @ Rb
    tot = np.degrees(np.arccos(np.clip((np.trace(d, axis1=-2, axis2=-1) - 1) / 2, -1, 1)))
    ax = np.degrees(np.arccos(np.clip((Ra[:, :, 1] * Rb[:, :, 1]).sum(-1), -1, 1)))
    tw = np.degrees(np.abs(np.arctan2(d[:, 0, 2] - d[:, 2, 0], d[:, 0, 0] + d[:, 2, 2])))   # y (kemik) ekseni etrafı
    print(f"{b:<14}{tot.mean():11.1f}{np.median(tot):8.1f}{ax.mean():9.1f}{tw.mean():13.1f}{np.median(tw):8.1f}")
