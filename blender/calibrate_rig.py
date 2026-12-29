"""kukla — iskelet ayarı: Mixamo kliplerinden dirsek ve diz bükülme ekseninin kemiklerin kendi uzayındaki yönü.

  Blender -b --factory-startup -P blender/calibrate_rig.py -- --char <karakter.fbx> --out <rig_calib.json> <klip.fbx> ...

Nokta verisi kemiğin kendi ekseni etrafındaki dönüşünü (burulma) vermez; kuklacı onu bükülme düzleminden kurar
(puppet.py). Bunun için bükülme düzleminin normali n = (üst uzuv × alt uzuv) üst ve alt kemiğin yerel x–z düzleminde
hangi açıda duruyor, bilinmeli. Burada mocap kliplerinin (uzuv 25°'den çok büküldüğü karelerde) açı ortalaması ve
yayılımı ölçülür. Test klibi burada kullanılmamalı.
Çıktı: {Left/Right Arm/Leg: {upper_deg, lower_deg, upper_spread_deg, lower_spread_deg, frames}}.
"""
import bpy, sys, json, math
import numpy as np
from pathlib import Path

A = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else []
def arg(k, d=None): return A[A.index(k) + 1] if k in A else d
CHAR, OUT = Path(arg('--char')), Path(arg('--out'))
CLIPS = [Path(a) for a in A if a.endswith('.fbx') and a != arg('--char')]
LIMBS = {'LeftArm': ('LeftArm', 'LeftForeArm', 'LeftHand'), 'RightArm': ('RightArm', 'RightForeArm', 'RightHand'),
         'LeftLeg': ('LeftUpLeg', 'LeftLeg', 'LeftFoot'), 'RightLeg': ('RightUpLeg', 'RightLeg', 'RightFoot')}
MIN_BEND = math.sin(math.radians(25))

def import_fbx(path):
    before = set(bpy.data.objects)
    bpy.ops.import_scene.fbx(filepath=str(path), automatic_bone_orientation=False, ignore_leaf_bones=True)
    new = [o for o in bpy.data.objects if o not in before]
    return next(o for o in new if o.type == 'ARMATURE'), new
bpy.ops.object.select_all(action='SELECT'); bpy.ops.object.delete(use_global=False)
char, _ = import_fbx(CHAR)
char.animation_data_create()
sc = bpy.context.scene
ang = {k: ([], []) for k in LIMBS}
for clip_path in CLIPS:
    clip, new = import_fbx(clip_path)
    act = clip.animation_data.action
    char.animation_data.action = act
    if act.slots: char.animation_data.action_slot = act.slots[0]
    for o in new: bpy.data.objects.remove(o, do_unlink=True)
    f0, f1 = (int(round(v)) for v in act.frame_range)
    for f in range(f0, f1 + 1):
        sc.frame_set(f)
        pb = lambda n: char.pose.bones['mixamorig:' + n]
        for k, (a, b, c) in LIMBS.items():
            pa, pbb, pc = (np.array(pb(n).head) for n in (a, b, c))
            u, w = pbb - pa, pc - pbb
            n = np.cross(u, w)
            if np.linalg.norm(n) / (np.linalg.norm(u) * np.linalg.norm(w)) < MIN_BEND: continue
            for bone, store in ((a, ang[k][0]), (b, ang[k][1])):
                R = np.array(pb(bone).matrix)[:3, :3]; R = R / np.linalg.norm(R, axis=0)
                nl = R.T @ n
                store.append(math.atan2(nl[2], nl[0]))   # yerel x'ten z'ye, y (kemik) ekseni etrafında
def circ(a):
    if not a: return 0.0, 0.0
    a = np.array(a); sm, cm = float(np.sin(a).mean()), float(np.cos(a).mean())
    m = math.atan2(sm, cm); r = min(1.0, max(math.hypot(sm, cm), 1e-9))
    return math.degrees(m), math.degrees(math.sqrt(-2 * math.log(r)))
out = {}
for k, (up, lo) in ang.items():
    (mu, su), (ml, sl) = circ(up), circ(lo)
    out[k] = {'upper_deg': mu, 'lower_deg': ml, 'upper_spread_deg': su, 'lower_spread_deg': sl, 'frames': len(up)}
    print(f"KUKLA rig {k}: üst {mu:6.1f}° (yayılım {su:4.1f}°), alt {ml:6.1f}° (yayılım {sl:4.1f}°), {len(up)} kare")
json.dump({'char': str(CHAR), 'clips': [c.name for c in CLIPS], 'limbs': out}, open(OUT, 'w'), indent=1)
