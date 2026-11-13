"""kukla — hata bütçesi: gövde hatası hangi aşamada doğuyor? Doğru cevabı bilinen (Blender çizimi) bir klibin iki
görüşünü alır, hattın her aşamasını sırayla gerçek girdiyle değiştirir ve kemik açısı hatasını ölçer.

  <bpy> blender/budget.py <çıktı klasörü> <görüş A> <görüş B> [--only ad,ad] [--tri-args "..."] [--skip-selfcal]

Her görüş: render_truth.py çıktısı (truth.json, frames/, fps.txt) + vision2d.json.
Satırlar (hepsi triangulate.py + compare.py'den geçer; süzgeç yok):
  gt2d_truecam    gerçek 2D izdüşüm + gerçek kamera      üçgenlemenin kendi hatası (0 olmalı)
  gt2d_selfcal    gerçek 2D + selfcal.py kameraları      kamera ve zaman kestiriminin payı
  gt2d_retime     gerçek 2D, ikinci video başka hızda ve kaymış (t_B = 1,095·t_A − 0,225 s; YZ saplama çiftindeki gibi)
                  + selfcal                              zaman eşlemesinin payı (kareler arası örnekleme dahil)
  vis_truecam     Vision 2D + gerçek kamera              2D okumanın payı
  vis_selfcal     Vision 2D + selfcal                    bugünkü hat
2D okumanın içi (hepsi gerçek kamerayla):
  only_<grup>     yalnız o eklem grubu Vision'dan, gerisi gerçek (omuz, dirsek, bilek, kalça, diz, ayak bileği)
  fill_missing    Vision'ın bulamadığı eklem gerçekten doldurulur        → görünmeyen eklemin payı
  oracle_lr       Vision'ın sol/sağ etiketi gerçeğe göre düzeltilir      → sol/sağ karışmasının payı
  no_gross        Vision'ın gerçekten GROSS_PX'ten uzak noktası gerçekle değiştirilir → kaba hataların payı
  bias_only       gerçek + Vision'ın eklem başına ortalama kayması (kaba hatalar hariç, gövde çerçevesinde)
  noise_only      gerçek + Vision'ın artığı (kaba hatasız, ortalama kayma çıkarılmış)
Çıktı: <çıktı>/budget.json (satır → compare.py json'u) ve ekrana tablo.
"""
import json, sys, subprocess, os, shutil
import numpy as np
from pathlib import Path

ARGS = sys.argv[1:]
def opt(k, d=None):
    if k in ARGS:
        i = ARGS.index(k); v = ARGS[i + 1]; del ARGS[i:i + 2]; return v
    return d
ONLY = opt('--only'); TRI_ARGS = (opt('--tri-args') or '').split(); SELF_ARGS = (opt('--selfcal-args') or '').split()
SKIP_SELF = '--skip-selfcal' in ARGS
if SKIP_SELF: ARGS.remove('--skip-selfcal')
OUT = Path(ARGS[0]); DIRS = [Path(d) for d in ARGS[1:]]
HERE = Path(__file__).parent; BPY = sys.executable
JOINTS = ['leftShoulder', 'leftElbow', 'leftWrist', 'rightShoulder', 'rightElbow', 'rightWrist',
          'leftHip', 'leftKnee', 'leftAnkle', 'rightHip', 'rightKnee', 'rightAnkle']
GROUPS = {'omuz': ['leftShoulder', 'rightShoulder'], 'dirsek': ['leftElbow', 'rightElbow'], 'bilek': ['leftWrist', 'rightWrist'],
          'kalca': ['leftHip', 'rightHip'], 'diz': ['leftKnee', 'rightKnee'], 'ayak': ['leftAnkle', 'rightAnkle']}
RETIME = (1.095, -0.225)
GROSS_PX = 40          # 960 px'lik karede; eklem tanımı farkı ve gürültü bunun altında, karışma ve kopma üstünde
def mirror(j): return j.replace('left', 'right') if j.startswith('left') else j.replace('right', 'left')

class View:
    def __init__(self, d):
        self.d = d; self.truth = json.load(open(d / 'truth.json')); t = self.truth
        k = t['lens_mm'] / t['sensor_mm']; self.res = t['res']
        K = np.array([[k, 0, 0.5], [0, k, 0.5], [0, 0, 1]])
        self.P = K @ np.diag([1, 1, -1]) @ np.linalg.inv(np.array(t['camera_world']))[:3, :]
        self.files = [f['file'] for f in t['frames']]
        self.G3 = np.array([[f['joints'][j] for j in JOINTS] for f in t['frames']])           # (kare, eklem, 3)
        q = np.einsum('ij,fkj->fki', self.P, np.concatenate([self.G3, np.ones(self.G3.shape[:2] + (1,))], -1))
        self.G2 = q[..., :2] / q[..., 2:]                                                    # gerçek izdüşüm (Apple 'img')
        vis = {f['file']: f.get('joints', {}) for f in json.load(open(d / 'vision2d.json'))['frames']}
        self.V2 = np.full(self.G2.shape, np.nan); self.C = np.zeros(self.G2.shape[:2])
        for i, f in enumerate(self.files):
            for k_, j in enumerate(JOINTS):
                p = vis.get(f, {}).get(j)
                if p: self.V2[i, k_] = p['img']; self.C[i, k_] = p['conf']
        self.has = ~np.isnan(self.V2[..., 0])
    def body_axes(self):
        """Kare başına görüntüde gövde çerçevesi (gerçekten): omurga yönü ve ona dik; kayma bu çerçevede ortalanır."""
        up = (self.G2[:, 0] + self.G2[:, 3]) / 2 - (self.G2[:, 6] + self.G2[:, 9]) / 2
        L = np.linalg.norm(up, axis=1, keepdims=True); up = up / L
        return up, np.c_[up[:, 1], -up[:, 0]], L[:, 0]
    def write(self, name, X, C, has):
        o = OUT / name / self.d.name; o.mkdir(parents=True, exist_ok=True)
        fr = [{'file': f, 'joints': {j: {'img': X[i, k].tolist(), 'conf': float(C[i, k])} for k, j in enumerate(JOINTS) if has[i, k]}}
              for i, f in enumerate(self.files)]
        json.dump({'frames': fr}, open(o / 'vision2d.json', 'w'))
        shutil.copy(self.d / 'truth.json', o / 'truth.json'); (o / 'fps.txt').write_text(open(self.d / 'fps.txt').read())
        if not (o / 'frames').exists(): os.symlink((self.d / 'frames').resolve(), o / 'frames')
        return o

VIEWS = [View(d) for d in DIRS]
ones = lambda v: np.ones(v.G2.shape[:2])
def variant(name):
    """(X, C, has) her görüş için."""
    out = []
    for v in VIEWS:
        e = np.linalg.norm(v.V2 - v.G2, axis=2) * v.res                      # px; nan = bulunamadı
        gross = v.has & (e > GROSS_PX); fine = v.has & ~gross
        up, side, L = v.body_axes()
        d = v.V2 - v.G2                                                      # kayma, görüntüde
        du, ds = (d * up[:, None]).sum(-1) / L[:, None], (d * side[:, None]).sum(-1) / L[:, None]   # gövde boyu biriminde
        bu = np.array([np.median(du[:, k][fine[:, k]]) for k in range(12)]); bs = np.array([np.median(ds[:, k][fine[:, k]]) for k in range(12)])
        bias = (bu[None, :, None] * up[:, None] + bs[None, :, None] * side[:, None]) * L[:, None, None]
        if name == 'gt2d': X, C, has = v.G2, ones(v), np.ones_like(v.has)
        elif name == 'gt2d_retime':
            X, C, has = v.G2.copy(), ones(v), np.ones_like(v.has)
            if v is not VIEWS[0]:                                # B'nin j. karesi, A zamanında (j/fps − b)/a anını gösterir
                fps = float(open(v.d / 'fps.txt').read()); n = len(v.G3)
                x = (np.arange(n) / fps - RETIME[1]) / RETIME[0] * fps; ok = (x >= 0) & (x <= n - 1)
                i1 = np.clip(np.floor(x).astype(int), 0, n - 2); t = (x - i1)[:, None, None]
                p0, p1, p2, p3 = (v.G3[np.clip(i1 + o, 0, n - 1)] for o in (-1, 0, 1, 2))     # Catmull–Rom: gerçeğin ara anı
                G = 0.5 * (2 * p1 + (p2 - p0) * t + (2 * p0 - 5 * p1 + 4 * p2 - p3) * t ** 2 + (3 * p1 - p0 - 3 * p2 + p3) * t ** 3)
                q = np.einsum('ij,fkj->fki', v.P, np.concatenate([G, np.ones(G.shape[:2] + (1,))], -1)); X = q[..., :2] / q[..., 2:]
                has = has & ok[:, None]
        elif name == 'vis': X, C, has = v.V2, v.C, v.has
        elif name.startswith('only_'):
            ks = [JOINTS.index(j) for j in GROUPS[name[5:]]]
            X, C, has = v.G2.copy(), ones(v), np.ones_like(v.has)
            X[:, ks] = v.V2[:, ks]; C[:, ks] = v.C[:, ks]; has[:, ks] = v.has[:, ks]
        elif name == 'fill_missing':
            X, C, has = np.where(v.has[..., None], v.V2, v.G2), np.where(v.has, v.C, 1.0), np.ones_like(v.has)
        elif name == 'oracle_lr':
            X, C, has = v.V2.copy(), v.C.copy(), v.has.copy()
            M = [JOINTS.index(mirror(j)) for j in JOINTS]
            for i in range(len(X)):
                for a, b in ((0, 3), (1, 4), (2, 5), (6, 9), (7, 10), (8, 11)):      # eklem çifti başına
                    if not (has[i, a] and has[i, b]): continue
                    keep = np.linalg.norm(X[i, a] - v.G2[i, a]) + np.linalg.norm(X[i, b] - v.G2[i, b])
                    swap = np.linalg.norm(X[i, b] - v.G2[i, a]) + np.linalg.norm(X[i, a] - v.G2[i, b])
                    if swap < keep: X[i, [a, b]] = X[i, [b, a]]; C[i, [a, b]] = C[i, [b, a]]
        elif name == 'no_gross':
            X, C, has = np.where(fine[..., None], v.V2, v.G2), np.where(fine, v.C, 1.0), np.ones_like(v.has)
        elif name == 'bias_only': X, C, has = v.G2 + bias, ones(v), np.ones_like(v.has)
        elif name == 'noise_only':
            X, C, has = np.where(fine[..., None], v.V2 - bias, v.G2), np.where(fine, v.C, 1.0), np.ones_like(v.has)
        else: raise SystemExit(f'bilinmeyen satır {name}')
        out.append((X, C, has))
    return out

def run(cmd):
    r = subprocess.run([BPY] + [str(c) for c in cmd], capture_output=True, text=True)
    if r.returncode: raise SystemExit(f"HATA {' '.join(map(str, cmd))}\n{r.stdout}\n{r.stderr}")
    return r.stdout
def stage(row, var, selfcal):
    dirs = [v.write(var, *x) for v, x in zip(VIEWS, variant(var))]
    o = OUT / row; o.mkdir(parents=True, exist_ok=True); log = ''
    if selfcal:
        log += run([HERE / 'selfcal.py', o] + SELF_ARGS + dirs)
        log += run([HERE / 'triangulate.py', o] + dirs + ['--cams', o / 'selfcal.json'] + TRI_ARGS)
    else: log += run([HERE / 'triangulate.py', o] + dirs + TRI_ARGS)
    run([HERE / 'compare.py', o, 0, 'tri'])
    r = json.load(open(o / 'report_tri.json')); r['log'] = [l for l in log.splitlines() if l.startswith('KUKLA')]
    return r

ROWS = [('gt2d_truecam', 'gt2d', False), ('gt2d_selfcal', 'gt2d', True), ('gt2d_retime', 'gt2d_retime', True), ('vis_truecam', 'vis', False), ('vis_selfcal', 'vis', True)]
ROWS += [(f'only_{g}', f'only_{g}', False) for g in GROUPS]
ROWS += [(n, n, False) for n in ('fill_missing', 'oracle_lr', 'no_gross', 'bias_only', 'noise_only')]
if ONLY: ROWS = [r for r in ROWS if r[0] in ONLY.split(',')]
if SKIP_SELF: ROWS = [r for r in ROWS if not r[2]]
OUT.mkdir(parents=True, exist_ok=True)
res = json.load(open(OUT / 'budget.json')) if (OUT / 'budget.json').exists() and ONLY else {}
for row, var, sc in ROWS: res[row] = stage(row, var, sc)
# 2D okumanın özeti: görüş başına px
info = {}
for v in VIEWS:
    e = np.linalg.norm(v.V2 - v.G2, axis=2) * v.res
    info[v.d.name] = {'missing': int((~v.has).sum()), 'gross': int((v.has & (e > GROSS_PX)).sum()), 'points': int(v.has.size),
                      'median_px': float(np.nanmedian(e)), 'mean_px_fine': float(e[v.has & (e <= GROSS_PX)].mean())}
res['_views'] = info
json.dump(res, open(OUT / 'budget.json', 'w'), indent=1)
B = list(next(iter(v for k, v in res.items() if not k.startswith('_')))['bones'])
print(f"{'satır':<15}{'ort':>6}{'med':>6}{'hizasız':>8} | " + ' '.join(f'{b[:9]:>9}' for b in B) + f"{'omurga':>8}")
for row, r in res.items():
    if row.startswith('_'): continue
    print(f"{row:<15}{r['mean']:6.1f}{r['median']:6.1f}{r['noalign_mean']:8.1f} | " + ' '.join(f"{r['bones'][b][0]:9.1f}" for b in B) + f"{r['spine'][0]:8.1f}")
for n, i in info.items():
    print(f"2D {n}: bulunamayan {i['missing']}, kaba (> {GROSS_PX} px) {i['gross']} / {i['points']}; medyan {i['median_px']:.1f} px, kabasız ortalama {i['mean_px_fine']:.1f} px")
