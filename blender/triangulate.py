"""kukla — çok kamera: aynı hareketi birden çok açıdan gören Apple 2D noktalarından üçgenleme ile 3D.

  <Blender python> blender/triangulate.py <çıktı klasörü> <klasör1> <klasör2> [<klasör3> ...] [--plain]

Klasörler aynı hareketin farklı kamera açılarıdır: render_truth.py çizimleri (kamera truth.json'dan bilinir) ya da
dış videolar (run_real.sh + fit_camera.py; kamera camera.json'dan). Kareler gerçeğin kare numarasıyla eşlenir
(truth_frame). Kameralar bilindiği ya da gerçekten kestirildiği için bu bir üst sınırdır.
  ... --cams <selfcal.json>: kameralar ve kare eşlemesi selfcal.py'nin gerçeksiz kestiriminden gelir (gerçek yalnız
  ölçüm için truth.json olarak kopyalanır).

Yöntem (13 Kas 2026; hata bütçesi: gövde hatasının tamamı 2D okumada doğuyor, README "Gövde hatası"):
1. Sol/sağ: Apple 2D modeli arkadan ya da yandan görülen karede sol ve sağı karıştırabilir. Durum = her kamera için
   "etiketler doğru" ya da "bütün gövde sol↔sağ ters". Kare başına maliyet: o etiketlerle üçgenlemenin izdüşüm hatası
   + çevirme cezası (Apple'ın etiketi varsayılan olarak doğru); kareler arası maliyet: eklemlerin yer değiştirmesi
   (bütün kameralar birden ters etiketlediğinde izdüşüm iki seçeneği ayıramaz, süreklilik ayırır). Bütün klip için en
   ucuz yol birlikte seçilir (Viterbi; kare kare seçim bir kez yanlış duruma düşünce orada kalıyordu).
2. Sağlam, zamanda düzgün üçgenleme, eklem başına bütün klip birlikte: izdüşüm hatası (Cauchy ağırlıklı: bir kameranın
   kopuk noktası kendiliğinden düşer, öteki kameranın ışını ve komşu kareler boşluğu doldurur) + ivme cezası (eklem
   bir kareden ötekine ışınlanamaz; kalça ve omuz ağır, bilek hafif). Gözlem gürültüsü kişinin görüntüdeki boyuna
   oranlıdır. İki kameranın göremediği kare artık "önceki kareyi koru" değil, ışın + süreklilik.
3. Kemik boyu: boylar klip boyunca sabit, sol = sağ (medyan); her eklem komşularına göre bu boya yumuşakça çekilir.
--plain: 13 Kas 2026 öncesi yöntem (kare başına doğrusal üçgenleme, ilk kamera esas alınarak kare kare sol/sağ
seçimi); eski sayıları yeniden üretmek için.
Çıktı: <çıktı klasörü>/tri.json (compare.py biçimi; kaynak adı 'tri') + truth.json kopyası.
"""
import json, sys, shutil, hashlib
import numpy as np
from pathlib import Path

ARGS = sys.argv[1:]
PLAIN = '--plain' in ARGS
if PLAIN: ARGS.remove('--plain')
CAMS = CAMS_ID = CAMS_PATH = None
if '--cams' in ARGS:
    i = ARGS.index('--cams'); CAMS_PATH = Path(ARGS[i + 1]).resolve(); CAMS = json.load(open(CAMS_PATH)); CAMS_ID = hashlib.sha1(open(CAMS_PATH, 'rb').read()).hexdigest(); del ARGS[i:i + 2]
OUT = Path(ARGS[0]); OUT.mkdir(parents=True, exist_ok=True)
DIRS = [Path(d) for d in ARGS[1:]]
JOINTS = ['leftShoulder', 'leftElbow', 'leftWrist', 'rightShoulder', 'rightElbow', 'rightWrist',
          'leftHip', 'leftKnee', 'leftAnkle', 'rightHip', 'rightKnee', 'rightAnkle']

def fps_of(d):
    if (d / 'fps.txt').exists(): return float(open(d / 'fps.txt').read())
    if (d / 'truth.json').exists(): return float(json.load(open(d / 'truth.json')).get('fps', 30))
    return 30.0
def img_wh(p):
    with open(p, 'rb') as f:
        h = f.read(24)
        if h[:8] == b'\x89PNG\r\n\x1a\n':
            return int.from_bytes(h[16:20], 'big'), int.from_bytes(h[20:24], 'big')
        if h[:2] == b'\xff\xd8':
            f.seek(2)
            while True:
                b = f.read(1)
                while b == b'\xff': b = f.read(1)
                if not b: break
                m = b[0]
                if m in (0xd8, 0xd9) or 0xd0 <= m <= 0xd7 or m == 0x01: continue
                ln = int.from_bytes(f.read(2), 'big')
                if m in (0xc0, 0xc1, 0xc2, 0xc3, 0xc5, 0xc6, 0xc7, 0xc9, 0xca, 0xcb, 0xcd, 0xce, 0xcf):
                    seg = f.read(5)
                    return int.from_bytes(seg[3:5], 'big'), int.from_bytes(seg[1:3], 'big')
                f.seek(ln - 2, 1)
    return None
def first_frame_wh(d):
    fdir = d / 'frames'
    if not fdir.exists(): return (1, 1)
    imgs = sorted(p for p in fdir.iterdir() if p.suffix.lower() in ('.png', '.jpg', '.jpeg'))
    if not imgs:
        if any(fdir.iterdir()):
            sys.exit(f'KUKLA tri HATA: {d}/frames içinde PNG veya JPEG yok; görüntünün en-boy oranı okunamıyor')
        return (1, 1)
    wh = img_wh(imgs[0])
    if wh is None:
        sys.exit(f'KUKLA tri HATA: {imgs[0]} okunamadı; görüntünün en-boy oranı belirlenemiyor')
    return wh
def mirror(j): return j.replace('left', 'right') if j.startswith('left') else j.replace('right', 'left')
def match_view(vlist, d):
    dr = d.resolve()
    v = next((vv for vv in vlist if Path(vv['dir']).resolve() == dr), None)
    if v is not None: return v
    hits = [vv for vv in vlist if not Path(vv['dir']).is_absolute() and dr.parts[-len(Path(vv['dir']).parts):] == Path(vv['dir']).parts]
    return hits[0] if len(hits) == 1 else None
def resolve_ref(v0):
    for d in DIRS:
        if match_view([v0], d) is not None: return d
    p = Path(v0['dir'])
    if p.exists(): return p
    if CAMS_PATH is not None and not p.is_absolute():
        for anc in CAMS_PATH.parents:
            if (anc / p / 'vision2d.json').exists(): return anc / p
    return p
REF_DIR, REF_FRAMES, REF_FPS = None, None, None
if CAMS:
    REF_DIR = resolve_ref(CAMS['views'][0])
    if (REF_DIR / 'vision2d.json').exists():
        REF_FRAMES = json.load(open(REF_DIR / 'vision2d.json'))['frames']
        REF_FPS = fps_of(REF_DIR)
views, order = [], []
for d in DIRS:
    fr = json.load(open(d / 'vision2d.json'))['frames']
    byfile = {f['file']: f for f in fr}
    w_img, h_img = first_frame_wh(d)
    if CAMS:
        c = match_view(CAMS['views'], d)
        if c is None: sys.exit(f'KUKLA tri HATA: {d} klasörü --cams dosyasında bulunamadı')
        P, keys = np.array(c['P'], dtype=float), c['keys']
        v2 = {k: byfile.get(f, {}) for f, k in keys.items()}
        if not PLAIN and 'sync' in c:
            # Ana videonun (selfcal'deki views[0]) n. karesi bu videoda x = (a·n/fps_A + b)·fps_B anına düşer;
            # çoğu zaman iki karenin arasıdır. En yakın kareyi almak (keys) yarım kareye kadar kaydırır ve a < 1 iken
            # iki ana karenin aynı kareye düşmesi birini gözlemsiz bırakır; burada iki komşu kare arası doğrusal örneklenir.
            if REF_FRAMES is None:
                sys.exit(f'KUKLA tri HATA: selfcal ana kamerası ({REF_DIR}) okunamıyor')
            fa, fb = REF_FPS, fps_of(d); asp_d = h_img / w_img
            v2 = {}; ord_d = []
            for n in range(len(REF_FRAMES)):
                x = (c['sync']['a'] * n / fa + c['sync']['b']) * fb; i0 = int(np.floor(x + 1e-6)); w = min(max(x - i0, 0.0), 1.0)
                if i0 < -1 or i0 >= len(fr): continue
                if d == DIRS[0]:
                    fn = REF_FRAMES[n]['file'] if d.resolve() == REF_DIR.resolve() else fr[int(np.clip(round(x), 0, len(fr) - 1))]['file']
                    ord_d.append((n, fn))
                j0 = fr[i0].get('joints', {}) if i0 >= 0 else {}; j1 = fr[i0 + 1].get('joints', {}) if i0 + 1 < len(fr) else {}
                # İki komşu karede Apple'ın sol/sağ etiketi farklıysa (eklemler kendi adlarına değil karşı adlarına yakın)
                # araları karıştırılmaz: karışım iki uzvun ortasına düşer, hiçbir etikete uymaz. En yakın kare alınır.
                both = [j for j in JOINTS if j in j0 and j in j1 and mirror(j) in j1]
                gap = lambda a, b: float(np.hypot(j0[a]['img'][0] - j1[b]['img'][0], (j0[a]['img'][1] - j1[b]['img'][1]) * asp_d))
                if both and sum(gap(j, mirror(j)) for j in both) < sum(gap(j, j) for j in both): w = float(round(w))
                out = {}
                for j in set(j0) | set(j1):
                    if j in j0 and j in j1:
                        out[j] = {'img': ((1 - w) * np.array(j0[j]['img']) + w * np.array(j1[j]['img'])).tolist(), 'conf': (1 - w) * j0[j]['conf'] + w * j1[j]['conf']}
                    elif j in j0 and w < 0.25: out[j] = j0[j]
                    elif j in j1 and w > 0.75: out[j] = j1[j]
                if out: v2[n] = {'joints': out}
            if d == DIRS[0]: order = ord_d
        elif d == DIRS[0]:
            order = sorted((k, f) for f, k in keys.items())
    else:
        t = json.load(open(d / 'truth.json'))
        if (d / 'camera.json').exists():
            P = np.array(json.load(open(d / 'camera.json'))['P'], dtype=float)
            # DLT matrisi işaret/ölçek belirsiz olabilir: kameranın önündeki noktalar için z > 0 ve ||P[2,:3]|| = 1
            pts_t = np.array([fr_['joints'][j] for fr_ in t['frames'] for j in JOINTS if j in fr_['joints']])
            if len(pts_t):
                sgn = 1.0 if np.median(pts_t @ P[2, :3] + P[2, 3]) >= 0 else -1.0
                P = P * (sgn / max(np.linalg.norm(P[2, :3]), 1e-12))
        else:
            k = t['lens_mm'] / t['sensor_mm']
            ku, kv = k * max(1.0, h_img / w_img), k * max(1.0, w_img / h_img)
            K = np.array([[ku, 0, 0.5], [0, kv, 0.5], [0, 0, 1]])
            P = K @ np.diag([1, 1, -1]) @ np.linalg.inv(np.array(t['camera_world']))[:3, :]   # Blender kamerası -z'ye bakar
        keys = {fr_['file']: fr_.get('truth_frame', i) for i, fr_ in enumerate(t['frames'])}
        v2 = {k: byfile.get(f, {}) for f, k in keys.items()}
        if d == DIRS[0]: order = sorted((k, f) for f, k in keys.items())   # çıktı kareleri: ilk kameranın kareleri
    views.append((P, v2, h_img / w_img))
if (DIRS[0] / 'truth.json').exists(): shutil.copy(DIRS[0] / 'truth.json', OUT / 'truth.json')   # yalnız ölçüm için

def triangulate(obs):
    A = []
    for P, (u, v), w in obs:
        A += [w * (u * P[2] - P[0]), w * (v * P[2] - P[1])]
    X = np.linalg.svd(np.array(A))[2][-1]
    return X[:3] / X[3]

import itertools
def reproj(P, X, uv):
    q = P @ np.r_[X, 1]; return np.hypot(q[0] / q[2] - uv[0], q[1] / q[2] - uv[1])
def write(frames, note):
    json.dump({'frames': frames, 'cams': CAMS_ID or 'truth'}, open(OUT / 'tri.json', 'w'))   # hangi kameralarla (dosyanın sha1'i): kuklacı yukarı yönü için bakar
    print(f"KUKLA tri: {len(frames)} kare, {len(DIRS)} kamera; {note}")
def record(file, X):
    J = {j: X[k] for k, j in enumerate(JOINTS)}; J['root'] = (J['leftHip'] + J['rightHip']) / 2
    joints = {}
    for j, x in J.items():
        m = np.eye(4); m[:3, 3] = x; joints[j] = {'pos': m.T.flatten().tolist()}
    return {'file': file, 'cameraOrigin': np.eye(4).flatten().tolist(), 'joints': joints}

W_CONT = 0.02      # izdüşüm hatası (görüntü birimi) karşısında süreklilik (metre) ağırlığı
W_FLIP = 0.002     # kamera başına etiket çevirme cezası (görüntü birimi, 960 px'te ~2 px)
V_MISS = 0.08      # iki kamerada eşleşemeyen eklem cezası (görüntü birimi): ters etiket eşleşmeleri bozarak 0 maliyet kazanmasın
if PLAIN:
    frames, used, swaps = [], [], 0
    last = {}
    for key, file in order:
        if not all(key in v2 for _, v2, _ in views): continue
        seen = [v2[key].get('joints', {}) for _, v2, _ in views]
        best = None
        # ilk kameranın etiketi esas: bütün kameraları birlikte çevirmek izdüşümü değiştirmez, yalnız sol ve sağın adını
        # takas eder; süreklilik bir kez o duruma düşeni orada tutuyordu (bıçaklı Blender çiftinde 79 kamera-kare)
        for flips in ((False,) + f for f in itertools.product([False, True], repeat=len(views) - 1)):
            J, err = {}, 0.0
            for j in JOINTS:
                obs = [(P, sj[mirror(j) if fl else j]['img'], sj[mirror(j) if fl else j]['conf'])
                       for (P, _, _), sj, fl in zip(views, seen, flips) if (mirror(j) if fl else j) in sj]
                if len(obs) >= 2:
                    J[j] = triangulate(obs); err += sum(reproj(P, J[j], uv) for P, uv, _ in obs) / len(obs)
                else:
                    err += V_MISS
            err += W_FLIP * sum(flips)                           # Apple'ın etiketi varsayılan olarak doğru
            if last:                                             # süreklilik: aynalı birleşim önceki kareden uzak düşer
                err += W_CONT * sum(np.linalg.norm(J[j] - last[j]) if j in J else 0.25 for j in last)
            if best is None or err < best[0]: best = (err, J, flips)
        swaps += sum(best[2])
        J = best[1]
        for j in JOINTS:
            used.append(j in J)
            if j in J: last[j] = J[j]
            elif j in last: J[j] = last[j]                     # iki kamera göremediyse önceki kareyi koru
        if len(J) < len(JOINTS): continue
        frames.append(record(file, [J[j] for j in JOINTS]))
    used = np.array(used)
    write(frames, f"sol/sağ düzeltilen kamera-kare {swaps}, iki kameranın göremediği eklem-kare {int((~used).sum())} (--plain)")
    sys.exit(0)

# ---------------------------------------------------------------------------------------------------------------------
V_CONT, V_CAP = 0.05, 0.5      # Viterbi: eklem başına yer değiştirme ağırlığı (görüntü birimi / metre) ve tavanı (metre)
S_REL = 0.012                  # 2D gözlem gürültüsü, kişinin görüntüdeki boyuna (eklem kutusunun büyük kenarı) oranla
S_ACC = 27.0                   # ivme ölçeği, m/s² (dirsek ve diz); eklem türüne göre çarpan:
ACC_FAC = {'Shoulder': 0.5, 'Elbow': 1.0, 'Wrist': 1.5, 'Hip': 0.25, 'Knee': 1.0, 'Ankle': 1.5}
CAUCHY = 2.0                   # sağlam ağırlık: hata bu kadar gürültü ölçeğini aşınca gözlem yarı ağırlığa iner
S_BONE, SWEEPS = 0.05, 2       # kemik boyu sapması ölçeği (oran) ve tur sayısı
S_STAY = 1.0                   # m: başlangıç kestirimine çok zayıf bağ (hiç gözlemi olmayan uçlar savrulmasın)
BONES = [(0, 1), (1, 2), (3, 4), (4, 5), (6, 7), (7, 8), (9, 10), (10, 11), (0, 3), (6, 9)]
SYM = [0, 1, 0, 1, 2, 3, 2, 3, 4, 5]    # sol ve sağ eşi aynı boyda
MIR = [JOINTS.index(mirror(j)) for j in JOINTS]

keys = [k for k, _ in order]; nk, nc = len(keys), len(views)
U = np.full((nc, nk, 12, 2), np.nan); C = np.zeros((nc, nk, 12)); ASP = [asp for _, _, asp in views]
for c, (P, v2, _) in enumerate(views):
    for i, k in enumerate(keys):
        for q, j in enumerate(JOINTS):
            p = v2.get(k, {}).get('joints', {}).get(j)
            if p and p['conf'] > 0: U[c, i, q] = p['img']; C[c, i, q] = p['conf']
PS = [P for P, _, _ in views]
seen2 = (~np.isnan(U[..., 0])).any(axis=2).sum(axis=0) >= 2          # en az iki kameranın insan gördüğü kareler
if not seen2.any(): sys.exit('KUKLA tri HATA: hiçbir karede iki kamera birden insan görmüyor')
i0, i1 = np.flatnonzero(seen2)[[0, -1]]                             # uçlardaki tek kameralı kareler atılır
U, C, keys, order = U[:, i0:i1 + 1], C[:, i0:i1 + 1], keys[i0:i1 + 1], order[i0:i1 + 1]; nk = len(keys)
if nk < 3: sys.exit(f'KUKLA tri HATA: iki kameranın birlikte gördüğü aralık {nk} kare; en az 3 kare gerekir')
DT = 1.0 / (REF_FPS if (CAMS and REF_FPS is not None) else fps_of(DIRS[0]))

def dlt(uv, w, cams):
    A = []
    for c, (u, v), wi in zip(cams, uv, w):
        P = PS[c]; A += [wi * (u * P[2] - P[0]), wi * ASP[c] * (v * P[2] - P[1])]
    X = np.linalg.svd(np.array(A))[2][-1]; return X[:3] / X[3]
def proj(c, X):
    q = X @ PS[c][:, :3].T + PS[c][:, 3]; return q[..., :2] / q[..., 2:]
def res2(c, X, uv):   # izdüşüm hatası, görüntü genişliği biriminde (kare olmayan görüntüde y ekseni en-boy oranıyla)
    d = proj(c, X) - uv; return np.hypot(d[..., 0], d[..., 1] * ASP[c])

# 1. sol/sağ: gövde bazında, bütün klip birlikte --------------------------------------------------------------------
states = list(itertools.product([0, 1], repeat=nc))
cost = np.zeros((nk, len(states))); pos = np.full((nk, len(states), 12, 3), np.nan)
for i in range(nk):
    for s, st in enumerate(states):
        for q in range(12):
            cams = [c for c in range(nc) if not np.isnan(U[c, i, MIR[q] if st[c] else q, 0])]
            if len(cams) < 2:
                cost[i, s] += V_MISS; continue
            uv = [U[c, i, MIR[q] if st[c] else q] for c in cams]
            X = dlt(uv, [C[c, i, MIR[q] if st[c] else q] for c in cams], cams); pos[i, s, q] = X
            cost[i, s] += np.mean([res2(c, X, u) for c, u in zip(cams, uv)])
        cost[i, s] += W_FLIP * sum(st)
Dv = cost[0].copy(); back = np.zeros((nk, len(states)), int)
for i in range(1, nk):
    step = np.linalg.norm(pos[i][None] - pos[i - 1][:, None], axis=-1)       # (önceki durum, şimdiki durum, eklem)
    step_pen = np.where(np.isnan(step), 0.25 * V_CAP, np.minimum(step, V_CAP))
    tot = Dv[:, None] + V_CONT * step_pen.sum(axis=-1); back[i] = tot.argmin(0); Dv = tot.min(0) + cost[i]
s = int(Dv.argmin()); path = [s]
for i in range(nk - 1, 0, -1): s = back[i, s]; path.append(s)
path = path[::-1]; swaps = 0
for i in range(nk):
    for c in range(nc):
        if states[path[i]][c]: U[c, i] = U[c, i, MIR]; C[c, i] = C[c, i, MIR]; swaps += 1

# 2. sağlam, zamanda düzgün üçgenleme --------------------------------------------------------------------------------
ext = []
for c in range(nc):
    ok_c = ~np.isnan(U[c, ..., 0])
    vals = []
    for i in range(nk):
        if ok_c[i].sum() >= 2:
            ux = U[c, i, ok_c[i], 0]; uy = U[c, i, ok_c[i], 1]
            vals.append(max(ux.max() - ux.min(), (uy.max() - uy.min()) * ASP[c]))
    ext.append(float(np.median(vals)) if vals and np.median(vals) > 1e-6 else 1.0)
S_PX = [S_REL * e for e in ext]                                             # kamera başına gözlem gürültüsü
X0 = np.full((nk, 12, 3), np.nan); idx = np.arange(nk)
for i in range(nk):
    for q in range(12):
        cams = [c for c in range(nc) if not np.isnan(U[c, i, q, 0])]
        if len(cams) >= 2: X0[i, q] = dlt([U[c, i, q] for c in cams], [C[c, i, q] for c in cams], cams)
for q in range(12):
    ok = ~np.isnan(X0[:, q, 0])
    if not ok.any(): sys.exit(f'KUKLA tri HATA: {JOINTS[q]} hiçbir karede iki kamerada birden görünmüyor')
    for d in range(3): X0[:, q, d] = np.interp(idx, idx[ok], X0[ok, q, d])
ACC = np.zeros((3 * (nk - 2), 3 * nk))
for t in range(1, nk - 1):
    for d in range(3): ACC[3 * (t - 1) + d, [3 * (t - 1) + d, 3 * t + d, 3 * (t + 1) + d]] = 1, -2, 1
def solve_joint(q, X, extra=None, iters=8):
    """Bir eklemin bütün klipteki yolu: ağırlıklı en küçük kareler, ağırlıklar her turda izdüşüm hatasından (IRLS);
    eşik geniş başlar, daralır (kötü başlangıçtan kurtulmak için). extra: ek doğrusal satırlar (kemik boyu)."""
    acc = ACC / (S_ACC * next(f for k, f in ACC_FAC.items() if JOINTS[q].endswith(k)) * DT * DT)
    Wr = np.ones((nc, nk))
    for it in range(iters):
        cs = CAUCHY * (4.0 if it < 2 else 2.0 if it < 4 else 1.0) if iters >= 8 else CAUCHY
        rows, rhs = [], []
        for c in range(nc):
            P = PS[c]; z = np.maximum(X @ P[2, :3] + P[2, 3], 1e-3); e = res2(c, X, U[c, :, q]) / S_PX[c]
            for t in np.flatnonzero(~np.isnan(U[c, :, q, 0])):
                Wr[c, t] = 1 / (1 + (e[t] / cs) ** 2); w = np.sqrt(C[c, t, q] * Wr[c, t]) / (S_PX[c] * z[t])
                for o, a in ((0, 1.0), (1, ASP[c])):
                    r = np.zeros(3 * nk); r[3 * t:3 * t + 3] = w * a * (U[c, t, q, o] * P[2, :3] - P[o, :3]); rows.append(r)
                    rhs.append(-w * a * (U[c, t, q, o] * P[2, 3] - P[o, 3]))
        A = np.vstack([np.array(rows), acc, np.eye(3 * nk) / S_STAY]); b = np.r_[rhs, np.zeros(len(acc)), X0[:, q].reshape(-1) / S_STAY]
        if extra is not None: A = np.vstack([A, extra[0]]); b = np.r_[b, extra[1]]
        X = np.linalg.solve(A.T @ A, A.T @ b).reshape(nk, 3)
    return X, Wr
X = X0.copy(); WR = np.ones((12, nc, nk))
for q in range(12): X[:, q], WR[q] = solve_joint(q, X[:, q])
# 3. kemik boyu --------------------------------------------------------------------------------------------------------
for _ in range(SWEEPS):
    Ls = np.array([np.median(np.linalg.norm(X[:, a] - X[:, b], axis=1)) for a, b in BONES])
    L = np.array([Ls[[k for k in range(len(BONES)) if SYM[k] == g]].mean() for g in SYM])
    for q in range(12):
        rows, rhs = [], []
        for (a, b), l in zip(BONES, L):
            if q not in (a, b) or l <= 1e-6: continue
            o = b if q == a else a; dh = X[:, q] - X[:, o]; dn = np.linalg.norm(dh, axis=1, keepdims=True)
            for t in range(nk):                               # |X_q − X_o| = l, şimdiki yön etrafında doğrusallaştırılmış
                if dn[t, 0] <= 1e-6: continue
                d_unit = dh[t] / dn[t, 0]
                r = np.zeros(3 * nk); r[3 * t:3 * t + 3] = d_unit / (S_BONE * l); rows.append(r); rhs.append((l + d_unit @ X[t, o]) / (S_BONE * l))
        if rows: X[:, q], WR[q] = solve_joint(q, X[:, q], extra=(np.array(rows), np.array(rhs)), iters=4)
has = ~np.isnan(U[..., 0]).transpose(2, 0, 1)                                # (eklem, kamera, kare)
lone = int(((has & (WR > 0.5)).sum(1) < 2).sum())                            # güvenilir gözlemi ikiden az olan eklem-kare
Lf = np.stack([np.linalg.norm(X[:, a] - X[:, b], axis=1) for a, b in BONES], 1)
write([record(f, X[i]) for i, (_, f) in enumerate(order)],
      f"sol/sağ düzeltilen kamera-kare {swaps}, ağırlığı düşen gözlem %{100 * (WR[has] < 0.5).mean():.1f}, iki güvenilir "
      f"gözlemi olmayan eklem-kare {lone}, kemik boyu sapması medyan %{100 * np.median(np.abs(Lf / np.median(Lf, 0) - 1)):.1f}")
