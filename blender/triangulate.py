"""kukla — çok kamera: aynı hareketi birden çok açıdan gören Apple 2D noktalarından üçgenleme ile 3D.

  <Blender python> blender/triangulate.py <çıktı klasörü> <klasör1> <klasör2> [<klasör3> ...]

Klasörler aynı hareketin farklı kamera açılarıdır: render_truth.py çizimleri (kamera truth.json'dan bilinir) ya da
dış videolar (run_real.sh + fit_camera.py; kamera camera.json'dan). Kareler gerçeğin kare numarasıyla eşlenir
(truth_frame). Kameralar bilindiği ya da gerçekten kestirildiği için bu bir üst sınırdır.
  ... --cams <selfcal.json>: kameralar ve kare eşlemesi selfcal.py'nin gerçeksiz kestiriminden gelir (gerçek yalnız
  ölçüm için truth.json olarak kopyalanır).
Sol/sağ karışması: Apple 2D modeli arkadan ya da yandan görülen karede sol ve sağ kolu (bacağı) karıştırabilir.
Kare başına her kamera için "etiketler doğru" ve "sol↔sağ ters" denenir; bütün kameralarda izdüşüm hatası en küçük
olan birleşim seçilir (yanlış etiketli kamera ötekilerle çelişir). Bütün kameralar birden ters etiketlediğinde
izdüşüm hatası iki seçeneği ayıramaz (ayna); o zaman önceki kareye yakın olan seçilir (süreklilik).
Çıktı: <çıktı klasörü>/tri.json (compare.py biçimi; kaynak adı 'tri') + truth.json kopyası.
"""
import json, sys, shutil, hashlib
import numpy as np
from pathlib import Path

ARGS = sys.argv[1:]
CAMS = CAMS_ID = None
if '--cams' in ARGS:
    i = ARGS.index('--cams'); CAMS = json.load(open(ARGS[i + 1])); CAMS_ID = hashlib.sha1(open(ARGS[i + 1], 'rb').read()).hexdigest(); del ARGS[i:i + 2]
OUT = Path(ARGS[0]); OUT.mkdir(parents=True, exist_ok=True)
DIRS = [Path(d) for d in ARGS[1:]]
JOINTS = ['leftShoulder', 'leftElbow', 'leftWrist', 'rightShoulder', 'rightElbow', 'rightWrist',
          'leftHip', 'leftKnee', 'leftAnkle', 'rightHip', 'rightKnee', 'rightAnkle']

views = []
for d in DIRS:
    byfile = {f['file']: f for f in json.load(open(d / 'vision2d.json'))['frames']}
    if CAMS:
        c = next(v for v in CAMS['views'] if Path(v['dir']).resolve() == d.resolve())
        P, keys = np.array(c['P']), c['keys']
        v2 = {k: byfile.get(f, {}) for f, k in keys.items()}
    else:
        t = json.load(open(d / 'truth.json'))
        if (d / 'camera.json').exists():
            P = np.array(json.load(open(d / 'camera.json'))['P'])
        else:
            k = t['lens_mm'] / t['sensor_mm']
            K = np.array([[k, 0, 0.5], [0, k, 0.5], [0, 0, 1]])
            P = K @ np.diag([1, 1, -1]) @ np.linalg.inv(np.array(t['camera_world']))[:3, :]   # Blender kamerası -z'ye bakar
        keys = {fr['file']: fr.get('truth_frame', i) for i, fr in enumerate(t['frames'])}
        v2 = {k: byfile.get(f, {}) for f, k in keys.items()}
    views.append((P, v2))
    if d == DIRS[0]: order = sorted((k, f) for f, k in keys.items())   # çıktı kareleri: ilk kameranın kareleri
if (DIRS[0] / 'truth.json').exists(): shutil.copy(DIRS[0] / 'truth.json', OUT / 'truth.json')   # yalnız ölçüm için

def triangulate(obs):
    A = []
    for P, (u, v), w in obs:
        A += [w * (u * P[2] - P[0]), w * (v * P[2] - P[1])]
    X = np.linalg.svd(np.array(A))[2][-1]
    return X[:3] / X[3]

import itertools
def mirror(j): return j.replace('left', 'right') if j.startswith('left') else j.replace('right', 'left')
def reproj(P, X, uv):
    q = P @ np.r_[X, 1]; return np.hypot(q[0] / q[2] - uv[0], q[1] / q[2] - uv[1])

W_CONT = 0.02      # izdüşüm hatası (görüntü birimi) karşısında süreklilik (metre) ağırlığı
W_FLIP = 0.002     # kamera başına etiket çevirme cezası (görüntü birimi, 960 px'te ~2 px)
frames, used, swaps = [], [], 0
last = {}
for key, file in order:
    if not all(key in v2 for _, v2 in views): continue
    seen = [v2[key].get('joints', {}) for _, v2 in views]
    best = None
    # ilk kameranın etiketi esas: bütün kameraları birlikte çevirmek izdüşümü değiştirmez, yalnız sol ve sağın adını
    # takas eder; süreklilik bir kez o duruma düşeni orada tutuyordu (bıçaklı Blender çiftinde 79 kamera-kare)
    for flips in ((False,) + f for f in itertools.product([False, True], repeat=len(views) - 1)):
        J, err = {}, 0.0
        for j in JOINTS:
            obs = [(P, sj[mirror(j) if fl else j]['img'], sj[mirror(j) if fl else j]['conf'])
                   for (P, _), sj, fl in zip(views, seen, flips) if (mirror(j) if fl else j) in sj]
            if len(obs) >= 2:
                J[j] = triangulate(obs); err += sum(reproj(P, J[j], uv) for P, uv, _ in obs) / len(obs)
        err += W_FLIP * sum(flips)                           # Apple'ın etiketi varsayılan olarak doğru
        if last:                                             # süreklilik: aynalı birleşim önceki kareden uzak düşer
            err += W_CONT * sum(np.linalg.norm(J[j] - last[j]) for j in J if j in last)
        if best is None or err < best[0]: best = (err, J, flips)
    swaps += sum(best[2])
    J = best[1]
    for j in JOINTS:
        used.append(j in J)
        if j in J: last[j] = J[j]
        elif j in last: J[j] = last[j]                     # iki kamera göremediyse önceki kareyi koru
    if len(J) < len(JOINTS): continue
    J['root'] = (J['leftHip'] + J['rightHip']) / 2
    joints = {}
    for j, x in J.items():
        m = np.eye(4); m[:3, 3] = x; joints[j] = {'pos': m.T.flatten().tolist()}
    frames.append({'file': file, 'cameraOrigin': np.eye(4).flatten().tolist(), 'joints': joints})
json.dump({'frames': frames, 'cams': CAMS_ID or 'truth'}, open(OUT / 'tri.json', 'w'))   # hangi kameralarla (dosyanın sha1'i): kuklacı yukarı yönü için bakar
used = np.array(used)
print(f"KUKLA tri: {len(frames)} kare, {len(DIRS)} kamera; sol/sağ düzeltilen kamera-kare {swaps}, "
      f"iki kameranın göremediği eklem-kare {int((~used).sum())}")
