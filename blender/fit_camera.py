"""kukla — tutarlılık sınavı: bir videonun kameraysını, bilinen 3D hareketten (gerçek) ve Apple 2D noktalarından kestirir.

  <Blender python> blender/fit_camera.py <klasör>          (truth.json eşlenmiş + vision2d.json)

Video gerçek hareketin bir kamera görüntüsüyse, TEK bir kamera (3×4 izdüşüm, DLT) bütün kareleri küçük hatayla
açıklar. Yapay zekâ hareketi yeniden hayal ettiyse hiçbir tek kamera tutmaz ve izdüşüm hatası büyür.
Çıktı: <klasör>/camera.json {P, medyan_px, ort_px, iç_oran}. triangulate.py bu P'yi kullanabilir.
Gerçeği kullandığı için üst sınırdır; gerçek kullanımda kamera iki görüntüden ve kemik boylarından kestirilir
(selfcal.py).
"""
import json, sys
import numpy as np
from pathlib import Path

DIR = Path(sys.argv[1])
JOINTS = ['leftShoulder', 'leftElbow', 'leftWrist', 'rightShoulder', 'rightElbow', 'rightWrist',
          'leftHip', 'leftKnee', 'leftAnkle', 'rightHip', 'rightKnee', 'rightAnkle']
truth = json.load(open(DIR / 'truth.json'))
v2 = {f['file']: f for f in json.load(open(DIR / 'vision2d.json'))['frames']}
def img_wh(path):
    with open(path, 'rb') as f:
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
    return int(truth.get('res', 960)), int(truth.get('res_y', truth.get('res', 960)))
res, res_h = img_wh(DIR / 'frames' / truth['frames'][0]['file'])
asp = res_h / res
X, x = [], []
for fr in truth['frames']:
    J = v2.get(fr['file'], {}).get('joints', {})
    for j in JOINTS:
        if j in J: X.append(fr['joints'][j]); x.append(J[j]['img'])
if len(X) < 6: sys.exit(f'KUKLA kamera HATA: DLT için yeterli nokta yok ({len(X)} < 6)')
X, x = np.array(X), np.array(x)

def norm_T(P):
    c = P.mean(0); s = np.sqrt(P.shape[1]) / np.linalg.norm(P - c, axis=1).mean()
    T = np.eye(P.shape[1] + 1); T[:-1, :-1] *= s; T[:-1, -1] = -s * c
    return T
def dlt(X, x):
    TX, Tx = norm_T(X), norm_T(x)
    Xh = (TX @ np.c_[X, np.ones(len(X))].T).T; xh = (Tx @ np.c_[x, np.ones(len(x))].T).T
    A = []
    for (a, b, c, d), (u, v, w) in zip(Xh, xh):
        A.append([0, 0, 0, 0, -w * a, -w * b, -w * c, -w * d, v * a, v * b, v * c, v * d])
        A.append([w * a, w * b, w * c, w * d, 0, 0, 0, 0, -u * a, -u * b, -u * c, -u * d])
    P = np.linalg.svd(np.array(A))[2][-1].reshape(3, 4)
    return np.linalg.inv(Tx) @ P @ TX
def reproj(P, X, x):
    q = (P @ np.c_[X, np.ones(len(X))].T).T
    d = q[:, :2] / q[:, 2:3] - x
    return np.hypot(d[:, 0], d[:, 1] * asp)

keep = np.ones(len(X), bool)
for _ in range(3):                                   # uç değerleri (sol/sağ karışması vb.) at, yeniden kur
    if int(keep.sum()) < 6: break
    P = dlt(X[keep], x[keep]); e = reproj(P, X, x)
    keep = e < max(3 * np.median(e), 0.01)
# P'nin işaretini (kameranın önündeki noktalar için z > 0) ve ölçeğini (||P[2, :3]|| = 1) sabitle
q = (P @ np.c_[X[keep], np.ones(int(keep.sum()))].T).T
sgn = 1.0 if np.median(q[:, 2]) >= 0 else -1.0
P = P * (sgn / max(np.linalg.norm(P[2, :3]), 1e-12))
e = reproj(P, X, x) * res
out = {'P': P.tolist(), 'median_px': float(np.median(e)), 'mean_px': float(e.mean()),
       'inlier_frac': float(keep.mean()), 'res': res, 'res_h': res_h, 'points': int(len(X))}
json.dump(out, open(DIR / 'camera.json', 'w'), indent=1)
print(f"KUKLA kamera: izdüşüm hatası medyan {out['median_px']:.1f} px, ortalama {out['mean_px']:.1f} px "
      f"({res} px), iç nokta %{100 * out['inlier_frac']:.0f}, {len(X)} nokta")
