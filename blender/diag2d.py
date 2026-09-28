"""kukla — tanı: hata görüntüde mi (göz eklemi yanlış yerde görüyor) yoksa derinlikte mi (doğru görüyor, 3D'ye yanlış
kaldırıyor)? Gerçek eklemleri kameradan görüntüye izdüşürür, Vision'ın görüntü noktalarıyla karşılaştırır.
vision2d.json varsa (vision/pose2d, Apple'ın ayrı 2D modeli) onu da aynı ölçüyle yazar.

  <Blender python> blender/diag2d.py <klasör>
"""
import json, sys
import numpy as np
from pathlib import Path

DIR = Path(sys.argv[1])
LIMBS = ['leftShoulder', 'leftElbow', 'leftWrist', 'rightShoulder', 'rightElbow', 'rightWrist',
         'leftHip', 'leftKnee', 'leftAnkle', 'rightHip', 'rightKnee', 'rightAnkle']
truth = json.load(open(DIR / 'truth.json'))
vision = {f['file']: f for f in json.load(open(DIR / 'vision.json'))['frames']}
inv = np.linalg.inv(np.array(truth['camera_world']))
k = truth['lens_mm'] / truth['sensor_mm']            # kare görüntü: yatay sensöre oturur

def project(p):   # Blender kamerası -Z'ye bakar, x sağ, y yukarı; çıktı 0..1, sol alt köşe 0,0
    c = inv @ np.r_[p, 1]
    return np.array([0.5 + k * c[0] / -c[2], 0.5 + k * c[1] / -c[2]])

def errors(path):
    frames = {f['file']: f for f in json.load(open(path))['frames']}
    E = []
    for fr in truth['frames']:
        v = frames.get(fr['file'], {}).get('joints', {})
        E.append([np.linalg.norm(project(np.array(fr['joints'][j])) - np.array(v[j]['img'])) if j in v else np.nan
                  for j in LIMBS])
    return np.array(E) * truth['res']

cols = [('3D model', errors(DIR / 'vision.json'))]
if (DIR / 'vision2d.json').exists(): cols.append(('2D model', errors(DIR / 'vision2d.json')))
print(f"görüntüde eklem hatası, px ({truth['res']} px kare; ortalama / en kötü; eksik = bulunamayan kare)")
print(f"{'':<14}" + "".join(f"{n:>22}" for n, _ in cols))
for i, j in enumerate(LIMBS):
    print(f"{j:<14}" + "".join(f"{np.nanmean(E[:, i]):10.1f} /{np.nanmax(E[:, i]):5.0f}  eksik {int(np.isnan(E[:, i]).sum()):2d}" for _, E in cols))
print(f"{'ortalama':<14}" + "".join(f"{np.nanmean(E):10.1f} /{np.nanmax(E):5.0f}{'':>10}" for _, E in cols))
