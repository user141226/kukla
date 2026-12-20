"""kukla — öz-kalibrasyon: videoların zaman eşlemesini ve kameralarını gerçeği kullanmadan kestirir.

  <Blender python> blender/selfcal.py <çıktı klasörü> <klasör A> <klasör B> [<klasör C> ...]
      (her klasörde frames/, vision2d.json, fps.txt)

Gerçek (truth.json) hiç okunmaz; yalnız videoların Apple 2D noktaları kullanılır. A ana videodur (zaman ve dünya
ekseni onun kamerası); her ek video A ile eşlenir.
1. Zaman: B'nin zamanı A'nınkine doğrusal bağlı varsayılır, t_B = a·t_A + b (hız farkı ve kayma). Doğru eşlemede
   aynı anın iki görüntüsü tek bir epipolar geometriye (temel matris F) uyar, yanlış eşlemede uymaz. a, b ızgarası
   taranır; F'ye göre epipolar hatanın (Sampson, medyan) en küçük olduğu eşleme seçilir.
2. Kamera: odak uzaklıkları bilinmiyor (yapay zekâ videosu); optik merkez görüntü merkezi varsayılır. Her odak
   çifti F'den bir göreli dönüş ve öteleme verir. Yanlış odak üçgenlenen gövdeyi çarpıtır: hareket ettikçe kemik
   boyları değişir, sol ve sağ kol eşit çıkmaz. Odak ızgarasında kemik boyu en tutarlı çiftten başlanır; sonra
   izdüşüm hatası + kemik boyu tutarlılığı birlikte en küçüklenir (Nelder–Mead). Önce her ek video A ile çift olarak,
   ikiden fazla videoda sonra bütün kameralar birlikte.
3. Ölçek: bacak boyu (kalça → diz → ayak bileği) 0,85 m varsayılır; kemik açısını etkilemez.
Çıktı: <çıktı klasörü>/selfcal.json {views: [{dir, P (Apple 'img' koordinatlarında), keys: dosya → ortak kare}], ...}.
triangulate.py --cams bu dosyayı kullanır.
"""
import json, sys
import numpy as np
from pathlib import Path

OUT = Path(sys.argv[1]); OUT.mkdir(parents=True, exist_ok=True)
DIRS = [Path(d) for d in sys.argv[2:]]
JOINTS = ['leftShoulder', 'leftElbow', 'leftWrist', 'rightShoulder', 'rightElbow', 'rightWrist',
          'leftHip', 'leftKnee', 'leftAnkle', 'rightHip', 'rightKnee', 'rightAnkle']
BONES = [(0, 1), (1, 2), (3, 4), (4, 5), (6, 7), (7, 8), (9, 10), (10, 11), (0, 3), (6, 9)]
PAIR = [0, 1, 0, 1, 2, 3, 2, 3, 4, 5]    # sol ve sağ eşi aynı boy grubunda: üst kol, ön kol, uyluk, baldır, omuz, kalça
A_GRID = np.arange(0.80, 1.2501, 0.02)   # hız oranı
B_GRID = np.arange(-0.6, 0.6001, 1 / 30) # kayma, saniye
S_REP, S_BONE = 0.01, 0.05               # varsayılan gürültü: izdüşüm (görüntü genişliği oranı), kemik boyu (oran)
LEG_M = 0.85

def img_wh(p):
    """PNG veya JPEG görüntünün genişlik ve yüksekliğini okur."""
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
    sys.exit(f'KUKLA selfcal HATA: {p} PNG veya JPEG değil; görüntü boyutu okunamıyor')
def load(d):
    fr = json.load(open(d / 'vision2d.json'))['frames']
    if not fr: sys.exit(f'KUKLA selfcal HATA: {d}/vision2d.json içinde kare yok')
    W, H = img_wh(d / 'frames' / fr[0]['file'])
    X = np.full((len(fr), len(JOINTS), 3), np.nan)   # x, y (genişlik birimi, merkez 0, y aşağı), güven
    for i, f in enumerate(fr):
        for k, j in enumerate(JOINTS):
            p = f.get('joints', {}).get(j)
            if p: X[i, k] = [p['img'][0] - 0.5, (0.5 - p['img'][1]) * H / W, p['conf']]
    return {'X': X, 'fps': float(open(d / 'fps.txt').read()), 'W': W, 'H': H, 'files': [f['file'] for f in fr]}
V = [load(d) for d in DIRS]
A = V[0]; TA = np.arange(len(A['X'])) / A['fps']

# 1. zaman eşlemesi -------------------------------------------------------------------------------------------------
def sample(v, t):
    """Bir videonun 2D noktaları t anlarında (komşu iki kare arası doğrusal)."""
    B = v['X']; n = len(B)
    if n == 0: return np.full((len(t), B.shape[1], B.shape[2]), np.nan)
    x = t * v['fps']; i0 = np.floor(x).astype(int); w = x - i0
    on_last = (i0 == n - 1) & (w < 1e-6)
    i0 = np.where(on_last, max(0, n - 2), i0)
    w = np.where(on_last, 1.0 if n > 1 else 0.0, w)
    ok = (i0 >= 0) & (i0 + (1 if n > 1 else 0) < n)
    i0c = np.clip(i0, 0, max(0, n - 2)); i1c = np.clip(i0c + 1, 0, n - 1)
    w3 = w[:, None, None]; b0, b1 = B[i0c], B[i1c]
    # Tam karede (w ≈ 0 veya 1) 0 * NaN = NaN nedeniyle geçerli komşu silinmesin
    out = np.where(w3 < 1e-9, b0, np.where(w3 > 1 - 1e-9, b1, b0 * (1 - w3) + b1 * w3))
    out[~ok] = np.nan
    return out
def norm_T(x):
    c = x.mean(0); d = np.linalg.norm(x - c, axis=1).mean()
    s = np.sqrt(2) / max(d, 1e-9)
    return np.array([[s, 0, -s * c[0]], [0, s, -s * c[1]], [0, 0, 1]])
def fit_F(x1, x2, w):
    T1, T2 = norm_T(x1), norm_T(x2)
    p = (T1 @ np.c_[x1, np.ones(len(x1))].T).T; q = (T2 @ np.c_[x2, np.ones(len(x2))].T).T
    F = np.linalg.svd(np.einsum('ni,nj->nij', q, p).reshape(-1, 9) * np.sqrt(w)[:, None])[2][-1].reshape(3, 3)
    U, S, Vt = np.linalg.svd(F)
    return T2.T @ U @ np.diag([S[0], S[1], 0]) @ Vt @ T1
def sampson(F, x1, x2):
    p = np.c_[x1, np.ones(len(x1))]; q = np.c_[x2, np.ones(len(x2))]
    Fp = p @ F.T; Fq = q @ F
    denom = np.sqrt(Fp[:, 0] ** 2 + Fp[:, 1] ** 2 + Fq[:, 0] ** 2 + Fq[:, 1] ** 2)
    return np.abs((q * Fp).sum(1)) / np.maximum(denom, 1e-12)
def epipolar(v, a, b):
    """Sağlam F (Cauchy ağırlıklı yinelemeli 8 nokta; sol/sağ karışması uç değer olarak düşer) ve medyan hata."""
    Bs = sample(v, a * TA + b); X = A['X']
    ok = ~np.isnan(X[..., 0]) & ~np.isnan(Bs[..., 0])
    if ok.any(axis=1).mean() < 0.7 or int(ok.sum()) < 8: return np.inf, None
    x1, x2 = X[..., :2][ok], Bs[..., :2][ok]
    w = np.sqrt(X[..., 2][ok] * Bs[..., 2][ok]); wr = w
    for _ in range(6):
        F = fit_F(x1, x2, wr); e = sampson(F, x1, x2)
        s = max(1.4826 * np.median(e), 1e-4); wr = w / (1 + (e / (2 * s)) ** 2)
    return float(np.median(e)), F
def sync(v):
    grid = lambda As, Bs: min((epipolar(v, a, b)[0], a, b) for a in As for b in Bs)
    e0, a0, b0 = grid(A_GRID, B_GRID)
    if not np.isfinite(e0):
        sys.exit('KUKLA selfcal HATA: videolar arasında yeterli ortak kare bulunamadı (zaman kayması ±0,6 s dışında olabilir)')
    err, a, b = grid(a0 + np.arange(-0.02, 0.0201, 0.005), b0 + np.arange(-1 / 30, 1 / 30 + 1e-9, 1 / 120))
    return float(a), float(b), err, epipolar(v, a, b)[1]

# 2. kameralar ------------------------------------------------------------------------------------------------------
def rodrigues(r):
    th = np.linalg.norm(r)
    if th < 1e-12: return np.eye(3)
    k = r / th; Kx = np.array([[0, -k[2], k[1]], [k[2], 0, -k[0]], [-k[1], k[0], 0]])
    return np.eye(3) + np.sin(th) * Kx + (1 - np.cos(th)) * Kx @ Kx
def log_rot(R):
    th = np.arccos(np.clip((np.trace(R) - 1) / 2, -1, 1))
    if th < 1e-9: return np.zeros(3)
    if th > np.pi - 1e-6:
        d = np.maximum(np.diag(R) + 1.0, 0.0) / 2
        k = int(np.argmax(d)); v = np.zeros(3); v[k] = np.sqrt(d[k])
        for j in range(3):
            if j != k: v[j] = R[j, k] / (2 * v[k])
        return th * v / np.linalg.norm(v)
    return th / (2 * np.sin(th)) * np.array([R[2, 1] - R[1, 2], R[0, 2] - R[2, 0], R[1, 0] - R[0, 1]])
def sph(u, v): return np.array([np.cos(v) * np.sin(u), np.sin(v), np.cos(v) * np.cos(u)])
def cauchy(r): return np.log1p(r ** 2)

class Problem:
    """Aynı zamana hizalanmış gözlemler (video başına (kare, eklem, 3)); en az iki videoda görünen noktalar kullanılır."""
    def __init__(self, obs):
        vis = np.stack([~np.isnan(o[..., 0]) for o in obs])
        use = vis.sum(0) >= 2
        self.x = [np.nan_to_num(o[..., :2][use]) for o in obs]   # görünmeyen nokta 0 (ağırlığı 0)
        self.vis = vis[:, use]                                    # (video, nokta)
        # Kemik bazında görünürlük: tek bir eklem her karede eksik kalsa bile diğer kemikler ölçülür (nfull == 0 çökmez)
        idx = np.full(use.shape, -1, int); idx[use] = np.arange(int(use.sum()))
        self.bi = [(idx[m, a], idx[m, b]) for a, b in BONES for m in [use[:, a] & use[:, b]]]
        if not any(len(ia) for ia, _ in self.bi):
            sys.exit('KUKLA selfcal HATA: en az iki kamerada ortak görünen hiçbir kemik yok')
        self.leg_both = idx[use[:, 6] & use[:, 7] & use[:, 8] & use[:, 9] & use[:, 10] & use[:, 11]][:, [6, 7, 8, 9, 10, 11]]
        self.leg_one = [idx[use[:, a] & use[:, b] & use[:, c]][:, [a, b, c]] for a, b, c in ((6, 7, 8), (9, 10, 11))]
    def solve(self, fs, Rs, ts):
        Ps = [np.c_[R, t] for R, t in zip(Rs, ts)]
        rows = []
        for P, x, f, v in zip(Ps, self.x, fs, self.vis):
            y = x / f; w = v[:, None].astype(float)
            rows += [w * (y[:, 0, None] * P[2] - P[0]), w * (y[:, 1, None] * P[2] - P[1])]
        Xh = np.linalg.svd(np.stack(rows, axis=1))[2][:, -1]; X = Xh[:, :3] / Xh[:, 3:]
        errs, behind = [], np.zeros(len(X), bool)
        for R, t, x, f, v in zip(Rs, ts, self.x, fs, self.vis):
            Xc = X @ R.T + t
            errs.append(np.linalg.norm(Xc[:, :2] / Xc[:, 2:] * f - x, axis=1)[v])
            behind |= v & (Xc[:, 2] <= 0)
        return X, errs, behind.mean()
    def bones(self, X):
        Ls = [np.linalg.norm(X[ia] - X[ib], axis=1) for ia, ib in self.bi]
        g = {}
        for p in set(PAIR):
            vals = [Ls[k] for k in range(len(BONES)) if PAIR[k] == p and len(Ls[k])]
            if vals: g[p] = float(np.median(np.concatenate(vals)))
        r = np.concatenate([Ls[k] / g[PAIR[k]] - 1 for k in range(len(BONES)) if len(Ls[k]) and g.get(PAIR[k], 0) > 1e-9])
        return Ls, r                                      # boylar ve grup medyanından sapma (sabitlik + sol/sağ eşitlik)
    def cost(self, fs, Rs, ts):
        X, errs, behind = self.solve(fs, Rs, ts)
        _, r = self.bones(X)
        return np.mean([cauchy(e / S_REP).mean() for e in errs if len(e)]) + cauchy(r / S_BONE).mean() + 10 * behind
    def leg_scale(self, X):
        if len(self.leg_both):
            q = self.leg_both
            L = (np.linalg.norm(X[q[:, 0]] - X[q[:, 1]], axis=1) + np.linalg.norm(X[q[:, 1]] - X[q[:, 2]], axis=1)
                 + np.linalg.norm(X[q[:, 3]] - X[q[:, 4]], axis=1) + np.linalg.norm(X[q[:, 4]] - X[q[:, 5]], axis=1)) / 2
            return LEG_M / float(np.median(L))
        vals = [np.linalg.norm(X[q[:, 0]] - X[q[:, 1]], axis=1) + np.linalg.norm(X[q[:, 1]] - X[q[:, 2]], axis=1)
                for q in self.leg_one if len(q)]
        if vals: return LEG_M / float(np.median(np.concatenate(vals)))
        return 1.0

def nelder_mead(f, x0, step, iters):
    n = len(x0); S = [x0] + [x0 + step * np.eye(n)[i] for i in range(n)]; F = [f(x) for x in S]
    for _ in range(iters):
        o = np.argsort(F); S = [S[i] for i in o]; F = [F[i] for i in o]
        if F[-1] - F[0] < 1e-9: break
        c = np.mean(S[:-1], 0); xr = c + (c - S[-1]); fr = f(xr)
        if fr < F[0]:
            xe = c + 2 * (c - S[-1]); fe = f(xe)
            S[-1], F[-1] = (xe, fe) if fe < fr else (xr, fr)
        elif fr < F[-2]: S[-1], F[-1] = xr, fr
        else:
            xc = c + 0.5 * (S[-1] - c); fc = f(xc)
            if fc < F[-1]: S[-1], F[-1] = xc, fc
            else:
                S = [S[0]] + [S[0] + 0.5 * (x - S[0]) for x in S[1:]]; F = [F[0]] + [f(x) for x in S[1:]]
    return S[0], F[0]

I3, Z3 = np.eye(3), np.zeros(3)
def calibrate_pair(prob, F):
    """A + bir video: odak ızgarası (F'den dönüş/öteleme, kemik boyu) → Nelder–Mead (iki odak, dönüş, öteleme yönü)."""
    def from_F(f1, f2):
        U, _, Vt = np.linalg.svd(np.diag([f2, f2, 1]) @ F @ np.diag([f1, f1, 1]))
        U, Vt = U * np.sign(np.linalg.det(U)), Vt * np.sign(np.linalg.det(Vt))
        W = np.array([[0, -1, 0], [1, 0, 0], [0, 0, 1]])
        sols = [(U @ M @ Vt, s * U[:, 2]) for M in (W, W.T) for s in (1, -1)]
        return min(sols, key=lambda Rt: prob.solve([f1, f2], [I3, Rt[0]], [Z3, Rt[1]])[2])
    def unpack(th): return np.exp(th[:2]), rodrigues(th[2:5]), sph(th[5], th[6])
    def cost(th):
        fs, R, t = unpack(th); return prob.cost(fs, [I3, R], [Z3, t])
    def pack(f1, f2, R, t):
        return np.r_[np.log([f1, f2]), log_rot(R), np.arctan2(t[0], t[2]), np.arcsin(np.clip(t[1], -1, 1))]
    fg = np.exp(np.linspace(np.log(0.6), np.log(5), 25))   # odak, genişlik biriminde (0,6 ≈ 80°, 5 ≈ 11° görüş)
    starts = sorted((cost(pack(f1, f2, *from_F(f1, f2))), f1, f2) for f1 in fg for f2 in fg)[:3]
    th = min((nelder_mead(cost, pack(f1, f2, *from_F(f1, f2)), 0.1, 1500) for _, f1, f2 in starts),
             key=lambda r: r[1])[0]
    return unpack(th)

# çift çift: her ek video A ile
syncs, obs, pairs = [(1.0, 0.0, 0.0)], [A['X']], []
for v, d in zip(V[1:], DIRS[1:]):
    a, b, err, F = sync(v)
    syncs.append((a, b, err)); obs.append(sample(v, a * TA + b))
    prob = Problem([A['X'], obs[-1]])
    fs, R, t = calibrate_pair(prob, F)
    k = prob.leg_scale(prob.solve(fs, [I3, R], [Z3, t])[0])
    pairs.append((fs, R, t * k))
    print(f"KUKLA selfcal {d.name}: zaman t = {a:.3f}·t_A {b:+.3f} s (epipolar {err * A['W']:.1f} px / {A['W']}), "
          f"çift odak {fs[0]:.2f} / {fs[1]:.2f}, A ile açı {np.degrees(np.arccos(np.clip(R[2, 2], -1, 1))):.0f}°")

# hepsi birlikte (ikiden fazla videoda): A'nın odağı ortak; ölçek ilk ek videonun ötelemesiyle sabitlenir
prob = Problem(obs)
fs = [float(np.exp(np.mean([np.log(p[0][0]) for p in pairs])))] + [p[0][1] for p in pairs]
Rs = [I3] + [p[1] for p in pairs]; ts = [Z3] + [p[2] for p in pairs]
if len(V) > 2:
    s1 = np.linalg.norm(ts[1])
    def unpack(th):
        f = np.exp(th[:len(V)]); R = [I3] + [rodrigues(th[len(V) + 3 * i:len(V) + 3 * i + 3]) for i in range(len(V) - 1)]
        o = len(V) + 3 * (len(V) - 1)
        t = [Z3, sph(th[o], th[o + 1])] + [th[o + 2 + 3 * i:o + 5 + 3 * i] for i in range(len(V) - 2)]
        return f, R, t
    t1 = ts[1] / s1
    th0 = np.r_[np.log(fs), np.concatenate([log_rot(R) for R in Rs[1:]]), np.arctan2(t1[0], t1[2]),
                np.arcsin(np.clip(t1[1], -1, 1)), np.concatenate([t / s1 for t in ts[2:]])]
    cost = lambda th: prob.cost(*unpack(th))
    print(f"KUKLA selfcal birlikte: başlangıç maliyeti {cost(th0):.4f}")
    th, c = nelder_mead(cost, th0, 0.05, 6000)
    th, c = nelder_mead(cost, th, 0.02, 6000)             # yeniden başlat: erken daralan simpleksten kurtul
    print(f"KUKLA selfcal birlikte: son maliyet {c:.4f}")
    fs, Rs, ts = unpack(th)
X, errs, behind = prob.solve(fs, Rs, ts)
k = prob.leg_scale(X); ts = [t * k for t in ts]; X = X * k
_, r = prob.bones(X)

# 3. çıktı ----------------------------------------------------------------------------------------------------------
def to_img(P, W, H):   # normalize (merkez 0, y aşağı, genişlik birimi) → Apple 'img' (0..1, y yukarı)
    T = np.array([[1, 0, -0.5], [0, -H / W, 0.5 * H / W], [0, 0, 1]])
    return (np.linalg.inv(T) @ P).tolist()
views = []
for i, (v, d, f, R, t, (a, b, err), e) in enumerate(zip(V, DIRS, fs, Rs, ts, syncs, errs)):
    idx = np.rint((a * TA + b) * v['fps']).astype(int)
    keys = {v['files'][j]: n for n, j in enumerate(idx) if 0 <= j < len(v['files'])}
    axis = float(np.degrees(np.arccos(np.clip(R[2, 2], -1, 1))))   # A'nın bakış yönüyle arası
    views.append({'dir': str(d), 'P': to_img(np.diag([f, f, 1]) @ np.c_[R, t], v['W'], v['H']), 'keys': keys,
                  'sync': {'a': a, 'b': b, 'epipolar_px': err * A['W']}, 'focal': float(f), 'axis_deg': axis,
                  'reproj_px': float(np.median(e) * v['W'])})
    print(f"KUKLA selfcal kamera {d.name}: odak {f:.2f} (genişlik), A ile açı {axis:.0f}°, "
          f"izdüşüm medyan {views[-1]['reproj_px']:.1f} px / {v['W']}")
json.dump({'views': views, 'bone_dev': float(np.median(np.abs(r))), 'behind': float(behind)},
          open(OUT / 'selfcal.json', 'w'), indent=1)
print(f"KUKLA selfcal: {len(V)} video, kemik boyu sapması medyan %{100 * np.median(np.abs(r)):.1f}, "
      f"arkada kalan nokta %{100 * behind:.1f}")
