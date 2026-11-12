"""kukla — oyunda doğrulama, Blender tarafı: bir klibin (FBX) eklem konumları, oyun çerçevesinde.

  Blender -b --factory-startup -P blender/unity_ref.py -- <klip.fbx> <çıktı.json>

Unity'deki KuklaVerifyRun'ın yazdığı kemiklerin aynısı, 30 fps tam karelerde. Oyun çerçevesi: x sağ, y ileri, z yukarı
(Blender dünyasında karakterin sağı -X, ileri -Y). Kılıç ucu yazılmaz; unity_compare.py elden ve bıçak ekseninden
(el → orta parmak kökü), Unity'de ölçülen bıçak boyuyla kurar.
"""
import bpy, sys, json
from pathlib import Path

A = sys.argv[sys.argv.index('--') + 1:]
SRC, OUT = Path(A[0]), Path(A[1])
MAP = {'Hips': 'Hips', 'Head': 'Head', 'LeftUpperArm': 'LeftArm', 'LeftLowerArm': 'LeftForeArm', 'LeftHand': 'LeftHand',
       'RightUpperArm': 'RightArm', 'RightLowerArm': 'RightForeArm', 'RightHand': 'RightHand', 'RightMiddleProximal': 'RightHandMiddle1',
       'LeftUpperLeg': 'LeftUpLeg', 'LeftLowerLeg': 'LeftLeg', 'LeftFoot': 'LeftFoot',
       'RightUpperLeg': 'RightUpLeg', 'RightLowerLeg': 'RightLeg', 'RightFoot': 'RightFoot'}
bpy.ops.object.select_all(action='SELECT'); bpy.ops.object.delete(use_global=False)
bpy.ops.import_scene.fbx(filepath=str(SRC), automatic_bone_orientation=False, ignore_leaf_bones=True)
arm = next(o for o in bpy.data.objects if o.type == 'ARMATURE')
f0, f1 = (int(round(v)) for v in arm.animation_data.action.frame_range)
sc = bpy.context.scene; frames = []
for f in range(f0, f1 + 1):
    sc.frame_set(f); fr = {}
    for u, b in MAP.items():
        p = arm.matrix_world @ arm.pose.bones['mixamorig:' + b].head; fr[u] = [-p.x, -p.y, p.z]
    frames.append(fr)
json.dump({'clip': SRC.name, 'fps': 30, 'frames': frames}, open(OUT, 'w'))
print(f'KUKLA unity_ref: {len(frames)} kare → {OUT}')
