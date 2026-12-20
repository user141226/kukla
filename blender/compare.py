"""kukla — ölçüm: Vision'ın bulduğu eklemleri gerçek konumlarla karşılaştırır.

  <Blender python> blender/compare.py <klasör> [süzgeç sigma, kare] [vision|lift]   (truth.json + <kaynak>.json)

Blender'ın kendi python'u numpy içerir:
  /Applications/Blender.app/Contents/Resources/5.2/python/bin/python3.13

Vision'ın "pos" konumları gövdeye sabitlenmiştir (kalça hep aynı yöne bakar); gövdenin kameraya göre dönüşü
kare başına cameraOrigin matrisindedir. Burada ikisi birleştirilir: p = cameraOrigin.dönüş × pos.
Hizalama bütün klip için TEK dönüş + ölçektir (kamera → dünya). Kare başına hizalama hatayı gizler, yalnız bilgi.

Asıl ölçü kemik açısıdır: animasyona konum değil kemik yönü aktarılır. Açı hatası ölçekten ve
kemik boyu farkından etkilenmez.
"""
import json, sys
import numpy as np
from pathlib import Path

DIR = Path(sys.argv[1])
SIGMA = float(sys.argv[2]) if len(sys.argv) > 2 else 0.0   # zaman süzgeci (kare); 0 = ham
SRC = sys.argv[3] if len(sys.argv) > 3 else 'vision'        # 'vision' (Apple 3D) ya da 'lift' (kendi kaldırıcımız)
LIMBS = ['leftShoulder', 'leftElbow', 'leftWrist', 'rightShoulder', 'rightElbow', 'rightWrist',
         'leftHip', 'leftKnee', 'leftAnkle', 'rightHip', 'rightKnee', 'rightAnkle']
IX = {j: i for i, j in enumerate(LIMBS)}
BONES = [('sol üst kol', 'leftShoulder', 'leftElbow'), ('sol ön kol', 'leftElbow', 'leftWrist'),
         ('sağ üst kol', 'rightShoulder', 'rightElbow'), ('sağ ön kol', 'rightElbow', 'rightWrist'),
         ('sol uyluk', 'leftHip', 'leftKnee'), ('sol baldır', 'leftKnee', 'leftAnkle'),
         ('sağ uyluk', 'rightHip', 'rightKnee'), ('sağ baldır', 'rightKnee', 'rightAnkle'),
         ('omuz hattı', 'leftShoulder', 'rightShoulder'), ('kalça hattı', 'leftHip', 'rightHip')]

truth = json.load(open(DIR / 'truth.json'))
vision = {f['file']: f for f in json.load(open(DIR / f'{SRC}.json'))['frames']}

G, V, names = [], [], []
skipped_partial = 0
for fr in truth['frames']:
    v = vision.get(fr['file'])
    if not v or 'joints' not in v: continue
    vj = v['joints']
    if 'root' not in vj or any(j not in vj for j in LIMBS):
        skipped_partial += 1; continue
    root = np.array(fr['joints']['root'])
    G.append([np.array(fr['joints'][j]) - root for j in LIMBS])
    turn = np.array(v['cameraOrigin']).reshape(4, 4).T[:3, :3]
    vp = {j: turn @ np.array(vj[j]['pos'][12:15]) for j in vj}
    V.append([vp[j] - vp['root'] for j in LIMBS])
    names.append(fr['file'])
if not G:
    print(f'KUKLA compare HATA: {DIR} içinde eşleşen kare yok (truth.json ↔ {SRC}.json)', file=sys.stderr)
    sys.exit(2)
G, V = np.array(G), np.array(V)   # (kare, eklem, 3), köke göre, metre

def smooth(X, sigma):
    """Gauss zaman süzgeci; kenarlar yansıtılır."""
    if sigma <= 0 or len(X) < 2: return X
    r = int(3 * sigma); k = np.exp(-0.5 * (np.arange(-r, r + 1) / sigma) ** 2); k /= k.sum()
    P = np.pad(X, ((r, r),) + ((0, 0),) * (X.ndim - 1), mode='reflect') if len(X) > r else np.pad(X, ((r, r),) + ((0, 0),) * (X.ndim - 1), mode='edge')
    return np.stack([sum(k[i] * P[i + t] for i in range(2 * r + 1)) for t in range(len(X))])
V = smooth(V, SIGMA)

def umeyama(src, dst):
    """dst ≈ s R src (ikisi de köke göre, öteleme yok)."""
    U, S, Wt = np.linalg.svd(src.T @ dst)
    D = np.diag([1, 1, np.sign(np.linalg.det(Wt.T @ U.T))])
    R = Wt.T @ D @ U.T
    return (S * np.diag(D)).sum() / (src ** 2).sum(), R

s, R = umeyama(V.reshape(-1, 3), G.reshape(-1, 3))
A = s * V @ R.T
E = np.linalg.norm(A - G, axis=2)            # konum hatası (kare, eklem), metre
pa = []
for g, v in zip(G, V):
    ps, pR = umeyama(v, g); pa.append(np.linalg.norm(ps * v @ pR.T - g, axis=1).mean())

def unit(x): return x / np.linalg.norm(x, axis=-1, keepdims=True)
ANG = np.array([np.degrees(np.arccos(np.clip((unit(A[:, IX[b]] - A[:, IX[a]]) * unit(G[:, IX[b]] - G[:, IX[a]])).sum(-1), -1, 1)))
                for _, a, b in BONES]).T    # (kare, kemik) derece

def jitter(X):   # ivme: ardışık iki kare farkının farkı, cm
    if len(X) < 3: return np.zeros(X.shape[1])
    return np.linalg.norm(X[2:] - 2 * X[1:-1] + X[:-2], axis=2).mean(axis=0) * 100

jv, jg = jitter(A), jitter(G)
lines = [
    f"klip {truth['clip']}  kamera açısı {truth['azim_deg']:.0f}°  {len(G)} kare  süzgeç {SIGMA:g}  kaynak {SRC}",
    f"kemik açısı hatası: ortalama {ANG.mean():.1f}°  medyan {np.median(ANG):.1f}°  en kötü {ANG.max():.0f}°",
    f"eklem konumu hatası: ortalama {E.mean()*100:.1f} cm (kare başına hizalı, bilgi: {np.mean(pa)*100:.1f} cm)",
    f"ölçek {s:.3f} (Vision'ın varsaydığı boy gerçeğe göre; animasyon aktarımında önemsiz)",
    "",
    f"{'kemik':<13}{'ort °':>7}{'medyan °':>10}{'en kötü °':>11}",
]
for k, (n, _, _) in enumerate(BONES):
    lines.append(f"{n:<13}{ANG[:, k].mean():7.1f}{np.median(ANG[:, k]):10.1f}{ANG[:, k].max():11.0f}")
lines += ["", f"{'eklem':<14}{'ort cm':>8}{'en kötü cm':>12}{'titreme V':>11}{'titreme G':>11}"]
for i, j in enumerate(LIMBS):
    lines.append(f"{j:<14}{E[:, i].mean()*100:8.1f}{E[:, i].max()*100:12.1f}{jv[i]:11.2f}{jg[i]:11.2f}")
worst = np.argsort(ANG.mean(axis=1))[::-1][:5]
lines += ["", "titreme: kare başına ivme (cm); V = Vision, G = gerçek",
          "en kötü kareler: " + ", ".join(f"{names[k]} ({ANG[k].mean():.0f}°)" for k in worst)]
report = "\n".join(lines)
print(report)
tag = (f"_{SRC}" if SRC != 'vision' else "") + (f"_s{SIGMA:g}" if SIGMA else "")
(DIR / f'report{tag}.txt').write_text(report + "\n")
# Makine için aynı sayılar (budget.py okur). Ek bilgi, ortalamaya GİRMEZ: omurga (kalça ortası → omuz ortası) ve
# hizalamasız ölçü (R = birim; yalnız noktalar gerçeğin dünyasındaysa, yani gerçek kameralarla üçgenlemede anlamlı:
# tek dönüş + ölçek hizalaması hatayı gizliyor mu, onu gösterir).
def ang(a, g): return np.degrees(np.arccos(np.clip((unit(a) * unit(g)).sum(-1), -1, 1)))
sp = lambda X: (X[:, IX['leftShoulder']] + X[:, IX['rightShoulder']] - X[:, IX['leftHip']] - X[:, IX['rightHip']]) / 2
RAW = np.array([ang(V[:, IX[b]] - V[:, IX[a]], G[:, IX[b]] - G[:, IX[a]]) for _, a, b in BONES]).T
json.dump({'mean': float(ANG.mean()), 'median': float(np.median(ANG)), 'max': float(ANG.max()), 'frames': len(G),
           'skipped_partial': skipped_partial, 'files': names,
           'bones': {n: [float(ANG[:, k].mean()), float(np.median(ANG[:, k]))] for k, (n, _, _) in enumerate(BONES)},
           'spine': [float(ang(sp(A), sp(G)).mean()), float(np.median(ang(sp(A), sp(G))))],
           'align_rot_deg': float(np.degrees(np.arccos(np.clip((np.trace(R) - 1) / 2, -1, 1)))),
           'noalign_mean': float(RAW.mean()), 'noalign_median': float(np.median(RAW)),
           'pos_cm': float(E.mean() * 100)}, open(DIR / f'report{tag}.json', 'w'), indent=1)
json.dump(names, open(DIR / f'files{tag}.json', 'w'))
np.save(DIR / f'ang{tag}.npy', ANG)
np.save(DIR / f'aligned{tag}.npy', A)
np.save(DIR / f'truth{tag}.npy', G)
np.save(DIR / 'truth.npy', G)
