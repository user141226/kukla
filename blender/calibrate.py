"""kukla — ayar: Apple 2D modelinin eklem tanımı ile Mixamo ekleminin farkı.

  <Blender python> blender/calibrate.py <çıktı calib.json> <klasör> [<klasör> ...]

Apple'ın 2D "kalça" noktası Mixamo'nun UpLeg ekleminden farklı yerdedir (ör. daha dışta); bu yüzden görüntüde
ölçülen kemik boyu gerçek boydan sistematik olarak farklı çıkar. Kemik görüntü düzlemine yakınken (derinlik açısı
< 20°) görülen boy / beklenen boy oranının medyanı kemik başına düzeltmedir. Dedektörün ve iskeletin özelliğidir,
klibin değil; bir kez ölçülür, gerçek videoda da kullanılır. Dürüst ölçüm için ayarı bazı kliplerde öğrenip
başkalarında sına.
"""
import json, sys
import numpy as np
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
from cam_util import dir_wh, focal_wh

OUT = Path(sys.argv[1])
TREE = [('root', 'leftHip'), ('root', 'rightHip'), ('root', 'neck'),
        ('neck', 'leftShoulder'), ('neck', 'rightShoulder'),
        ('leftShoulder', 'leftElbow'), ('leftElbow', 'leftWrist'),
        ('rightShoulder', 'rightElbow'), ('rightElbow', 'rightWrist'),
        ('leftHip', 'leftKnee'), ('leftKnee', 'leftAnkle'),
        ('rightHip', 'rightKnee'), ('rightKnee', 'rightAnkle')]

def tj(J, n):
    if n == 'neck': return (np.array(J['leftShoulder']) + np.array(J['rightShoulder'])) / 2
    if n == 'root': return (np.array(J['leftHip']) + np.array(J['rightHip'])) / 2
    return np.array(J[n])
def vj(J, n):
    if n in J: return np.array(J[n]['img'])
    if n == 'neck' and 'leftShoulder' in J and 'rightShoulder' in J: return (vj(J, 'leftShoulder') + vj(J, 'rightShoulder')) / 2
    if n == 'root' and 'leftHip' in J and 'rightHip' in J: return (vj(J, 'leftHip') + vj(J, 'rightHip')) / 2
    return None

R = {b: [] for b in TREE}
for d in map(Path, sys.argv[2:]):
    truth = json.load(open(d / 'truth.json'))
    v2 = {f['file']: f for f in json.load(open(d / 'vision2d.json'))['frames']}
    inv = np.linalg.inv(np.array(truth['camera_world']))
    w_img, h_img = dir_wh(d, fallback=(int(truth.get('res', 960)), int(truth.get('res_y', truth.get('res', 960)))))
    _, ku, kv, asp = focal_wh(truth['lens_mm'], truth['sensor_mm'], w_img, h_img)
    def cam(p): return (inv @ np.r_[p, 1])[:3]
    def proj(c): return np.array([0.5 + ku * c[0] / -c[2], 0.5 + kv * c[1] / -c[2]])
    for fr in truth['frames']:
        J2 = v2.get(fr['file'], {}).get('joints', {})
        for b in TREE:
            a2, c2 = vj(J2, b[0]), vj(J2, b[1])
            if a2 is None or c2 is None: continue
            A, C = cam(tj(fr['joints'], b[0])), cam(tj(fr['joints'], b[1]))
            bone = C - A
            if abs(bone[2]) / np.linalg.norm(bone) > np.sin(np.radians(20)): continue   # derinliğe çok eğik
            dp = proj(C) - proj(A); dm = c2 - a2
            expected = float(np.hypot(dp[0], dp[1] * asp))
            if expected > 1e-4: R[b].append(float(np.hypot(dm[0], dm[1] * asp)) / expected)
calib = {f'{p}-{c}': float(np.median(r)) if r else 1.0 for (p, c), r in R.items()}
json.dump(calib, open(OUT, 'w'), indent=1)
for (p, c), r in R.items():
    print(f"{p + '-' + c:<28} {calib[f'{p}-{c}']:.3f}  ({len(r)} örnek)")
