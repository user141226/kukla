"""kukla — oyunda doğrulama, karşılaştırma: Blender'daki klip ile Unity Humanoid'in oyundaki şövalyede oynattığı.

  <bpy> blender/unity_compare.py <blender_ref.json> <unity.json> [--window a,b]

blender_ref.json: unity_ref.py; unity.json: KuklaVerifyRun (animatör kökünün çerçevesi: x sağ, y yukarı, z ileri).
--window: vuruş penceresi, klibin 30 fps kareleri (puppet.json 'thrust.frames', 1 tabanlı). Verilmezse kolun uzanışından.
İki klip ilk karede kalçanın yatay yerinden üst üste konur (yalnız öteleme; Unity kökü kütle merkezine göre koyabilir).
Ölçüler: eklem konumu farkı (cm), kalçanın ileri yolu ve dönüşü (kök ayarı hamleyi ve dönüşü düşürüyor mu), uzanmada uç
yüksekliği farkı, Unity'de ucun hattan sapması ve bıçak–hat açısı (oyunun kendi kılıcıyla), vuruş dışında tek karede
uç sıçraması, basan ayağın kayması (Unity'nin kendi basma kareleri).
"""
import json, sys
import numpy as np

A = sys.argv[1:]
WIN = None
if '--window' in A:
    i = A.index('--window'); WIN = [int(v) - 1 for v in A[i + 1].split(',')]; del A[i:i + 2]
B, U = json.load(open(A[0])), json.load(open(A[1]))
NAMES = [k for k in B['frames'][0]]
n = min(len(B['frames']), len(U['frames']))
Bp = np.array([[f[k] for k in NAMES] for f in B['frames'][:n]])                       # x sağ, y ileri, z yukarı
Up = np.array([[[f[k][0], f[k][2], f[k][1]] for k in NAMES] for f in U['frames'][:n]])
Ut = np.array([[f['tip'][0], f['tip'][2], f['tip'][1]] for f in U['frames'][:n]])
ix = {k: i for i, k in enumerate(NAMES)}
def unit(v): return v / np.linalg.norm(v, axis=-1, keepdims=True)
off = np.r_[Bp[0, ix['Hips'], :2] - Up[0, ix['Hips'], :2], 0]
Up, Ut = Up + off, Ut + off
L = float(np.median(np.linalg.norm(Ut - Up[:, ix['RightHand']], axis=1)))             # oyunun kılıcı: elden uca
bd = unit(Bp[:, ix['RightMiddleProximal']] - Bp[:, ix['RightHand']]); Bt = Bp[:, ix['RightHand']] + bd * L
ud = unit(Ut - Up[:, ix['RightHand']])
if WIN is None:
    ext = np.linalg.norm(Bp[:, ix['RightHand']] - Bp[:, ix['RightUpperArm']], axis=1)
    a = b = int(np.argmax(np.gradient(ext)))
    while a > 0 and ext[a - 1] < ext[a]: a -= 1
    while b < n - 1 and ext[b + 1] > ext[b]: b += 1
else: a, b = WIN
E = np.linalg.norm(Up - Bp, axis=2) * 100
def line(T, D):
    seg = T[a:b + 1]; c = seg.mean(0); ax = np.linalg.svd(seg - c)[2][0]; ax = ax if ax @ (seg[-1] - seg[0]) > 0 else -ax
    dev = np.linalg.norm((seg - c) - np.outer((seg - c) @ ax, ax), axis=1) * 100
    return np.sqrt((dev ** 2).mean()), dev.max(), np.degrees(np.arccos(np.clip(D[a:b + 1] @ ax, -1, 1))).mean(), np.degrees(np.arcsin(np.clip(ax[2], -1, 1))), np.degrees(np.arctan2(ax[0], ax[1]))
def yaw(P): d = P[:, ix['RightUpperLeg']] - P[:, ix['LeftUpperLeg']]; return np.degrees(np.unwrap(np.arctan2(d[:, 1], d[:, 0])))
def slide(P):
    out = []
    for k in ('LeftFoot', 'RightFoot'):
        X = P[:, ix[k]]; h = X[:, 2] - X[:, 2].min(); v = np.zeros(n); v[1:-1] = np.linalg.norm(X[2:, :2] - X[:-2, :2], axis=1) * 15; v[0], v[-1] = v[1], v[-2]
        c = (h < 0.04) & (v < 0.4); both = c[1:] & c[:-1]; out += list(np.linalg.norm(X[1:, :2] - X[:-1, :2], axis=1)[both] * 3000)
    return np.mean(out) if out else float('nan'), len(out)
out_idx = [i for i in range(n - 1) if not (a <= i < b)]
jump = lambda T: float((np.linalg.norm(np.diff(T, axis=0), axis=1)[out_idx] * 100).max()) if out_idx else 0.0
br, bm, ba, bel, byw = line(Bt, bd); ur, um, ua, uel, uyw = line(Ut, ud)
hb, hu = Bp[:, ix['Hips']], Up[:, ix['Hips']]; yb, yu = yaw(Bp), yaw(Up)
max_f, max_j = np.unravel_index(int(E.argmax()), E.shape)
print(f"KUKLA unity: {U['clip']} ({U['variant']}), {n} kare (Blender {len(B['frames'])}, Unity {len(U['frames'])}); vuruş penceresi kare {a + 1}–{b + 1}; oyunun kılıcı elden uca {L:.2f} m")
print(f"  eklem konumu farkı: ort {E.mean():.1f} cm, en çok {E.max():.1f} cm ({NAMES[int(max_j)]}, kare {int(max_f) + 1}); kalça {E[:, ix['Hips']].mean():.1f} / {E[:, ix['Hips']].max():.1f}, sağ el {E[:, ix['RightHand']].mean():.1f} / {E[:, ix['RightHand']].max():.1f}, ayaklar {E[:, [ix['LeftFoot'], ix['RightFoot']]].mean():.1f} / {E[:, [ix['LeftFoot'], ix['RightFoot']]].max():.1f}")
print(f"  kalça ileri yolu en çok: Blender {(hb[:, 1] - hb[0, 1]).max() * 100:.0f} cm, Unity {(hu[:, 1] - hu[0, 1]).max() * 100:.0f} cm; kalça dönüşü aralığı: Blender {yb.max() - yb.min():.0f}°, Unity {yu.max() - yu.min():.0f}°")
print(f"  uzanmada uç (kare {b + 1}): yükseklik Blender {Bt[b, 2]:.3f} m, Unity {Ut[b, 2]:.3f} m (fark {abs(Bt[b, 2] - Ut[b, 2]) * 100:.1f} cm); ileri Blender {Bt[b, 1] - hb[0, 1]:.2f} m, Unity {Ut[b, 1] - hu[0, 1]:.2f} m; uçlar arası {np.linalg.norm(Bt[b] - Ut[b]) * 100:.1f} cm")
print(f"  uç hattan sapma rms / en çok: Blender {br:.1f} / {bm:.1f} cm, Unity {ur:.1f} / {um:.1f} cm; bıçak–hat açısı: Blender {ba:.1f}°, Unity {ua:.1f}°; hattın yönü (yükseliş, sağa sapma): Blender {bel:.0f}°, {byw:.0f}°; Unity {uel:.0f}°, {uyw:.0f}°")
sb, su = slide(Bp), slide(Up)
print(f"  vuruş dışında tek karede uç sıçraması en çok: Blender {jump(Bt):.1f} cm, Unity {jump(Ut):.1f} cm; ayak kayması (kendi basışında): Blender {sb[0]:.1f} cm/s ({sb[1]} kare çifti), Unity {su[0]:.1f} cm/s ({su[1]})")
