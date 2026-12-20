"""kukla — kuklacı: 3D eklem noktalarından (triangulate.py → tri.json) Mixamo iskeletine animasyon klibi.

  Blender -b --factory-startup -P blender/puppet.py -- --char <karakter.fbx> --points <klasör>/tri.json --fps <video fps>
      --out <klasör> [--sigma <kare>] [--rig-calib rig_calib.json] [--foot-lock]
      [--thrust right|left [--thrust-window t0,t1] [--thrust-aim yükseliş,sapma] [--blade 1.13]] [--up x,y,z]

Gerçek kullanılmaz; <points> klasöründe truth.json varsa yalnız ölçüm için çıktı klasörüne kopyalanır.
1. Zemin ve yön: yere basan ayak bileklerine düzlem oturtulur (zıplayan kareler dışarıda kalır), yukarı = düzlem
   normali; ayaklar yerinden oynamıyorsa kameraların ufkundan (selfcal.json) ya da dengeden. İlk karede kalçanın önü Duellum'un önüne (-Y) döndürülür, kökün izdüşümü orijine konur. Ölçek: bacak boyu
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
   - --thrust: saplama katmanı (hibrit). Gövde ve bacak videodan kalır; silah kolu IK ile yeniden kurulur. Vuruş
     penceresi videodaki kolun kendi uzanışından bulunur (omuz–bilek uzaklığının en hızlı arttığı aralık; ya da
     --thrust-window saniye). Bilek o aralıkta gittiği yolun kirişine (düz hat) izdüşürülür: ilerleme videonun
     zamanlamasıyla, yol düz. El, bıçağı (el → orta parmak kökü ekseni, Duellum'un tutuşu) hatta yatıracak kadar
     bilekten döner; böylece kılıç ucu da aynı hattadır. --thrust-aim hattı yeniden yönlendirir (derece; yükseliş
     yukarı +, sapma karakterin soluna +); hat, bileğin videodaki yolunun ortasından döner (uçtan döndürmek hattı omuzdan geçirir, bilek kırılır); kolun
     yetişmediği yerde bilek hat boyunca geri kayar. Klip düşey eksende döndürülür: saplamanın
     yataydaki yönü ileri (-Y) olur (rakip oradadır; yan duruşta ilk karedeki kalça önü rakibe bakmaz).
     Hatta giriş pencereden önceki 1 s boyunca (en az 0,4 s); kol videoda uzanmış kaldıkça hat korunur, sonra 0,5 s'de
     çıkış. Pencerenin dışında bilek videodaki bileğin hatta izdüşümünü izler ve en çok 50° bükülür (hazırlıkta ön kol hatta
     dik durur; bıçak o sırada hatta tam yatmaz, pencerede yatar). Sonuç anahtarlanmış pozdan ölçülür (uç hattan kaç cm, bıçak
     hatla kaç derece) ve puppet.json'a 'thrust' olarak yazılır.
3. Anahtarlar videonun zamanında (kare 1 + t·30), dışa aktarma 30 fps; FBX ayarları Duellum'un klip hattıyla aynı.
Çıktı: <out>/kukla.fbx, <out>/kukla.json (compare.py biçimi, kaynak 'kukla'), <out>/puppet.json (ayarlar, ölçek),
<out>/kukla_pose.json (kare başına kemik dönüşü ve kalça konumu, karakterin kendi kemik uzayında: Duellum'un klip
hattı bunu okur; kukla.fbx Blender'a geri yüklenince kemik eksenleri değiştiği için kaynak olarak kullanılamaz).
"""
import bpy, sys, json, math, shutil, hashlib, re
import numpy as np
from pathlib import Path
from mathutils import Matrix

A = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else []
def arg(k, d=None): return A[A.index(k) + 1] if k in A else d
CHAR, PTS, OUT = Path(arg('--char')), Path(arg('--points')), Path(arg('--out'))
FPS, SIGMA = float(arg('--fps')), float(arg('--sigma', 0))
CALIB = json.load(open(arg('--rig-calib')))['limbs'] if arg('--rig-calib') else None
FOOT_LOCK = '--foot-lock' in A
THRUST = arg('--thrust')                                    # 'right' | 'left': silahı tutan kol
TH_WINDOW = [float(v) for v in arg('--thrust-window').split(',')] if arg('--thrust-window') else None
TH_AIM = [float(v) for v in arg('--thrust-aim').split(',')] if arg('--thrust-aim') else None
BLADE = float(arg('--blade', 1.13))                         # el pivotundan uca, metre (Duellum kılıcı 0,03 + 1,10)
TH_IN_MIN, TH_IN_MAX, TH_OUT = 0.4, 1.0, 0.5                 # s: hatta giriş (hazırlık boyunca) en az / en çok, çıkış
TH_WRIST = 50.0                                             # derece: vuruş penceresi dışında bileğin en çok bükülmesi
TH_CAP = 0.2                                                # s: bilek sınırının pencere kenarına doğru açıldığı süre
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
    if th > math.pi - 1e-6:
        d = np.maximum(np.diag(R) + 1.0, 0.0) / 2
        k = int(np.argmax(d)); v = np.zeros(3); v[k] = math.sqrt(d[k])
        for j in range(3):
            if j != k: v[j] = R[j, k] / (2 * v[k])
        return th * v / np.linalg.norm(v)
    return th / (2 * math.sin(th)) * np.array([R[2, 1] - R[1, 2], R[0, 2] - R[2, 0], R[1, 0] - R[0, 1]])
def rot_exp(r):
    th = np.linalg.norm(r)
    if th < 1e-12: return np.eye(3)
    k = r / th; K = np.array([[0, -k[2], k[1]], [k[2], 0, -k[0]], [-k[1], k[0], 0]])
    return np.eye(3) + math.sin(th) * K + (1 - math.cos(th)) * K @ K

# 1. noktalar -------------------------------------------------------------------------------------------------------
def frame_num(name, fallback):
    m = re.search(r'(\d+)$', Path(name).stem)
    return int(m.group(1)) if m else fallback
PTS_DOC = json.load(open(PTS)); frames = PTS_DOC['frames']
FILES = [f['file'] for f in frames]
SRC_FPS = float(PTS_DOC.get('fps', FPS))
# Referans time_s / frame_index varsa dosya adından bağımsız kullan (farklı FPS'li kameralarda sıra değişince çakışmasın)
if frames and all('time_s' in f for f in frames):
    T_RAW = np.array([float(f['time_s']) for f in frames])
elif frames and all('frame_index' in f for f in frames):
    T_RAW = np.array([int(f['frame_index']) / SRC_FPS for f in frames])
else:
    T_RAW = np.array([(frame_num(f, i + 1) - 1) / FPS for i, f in enumerate(FILES)])
T0 = float(T_RAW[0])
T = T_RAW - T0                                              # klip 0. saniyeden başlar (kırpılan baştaki kareler donuk kalmasın)
P = np.array([[np.array(f['joints'][j]['pos'][12:15]) for j in NAMES] for f in frames])   # (kare, eklem, 3)
if SIGMA > 0:   # Gauss zaman süzgeci; eksik karelere dayanıklı (ağırlık zamana göre)
    W = np.exp(-0.5 * ((T[:, None] - T[None]) * SRC_FPS / SIGMA) ** 2); W /= W.sum(1, keepdims=True)
    P = np.einsum('ik,kjc->ijc', W, P)
J = {n: P[:, i] for i, n in enumerate(NAMES)}
mid = lambda a, b: (J[a] + J[b]) / 2
root = mid('leftHip', 'rightHip')

# zemin: her karede alttaki ayak bileği; en alttaki %70'e düzlem (zıplama dışarıda). Düzlem ancak ayaklar yerde
# gezindiyse belirlidir: saplama gibi ayakların yerinden oynamadığı klipte noktalar bir öbek ya da tek doğrudur,
# normal rastgele çıkar (ölçüm: Stabbing 75°, Downward 96° yanlış). O zaman, sırayla: kameraların ufku (selfcal.json
# yanındaysa: kameralar yatay tutulmuş sayılır, yukarı her kameranın yatay eksenine diktir; ölçüm 0,2–0,8°, YZ
# videolarında 1–6°), yoksa denge (kalça, iki ayağı birleştiren doğrunun üstündedir; 3–10°). --up x,y,z ile verilebilir.
spine = unit(np.median(unit(mid('leftShoulder', 'rightShoulder') - root), axis=0)); up = spine
def lowest(up):
    low = np.where(((J['leftAnkle'] - J['rightAnkle']) @ up < 0)[:, None], J['leftAnkle'], J['rightAnkle'])
    r = low @ up; return low, r <= np.percentile(r, 70)
for _ in range(4):
    low, keep = lowest(up)
    c = low[keep].mean(0); sv = np.linalg.svd(low[keep] - c); n = sv[2][-1]
    up = n if n @ up > 0 else -n
leg_pts = np.median(sum(np.linalg.norm(J[s + a] - J[s + b], axis=1) for s in ('left', 'right') for a, b in (('Hip', 'Knee'), ('Knee', 'Ankle'))) / 2)
spread = sv[1][1] / math.sqrt(keep.sum()) / leg_pts        # ayakların gezindiği alanın dar kenarı, bacak boyuna oranla
UP_SRC = 'zemin düzlemi'
if arg('--up'): up = unit(np.array([float(v) for v in arg('--up').split(',')])); UP_SRC = 'verildi'
elif spread < 0.12:
    # selfcal.json ancak bu noktaları üreten kameralarsa geçerlidir (triangulate.py dosyanın sha1'ini 'cams' alanına yazar;
    # gerçek kameralarla üretildiyse 'truth'; eski dosyada alan yok, o zaman denetlenmez).
    cal = PTS.parent / 'selfcal.json'; rec = PTS_DOC.get('cams')
    if cal.exists() and rec is not None and rec != hashlib.sha1(cal.read_bytes()).hexdigest():
        print(f"KUKLA zemin: {cal} bu noktaları üreten kameralar değil (noktalar: {rec[:12]}); kamera ufku kullanılmadı"); cal = Path('/yok')
    X = np.array([np.linalg.qr(np.flipud(np.array(v['P'])[:, :3]).T)[0].T[-1] for v in json.load(open(cal))['views']]) if cal.exists() else np.zeros((0, 3))
    sx = np.linalg.svd(X) if len(X) >= 2 else None         # X: her kameranın yatay ekseni (P = K·R ayrışımında R'nin ilk satırı)
    if sx is not None and sx[1][1] > 0.25:
        up = sx[2][-1] if sx[2][-1] @ spine > 0 else -sx[2][-1]; UP_SRC = 'kamera ufku'
    else:
        A2 = np.r_[J['leftAnkle'], J['rightAnkle']]; c2 = A2.mean(0); l = np.linalg.svd(A2 - c2)[2][0]
        up = unit(np.median((root - c2) - np.outer((root - c2) @ l, l), axis=0)); UP_SRC = 'denge'
low, keep = lowest(up)
ankle_level = np.median(low[keep] @ up)
print(f"KUKLA zemin: yukarı yönü {UP_SRC} (ayak alanının dar kenarı bacak boyunun %{spread * 100:.0f}'i; omurgayla açı {math.degrees(math.acos(np.clip(up @ spine, -1, 1))):.0f}°)")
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
    nm = np.cross(u, f); nmn = np.linalg.norm(nm)
    s = nmn / (np.linalg.norm(u) * np.linalg.norm(f))
    nd_raw = np.cross(u, flex * fwd); ndn = np.linalg.norm(nd_raw)
    if ndn > 1e-6 * np.linalg.norm(u):
        nd = nd_raw / ndn
    else:
        alt = np.cross(u, UPA)
        if np.linalg.norm(alt) < 1e-6 * np.linalg.norm(u): alt = np.cross(u, np.array([1.0, 0.0, 0.0]))
        nd = unit(alt)
    w = float(np.clip((s - BLEND_LO) / (BLEND_HI - BLEND_LO), 0, 1))
    if w <= 0.0 or nmn <= 1e-9:
        n = nd
    elif w >= 1.0:
        n = nm / nmn
    else:
        n = w * (nm / nmn) + (1 - w) * nd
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
        rnum = np.zeros((len(T), 3)); rden = np.zeros(len(T)); rmax = np.zeros(len(T))
        for i, j in segs:
            tgt = np.r_[np.median(Aw[i:j + 1, :2], axis=0), rig_ankle_z]
            off[i:j + 1] = tgt - Aw[i:j + 1]; wt[i:j + 1] = 1
            for k in range(len(T)):                           # giriş/çıkış rampası: kenardaki farkı sönümle
                dt = T[i] - T[k] if k < i else T[k] - T[j] if k > j else 0
                w = 1 - dt / LOCK_RAMP
                if 0 < dt < LOCK_RAMP:
                    rnum[k] += w * (tgt - Aw[i if k < i else j]); rden[k] += w; rmax[k] = max(rmax[k], w)
        ramp = (wt < 1) & (rden > 0)
        off[ramp] = (rnum[ramp] / rden[ramp, None]) * rmax[ramp, None]; wt[ramp] = rmax[ramp]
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
rest_root = (RJ['leftHip'] + RJ['rightHip']) / 2
bend_log = {}
def solve(i, fix=None):
    """i. karenin pozu: kemik adı → iskelet uzayında kemik matrisi, kemik adı → yerel (basis) matris.
    fix = (omuz, dirsek, bilek, bıçak yönü, ağırlık, bilek sınırı): saplama kolunun IK çözümü; eklemler karakterin kendi kemik
    boylarıyla, iskelet uzayında. El, bıçağı istenen yöne yatıracak en kısa dönüşün ağırlık kadarını yapar."""
    Di = {n: D[n][i] for n in NAMES}
    FH, fwd = body(Di, 'Hip'); FC, fwdc = body(Di, 'Shoulder')
    dh, dc = FH @ FH0.T, FC @ FC0.T
    rel = rot_log(dh.T @ dc)
    Dl = {'Hips': dh, 'Spine': dh @ rot_exp(rel / 3), 'Spine1': dh @ rot_exp(2 * rel / 3), 'Spine2': dc}
    for s in ('left', 'right'):
        S = s.capitalize()
        a, b, c = fix[:3] if fix and s == THRUST else (Di[s + 'Shoulder'], Di[s + 'Elbow'], Di[s + 'Wrist'])
        Dl[S + 'Arm'], Dl[S + 'ForeArm'], _ = limb(a, b, c, RJ[s + 'Shoulder'], RJ[s + 'Elbow'], RJ[s + 'Wrist'], fwdc, +1, NR[s + 'Arm'])
        Dl[S + 'UpLeg'], Dl[S + 'Leg'], knee = limb(Di[s + 'Hip'], Di[s + 'Knee'], Di[s + 'Ankle'],
                                                    RJ[s + 'Hip'], RJ[s + 'Knee'], RJ[s + 'Ankle'], fwd, -1, NR[s + 'Leg'])
        kh = knee - (knee @ UPA) * UPA
        if np.linalg.norm(kh) < 1e-6: kh = fwd - (fwd @ UPA) * UPA
        Dl[S + 'Foot'] = frame(kh, UPA) @ frame(FWD0 - (FWD0 @ UPA) * UPA, UPA).T
    if fix:
        S = THRUST.capitalize(); nat = Dl[S + 'ForeArm'] @ BLADE0; ax = np.cross(nat, fix[3]); axn = np.linalg.norm(ax)
        ang = min(math.atan2(axn, nat @ fix[3]) * fix[4], fix[5])
        if axn > 1e-9:
            rot_w = rot_exp((ax / axn) * ang)
        elif ang > 1e-9:
            perp = np.cross(nat, UPA)
            if np.linalg.norm(perp) < 1e-6: perp = np.cross(nat, np.array([1.0, 0.0, 0.0]))
            rot_w = rot_exp(unit(perp) * ang)
        else:
            rot_w = np.eye(3)
        Dl[S + 'Hand'] = rot_w @ Dl[S + 'ForeArm']
        bend_log[i] = math.degrees(ang)
    pose, local = {}, {}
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
        pose[b.name] = M; local[b.name] = basis
    return pose, local

ARMFIX, thrust = {}, None
if THRUST:
    # Saplama katmanı. Kolun videodan gelen hali (karakterin kemik boylarıyla): omuz, dirsek, bilek, iskelet uzayında.
    TS = THRUST.capitalize()
    BLADE0 = unit(H(TS + 'HandMiddle1') - H(TS + 'Hand'))     # dinlenmede bıçak ekseni (Duellum: el → orta parmak kökü)
    def arm_nat():
        nat = np.array([[solve(i)[0]['mixamorig:' + TS + b][:3, 3] for b in ('Arm', 'ForeArm', 'Hand')] for i in range(len(T))])
        return nat[:, 0], nat[:, 1], nat[:, 2]
    Sr, En, Wn = arm_nat()
    Lu, Lf = np.linalg.norm(RJ[THRUST + 'Elbow'] - RJ[THRUST + 'Shoulder']), np.linalg.norm(RJ[THRUST + 'Wrist'] - RJ[THRUST + 'Elbow'])
    ext = np.linalg.norm(Wn - Sr, axis=1)                    # omuz–bilek uzaklığı: kolun uzanışı
    if TH_WINDOW: ia, ib = (int(np.argmin(abs(T - t))) for t in TH_WINDOW)
    else:
        ia = ib = int(np.argmax(np.gradient(ext, T)))
        while ia > 0 and ext[ia - 1] < ext[ia]: ia -= 1
        while ib < len(T) - 1 and ext[ib + 1] > ext[ib]: ib += 1
    if T[ib] - T[ia] < 0.1:                                  # ölçüm en az üç dışa aktarma karesi ister; kiriş sıfır olmasın
        print(f"KUKLA saplama HATA: vuruş penceresi çok kısa ({T[ia]:.2f}–{T[ib]:.2f} s); --thrust-window t0,t1 ile ver"); sys.exit(1)
    # Klibin önü saplamanın gittiği yöndür (rakip orada): bütün hareket düşey eksende döndürülür, hattın yataydaki
    # yönü ileriye (-Y) gelir. İlk karedeki kalça önü yan duruşta rakibe bakmaz (Mixamo "Stabbing"de 68° yanda).
    # Dikeye yakın saplamada (aşağı doğru bitirici) yatay yön belirsizdir: klip döndürülmez, ilk karedeki kalça önü kalır.
    dm = unit(Wn[ib] - Wn[ia]); fs = unit(MWi[:3, :3] @ np.array([0, -1.0, 0])); dh = dm - (dm @ UPA) * UPA
    yaw0 = math.atan2(np.cross(fs, dh) @ UPA, fs @ dh) if np.linalg.norm(dh) > 0.35 else 0.0
    if yaw0 == 0.0 and np.linalg.norm(dh) <= 0.35: print(f"KUKLA saplama: hat dikeye yakın (yatay payı {np.linalg.norm(dh):.2f}); klip saplama yönüne döndürülmedi")
    Rz = rot_exp(-yaw0 * UPA)
    for n in NAMES: D[n] = D[n] @ Rz.T
    Sr, En, Wn = arm_nat()
    chord = Wn[ib] - Wn[ia]; Lc = np.linalg.norm(chord); dmeas = chord / Lc
    to_world_dir = lambda d: unit(MW[:3, :3] @ d)
    if TH_AIM:
        el, yw = (math.radians(v) for v in TH_AIM)
        dline = unit(MWi[:3, :3] @ np.array([math.sin(yw) * math.cos(el), -math.cos(yw) * math.cos(el), math.sin(el)]))
    else: dline = dmeas
    prog = np.clip((Wn - Wn[ia]) @ dmeas, 0, Lc); prog[:ia + 1] = 0; prog[ib:] = Lc
    prog[ia:ib + 1] = np.maximum.accumulate(prog[ia:ib + 1])      # ilerleme geri dönmez (videonun zamanlaması, tek yön)
    line = (Wn[ia] + Wn[ib]) / 2 + np.outer(prog - Lc / 2, dline)   # bileğin hattaki yeri; yeniden yönlendirme yolun ortasından
    sm = lambda u: (lambda v: v * v * (3 - 2 * v))(min(1.0, max(0.0, u)))
    # Giriş: pencereden önceki 1 s boyunca (hazırlıkta kılıç zaten rakibe doğrulur); kısa giriş (0,2 s) bıçağı tek
    # karede 30° çeviriyor, uç 65 cm sıçrıyordu. Pencerenin dışında bilek dünyaya çakılmaz, videodaki bileğin hatta
    # izdüşümünü izler: ilerleme videodan, yalnız hattan yana sapma alınır (gövde hamleyi sürdürürken kol çökmesin).
    # Tutuş: kol videoda uzanmış kaldıkça (uzanışın %15'ini geri alana dek) hat korunur; sonra TH_OUT saniyede çıkış.
    TH_IN = float(np.clip(T[ia] - T[0], TH_IN_MIN, TH_IN_MAX))
    ic = ib
    while ic < len(T) - 1 and ext[ic + 1] > ext[ib] - 0.15 * (ext[ib] - ext[ia]): ic += 1
    line[ib + 1:] = line[ib] + np.outer((Wn[ib + 1:] - Wn[ib]) @ dline, dline)
    line[:ia] = line[ia] + np.outer((Wn[:ia] - Wn[ia]) @ dline, dline)
    short_max, Rmax, sol = 0.0, (Lu + Lf) * 0.999, {}
    side = lambda q, e: unit(q - (q @ e) * e) if np.linalg.norm(q - (q @ e) * e) > 1e-6 * Lu else np.zeros(3)
    for i in range(len(T)):
        t = T[i]
        w = sm((t - (T[ia] - TH_IN)) / TH_IN) if t < T[ia] else 1.0 if t <= T[ic] else 1 - sm((t - T[ic]) / TH_OUT)
        if w <= 0: continue
        X = line[i]; r = X - Sr[i]
        if np.linalg.norm(r) > Rmax:                          # kol yetişmiyor: bilek hattan çıkmaz, hat boyunca en yakın
            pb_, pc_ = r @ dline, r @ r - Rmax ** 2               # erişilebilir noktaya kayar (uç hatta kalır)
            if pb_ ** 2 >= pc_: X = X + dline * min((-pb_ + sg * math.sqrt(pb_ ** 2 - pc_) for sg in (-1, 1)), key=abs)
        e = Wn[i] + w * (X - Wn[i]) - Sr[i]
        d = np.clip(np.linalg.norm(e), abs(Lu - Lf) + 1e-4 * Lu, Rmax); short_max = max(short_max, np.linalg.norm(e) - d)
        e = unit(e)
        # dirsek: videodaki yanından, ön kolu hatta yatıran yana (dirsek bileğin arkasında, hat üzerinde). Kol hatta
        # uzanmışken o yan belirsizdir (dik bileşen küçük): ağırlığı dik bileşenin büyüklüğüyle kısılır.
        q = d * e - Lf * dline; m = np.linalg.norm(q - (q @ e) * e) / Lf
        sn, sl = side(En[i] - Sr[i], e), side(q, e)
        has_sl = np.linalg.norm(sl) > 0.5
        if np.linalg.norm(sn) < 0.5:
            if has_sl: sn = sl
            else:
                alt = np.cross(e, UPA)
                if np.linalg.norm(alt) < 1e-6: alt = np.cross(e, np.array([1.0, 0.0, 0.0]))
                sn = unit(alt)
        phi = math.atan2(np.cross(sn, sl) @ e, sn @ sl) if has_sl else 0.0
        sol[i] = dict(e=e, d=d, sn=sn, phi=phi, has_sl=has_sl, w=w, ws=w * min(1.0, m / 0.25))
        if '--thrust-debug' in A:
            print(f"KUKLA sap-ayıkla t {t:.2f} w {w:.2f} uzanış {d / (Lu + Lf):.2f} dirsek yanları arası {math.degrees(phi):+5.0f}° (ağırlık {sol[i]['ws']:.2f}) "
                  f"doğal kol–hat {math.degrees(math.acos(np.clip(unit(Wn[i] - En[i]) @ dline, -1, 1))):4.0f}°")
    ks = sorted(sol); ph = []; prev = None
    for k in ks:
        v = sol[k]
        if not v['has_sl']:
            f = 0.0 if prev is None else prev
        elif prev is None or v['ws'] >= 0.999:
            # ws ≈ 1 iken φ ve φ ± 2π aynı yönü verir; en kısa dala (-π, π] sararak çıkışta 360° dönmeyi önle
            f = v['phi']
        else:
            f = prev + math.atan2(math.sin(v['phi'] - prev), math.cos(v['phi'] - prev))
        ph.append(f)
        if v['has_sl']: prev = f
    for k, f in zip(ks, ph):
        v = sol[k]; pdir = rot_exp(v['e'] * f * v['ws']) @ v['sn']
        ca = (Lu ** 2 + v['d'] ** 2 - Lf ** 2) / (2 * Lu * v['d'])
        ARMFIX[k] = (Sr[k], Sr[k] + Lu * (ca * v['e'] + math.sqrt(max(0.0, 1 - ca * ca)) * unit(pdir)), Sr[k] + v['d'] * v['e'], dline, v['w'], math.pi)
    # Bilek sınırı: vuruş ve tutuşta (ia..ic, w = 1) yok (bıçak hatta tam yatar), dışında TH_WRIST (hazırlıkta ön kol
    # hatta dik). Sınır kenarda tek karede açılıp kapanmaz: kenarda gereken bükülme sınırdan büyükse TH_CAP saniyede iner.
    need = {}
    for k in (ia, ic): solve(k, ARMFIX[k]); need[k] = bend_log[k]
    for k in ks:
        if ia <= k <= ic: continue
        edge = ia if k < ia else ic
        ARMFIX[k] = ARMFIX[k][:5] + (math.radians(TH_WRIST + sm(1 - abs(T[k] - T[edge]) / TH_CAP) * max(0.0, need[edge] - TH_WRIST)),)
    bend_log.clear()
    wd, wm = to_world_dir(dline), to_world_dir(dmeas)
    thrust = {'side': THRUST, 'window_s': [float(T[ia]), float(T[ib])], 'blade_m': BLADE, 'aim': TH_AIM,
              'line_world': wd.tolist(), 'line_elev_deg': math.degrees(math.asin(np.clip(wd[2], -1, 1))), 'line_yaw_left_deg': math.degrees(math.atan2(wd[0], -wd[1])),
              'measured_elev_deg': math.degrees(math.asin(np.clip(wm[2], -1, 1))), 'measured_yaw_left_deg': math.degrees(math.atan2(wm[0], -wm[1])),
              'turned_deg': math.degrees(yaw0), 'ramp_in_s': TH_IN, 'hold_until_s': float(T[ic]), 'ramp_out_s': TH_OUT, 'wrist_travel_m': float(Lc * np.linalg.norm(MW[:3, 0])), 'reach_shortfall_cm': float(short_max * np.linalg.norm(MW[:3, 0]) * 100)}
    DRIVEN.append(TS + 'Hand')
last_q, out_frames = {}, []
for i in range(len(T)):
    pose, local = solve(i, ARMFIX.get(i))
    fr = 1 + T[i] * 30
    for b in order:
        if b.name.split(':')[-1] not in DRIVEN: continue
        pb = arm.pose.bones[b.name]; basis = local[b.name]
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
    rec_out = {'file': FILES[i], 'time_s': float(T_RAW[i]), 'cameraOrigin': np.eye(4).flatten().tolist(), 'joints': joints}
    if 'frame_index' in frames[i]: rec_out['frame_index'] = int(frames[i]['frame_index'])
    out_frames.append(rec_out)
json.dump({'frames': out_frames, 'fps': SRC_FPS}, open(OUT / 'kukla.json', 'w'))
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
sc = bpy.context.scene; sc.render.fps = 30
sc.frame_start = 1; sc.frame_end = int(math.ceil(1 + T[-1] * 30))
if THRUST:
    # Saplama ölçümü, anahtarlanmış pozdan (dışa aktarılacak tam karelerde): uç = el + bıçak ekseni × boy.
    def tip_at(f):
        sc.frame_set(f); h, m = (np.array(arm.matrix_world @ arm.pose.bones[f'mixamorig:{TS}{b}'].head) for b in ('Hand', 'HandMiddle1'))
        return h + unit(m - h) * BLADE, unit(m - h)
    fa, fb = int(math.ceil(1 + thrust['window_s'][0] * 30)), int(math.floor(1 + thrust['window_s'][1] * 30))
    tips, dirs = (np.array(v) for v in zip(*[tip_at(f) for f in range(fa, fb + 1)]))
    c = tips.mean(0); ax = np.linalg.svd(tips - c)[2][0]; ax = ax if ax @ (tips[-1] - tips[0]) > 0 else -ax
    dev = np.linalg.norm((tips - c) - np.outer((tips - c) @ ax, ax), axis=1) * 100
    ang = np.degrees(np.arccos(np.clip(dirs @ ax, -1, 1))); step = np.linalg.norm(np.diff(tips, axis=0), axis=1)
    hips = np.array(arm.matrix_world @ arm.pose.bones['mixamorig:Hips'].head)   # uzanma karesinde (son frame_set)
    alltips = np.array([tip_at(f)[0] for f in range(1, sc.frame_end + 1)]); st_all = np.linalg.norm(np.diff(alltips, axis=0), axis=1) * 100
    outside = [k for k in range(len(st_all)) if not (fa <= k + 1 < fb)]          # k: kare k+1 → k+2; pencere kenarları dahil
    out_max = float(st_all[outside].max()) if outside else 0.0
    out_at = int(outside[int(st_all[outside].argmax())] + 1) if outside else 0
    thrust.update({'frames': [fa, fb], 'tip_dev_rms_cm': float(np.sqrt((dev ** 2).mean())), 'tip_dev_max_cm': float(dev.max()),
                   'blade_vs_line_deg': [float(ang.mean()), float(ang.max())], 'tip_path_m': float(step.sum()),
                   'tip_peak_ms': float(step.max() * 30), 'wrist_bend_max_deg': float(max(bend_log.values())),
                   'wrist_bend_max_at_s': float(T[max(bend_log, key=bend_log.get)]),
                   'wrist_bend_window_max_deg': float(max(bend_log[k] for k in range(ia, ib + 1))),
                   # bileğin 1/30 s'de en çok kaç derece döndüğü; pencere kenarları dahil
                   'wrist_bend_step_max_deg': float(max((abs(bend_log[k + 1] - bend_log[k]) / ((T[k + 1] - T[k]) * 30) for k in bend_log if k + 1 in bend_log), default=0.0)),
                   'tip_step_outside_max_cm': out_max, 'tip_step_outside_at_frame': out_at,
                   'tip_at_reach_game_m': [float(-(tips[-1] - hips)[0]), float(-(tips[-1] - hips)[1]), float(tips[-1][2])]})
    print(f"KUKLA saplama ({THRUST}): pencere {thrust['window_s'][0]:.2f}–{thrust['window_s'][1]:.2f} s (kare {fa}–{fb}), bilek yolu "
          f"{thrust['wrist_travel_m'] * 100:.0f} cm; hat yükseliş {thrust['line_elev_deg']:.0f}° sapma {thrust['line_yaw_left_deg']:.0f}° "
          f"(videoda {thrust['measured_elev_deg']:.0f}° / {thrust['measured_yaw_left_deg']:.0f}°); klip saplama yönüne {thrust['turned_deg']:.0f}° döndürüldü")
    if thrust['wrist_bend_window_max_deg'] > TH_WRIST:
        print(f"KUKLA saplama UYARI: vuruş penceresinde bilek {thrust['wrist_bend_window_max_deg']:.0f}° bükülüyor (> {TH_WRIST:.0f}°): hat videodaki kolun yönünden uzak, bilek kırık görünür")
    print(f"KUKLA saplama ölçüm: uç hattan sapma rms {thrust['tip_dev_rms_cm']:.1f} cm, en çok {thrust['tip_dev_max_cm']:.1f} cm; bıçak–hat açısı "
          f"ort {ang.mean():.1f}° en çok {ang.max():.1f}°; uç yolu {step.sum():.2f} m, tepe hız {step.max() * 30:.1f} m/s; bilek bükülmesi en çok "
          f"{thrust['wrist_bend_max_deg']:.0f}° ({thrust['wrist_bend_max_at_s']:.2f} s'de), pencerede {thrust['wrist_bend_window_max_deg']:.0f}°, bir karede en çok {thrust['wrist_bend_step_max_deg']:.0f}° döner; erişim açığı {thrust['reach_shortfall_cm']:.1f} cm; vuruş dışında tek karede uç adımı en çok {thrust['tip_step_outside_max_cm']:.0f} cm (kare {thrust['tip_step_outside_at_frame']}; giriş {thrust['ramp_in_s']:.2f} s, hat {thrust['hold_until_s']:.2f} s'ye dek); uzanmada uç (kalçaya göre sağ, ileri; yerden) "
          + ', '.join(f'{v:.2f}' for v in thrust['tip_at_reach_game_m']) + ' m')
# Karakterin kendi kemik uzayında poz dosyası (tam kareler): Duellum'un klip hattı için kaynak.
pose_out = {'fps': 30, 'frames': sc.frame_end, 'char': CHAR.name, 'bones': {}}
keyed = [pb.name for pb in arm.pose.bones]                   # sürülmeyen kemikler de (dinlenme): okuyan hat eski pozu taşımasın
for f in range(1, sc.frame_end + 1):
    sc.frame_set(f)
    for n in keyed:
        pb = arm.pose.bones[n]; q = pb.rotation_quaternion.normalized()
        e = pose_out['bones'].setdefault(n, {'quat': []}); e['quat'].append([round(v, 6) for v in q])
        if pb.parent is None: e.setdefault('loc', []).append([round(v, 5) for v in pb.location])
json.dump(pose_out, open(OUT / 'kukla_pose.json', 'w'))
for extra in ('truth.json',):                               # gerçek varsa yalnız ölçüm için yanına kopyalanır
    if (PTS.parent / extra).exists() and PTS.parent.resolve() != OUT.resolve(): shutil.copy(PTS.parent / extra, OUT / extra)
(OUT / 'fps.txt').write_text(f'{SRC_FPS:g}\n')
# 3. dışa aktarma ---------------------------------------------------------------------------------------------------
act = arm.animation_data.action; act.name = 'Kukla'
bpy.ops.object.select_all(action='DESELECT'); arm.select_set(True); bpy.context.view_layer.objects.active = arm
bpy.ops.export_scene.fbx(filepath=str(OUT / 'kukla.fbx'), use_selection=True, object_types={'ARMATURE'}, add_leaf_bones=False,
                         bake_anim=True, bake_anim_use_all_bones=True, bake_anim_use_nla_strips=False, bake_anim_use_all_actions=False,
                         bake_anim_force_startend_keying=True, bake_anim_step=1, bake_anim_simplify_factor=0,
                         apply_scale_options='FBX_SCALE_NONE', apply_unit_scale=True, armature_nodetype='NULL',
                         primary_bone_axis='Y', secondary_bone_axis='X', path_mode='STRIP')
json.dump({'points': str(PTS), 'fps': SRC_FPS, 'start_time_s': T0, 'sigma': SIGMA, 'rig_calib': arg('--rig-calib'), 'scale': float(scale), 'frames': len(T),
           'up_camera': up.tolist(), 'up_source': UP_SRC, 'end_frame': sc.frame_end,
           'foot_lock': locked if FOOT_LOCK else None, 'thrust': thrust}, open(OUT / 'puppet.json', 'w'), indent=1)
print(f"KUKLA puppet: {len(T)} kare → {OUT / 'kukla.fbx'} (30 fps, {sc.frame_end} kare), ölçek {scale:.3f}")
