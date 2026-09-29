"""kukla — öz-kalibrasyon: iki videonun zaman eşlemesini ve kameralarını gerçeği kullanmadan kestirir.

  <Blender python> blender/selfcal.py <çıktı klasörü> <klasör A> <klasör B>   (her klasörde frames/, vision2d.json, fps.txt)

Gerçek (truth.json) hiç okunmaz; yalnız iki videonun Apple 2D noktaları kullanılır.
1. Zaman: B'nin zamanı A'nınkine doğrusal bağlı varsayılır, t_B = a·t_A + b (hız farkı ve kayma). Doğru eşlemede
   aynı anın iki görüntüsü tek bir epipolar geometriye (temel matris F) uyar, yanlış eşlemede uymaz. a, b ızgarası
   taranır; F'ye göre epipolar hatanın (Sampson, medyan) en küçük olduğu eşleme seçilir.
2. Kamera: odak uzaklıkları bilinmiyor (yapay zekâ videosu); optik merkez görüntü merkezi varsayılır. Her odak
   çifti F'den bir göreli dönüş ve öteleme verir. Yanlış odak üçgenlenen gövdeyi çarpıtır: hareket ettikçe kemik
   boyları değişir, sol ve sağ kol eşit çıkmaz. Odak ızgarasında kemik boyu en tutarlı çiftten başlanır; sonra
   izdüşüm hatası + kemik boyu tutarlılığı birlikte en küçüklenir (Nelder–Mead, 7 serbestlik: iki odak, dönüş,
   öteleme yönü).
3. Ölçek: bacak boyu (kalça → diz → ayak bileği) 0,85 m varsayılır; kemik açısını etkilemez.
Çıktı: <çıktı klasörü>/selfcal.json {views: [{dir, P (Apple 'img' koordinatlarında), keys: dosya → ortak kare}], ...}.
triangulate.py --cams bu dosyayı kullanır.
"""
import json, sys
import numpy as np
from pathlib import Path

OUT = Path(sys.argv[1]); OUT.mkdir(parents=True, exist_ok=True)
DIRS = [Path(d) for d in sys.argv[2:4]]
JOINTS = ['leftShoulder', 'leftElbow', 'leftWrist', 'rightShoulder', 'rightElbow', 'rightWrist',
          'leftHip', 'leftKnee', 'leftAnkle', 'rightHip', 'rightKnee', 'rightAnkle']
BONES = [(0, 1), (1, 2), (3, 4), (4, 5), (6, 7), (7, 8), (9, 10), (10, 11), (0, 3), (6, 9)]
PAIR = [0, 1, 0, 1, 2, 3, 2, 3, 4, 5]    # sol ve sağ eşi aynı boy grubunda: üst kol, ön kol, uyluk, baldır, omuz, kalça
A_GRID = np.arange(0.80, 1.2501, 0.02)   # hız oranı
B_GRID = np.arange(-0.6, 0.6001, 1 / 30) # kayma, saniye
S_REP, S_BONE = 0.01, 0.05               # varsayılan gürültü: izdüşüm (görüntü genişliği oranı), kemik boyu (oran)
LEG_M = 0.85

def png_wh(p):
    b = open(p, 'rb').read(24); return int.from_bytes(b[16:20], 'big'), int.from_bytes(b[20:24], 'big')
def load(d):
    fr = json.load(open(d / 'vision2d.json'))['frames']
    W, H = png_wh(d / 'frames' / fr[0]['file'])
    X = np.full((len(fr), len(JOINTS), 3), np.nan)   # x, y (genişlik birimi, merkez 0, y aşağı), güven
    for i, f in enumerate(fr):
        for k, j in enumerate(JOINTS):
            p = f.get('joints', {}).get(j)
            if p: X[i, k] = [p['img'][0] - 0.5, (0.5 - p['img'][1]) * H / W, p['conf']]
    return X, float(open(d / 'fps.txt').read()), W, H, [f['file'] for f in fr]
(A, fps_a, WA, HA, files_a), (B, fps_b, WB, HB, files_b) = load(DIRS[0]), load(DIRS[1])

# 1. zaman eşlemesi -------------------------------------------------------------------------------------------------
def sample(tB):
    """B'nin 2D noktaları t_B anlarında (komşu iki kare arası doğrusal)."""
    x = tB * fps_b; i0 = np.floor(x).astype(int); w = (x - i0)[:, None, None]
    ok = (i0 >= 0) & (i0 + 1 < len(B)); i0 = np.clip(i0, 0, len(B) - 2)
    out = B[i0] * (1 - w) + B[i0 + 1] * w
    out[~ok] = np.nan
    return out
def norm_T(x):
    c = x.mean(0); s = np.sqrt(2) / np.linalg.norm(x - c, axis=1).mean()
    return np.array([[s, 0, -s * c[0]], [0, s, -s * c[1]], [0, 0, 1]])
def fit_F(x1, x2, w):
    T1, T2 = norm_T(x1), norm_T(x2)
    p = (T1 @ np.c_[x1, np.ones(len(x1))].T).T; q = (T2 @ np.c_[x2, np.ones(len(x2))].T).T
    F = np.linalg.svd(np.einsum('ni,nj->nij', q, p).reshape(-1, 9) * w[:, None])[2][-1].reshape(3, 3)
    U, S, Vt = np.linalg.svd(F)
    return T2.T @ U @ np.diag([S[0], S[1], 0]) @ Vt @ T1
def sampson(F, x1, x2):
    p = np.c_[x1, np.ones(len(x1))]; q = np.c_[x2, np.ones(len(x2))]
    Fp = p @ F.T; Fq = q @ F
    return np.abs((q * Fp).sum(1)) / np.sqrt(Fp[:, 0] ** 2 + Fp[:, 1] ** 2 + Fq[:, 0] ** 2 + Fq[:, 1] ** 2)
def pairs(a, b):
    Bs = sample(a * np.arange(len(A)) / fps_a + b)
    ok = ~np.isnan(A[..., 0]) & ~np.isnan(Bs[..., 0])
    return Bs, ok
def epipolar(a, b):
    """Sağlam F (Cauchy ağırlıklı yinelemeli 8 nokta; sol/sağ karışması uç değer olarak düşer) ve medyan hata."""
    Bs, ok = pairs(a, b)
    if ok.any(axis=1).mean() < 0.7: return np.inf, None
    x1, x2 = A[..., :2][ok], Bs[..., :2][ok]
    w = np.sqrt(A[..., 2][ok] * Bs[..., 2][ok]); wr = w
    for _ in range(6):
        F = fit_F(x1, x2, wr); e = sampson(F, x1, x2)
        s = max(1.4826 * np.median(e), 1e-4); wr = w / (1 + (e / (2 * s)) ** 2)
    return float(np.median(e)), F
def grid(As, Bs):
    return min((epipolar(a, b)[0], a, b) for a in As for b in Bs)
_, a0, b0 = grid(A_GRID, B_GRID)
err, a, b = grid(a0 + np.arange(-0.02, 0.0201, 0.005), b0 + np.arange(-1 / 30, 1 / 30 + 1e-9, 1 / 120))
_, F = epipolar(a, b)
Bs, ok = pairs(a, b)
print(f"KUKLA selfcal zaman: t_B = {a:.3f}·t_A {b:+.3f} s, epipolar hata medyan {err * WA:.1f} px / {WA}")

# 2. kameralar ------------------------------------------------------------------------------------------------------
def rodrigues(r):
    th = np.linalg.norm(r)
    if th < 1e-12: return np.eye(3)
    k = r / th; Kx = np.array([[0, -k[2], k[1]], [k[2], 0, -k[0]], [-k[1], k[0], 0]])
    return np.eye(3) + np.sin(th) * Kx + (1 - np.cos(th)) * Kx @ Kx
def log_rot(R):
    th = np.arccos(np.clip((np.trace(R) - 1) / 2, -1, 1))
    if th < 1e-9: return np.zeros(3)
    return th / (2 * np.sin(th)) * np.array([R[2, 1] - R[1, 2], R[0, 2] - R[2, 0], R[1, 0] - R[0, 1]])
def sph(u, v): return np.array([np.cos(v) * np.sin(u), np.sin(v), np.cos(v) * np.cos(u)])
def triangulate(P1, P2, y1, y2):
    M = np.stack([y1[:, 0, None] * P1[2] - P1[0], y1[:, 1, None] * P1[2] - P1[1],
                  y2[:, 0, None] * P2[2] - P2[0], y2[:, 1, None] * P2[2] - P2[1]], axis=1)
    X = np.linalg.svd(M)[2][:, -1]
    return X[:, :3] / X[:, 3:]
full = ok.all(axis=1)                                     # bütün eklemleri iki kamerada görünen kareler
x1, x2 = A[..., :2][ok], Bs[..., :2][ok]
fidx = np.flatnonzero(full[:, None].repeat(12, 1)[ok])    # tam karelerin noktaları, (kare, eklem) sırasıyla
nfull = int(full.sum())
P1 = np.c_[np.eye(3), np.zeros(3)]
def cauchy(r): return np.log1p(r ** 2)
def bones(X):
    J = X[fidx].reshape(nfull, 12, 3)
    L = np.stack([np.linalg.norm(J[:, i] - J[:, j], axis=1) for i, j in BONES], 1)
    g = np.array([np.median(L[:, [k for k in range(10) if PAIR[k] == p]]) for p in PAIR])
    return L, L / g - 1                                   # boy ve grup medyanından sapma (sabitlik + sol/sağ eşitlik)
def solve(f1, f2, R, t):
    P2 = np.c_[R, t]
    X = triangulate(P1, P2, x1 / f1, x2 / f2)
    q1 = X[:, :2] / X[:, 2:] * f1; X2 = X @ R.T + t; q2 = X2[:, :2] / X2[:, 2:] * f2
    e1, e2 = np.linalg.norm(q1 - x1, axis=1), np.linalg.norm(q2 - x2, axis=1)
    behind = ((X[:, 2] <= 0) | (X2[:, 2] <= 0)).mean()
    return X, e1, e2, behind
def cost(th):
    f1, f2 = np.exp(th[:2])
    X, e1, e2, behind = solve(f1, f2, rodrigues(th[2:5]), sph(th[5], th[6]))
    _, r = bones(X)
    return (cauchy(e1 / S_REP).mean() + cauchy(e2 / S_REP).mean()) / 2 + cauchy(r / S_BONE).mean() + 10 * behind
def from_F(f1, f2):
    """F ve odak çiftinden göreli dönüş ve öteleme; önünde nokta çok olan çözüm."""
    U, _, Vt = np.linalg.svd(np.diag([f2, f2, 1]) @ F @ np.diag([f1, f1, 1]))
    U, Vt = U * np.sign(np.linalg.det(U)), Vt * np.sign(np.linalg.det(Vt))
    W = np.array([[0, -1, 0], [1, 0, 0], [0, 0, 1]])
    sols = [(U @ M @ Vt, s * U[:, 2]) for M in (W, W.T) for s in (1, -1)]
    return max(sols, key=lambda Rt: -solve(f1, f2, *Rt)[3])
def params(f1, f2, R, t):
    t = t / np.linalg.norm(t)
    return np.r_[np.log([f1, f2]), log_rot(R), np.arctan2(t[0], t[2]), np.arcsin(np.clip(t[1], -1, 1))]
def nelder_mead(f, x0, step, iters=1500):
    n = len(x0); S = [x0] + [x0 + step * np.eye(n)[i] for i in range(n)]; V = [f(x) for x in S]
    for _ in range(iters):
        o = np.argsort(V); S = [S[i] for i in o]; V = [V[i] for i in o]
        if V[-1] - V[0] < 1e-9: break
        c = np.mean(S[:-1], 0); xr = c + (c - S[-1]); fr = f(xr)
        if fr < V[0]:
            xe = c + 2 * (c - S[-1]); fe = f(xe)
            S[-1], V[-1] = (xe, fe) if fe < fr else (xr, fr)
        elif fr < V[-2]: S[-1], V[-1] = xr, fr
        else:
            xc = c + 0.5 * (S[-1] - c); fc = f(xc)
            if fc < V[-1]: S[-1], V[-1] = xc, fc
            else:
                S = [S[0]] + [S[0] + 0.5 * (x - S[0]) for x in S[1:]]; V = [V[0]] + [f(x) for x in S[1:]]
    return S[0], V[0]
fs = np.exp(np.linspace(np.log(0.6), np.log(5), 25))     # odak, görüntü genişliği biriminde (0,6 ≈ 80°, 5 ≈ 11° görüş)
starts = sorted((cost(params(f1, f2, *from_F(f1, f2))), f1, f2) for f1 in fs for f2 in fs)[:3]
best = min((nelder_mead(cost, params(f1, f2, *from_F(f1, f2)), 0.1) for _, f1, f2 in starts), key=lambda r: r[1])
th = best[0]; f1, f2 = np.exp(th[:2]); R, t = rodrigues(th[2:5]), sph(th[5], th[6])
X, e1, e2, behind = solve(f1, f2, R, t)
L, r = bones(X)

# 3. ölçek ve çıktı -------------------------------------------------------------------------------------------------
legs = (L[:, 4] + L[:, 5] + L[:, 6] + L[:, 7]) / 2
k = LEG_M / np.median(legs); t = t * k
axis_deg = np.degrees(np.arccos(np.clip(R[2, 2], -1, 1)))   # iki kameranın bakış yönleri arası açı
def to_img(P, W, H):   # normalize (merkez 0, y aşağı, genişlik birimi) → Apple 'img' (0..1, y yukarı)
    T = np.array([[1, 0, -0.5], [0, -H / W, 0.5 * H / W], [0, 0, 1]])
    return (np.linalg.inv(T) @ P).tolist()
tA = np.arange(len(A)) / fps_a; iB = np.rint((a * tA + b) * fps_b).astype(int)
keys_b = {files_b[j]: i for i, j in enumerate(iB) if 0 <= j < len(B)}
out = {
    'sync': {'a': a, 'b': b, 'epipolar_px': err * WA},
    'focal': [f1, f2], 'axis_deg': axis_deg, 'baseline_m': float(np.linalg.norm(t)),
    'reproj_px': [float(np.median(e1) * WA), float(np.median(e2) * WB)],
    'bone_dev': float(np.median(np.abs(r))), 'behind': float(behind),
    'views': [{'dir': str(DIRS[0]), 'P': to_img(np.diag([f1, f1, 1]) @ P1, WA, HA), 'keys': {f: i for i, f in enumerate(files_a)}},
              {'dir': str(DIRS[1]), 'P': to_img(np.diag([f2, f2, 1]) @ np.c_[R, t], WB, HB), 'keys': keys_b}],
}
json.dump(out, open(OUT / 'selfcal.json', 'w'), indent=1)
print(f"KUKLA selfcal kamera: odak {f1:.2f} / {f2:.2f} (genişlik), bakış yönleri arası {axis_deg:.0f}°, "
      f"izdüşüm medyan {out['reproj_px'][0]:.1f} px / {WA}, {out['reproj_px'][1]:.1f} px / {WB}, "
      f"kemik boyu sapması medyan %{100 * out['bone_dev']:.1f}, arkada kalan nokta %{100 * behind:.1f}")
