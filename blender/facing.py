"""kukla — yan kamera prompt'u için zaman çizelgesi: bir çizimin (render_truth.py) kamerasından adamın her an hangi
yüzünü gösterdiği (ön / profil / arka ve çaprazları), yüzünün kadrajın hangi kenarına döndüğü, kadrajdaki yeri,
zıplama/çömelme (kök yüksekliği) ve başın üstüne kalkan bilek.

  <Blender python> blender/facing.py <çizim klasörü> [...]

Gerçeği kullanır: ölçüm testlerinde yan prompt'u doğru yazmak için. Gerçek kullanımda bu bilgi önden videodan
kestirilmelidir (henüz yok).
"""
import json, sys
import numpy as np

for d in sys.argv[1:]:
    t = json.load(open(d + '/truth.json')); Cw = np.array(t['camera_world']); C = Cw[:3, 3]; camx = Cw[:3, 0]
    k = t['lens_mm'] / t['sensor_mm']; P = np.array([[k, 0, .5], [0, k, .5], [0, 0, 1]]) @ np.diag([1, 1, -1]) @ np.linalg.inv(Cw)[:3]
    J0 = t['frames'][0]['joints']; stand = J0['root'][2]
    print('==', d, 'azim', t['azim_deg'])
    for i in range(0, len(t['frames']), 4):
        J = {j: np.array(v) for j, v in t['frames'][i]['joints'].items()}
        right = (J['rightHip'] - J['leftHip']) + (J['rightShoulder'] - J['leftShoulder'])
        fwd = np.cross([0, 0, 1], right); fwd[2] = 0; fwd /= np.linalg.norm(fwd)
        to_cam = C - J['root']; to_cam[2] = 0; to_cam /= np.linalg.norm(to_cam)
        ang = np.degrees(np.arctan2(np.cross(fwd, to_cam)[2], fwd @ to_cam))   # 0 = kameraya bakıyor
        view = 'ÖN' if abs(ang) < 30 else 'ARKA' if abs(ang) > 150 else ('ön-çapraz' if abs(ang) < 60 else 'arka-çapraz' if abs(ang) > 120 else 'PROFİL')
        edge = 'sağ kenara' if fwd @ camx > 0 else 'sol kenara'
        q = P @ np.r_[J['root'], 1]; u = q[0] / q[2]
        up = [n for n in ('leftWrist', 'rightWrist') if J[n][2] > J['topHead'][2]]
        h = J['root'][2] - stand
        print(f"{i/30:4.2f}s açı {ang:+5.0f} {view:11s} yüz {edge:10s} kadraj x {u:.2f}  kök {h:+.2f} m  başın üstünde: {','.join(up) or '-'}")
