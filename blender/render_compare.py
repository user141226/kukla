"""kukla — iki klibi aynı karakterle, aynı sahnede yan yana çizer (gözle karşılaştırma).

  Blender -b --factory-startup -P blender/render_compare.py -- --char <karakter.fbx> --a <klip A.fbx> --b <klip B.fbx>
      --out <klasör> [--azim 30] [--labels "Asıl,Kukla"] [--res 960x540] [--tint-b r,g,b | none] [--sword 1.10]

İki klip de ilk anahtarı sahnenin 1. karesine gelecek şekilde kaydırılır (Blender FBX'i geri yüklerken kuklanın
klibini bir kare geç başlatır). Karakter, klibin kendi iskeletini dünya uzayında kopyalar. B, ilk karede A'yla aynı yöne bakacak şekilde döndürülür ve kameradan bakınca A'nın sağına konur.
--azim: kamera açısı, 0 = A'nın ilk karedeki önünden, 90 = sağından. B'nin zırhı renkle ayrılır (varsayılan mavimsi);
ilk karede ikisinin görüntüdeki yeri yazdırılır. --sword: iki karakterin sağ eline Duellum'un tutuşuyla (bıçak ekseni
el → orta parmak kökü, kabza elden 3 cm ileride) verilen boyda parlak bir kılıç çubuğu; saplamada ucun hattı görünsün.
Çıktı: <out>/frames/00001.png ... (video.py encode ile mp4'e çevrilir).
"""
import bpy, sys, math
import numpy as np
from pathlib import Path
from mathutils import Vector, Matrix
from bpy_extras.object_utils import world_to_camera_view

A = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else []
def arg(k, d=None): return A[A.index(k) + 1] if k in A else d
CHAR, CA, CB, OUT = Path(arg('--char')), Path(arg('--a')), Path(arg('--b')), Path(arg('--out'))
AZIM = math.radians(float(arg('--azim', 30)))
LABELS = arg('--labels', 'A,B').split(',')
TINT_B = tuple(float(v) for v in arg('--tint-b', '0.55,0.75,1.4').split(',')) if arg('--tint-b') != 'none' else None
RW, RH = (int(v) for v in arg('--res', '960x540').split('x'))
SWORD = float(arg('--sword', 0))
GAP = 1.6   # iki karakter arası, metre
OUT.mkdir(parents=True, exist_ok=True)

bpy.ops.object.select_all(action='SELECT'); bpy.ops.object.delete(use_global=False)
sc = bpy.context.scene; sc.render.fps = 30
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
    """Karakter + klibin kendi iskeleti; karakterin kemikleri klip iskeletini dünya uzayında kopyalar (klip FBX'inin
    kemik eksenleri karakterinkinden farklı olabilir: kuklanın FBX'i geri yüklenince öyle; eylemi doğrudan karaktere
    takmak pozu bozar)."""
    char, _ = import_fbx(CHAR)
    clip, new = import_fbx(clip_path)
    for o in new:
        if o is not clip: bpy.data.objects.remove(o, do_unlink=True)
    clip.hide_render = True
    act = clip.animation_data.action
    keys = [k.co.x for fc in fcurves(act) for k in fc.keyframe_points]
    shift = 1 - min(keys)                                 # ilk anahtar → sahnenin 1. karesi
    for fc in fcurves(act):
        for k in fc.keyframe_points:
            k.co.x += shift; k.handle_left.x += shift; k.handle_right.x += shift
    for pb in char.pose.bones:
        if pb.name in clip.pose.bones:
            c = pb.constraints.new('COPY_TRANSFORMS'); c.target = clip; c.subtarget = pb.name
    return char, clip, int(round(max(keys) - min(keys))) + 1
(ca, _, na), (cb, clip_b, nb) = dress(CA), dress(CB)
N = max(na, nb); sc.frame_start, sc.frame_end = 1, N
def head(arm, n): return arm.matrix_world @ arm.pose.bones['mixamorig:' + n].head
def facing(arm):
    r = head(arm, 'RightUpLeg') - head(arm, 'LeftUpLeg'); r.z = 0; r.normalize()
    return Vector((0, 0, 1)).cross(r), r, (head(arm, 'RightUpLeg') + head(arm, 'LeftUpLeg')) / 2
sc.frame_set(1)
fa, ra, pa = facing(ca); fb, _, pb = facing(cb)
yaw = math.atan2(fa.y, fa.x) - math.atan2(fb.y, fb.x)
target = pa + (fa * math.sin(AZIM) - ra * math.cos(AZIM)) * GAP; target.z = 0   # kameradan bakınca A'nın sağında
M = Matrix.Translation((target.x, target.y, 0)) @ Matrix.Rotation(yaw, 4, 'Z') @ Matrix.Translation((-pb.x, -pb.y, 0))
place = bpy.data.objects.new('B_yer', None); sc.collection.objects.link(place)   # klip iskeletinin kendi nesne
place.matrix_world = M                                  # dönüşümü de anahtarlı; taşımayı üst nesne yapar
clip_b.parent = place; clip_b.matrix_parent_inverse = Matrix.Identity(4)
bpy.context.view_layer.update()

def tip(arm):
    h, m = head(arm, 'RightHand'), head(arm, 'RightHandMiddle1'); return h + (m - h).normalized() * (0.03 + SWORD)
if SWORD:
    sm_ = bpy.data.materials.new('Kilic'); sm_.use_nodes = True; bs = sm_.node_tree.nodes['Principled BSDF']
    bs.inputs['Base Color'].default_value = (1.0, 0.35, 0.05, 1); bs.inputs['Emission Color'].default_value = (1.0, 0.35, 0.05, 1)
    bs.inputs['Emission Strength'].default_value = 1.5
    for arm in (ca, cb):                                    # el kemiğine bağlı çubuk; yerel z = bıçak ekseni
        h, m = head(arm, 'RightHand'), head(arm, 'RightHandMiddle1'); d = (m - h).normalized()
        bpy.ops.mesh.primitive_cube_add(size=1); sw = bpy.context.active_object; sw.name = 'Kilic'
        sw.data.materials.append(sm_)
        x = (Vector((0, 0, 1)) if abs(d.z) < 0.9 else Vector((0, 1, 0))).cross(d).normalized(); y = d.cross(x)
        Mw = Matrix((x, y, d)).transposed().to_4x4() @ Matrix.Diagonal((0.03, 0.012, SWORD, 1)); Mw.translation = h + d * (0.03 + SWORD / 2)
        sw.parent = arm; sw.parent_type = 'BONE'; sw.parent_bone = 'mixamorig:RightHand'
        bpy.context.view_layer.update(); sw.matrix_world = Mw
pts = []
for f in range(1, N + 1):
    sc.frame_set(f)
    for arm in (ca, cb):
        pts += [head(arm, n) for n in ('Head', 'LeftHand', 'RightHand', 'LeftFoot', 'RightFoot', 'Hips')] + ([tip(arm)] if SWORD else [])
mid = sum(pts, Vector()) / len(pts); mid.z = 0.95
cam = bpy.data.objects.new('Cam', bpy.data.cameras.new('Cam')); sc.collection.objects.link(cam); sc.camera = cam
cam.data.lens = 35
sc.render.resolution_x, sc.render.resolution_y = RW, RH
direction = fa * math.cos(AZIM) + ra * math.sin(AZIM)
d = 3.0
while d < 100.0:
    cam.location = mid + direction * d + Vector((0, 0, 0.4))
    cam.rotation_euler = (mid - cam.location).to_track_quat('-Z', 'Y').to_euler()
    bpy.context.view_layer.update()
    if all(v.z > 0 and 0.04 < v.x < 0.96 and 0.05 < v.y < 0.95 for v in (world_to_camera_view(sc, cam, p) for p in pts)): break
    d += 0.1

def tint(arm, rgb):
    """Karakterin malzemelerini kopyalayıp taban rengini rgb ile çarpar (hangi karakterin hangisi olduğu görünsün)."""
    for o in bpy.data.objects:
        if o.type != 'MESH' or o.parent != arm: continue
        for slot in o.material_slots:
            if not slot.material or not slot.material.use_nodes: continue
            m = slot.material.copy(); slot.material = m; nt = m.node_tree
            bsdf = next((n for n in nt.nodes if n.type == 'BSDF_PRINCIPLED'), None)
            if bsdf is None: continue
            inp = bsdf.inputs['Base Color']
            mix = nt.nodes.new('ShaderNodeMix'); mix.data_type = 'RGBA'; mix.blend_type = 'MULTIPLY'
            mix.inputs['Factor'].default_value = 1.0; mix.inputs['B'].default_value = (*rgb, 1)
            if inp.links: nt.links.new(inp.links[0].from_socket, mix.inputs['A'])
            else: mix.inputs['A'].default_value = inp.default_value
            nt.links.new(mix.outputs['Result'], inp)
if TINT_B: tint(cb, TINT_B); print("KUKLA renk: " + str(sum(1 for o in bpy.data.objects if o.type == "MESH" and o.parent == cb)) + " parça")
sc.frame_set(1)
side = {n: world_to_camera_view(sc, cam, facing(a)[2]).x for n, a in ((LABELS[0], ca), (LABELS[1], cb))}
print('KUKLA karşılaştırma yerleşimi (ilk kare, görüntüde x): ' + ', '.join(f'{k} {v:.2f}' for k, v in side.items()))

world = bpy.data.worlds.new('W'); sc.world = world; world.use_nodes = True
world.node_tree.nodes['Background'].inputs[0].default_value = (0.35, 0.37, 0.4, 1)
sun = bpy.data.objects.new('Sun', bpy.data.lights.new('Sun', 'SUN')); sc.collection.objects.link(sun)
sun.data.energy = 3.0   # ışık kameranın arkasından, biraz yandan ve yukarıdan
side_dir = Vector((0, 0, 1)).cross(direction).normalized()
sun.rotation_euler = (-(direction + Vector((0, 0, 1.3))) + side_dir * 0.5).normalized().to_track_quat('-Z', 'Y').to_euler()
bpy.ops.mesh.primitive_plane_add(size=40, location=(mid.x, mid.y, 0))
fm = bpy.data.materials.new('Floor'); fm.use_nodes = True
fm.node_tree.nodes['Principled BSDF'].inputs['Base Color'].default_value = (0.25, 0.23, 0.2, 1)
bpy.context.active_object.data.materials.append(fm)
sc.render.engine = 'BLENDER_EEVEE'; sc.eevee.taa_render_samples = 16
sc.view_settings.view_transform = 'Standard'
sc.render.image_settings.file_format = 'PNG'
sc.render.filepath = str(OUT / 'frames' / '#####')
bpy.ops.render.render(animation=True)
print(f'KUKLA karşılaştırma: {N} kare ({na} / {nb}), kamera {d:.1f} m → {OUT}')
