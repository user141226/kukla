"""kukla — kuklacı: 3D eklem noktalarından (triangulate.py → tri.json) Mixamo iskeletine animasyon klibi.

  Blender -b --factory-startup -P blender/puppet.py -- --char <karakter.fbx> --points <klasör>/tri.json --fps <video fps>
      --out <klasör> [--sigma <kare>] [--rig-calib rig_calib.json] [--foot-lock]

Gerçek kullanılmaz; <points> klasöründe truth.json varsa yalnız ölçüm için çıktı klasörüne kopyalanır.
1. Zemin ve yön: yere basan ayak bileklerine düzlem oturtulur (zıplayan kareler dışarıda kalır), yukarı = düzlem
   normali. İlk karede kalçanın önü Duellum'un önüne (-Y) döndürülür, kökün izdüşümü orijine konur. Ölçek: bacak boyu
   karakterin bacak boyuna eşitlenir (kemik açısını etkilemez).
2. Kemik dönüşleri, her kemik için "şimdiki çerçeve × dinlenme çerçevesinin tersi × dinlenme dönüşü":
   - Kalça: kalça hattı + omurga (kalça ortası → omuz ortası). Göğüs: omuz hattı + omurga. Aradaki dönüş Spine,
     Spine1, Spine2'ye eşit dağıtılır.
   - Kol, bacak: kemik yönü eklemlerden; kemiğin kendi ekseni etrafındaki dönüşü bükülme düzleminden (dirsek öne,
     diz arkaya bükülür; dinlenme pozundaki düz uzuv bu kuralla eşlenir). Uzuv düze yakınken (<10°) bükülme düzlemi
     belirsizdir; gövdenin önünden türeyen varsayılan düzleme geçilir (10–25° arası karışım). Bükülme ekseninin
     kemiğin kendi uzayındaki açısı --rig-calib ile Mixamo kliplerinden ölçülmüş olarak verilir (calibrate_rig.py).
   - Ayak: yere paralel, dizin baktığı yöne döner. El, baş, köprücük kemiği, parmaklar: üst kemiği izler (veri yok).
   - --foot-lock: yere basan ayak (ayak bileği yavaş ve alçakta) basış boyunca kaymaz; diz IK ile yeniden kurulur.
3. Anahtarlar videonun zamanında (kare 1 + t·30), dışa aktarma 30 fps; FBX ayarları Duellum'un klip hattıyla aynı.
Çıktı: <out>/kukla.fbx, <out>/kukla.json (compare.py biçimi, kaynak 'kukla'), <out>/puppet.json (ayarlar, ölçek).
"""
import bpy, sys, json, math, shutil
import numpy as np
from pathlib import Path
from mathutils import Matrix

A = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else []
def arg(k, d=None): return A[A.index(k) + 1] if k in A else d
CHAR, PTS, OUT = Path(arg('--char')), Path(arg('--points')), Path(arg('--out'))
FPS, SIGMA = float(arg('--fps')), float(arg('--sigma', 0))
CALIB = json.load(open(arg('--rig-calib')))['limbs'] if arg('--rig-calib') else None
FOOT_LOCK = '--foot-lock' in A
LOCK_V, LOCK_H, LOCK_MIN, LOCK_RAMP = 0.35, 0.10, 0.1, 0.1   # m/s, m (ayak bileği, zeminin üstü), s, s
OUT.mkdir(parents=True, exist_ok=True)
NAMES = ['leftShoulder', 'leftElbow', 'leftWrist', 'rightShoulder', 'rightElbow', 'rightWrist',
         'leftHip', 'leftKnee', 'leftAnkle', 'rightHip', 'rightKnee', 'rightAnkle']
BONE_OF = {'leftShoulder': 'LeftArm', 'leftElbow': 'LeftForeArm', 'leftWrist': 'LeftHand',
           'rightShoulder': 'RightArm', 'rightElbow': 'RightForeArm', 'rightWrist': 'RightHand',
           'leftHip': 'LeftUpLeg', 'leftKnee': 'LeftLeg', 'leftAnkle': 'LeftFoot',
           'rightHip': 'RightUpLeg', 'rightKnee': 'RightLeg', 'rightAnkle': 'RightFoot'}
BLEND_LO, BLEND_HI = math.sin(math.radians(10)), math.sin(math.radians(25))

def unit(v): return v / np.linalg.norm(v, axis=-1, keepdims=True)
def frame(d, n):
    """Sütunları d, n'nin d'ye dik kısmı ve d × n olan dik çerçeve."""
    e1 = unit(d); e2 = unit(n - (n @ e1) * e1); return np.c_[e1, e2, np.cross(e1, e2)]
def rot_log(R):
    th = math.acos(np.clip((np.trace(R) - 1) / 2, -1, 1))
    if th < 1e-9: return np.zeros(3)
    return th / (2 * math.sin(th)) * np.array([R[2, 1] - R[1, 2], R[0, 2] - R[2, 0], R[1, 0] - R[0, 1]])
def rot_exp(r):
    th = np.linalg.norm(r)
    if th < 1e-12: return np.eye(3)
    k = r / th; K = np.array([[0, -k[2], k[1]], [k[2], 0, -k[0]], [-k[1], k[0], 0]])
    return np.eye(3) + math.sin(th) * K + (1 - math.cos(th)) * K @ K

# 1. noktalar -------------------------------------------------------------------------------------------------------
frames = json.load(open(PTS))['frames']
FILES = [f['file'] for f in frames]
T = np.array([(int(Path(f).stem) - 1) / FPS for f in FILES])
P = np.array([[np.array(f['joints'][j]['pos'][12:15]) for j in NAMES] for f in frames])   # (kare, eklem, 3)
if SIGMA > 0:   # Gauss zaman süzgeci; eksik karelere dayanıklı (ağırlık zamana göre)
    W = np.exp(-0.5 * ((T[:, None] - T[None]) * FPS / SIGMA) ** 2); W /= W.sum(1, keepdims=True)
    P = np.einsum('ik,kjc->ijc', W, P)
J = {n: P[:, i] for i, n in enumerate(NAMES)}
mid = lambda a, b: (J[a] + J[b]) / 2
root = mid('leftHip', 'rightHip')

# zemin: her karede alttaki ayak bileği; en alttaki %70'e düzlem (zıplama dışarıda)
up = unit(np.median(unit(mid('leftShoulder', 'rightShoulder') - root), axis=0))   # başlangıç: omurga yönü
for _ in range(4):
    low = np.where(((J['leftAnkle'] - J['rightAnkle']) @ up < 0)[:, None], J['leftAnkle'], J['rightAnkle'])
    r = low @ up
    keep = r <= np.percentile(r, 70)
    c = low[keep].mean(0); n = np.linalg.svd(low[keep] - c)[2][-1]
    up = n if n @ up > 0 else -n
ankle_level = np.median(low[keep] @ up)
right0 = unit((J['rightHip'][:3] - J['leftHip'][:3]).mean(0))
fwd0 = unit(np.cross(up, right0)); fwd0 = unit(fwd0 - (fwd0 @ up) * up)
Rw = np.stack([np.cross(up, fwd0), -fwd0, up])            # satırlar: dünya x (sol), y (arka), z (yukarı)
origin = root[0] - (root[0] @ up - ankle_level) * up
Pw = (P - origin) @ Rw.T                                  # dünya, metre; z = ayak bileği düzleminden yükseklik

# 2. karakter -------------------------------------------------------------------------------------------------------
bpy.ops.object.select_all(action='SELECT'); bpy.ops.object.delete(use_global=False)
bpy.ops.import_scene.fbx(filepath=str(CHAR), automatic_bone_orientation=False, ignore_leaf_bones=True)
arm = next(o for o in bpy.data.objects if o.type == 'ARMATURE')
MW = np.array(arm.matrix_world); MWi = np.linalg.inv(MW)
REST = {b.name: np.array(b.matrix_local) for b in arm.data.bones}
H = lambda n: np.array(arm.data.bones['mixamorig:' + n].head_local)
RJ = {j: H(b) for j, b in BONE_OF.items()}                # dinlenme eklemleri, iskelet uzayı
def world(p): return p @ MW[:3, :3].T + MW[:3, 3]
leg = lambda D: (np.linalg.norm(D['leftHip'] - D['leftKnee'], axis=-1) + np.linalg.norm(D['leftKnee'] - D['leftAnkle'], axis=-1)
                 + np.linalg.norm(D['rightHip'] - D['rightKnee'], axis=-1) + np.linalg.norm(D['rightKnee'] - D['rightAnkle'], axis=-1)) / 2
rig_leg = leg({j: world(p) for j, p in RJ.items()})
scale = rig_leg / np.median(leg({n: Pw[:, i] for i, n in enumerate(NAMES)}))
rig_ankle_z = (world(RJ['leftAnkle'])[2] + world(RJ['rightAnkle'])[2]) / 2
Pw = Pw * scale + np.array([0, 0, rig_ankle_z])           # ayak bileği düzlemi karakterin ayak bileği yüksekliğinde
Pa = (Pw - MW[:3, 3]) @ MWi[:3, :3].T                     # iskelet uzayı
D = {n: Pa[:, i] for i, n in enumerate(NAMES)}

UPA = unit(MWi[:3, :3] @ np.array([0, 0, 1.0]))           # iskelet uzayında yukarı
def body(Dd, part):
    """Kalça ('Hip') ya da göğüs ('Shoulder') çerçevesi: sağ hat + omurga; ayrıca önü (yukarı × sağ)."""
    right = Dd['right' + part] - Dd['left' + part]
    spine = (Dd['leftShoulder'] + Dd['rightShoulder']) / 2 - (Dd['leftHip'] + Dd['rightHip']) / 2
    return frame(right, spine), unit(np.cross(unit(spine), unit(right)))
FH0, FWD0 = body(RJ, 'Hip'); FC0, _ = body(RJ, 'Shoulder')   # dinlenme; önü iskelet uzayında +Z

def limb(a, b, c, ra, rb, rc, fwd, flex, nr):
    """Üst ve alt uzuv dönüş farkları; flex +1 = öne bükülür (dirsek), -1 = arkaya (diz). Ayrıca uzvun önü."""
    u, f = b - a, c - b
    nm = np.cross(u, f); s = np.linalg.norm(nm) / (np.linalg.norm(u) * np.linalg.norm(f))
    nd = unit(np.cross(u, flex * fwd))
    w = np.clip((s - BLEND_LO) / (BLEND_HI - BLEND_LO), 0, 1)
    n = w * unit(nm) + (1 - w) * nd
    if np.linalg.norm(n) < 0.3: n = nd
    du = frame(u, n) @ frame(rb - ra, nr[0]).T
    dl = frame(f, n) @ frame(rc - rb, nr[1]).T
    front = flex * unit(np.cross(n, u))                   # diz/dirseğin baktığı yön
    return du, dl, front

def rest_normals(limb_name, upper, lower, ra, rb, flex):
    """Dinlenme pozunda bükülme normali (üst, alt kemik için): ayar dosyası varsa Mixamo kliplerinden ölçülen açı
    (calibrate_rig.py), yoksa 'dirsek öne, diz arkaya bükülür' varsayımı."""
    if CALIB is None:
        n = np.cross(rb - ra, flex * FWD0); return n, n
    c = CALIB[limb_name]
    loc = lambda d: np.array([math.cos(math.radians(d)), 0, math.sin(math.radians(d))])
    return (REST['mixamorig:' + upper][:3, :3] @ loc(c['upper_deg']), REST['mixamorig:' + lower][:3, :3] @ loc(c['lower_deg']))
NR = {s + 'Arm': rest_normals(s.capitalize() + 'Arm', s.capitalize() + 'Arm', s.capitalize() + 'ForeArm',
                              RJ[s + 'Shoulder'], RJ[s + 'Elbow'], +1) for s in ('left', 'right')}
NR.update({s + 'Leg': rest_normals(s.capitalize() + 'Leg', s.capitalize() + 'UpLeg', s.capitalize() + 'Leg',
                                   RJ[s + 'Hip'], RJ[s + 'Knee'], -1) for s in ('left', 'right')})
if FOOT_LOCK:
    # Ayak kilidi: karakterin kendi bacak boylarıyla ayak bileğinin düştüğü yer (kalça eklemi + uyluk ve baldır yönleri).
    # Yavaş ve alçaktaki ayak (basma) o basış boyunca tek noktaya sabitlenir, yüksekliği zemine konur; diz iki kemikli
    # IK ile, bükülme yönü korunarak yeniden kurulur. Kilide giriş ve çıkış LOCK_RAMP saniyede yumuşatılır.
    Lt = {s: np.linalg.norm(RJ[s + 'Knee'] - RJ[s + 'Hip']) for s in ('left', 'right')}
    Ls = {s: np.linalg.norm(RJ[s + 'Ankle'] - RJ[s + 'Knee']) for s in ('left', 'right')}
    rest_root0 = (RJ['leftHip'] + RJ['rightHip']) / 2
    dhs = np.array([body({n: D[n][i] for n in NAMES}, 'Hip')[0] @ FH0.T for i in range(len(T))])
    rootA = (D['leftHip'] + D['rightHip']) / 2
    to_skel = lambda p: (p - MW[:3, 3]) @ MWi[:3, :3].T
    locked = {}
    for s in ('left', 'right'):
        Hr = rootA + np.einsum('ijk,k->ij', dhs, RJ[s + 'Hip'] - rest_root0)
        u, f = unit(D[s + 'Knee'] - D[s + 'Hip']), unit(D[s + 'Ankle'] - D[s + 'Knee'])
        Kfk = Hr + Lt[s] * u; Afk = Kfk + Ls[s] * f
        Aw = world(Afk)
        v = np.zeros(len(T))
        v[1:-1] = np.linalg.norm(Aw[2:, :2] - Aw[:-2, :2], axis=1) / (T[2:] - T[:-2]); v[0], v[-1] = v[1], v[-2]
        c = (v < LOCK_V) & (Aw[:, 2] - rig_ankle_z < LOCK_H)
        segs, i = [], 0
        while i < len(T):
            if not c[i]: i += 1; continue
            j = i
            while j + 1 < len(T) and c[j + 1]: j += 1
            if T[j] - T[i] >= LOCK_MIN: segs.append((i, j))
            i = j + 1
        off = np.zeros((len(T), 3)); wt = np.zeros(len(T))
        for i, j in segs:
            tgt = np.r_[np.median(Aw[i:j + 1, :2], axis=0), rig_ankle_z]
            off[i:j + 1] = tgt - Aw[i:j + 1]; wt[i:j + 1] = 1
            for k in range(len(T)):                           # giriş/çıkış rampası: kenardaki farkı sönümle
                dt = T[i] - T[k] if k < i else T[k] - T[j] if k > j else 0
                w = 1 - dt / LOCK_RAMP
                if 0 < dt < LOCK_RAMP and w > wt[k]:
                    off[k] = w * (tgt - Aw[i if k < i else j]); wt[k] = w
        Tg = to_skel(Aw + off)
        for k in np.nonzero(wt)[0]:
            e = Tg[k] - Hr[k]; d = np.clip(np.linalg.norm(e), abs(Lt[s] - Ls[s]) + 1e-4, (Lt[s] + Ls[s]) * 0.9999); e = unit(e)
            p = (Kfk[k] - Hr[k]) - ((Kfk[k] - Hr[k]) @ e) * e     # dizin şimdiki yanı, hedef doğrusuna dik
            if np.linalg.norm(p) < 1e-6 * Lt[s]: continue
            ca = (Lt[s] ** 2 + d ** 2 - Ls[s] ** 2) / (2 * Lt[s] * d)
            K = Hr[k] + Lt[s] * (ca * e + math.sqrt(max(0.0, 1 - ca * ca)) * unit(p))
            D[s + 'Knee'][k] = D[s + 'Hip'][k] + (K - Hr[k])       # kuklacı yalnız yönleri kullanır
            D[s + 'Ankle'][k] = D[s + 'Hip'][k] + d * e
        locked[s] = {'segments': [[float(T[i]), float(T[j])] for i, j in segs], 'frames': int(sum(j - i + 1 for i, j in segs))}
    print('KUKLA ayak kilidi: ' + ', '.join(f"{s} {len(v['segments'])} basış / {v['frames']} kare" for s, v in locked.items()))
order = []
def walk(b):
    order.append(b); [walk(c) for c in b.children]
walk(next(b for b in arm.data.bones if b.parent is None))
arm.animation_data_create(); arm.animation_data.action = None   # karakter FBX'i kendi T-poz eylemiyle gelir; üstüne yazma
for pb in arm.pose.bones: pb.rotation_mode = 'QUATERNION'
DRIVEN = ['Hips', 'Spine', 'Spine1', 'Spine2', 'LeftArm', 'LeftForeArm', 'RightArm', 'RightForeArm',
          'LeftUpLeg', 'LeftLeg', 'RightUpLeg', 'RightLeg', 'LeftFoot', 'RightFoot']
last_q, out_frames = {}, []
rest_root = (RJ['leftHip'] + RJ['rightHip']) / 2
for i in range(len(T)):
    Di = {n: D[n][i] for n in NAMES}
    FH, fwd = body(Di, 'Hip'); FC, fwdc = body(Di, 'Shoulder')
    dh, dc = FH @ FH0.T, FC @ FC0.T
    rel = rot_log(dh.T @ dc)
    Dl = {'Hips': dh, 'Spine': dh @ rot_exp(rel / 3), 'Spine1': dh @ rot_exp(2 * rel / 3), 'Spine2': dc}
    for s in ('left', 'right'):
        S = s.capitalize()
        Dl[S + 'Arm'], Dl[S + 'ForeArm'], _ = limb(Di[s + 'Shoulder'], Di[s + 'Elbow'], Di[s + 'Wrist'],
                                                   RJ[s + 'Shoulder'], RJ[s + 'Elbow'], RJ[s + 'Wrist'], fwdc, +1, NR[s + 'Arm'])
        Dl[S + 'UpLeg'], Dl[S + 'Leg'], knee = limb(Di[s + 'Hip'], Di[s + 'Knee'], Di[s + 'Ankle'],
                                                    RJ[s + 'Hip'], RJ[s + 'Knee'], RJ[s + 'Ankle'], fwd, -1, NR[s + 'Leg'])
        kh = knee - (knee @ UPA) * UPA
        Dl[S + 'Foot'] = frame(kh, UPA) @ frame(FWD0 - (FWD0 @ UPA) * UPA, UPA).T
    pose, fr = {}, 1 + T[i] * 30
    for b in order:
        short = b.name.split(':')[-1]; Rr = REST[b.name]
        if b.parent is None:
            M = np.eye(4); M[:3, :3] = Dl['Hips'] @ Rr[:3, :3]
            M[:3, 3] = (Di['leftHip'] + Di['rightHip']) / 2 + Dl['Hips'] @ (Rr[:3, 3] - rest_root)
            basis = np.linalg.inv(Rr) @ M
        else:
            Pm = pose[b.parent.name]; rl = np.linalg.inv(REST[b.parent.name]) @ Rr
            basis = np.eye(4)
            if short in Dl: basis[:3, :3] = (Pm[:3, :3] @ rl[:3, :3]).T @ (Dl[short] @ Rr[:3, :3])
            M = Pm @ rl @ basis
        pose[b.name] = M
        if short in DRIVEN:
            pb = arm.pose.bones[b.name]
            q = Matrix(basis[:3, :3].tolist()).to_quaternion()
            if b.name in last_q and q.dot(last_q[b.name]) < 0: q.negate()
            last_q[b.name] = q.copy()
            pb.rotation_quaternion = q; pb.keyframe_insert('rotation_quaternion', frame=fr)
            if b.parent is None:
                pb.location = basis[:3, 3].tolist(); pb.keyframe_insert('location', frame=fr)
    wj = {j: world(pose['mixamorig:' + bn][:3, 3]) for j, bn in BONE_OF.items()}
    wj['root'] = (wj['leftHip'] + wj['rightHip']) / 2
    joints = {}
    for j, x in wj.items():
        m = np.eye(4); m[:3, 3] = x; joints[j] = {'pos': m.T.flatten().tolist()}
    out_frames.append({'file': FILES[i], 'cameraOrigin': np.eye(4).flatten().tolist(), 'joints': joints})
json.dump({'frames': out_frames}, open(OUT / 'kukla.json', 'w'))
# doğrulama: Blender'ın anahtarlardan kurduğu poz, hesaplanan pozla aynı mı (eklem konumu farkı, cm). Anahtarlarda
# fark 0 olmalı; aradaki tam karelerde (dışa aktarma bunları örnekler) iki komşu anahtarın doğrusal ortasından sapma
# küçük olmalı (fazladan anahtar ya da taşma yok).
def posed(fr):
    bpy.context.scene.frame_set(int(fr), subframe=fr - int(fr))
    return np.array([np.array(arm.matrix_world @ arm.pose.bones['mixamorig:' + bn].head) for bn in BONE_OF.values()])
calc = np.array([[np.array(f['joints'][j]['pos'][12:15]) for j in BONE_OF] for f in out_frames])
dev_key = max(np.abs(posed(1 + T[i] * 30) - calc[i]).max() for i in range(0, len(T), max(1, len(T) // 12))) * 100
dev_mid = 0.0
for f in range(1, int(1 + T[-1] * 30) + 1):
    t = (f - 1) / 30; i = np.searchsorted(T, t, side='right') - 1
    if i < 0 or i + 1 >= len(T): continue
    w = (t - T[i]) / (T[i + 1] - T[i]); dev_mid = max(dev_mid, np.abs(posed(f) - ((1 - w) * calc[i] + w * calc[i + 1])).max() * 100)
print(f"KUKLA puppet doğrulama: anahtarlarda fark en çok {dev_key:.2f} cm, ara karelerde doğrusal ortadan sapma en çok {dev_mid:.1f} cm")
# 3. dışa aktarma ---------------------------------------------------------------------------------------------------
act = arm.animation_data.action; act.name = 'Kukla'
sc = bpy.context.scene; sc.render.fps = 30
sc.frame_start = 1; sc.frame_end = int(math.ceil(1 + T[-1] * 30))
bpy.ops.object.select_all(action='DESELECT'); arm.select_set(True); bpy.context.view_layer.objects.active = arm
bpy.ops.export_scene.fbx(filepath=str(OUT / 'kukla.fbx'), use_selection=True, object_types={'ARMATURE'}, add_leaf_bones=False,
                         bake_anim=True, bake_anim_use_all_bones=True, bake_anim_use_nla_strips=False, bake_anim_use_all_actions=False,
                         bake_anim_force_startend_keying=True, bake_anim_step=1, bake_anim_simplify_factor=0,
                         apply_scale_options='FBX_SCALE_NONE', apply_unit_scale=True, armature_nodetype='NULL',
                         primary_bone_axis='Y', secondary_bone_axis='X', path_mode='STRIP')
json.dump({'points': str(PTS), 'fps': FPS, 'sigma': SIGMA, 'rig_calib': arg('--rig-calib'), 'scale': float(scale), 'frames': len(T),
           'up_camera': up.tolist(), 'end_frame': sc.frame_end,
           'foot_lock': locked if FOOT_LOCK else None}, open(OUT / 'puppet.json', 'w'), indent=1)
print(f"KUKLA puppet: {len(T)} kare → {OUT / 'kukla.fbx'} (30 fps, {sc.frame_end} kare), ölçek {scale:.3f}")
