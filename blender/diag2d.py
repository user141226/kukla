"""kukla — tanı: hata görüntüde mi (göz eklemi yanlış yerde görüyor) yoksa derinlikte mi (doğru görüyor, 3D'ye yanlış
kaldırıyor)? Gerçek eklemleri kameradan görüntüye izdüşürür, Vision'ın görüntü noktalarıyla karşılaştırır.
vision2d.json varsa (vision/pose2d, Apple'ın ayrı 2D modeli) onu da aynı ölçüyle yazar.

  <Blender python> blender/diag2d.py <klasör>
"""
import json, sys
import numpy as np
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
from cam_util import dir_wh, focal_wh

DIR = Path(sys.argv[1])
LIMBS = ['leftShoulder', 'leftElbow', 'leftWrist', 'rightShoulder', 'rightElbow', 'rightWrist',
         'leftHip', 'leftKnee', 'leftAnkle', 'rightHip', 'rightKnee', 'rightAnkle']
truth = json.load(open(DIR / 'truth.json'))
inv = np.linalg.inv(np.array(truth['camera_world']))
w_img, h_img = dir_wh(DIR, fallback=(int(truth.get('res', 960)), int(truth.get('res_y', truth.get('res', 960)))))
_, ku, kv, asp = focal_wh(truth['lens_mm'], truth['sensor_mm'], w_img, h_img)

def project(p):   # Blender kamerası -Z'ye bakar, x sağ, y yukarı; çıktı 0..1, sol alt köşe 0,0
    c = inv @ np.r_[p, 1]
    return np.array([0.5 + ku * c[0] / -c[2], 0.5 + kv * c[1] / -c[2]])

def errors(path):
    frames = {f['file']: f for f in json.load(open(path))['frames']}
    E = []
    for fr in truth['frames']:
        v = frames.get(fr['file'], {}).get('joints', {})
        row = []
        for j in LIMBS:
            if j in v:
                d = project(np.array(fr['joints'][j])) - np.array(v[j]['img'])
                row.append(float(np.hypot(d[0], d[1] * asp)))
            else:
                row.append(np.nan)
        E.append(row)
    return np.array(E) * w_img

cols = []
if (DIR / 'vision.json').exists(): cols.append(('3D model', errors(DIR / 'vision.json')))
if (DIR / 'vision2d.json').exists(): cols.append(('2D model', errors(DIR / 'vision2d.json')))
if not cols: sys.exit(f'KUKLA diag2d HATA: {DIR} içinde vision.json veya vision2d.json bulunamadı')
print(f"görüntüde eklem hatası, px ({truth['res']} px kare; ortalama / en kötü; eksik = bulunamayan kare)")
print(f"{'':<14}" + "".join(f"{n:>22}" for n, _ in cols))
for i, j in enumerate(LIMBS):
    print(f"{j:<14}" + "".join(f"{np.nanmean(E[:, i]):10.1f} /{np.nanmax(E[:, i]):5.0f}  eksik {int(np.isnan(E[:, i]).sum()):2d}" for _, E in cols))
print(f"{'ortalama':<14}" + "".join(f"{np.nanmean(E):10.1f} /{np.nanmax(E):5.0f}{'':>10}" for _, E in cols))
