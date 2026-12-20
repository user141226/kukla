"""kukla — kaldırıcı: 2D eklem noktalarından, kemik boyları bilinen iskeletle 3D poz kurar.

  <Blender python> blender/lift.py <klasör> [--focal k] [--ortho] [--calib calib.json]

--focal: normalize odak (lens / sensör genişliği); verilmezse truth.json'dan. --ortho: perspektifsiz (yalnız ölçekli dik).

Girdi: <klasör>/vision2d.json (Apple 2D modeli: görüntüde eklem yeri, doğru), <klasör>/vision.json (Apple 3D modeli:
yalnız ipucu olarak, hangi kemik kameraya doğru hangisi uzağa). Kemik boyları şimdilik truth.json'dan (Duellum
karakteriyle aynı iskelet); gerçek videoda karakterin iskeletinden gelir.

Yöntem (ölçekli dik izdüşüm, Taylor 2000):
  1. Kare başına ölçek s: görüntüdeki boy / gerçek boy oranının en büyüğü (en az kısalan kemik görüntü düzlemine
     paraleldir). Zamanla süzülür.
  2. Her kemik için derinlik farkı dz = ±√(L² − (l/s)²). Görüntüde kısa görünen kemik kameraya doğru ya da ters eğiktir.
  3. İşaret (doğru mu ters mi): Apple 3D ipucu + kareden kareye süreklilik (kemik başına Viterbi, iki durum).
  4. Kurulum perspektifle: kök derinliği Z = odak / ölçek; her eklem kendi görüntü ışını üzerinde, ebeveyninden
     kemik boyu uzaklıkta (iki çözüm: yakın/uzak, 3. adımın işareti seçer).
Çıktı: <klasör>/lift.json, compare.py'nin okuduğu biçimde (joints[j].pos = 4×4, cameraOrigin = birim).
Eksen: x sağ, y yukarı, z kameraya doğru (metre).
"""
import json, sys
import numpy as np
from pathlib import Path

DIR = Path(sys.argv[1])
ARGS = sys.argv[2:]
ORTHO = '--ortho' in ARGS
CALIB = json.load(open(ARGS[ARGS.index('--calib') + 1])) if '--calib' in ARGS else {}   # calibrate.py çıktısı
TREE = [('root', 'leftHip'), ('root', 'rightHip'), ('root', 'neck'),
        ('neck', 'leftShoulder'), ('neck', 'rightShoulder'),
        ('leftShoulder', 'leftElbow'), ('leftElbow', 'leftWrist'),
        ('rightShoulder', 'rightElbow'), ('rightElbow', 'rightWrist'),
        ('leftHip', 'leftKnee'), ('leftKnee', 'leftAnkle'),
        ('rightHip', 'rightKnee'), ('rightKnee', 'rightAnkle')]
SCALE_BONES = {('root', 'neck'), ('leftShoulder', 'leftElbow'), ('rightShoulder', 'rightElbow'),
               ('leftHip', 'leftKnee'), ('leftKnee', 'leftAnkle'), ('rightHip', 'rightKnee'), ('rightKnee', 'rightAnkle')}
JOINTS = ['root', 'neck'] + [c for _, c in TREE if c != 'neck']

truth = json.load(open(DIR / 'truth.json'))
v2 = {f['file']: f for f in json.load(open(DIR / 'vision2d.json'))['frames']}
v3 = {f['file']: f for f in json.load(open(DIR / 'vision.json'))['frames']}
files = [fr['file'] for fr in truth['frames']]
FOCAL = float(ARGS[ARGS.index('--focal') + 1]) if '--focal' in ARGS else truth['lens_mm'] / truth['sensor_mm']
T = len(files)
def img_wh(d):
    fdir = d / 'frames'
    if not fdir.exists(): return (int(truth.get('res', 960)), int(truth.get('res_y', truth.get('res', 960))))
    imgs = sorted(p for p in fdir.iterdir() if p.suffix.lower() in ('.png', '.jpg', '.jpeg'))
    if not imgs: return (int(truth.get('res', 960)), int(truth.get('res_y', truth.get('res', 960))))
    with open(imgs[0], 'rb') as f:
        h = f.read(24)
        if h[:8] == b'\x89PNG\r\n\x1a\n': return int.from_bytes(h[16:20], 'big'), int.from_bytes(h[20:24], 'big')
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
                    seg = f.read(5); return int.from_bytes(seg[3:5], 'big'), int.from_bytes(seg[1:3], 'big')
                f.seek(ln - 2, 1)
    return (int(truth.get('res', 960)), int(truth.get('res_y', truth.get('res', 960))))
W_IMG, H_IMG = img_wh(DIR); ASP = H_IMG / W_IMG

# ---------------------------------------------------------------- kemik boyları (iskeletten)
def truth_joint(J, n):
    if n == 'neck': return (np.array(J['leftShoulder']) + np.array(J['rightShoulder'])) / 2
    return np.array(J[n])
L = {b: np.median([np.linalg.norm(truth_joint(fr['joints'], b[1]) - truth_joint(fr['joints'], b[0]))
                   for fr in truth['frames']]) * CALIB.get(f'{b[0]}-{b[1]}', 1.0) for b in TREE}

# ---------------------------------------------------------------- 2D noktalar: eksikleri doldur, hafif süz
P2 = np.full((T, len(JOINTS), 2), np.nan)
for t, f in enumerate(files):
    js = v2.get(f, {}).get('joints', {})
    for i, j in enumerate(JOINTS):
        if j in js: P2[t, i] = js[j]['img']
        elif j == 'neck' and 'leftShoulder' in js and 'rightShoulder' in js:
            P2[t, i] = (np.array(js['leftShoulder']['img']) + np.array(js['rightShoulder']['img'])) / 2
        elif j == 'root' and 'leftHip' in js and 'rightHip' in js:
            P2[t, i] = (np.array(js['leftHip']['img']) + np.array(js['rightHip']['img'])) / 2
missing = int(np.isnan(P2[..., 0]).sum())
for i in range(len(JOINTS)):
    for c in range(2):
        x = P2[:, i, c]; ok = ~np.isnan(x)
        if not ok.any(): sys.exit(f'KUKLA lift HATA: {JOINTS[i]} hiçbir karede bulunamadı')
        P2[:, i, c] = np.interp(np.arange(T), np.flatnonzero(ok), x[ok])

def smooth(X, sigma):
    if sigma <= 0 or len(X) < 2: return X
    r = int(3 * sigma); k = np.exp(-0.5 * (np.arange(-r, r + 1) / sigma) ** 2); k /= k.sum()
    P = np.pad(X, ((r, r),) + ((0, 0),) * (X.ndim - 1), mode='reflect') if len(X) > r else np.pad(X, ((r, r),) + ((0, 0),) * (X.ndim - 1), mode='edge')
    return np.stack([sum(k[i] * P[i + t] for i in range(2 * r + 1)) for t in range(len(X))])
P2 = smooth(P2, 1.0)
# Görüntü genişliği biriminde (kare olmayan 16:9 vb. videoda y ekseni en-boy oranıyla ölçeklenir; karede ASP = 1)
P2w = np.stack([P2[..., 0] - 0.5, (P2[..., 1] - 0.5) * ASP], axis=-1)
IX = {j: i for i, j in enumerate(JOINTS)}

# ---------------------------------------------------------------- 1. ölçek
ratios = np.array([[np.linalg.norm(P2w[t, IX[c]] - P2w[t, IX[p]]) / L[(p, c)] for (p, c) in TREE if (p, c) in SCALE_BONES]
                   for t in range(T)])
s_raw = ratios.max(axis=1)
s = np.array([np.median(s_raw[max(0, t - 7):t + 8]) for t in range(T)])   # zamanla süz (medyan, ±7 kare)

# ---------------------------------------------------------------- 2–3. derinlik farkı ve işareti
def vision3d(t):
    f = v3.get(files[t], {})
    if 'joints' not in f: return None
    turn = np.array(f['cameraOrigin']).reshape(4, 4).T[:3, :3]
    J = {j: turn @ np.array(f['joints'][j]['pos'][12:15]) for j in f['joints']}
    J['neck'] = (J['leftShoulder'] + J['rightShoulder']) / 2
    return J
V3 = [vision3d(t) for t in range(T)]

# Apple 3D'nin ekseni: görüntü x/y'si ile hangi eksen hangi yönde örtüşüyor? (bir kez, veriden)
dx2, dx3 = [], []
for t in range(T):
    if V3[t] is None: continue
    for p, c in TREE:
        dx2.append(P2w[t, IX[c]] - P2w[t, IX[p]]); dx3.append(V3[t][c] - V3[t][p])
dx2, dx3 = np.array(dx2), np.array(dx3)
C = np.array([[np.corrcoef(dx2[:, a], dx3[:, b])[0, 1] for b in range(3)] for a in range(2)])
ax_x = int(np.argmax(np.abs(C[0])))
ax_y = max((b for b in range(3) if b != ax_x), key=lambda b: abs(C[1, b]))
ax_z = 3 - ax_x - ax_y
sx, sy = np.sign(C[0, ax_x]), np.sign(C[1, ax_y])
sz = np.sign(np.linalg.det(np.array([np.eye(3)[ax_x] * sx, np.eye(3)[ax_y] * sy, np.eye(3)[ax_z]]))) # sağ el kuralı
def apple_dz(t, p, c):   # Apple 3D'ye göre çocuk ebeveynden ne kadar kameraya yakın (+)
    if V3[t] is None: return 0.0
    return sz * (V3[t][c] - V3[t][p])[ax_z]

W_PRIOR, W_SWITCH = 1.0, 4.0
dz, sign_st = {}, {}
for b in TREE:
    p, c = b
    mag = np.array([np.sqrt(max(L[b] ** 2 - (np.linalg.norm(P2w[t, IX[c]] - P2w[t, IX[p]]) / s[t]) ** 2, 0)) for t in range(T)])
    prior = np.array([apple_dz(t, p, c) for t in range(T)])
    cand = np.stack([mag, -mag], axis=1)                          # (kare, 2 durum)
    unary = W_PRIOR * np.abs(cand - np.clip(prior, -L[b], L[b])[:, None]) / L[b]
    cost = unary[0].copy(); back = np.zeros((T, 2), int)
    for t in range(1, T):
        trans = W_SWITCH * np.abs(cand[t][None, :] - cand[t - 1][:, None]) / L[b]   # [önceki, şimdiki]
        tot = cost[:, None] + trans
        back[t] = tot.argmin(axis=0); cost = tot.min(axis=0) + unary[t]
    st = np.zeros(T, int); st[-1] = cost.argmin()
    for t in range(T - 1, 0, -1): st[t - 1] = back[t, st[t]]
    dz[b] = cand[np.arange(T), st]; sign_st[b] = st

# ---------------------------------------------------------------- 3D kur: kökten zincir boyunca
def ray(t, j):   # kamera kökte, -z'ye bakar; görüntü noktasından geçen ışın
    u, v = P2w[t, IX[j]]
    return np.array([u / FOCAL, v / FOCAL, -1.0])
out = []
for t in range(T):
    if ORTHO:
        P = {'root': np.zeros(3)}
        for b in TREE:
            p, c = b
            d2 = (P2w[t, IX[c]] - P2w[t, IX[p]]) / s[t]
            P[c] = P[p] + np.array([d2[0], d2[1], dz[b][t]])
    else:
        P = {'root': ray(t, 'root') * (FOCAL / s[t])}          # s: görüntü birimi / metre ≈ odak / derinlik
        for b in TREE:
            p, c = b
            d = ray(t, c); a = d @ d; h = d @ P[p]; disc = h * h - a * (P[p] @ P[p] - L[b] ** 2)
            r = np.sqrt(max(disc, 0.0))
            k = (h - r) / a if sign_st[b][t] == 0 else (h + r) / a     # yakın çözüm = kameraya doğru (durum 0)
            P[c] = d * k
        P = {j: x - P['root'] for j, x in P.items()}
    joints = {}
    for j, x in P.items():
        m = np.eye(4); m[:3, 3] = x
        joints[j] = {'pos': m.T.flatten().tolist()}
    out.append({'file': files[t], 'cameraOrigin': np.eye(4).flatten().tolist(), 'joints': joints})
json.dump({'frames': out}, open(DIR / 'lift.json', 'w'))
print(f"KUKLA lift: {T} kare, eksik 2D nokta {missing} (dolduruldu), Apple 3D ekseni x→{'xyz'[ax_x]}{'+' if sx > 0 else '-'} "
      f"y→{'xyz'[ax_y]}{'+' if sy > 0 else '-'} derinlik {'xyz'[ax_z]}{'+' if sz > 0 else '-'} "
      f"(uyum {abs(C[0, ax_x]):.2f}/{abs(C[1, ax_y]):.2f})")
