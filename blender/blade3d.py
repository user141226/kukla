"""kukla — bıçak takibi, 3D: iki ya da daha çok kameradaki bıçak çizgilerinden bıçağın yönü; gerçek varsa ölçüm.

  <bpy> blender/blade3d.py <çıktı klasörü> <klasör A> <klasör B> [...] [--cams selfcal.json --tri tri.json]

Her klasörde blade2d.json (vision/blade2d) ve vision2d.json ister. Kameralar truth.json'dan (Blender çizimi) ya da
--cams ile öz-kalibrasyondan; --cams verilince yön gerçekle karşılaştırılmadan önce --tri'deki eklemler gerçeğin
eklemlerine tek bir dönüşle oturtulur (öz-kalibrasyonun dünyası kameranın dünyasıdır).
Bir kameradaki çizgi, kamera merkeziyle birlikte bir düzlem tanımlar; bıçak bütün düzlemlerde yatar, yönü düzlem
normallerine dik olan doğrudur. Uçların birbirine denk gelmesi gerekmez (bıçağın bir kısmı örtülse de yön çıkar).
Çıktı: blade3d.json (kare başına bıçak yönü, birim vektör) ve rapora ölçüm; gerçeğin eklem adları sag → right, sol → left.
Ayrıca gerçekten: bilek yok sayılsa (bıçak ön kola kilitli, en iyi sabit açıyla) hata ne olurdu.
"""
import sys, json, math
import numpy as np
from pathlib import Path

A = sys.argv[1:]
def opt(k):
    if k not in A: return None
    i = A.index(k); v = A[i + 1]; del A[i:i + 2]; return v
CAMS, TRI = opt('--cams'), opt('--tri')
OUT, DIRS = Path(A[0]), [Path(a) for a in A[1:]]
OUT.mkdir(parents=True, exist_ok=True)
SIDE = {'sag': 'right', 'sol': 'left'}
MIN_LEN, MIN_RATIO = 15.0, 3.0      # piksel; uzunluk / genişlik: kameraya doğru bakan bıçağın çizgisi güvenilmez

views = []
for i, d in enumerate(DIRS):
    t = json.load(open(d / 'truth.json')) if (d / 'truth.json').exists() else None
    if CAMS:
        v = json.load(open(CAMS))['views'][i]
        P, keys = np.array(v['P']), v['keys']
    else:
        k = t['lens_mm'] / t['sensor_mm']
        K = np.array([[k, 0, 0.5], [0, k, 0.5], [0, 0, 1]])
        P = K @ np.diag([1, 1, -1]) @ np.linalg.inv(np.array(t['camera_world']))[:3, :]
        keys = {fr['file']: j for j, fr in enumerate(t['frames'])}
    bl = {f['file']: f.get('blades', {}) for f in json.load(open(d / 'blade2d.json'))['frames']}
    body = {f['file']: f.get('joints', {}) for f in json.load(open(d / 'vision2d.json'))['frames']}
    views.append({'P': P, 'bl': {k: bl.get(f, {}) for f, k in keys.items()}, 'body': {k: body.get(f, {}) for f, k in keys.items()},
                  'file': {k: f for f, k in keys.items()}})
truth = json.load(open(DIRS[0] / 'truth.json')) if (DIRS[0] / 'truth.json').exists() else None

def hom(p): return np.array([p[0], p[1], 1.0])
def project(P, X): q = P @ np.r_[X, 1]; return q[:2] / q[2]
def tri_point(obs):
    M = []
    for P, (u, v) in obs: M += [u * P[2] - P[0], v * P[2] - P[1]]
    X = np.linalg.svd(np.array(M))[2][-1]; return X[:3] / X[3]

common = sorted(set.intersection(*[set(v['bl']) for v in views]))
W_TURN = 4.0     # yön seçimi: bir karede 180° dönüşün maliyeti (bilek kuralı oyu kamera başına en çok 1)
out, stats = [], {n: {'err': [], 'planes': [], 'frames': 0, 'solved': 0} for n in SIDE}
raw = {n: [] for n in SIDE}                              # (kare sırası, yön, bilek kuralı oyu, düzlem açısı, kamera sayısı)
for ki, key in enumerate(common):
    for name in SIDE:
        lines = []
        for v in views:
            b = v['bl'][key].get(name)
            if not b or b['len'] < MIN_LEN or b['len'] < MIN_RATIO * max(b['width'], 1.0): continue
            a2, b2 = np.array(b['a']), np.array(b['b'])
            wr = [np.array(j['img']) for n, j in v['body'][key].items() if n.endswith('Wrist')]
            margin = 0.0
            if wr:
                da, db = (min(np.linalg.norm(p - w) for w in wr) for p in (a2, b2))
                if db < da: a2, b2 = b2, a2                        # a = bileğe yakın uç (dip), b = uç
                margin = min(1.0, abs(da - db) / max(np.linalg.norm(b2 - a2), 1e-6))
            n = v['P'].T @ np.cross(hom(a2), hom(b2))              # çizgi + kamera merkezi → düzlem
            lines.append((v['P'], a2, b2, np.array(b['c']), n[:3] / np.linalg.norm(n[:3]), margin))
        stats[name]['frames'] += 1
        if len(lines) < 2: continue
        N = np.array([l[4] for l in lines])
        d = np.linalg.svd(N)[2][-1]
        plane_deg = max(math.degrees(math.acos(min(1.0, abs(N[i] @ N[j]))))    # düzlemler birbirine yakınsa yön belirsiz
                        for i in range(len(N)) for j in range(i + 1, len(N)))
        X0 = tri_point([(l[0], l[3]) for l in lines])
        vote = sum(l[5] * np.sign((project(l[0], X0 + 0.1 * d) - project(l[0], X0)) @ (l[2] - l[1])) for l in lines)
        raw[name].append((ki, d, vote, plane_deg, len(lines), X0, lines))
# yön (dip → uç): bilek kuralının oyu + süreklilik, iki durumlu en kısa yol
for name, R in raw.items():
    if not R: continue
    cost = [[max(0, -s * R[0][2]) for s in (1, -1)]]; back = []
    for i in range(1, len(R)):
        gap = R[i][0] - R[i - 1][0]
        row, br = [], []
        for s in (1, -1):
            opts = [cost[-1][j] + W_TURN / gap * math.degrees(math.acos(np.clip(s * sp * (R[i][1] @ R[i - 1][1]), -1, 1))) / 180
                    for j, sp in enumerate((1, -1))]
            j = int(np.argmin(opts)); row.append(opts[j] + max(0, -s * R[i][2])); br.append(j)
        cost.append(row); back.append(br)
    j = int(np.argmin(cost[-1])); signs = [0] * len(R)
    for i in range(len(R) - 1, -1, -1):
        signs[i] = (1, -1)[j]
        if i: j = back[i - 1][j]
    raw[name] = [(r[0], s * r[1]) + r[2:] for r, s in zip(R, signs)]
for ki, key in enumerate(common):
    rec = {'key': key, 'file': views[0]['file'][key], 'blades': {}}
    for name in SIDE:
        for (k2, d, vote, pd, nv, X0, lines) in raw[name]:
            if k2 != ki: continue
            # iç tutarlılık (gerçeksiz): uçları kameralarda d'ye göre yönlendirip üçgenle; boy ve izdüşüm hatası
            ends = []
            for P, a2, b2, *_ in lines:
                if (project(P, X0 + 0.1 * d) - project(P, X0)) @ (b2 - a2) < 0: a2, b2 = b2, a2
                ends.append((P, a2, b2))
            Xa, Xb = tri_point([(P, a2) for P, a2, _ in ends]), tri_point([(P, b2) for P, _, b2 in ends])
            rep = [np.linalg.norm(project(P, X) - x) * 960 for P, a2, b2 in ends for X, x in ((Xa, a2), (Xb, b2))]
            rec['blades'][name] = {'dir': d.tolist(), 'planes_deg': pd, 'views': nv, 'base': Xa.tolist(), 'tip': Xb.tolist(),
                                   'length': float(np.linalg.norm(Xb - Xa)), 'end_reproj_px': float(np.median(rep))}
            stats[name]['solved'] += 1; stats[name]['planes'].append(pd)
    out.append(rec)
json.dump({'frames': out}, open(OUT / 'blade3d.json', 'w'))

def inner(name):
    recs = [r['blades'][name] for r in out if name in r['blades']]
    if not recs: return f"{name}: çözülen kare yok"
    L = np.array([r['length'] for r in recs]); E = np.array([r['end_reproj_px'] for r in recs])
    dirs = [np.array(r['blades'][name]['dir']) if name in r['blades'] else None for r in out]
    jit = []
    for i in range(1, len(dirs) - 1):
        if dirs[i - 1] is None or dirs[i] is None or dirs[i + 1] is None: continue
        m = dirs[i - 1] + dirs[i + 1]
        if np.linalg.norm(m) > 1e-6: jit.append(math.degrees(math.acos(np.clip(unit_(m) @ dirs[i], -1, 1))))
    return (f"{name} iç tutarlılık: 3D boy medyan {np.median(L):.3f} (çeyrekler arası %{(np.percentile(L, 75) - np.percentile(L, 25)) / np.median(L) * 100:.0f}), "
            f"uçların izdüşüm hatası medyan {np.median(E):.1f} px / 960, yön titremesi medyan {np.median(jit):.1f}° %90 {np.percentile(jit, 90):.1f}°")
def unit_(v): return v / np.linalg.norm(v)
lines = [f"KUKLA blade3d: {len(common)} kare, {len(views)} kamera" + (" (öz-kalibrasyon)" if CAMS else " (bilinen kameralar)")]
if truth:
    G = np.eye(3)
    if CAMS:                                           # öz-kalibrasyon dünyası → gerçeğin dünyası (yalnız dönüş)
        tj = {fr['file']: fr['joints'] for fr in truth['frames']}
        X, Y = [], []
        for fr in json.load(open(TRI))['frames']:
            if fr['file'] not in tj: continue
            J = {n: np.array(j['pos']).reshape(4, 4).T[:3, 3] for n, j in fr['joints'].items()}
            for n in J:
                if n in tj[fr['file']] and n != 'root':
                    X.append(J[n] - J['root']); Y.append(np.array(tj[fr['file']][n]) - np.array(tj[fr['file']]['root']))
        U, S, Wt = np.linalg.svd(np.array(X).T @ np.array(Y))
        G = Wt.T @ np.diag([1, 1, np.sign(np.linalg.det(Wt.T @ U.T))]) @ U.T
    tb = {fr['file']: fr.get('blades', {}) for fr in truth['frames']}
    lock = {n: [] for n in SIDE}
    for rec in out:
        T = tb.get(rec['file'], {})
        for name, side in SIDE.items():
            if side not in T: continue
            dt = np.array(T[side]['tip']) - np.array(T[side]['base']); dt /= np.linalg.norm(dt)
            lock[name].append(np.array(T[side]['forearm_rot']).T @ dt)
            if name in rec['blades']:
                de = G @ np.array(rec['blades'][name]['dir'])
                stats[name]['err'].append(math.degrees(math.acos(np.clip(de @ dt, -1, 1))))
    for name, st in stats.items():
        e = np.array(st['err']); L = np.array(lock[name]); m = L.mean(0); m /= np.linalg.norm(m)
        le = np.degrees(np.arccos(np.clip(L @ m, -1, 1)))
        lines.append(f"{name} ({SIDE[name]}): çözülen kare {st['solved']}/{st['frames']}, yön hatası ort {e.mean():.1f}° "
                     f"medyan {np.median(e):.1f}° %90 {np.percentile(e, 90):.1f}° en çok {e.max():.1f}°; "
                     f"düzlem açısı medyan {np.median(st['planes']):.0f}°")
        lines.append(f"    kıyas, bilek yok sayılsa (bıçak ön kola kilitli, en iyi sabit açı): ort {le.mean():.1f}° medyan {np.median(le):.1f}° "
                     f"%90 {np.percentile(le, 90):.1f}°")
else:
    for name, st in stats.items():
        lines.append(f"{name}: çözülen kare {st['solved']}/{st['frames']}, düzlem açısı medyan {np.median(st['planes']):.0f}°")
lines += [inner(n) for n in SIDE]
open(OUT / 'report.txt', 'w').write('\n'.join(lines) + '\n')
print('\n'.join(lines))
