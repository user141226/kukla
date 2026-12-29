"""kukla — saplama ölçütü: bir klipte (FBX) kılıç ucu düz bir hat üzerinde mi gidiyor.

  Blender -b --factory-startup -P blender/thrust_metric.py -- [--side right|left] [--blade 1.13] [--window a,b] <klip.fbx> [...]

Kılıç Duellum'un tutuşuyla ele bağlı sayılır: bıçak ekseni el → orta parmak kökü, uç = el + eksen × --blade (metre;
kılıç 0,03 + 1,10). Vuruş penceresi kuklacınınkiyle aynı kuralla bulunur: omuz–bilek uzaklığının (kolun uzanışı) en
hızlı arttığı an çevresinde artmayı sürdürdüğü kareler; --window ile verilebilir (klibin ilk karesi 1: puppet.json
'thrust.frames' ve unity_compare.py ile aynı sayım).
Ölçüler, pencere içinde:
  - ucun en iyi oturan doğrudan sapması (cm, rms / en çok): saplamada birkaç cm, savuruşta onlarca cm
  - bıçağın o doğruyla açısı (derece, ortalama / en çok): saplamada 0'a yakın (bıçak gittiği yöne bakar)
  - uç yolu (m), tepe hız (m/s), kalçanın pencere içinde ileri gidişi (cm; hamle), uzanmada ucun kalçaya göre yeri.
Kemik eksenlerinden bağımsızdır (yalnız eklem konumları): Mixamo klibi, kuklanın FBX'i ve Duellum'un çıktısı aynı
ölçülür. Çıktı: klip başına bir satır (dosya yazılmaz).
"""
import bpy, sys
import numpy as np
from pathlib import Path

A = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else []
def opt(k, d=None):
    if k not in A: return d
    i = A.index(k); v = A[i + 1]; del A[i:i + 2]; return v
SIDE = opt('--side', 'right').capitalize(); BLADE = float(opt('--blade', 1.13))
WINDOW = [int(v) - 1 for v in opt('--window').split(',')] if '--window' in A else None
def unit(v): return v / np.linalg.norm(v, axis=-1, keepdims=True)

def measure(path):
    bpy.ops.object.select_all(action='SELECT'); bpy.ops.object.delete(use_global=False)
    bpy.ops.import_scene.fbx(filepath=str(path), automatic_bone_orientation=False, ignore_leaf_bones=True)
    arm = next(o for o in bpy.data.objects if o.type == 'ARMATURE')
    f0, f1 = (int(round(v)) for v in arm.animation_data.action.frame_range)
    sc = bpy.context.scene; fps = sc.render.fps / sc.render.fps_base
    pre = next((b.name.split(':')[0] + ':' for b in arm.data.bones if ':' in b.name), '')
    W = lambda n: np.array(arm.matrix_world @ arm.pose.bones[pre + n].head)
    K = ['Hand', 'HandMiddle1', 'Arm']; rows = []
    for f in range(f0, f1 + 1):
        sc.frame_set(f)
        rows.append([W(SIDE + k) for k in K] + [W('Hips'), W('LeftUpLeg'), W('RightUpLeg')])
    R = np.array(rows); hand, mid, sh, hips = R[:, 0], R[:, 1], R[:, 2], R[:, 3]
    d = unit(mid - hand); tip = hand + d * BLADE
    ext = np.linalg.norm(hand - sh, axis=1)
    if WINDOW: a, b = WINDOW
    else:
        a = b = int(np.argmax(np.gradient(ext)))
        while a > 0 and ext[a - 1] < ext[a]: a -= 1
        while b < len(ext) - 1 and ext[b + 1] > ext[b]: b += 1
    if a < 0 or b >= len(R) or b - a < 1:
        sys.exit(f"KUKLA saplama ölçüm HATA: geçersiz/çok kısa pencere ({a + 1}–{b + 1} / {len(R)})")
    seg = tip[a:b + 1]; c = seg.mean(0); ax = np.linalg.svd(seg - c)[2][0]; ax = ax if ax @ (seg[-1] - seg[0]) > 0 else -ax
    dev = np.linalg.norm((seg - c) - np.outer((seg - c) @ ax, ax), axis=1) * 100
    ang = np.degrees(np.arccos(np.clip(d[a:b + 1] @ ax, -1, 1))); step = np.linalg.norm(np.diff(seg, axis=0), axis=1)
    hs = hand[a:b + 1]; hdiff = hs[-1] - hs[0]; hlen = float(np.linalg.norm(hdiff))
    if hlen < 1e-6: sys.exit(f"KUKLA saplama ölçüm HATA: pencere içinde el yer değiştirmiyor ({path})")
    hdir = hdiff / hlen
    hh = hdir * np.array([1.0, 1.0, 0.0]); hhn = float(np.linalg.norm(hh))
    hdir_h = hh / hhn if hhn > 1e-6 else np.array([0.0, -1.0, 0.0])   # elin gidiş yönü (yatayda): dikeyde -Y yedek
    r = {'clip': Path(path).name, 'frames': len(R), 'fps': fps, 'window': [a + 1, b + 1],
         'tip_dev_rms_cm': float(np.sqrt((dev ** 2).mean())), 'tip_dev_max_cm': float(dev.max()),
         'blade_vs_line_deg': [float(ang.mean()), float(ang.max())], 'tip_path_m': float(step.sum()),
         'tip_peak_ms': float(step.max() * fps), 'hand_travel_m': hlen,
         'hand_elev_deg': float(np.degrees(np.arcsin(np.clip(hdir[2], -1, 1)))),
         'hips_forward_cm': float((hips[b] - hips[a]) @ hdir_h * 100),
         'tip_reach_m': [float((tip[b] - hips[b]) @ hdir_h), float(tip[b][2])]}
    print(f"KUKLA saplama ölçüm (klip) {r['clip']}: pencere kare {a + 1}–{b + 1} / {len(R)}; uç hattan sapma rms {r['tip_dev_rms_cm']:.1f} cm, en çok "
          f"{r['tip_dev_max_cm']:.1f} cm; bıçak–hat açısı ort {ang.mean():.1f}° en çok {ang.max():.1f}°; uç yolu {r['tip_path_m']:.2f} m, tepe hız "
          f"{r['tip_peak_ms']:.1f} m/s; el yolu {r['hand_travel_m'] * 100:.0f} cm (yükseliş {r['hand_elev_deg']:.0f}°); kalça ileri "
          f"{r['hips_forward_cm']:.0f} cm; uzanmada uç kalçadan {r['tip_reach_m'][0]:.2f} m ileride, yerden {r['tip_reach_m'][1]:.2f} m", flush=True)
    return r

for p in A: measure(p)
