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
def png_width(path):   # PNG başlığı: genişlik 16. bayttan itibaren 4 bayt
    return int.from_bytes(open(path, 'rb').read(24)[16:20], 'big')
res = png_width(DIR / 'frames' / truth['frames'][0]['file'])
X, x = [], []
for fr in truth['frames']:
    J = v2.get(fr['file'], {}).get('joints', {})
    for j in JOINTS:
        if j in J: X.append(fr['joints'][j]); x.append(J[j]['img'])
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
    return np.linalg.norm(q[:, :2] / q[:, 2:3] - x, axis=1)

keep = np.ones(len(X), bool)
for _ in range(3):                                   # uç değerleri (sol/sağ karışması vb.) at, yeniden kur
    P = dlt(X[keep], x[keep]); e = reproj(P, X, x)
    keep = e < max(3 * np.median(e), 0.01)
e = reproj(P, X, x) * res
out = {'P': P.tolist(), 'median_px': float(np.median(e)), 'mean_px': float(e.mean()),
       'inlier_frac': float(keep.mean()), 'res': res, 'points': int(len(X))}
json.dump(out, open(DIR / 'camera.json', 'w'), indent=1)
print(f"KUKLA kamera: izdüşüm hatası medyan {out['median_px']:.1f} px, ortalama {out['mean_px']:.1f} px "
      f"({res} px), iç nokta %{100 * out['inlier_frac']:.0f}, {len(X)} nokta")
