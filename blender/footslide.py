"""kukla — ayak kayması: yere basan ayak ne kadar kayıyor (cm/s).

  <bpy> blender/footslide.py <klasör> [kaynak]      (truth.json + <kaynak>.json, varsayılan kaynak 'kukla';
                                                     truth.json yoksa yalnız kaynağın kendi basma kareleri)

Basma kareleri gerçekten seçilir: ayak bileği, klip boyunca en alçak olduğu yerin en çok 4 cm üstünde ve yatay hızı
0,4 m/s'nin altında. Bu karelerde ayak bileğinin yatay hızı ortalanır: gerçeğin kendisi (mocap'in kendi kayması),
kaynak klip. Yükseklik ekseni ikisinde de +Z (Blender dünyası); yatay hız dönüşten bağımsız, ölçek iki klipte de
karakterin boyu.
Ayrıca kaynağın kendi basma kareleri (aynı kural kaynağa uygulanır): gözle görülen kayma çoğu zaman budur.
"""
import json, sys, re
import numpy as np
from pathlib import Path

DIR = Path(sys.argv[1]); SRC = sys.argv[2] if len(sys.argv) > 2 else 'kukla'
H_TOL, V_TOL = 0.04, 0.4
HAS_TRUTH = (DIR / 'truth.json').exists()                # gerçek yoksa (dış video) yalnız kaynağın kendi basışı ölçülür
src_frames = json.load(open(DIR / f'{SRC}.json'))['frames']
src = {f['file']: f for f in src_frames}
truth = json.load(open(DIR / 'truth.json')) if HAS_TRUTH else {'frames': [{'file': f['file'], 'joints': {j: f['joints'][j]['pos'][12:15] for j in ('leftAnkle', 'rightAnkle')}} for f in src_frames]}
if (DIR / 'fps.txt').exists(): fps = float(open(DIR / 'fps.txt').read())
elif HAS_TRUTH: fps = float(truth.get('fps', 30))
elif (DIR / 'puppet.json').exists(): fps = float(json.load(open(DIR / 'puppet.json'))['fps'])   # kukla.json kaynak videonun hızındadır
else: sys.exit(f'KUKLA ayak kayması: {DIR} içinde fps bilinmiyor (fps.txt, truth.json ya da puppet.json yok)')

files, times, G, S = [], [], [], []
for fr in truth['frames']:
    s = src.get(fr['file'])
    if not s: continue
    files.append(fr['file'])
    times.append(s.get('time_s'))
    G.append([fr['joints'][j] for j in ('leftAnkle', 'rightAnkle')])
    S.append([s['joints'][j]['pos'][12:15] for j in ('leftAnkle', 'rightAnkle')])
if len(files) < 2: sys.exit(f'KUKLA ayak kayması HATA: {DIR} içinde en az 2 kare gerekir ({len(files)})')
G, S = np.array(G), np.array(S)                      # (kare, ayak, 3)
def frame_num(name, fallback):
    m = re.search(r'(\d+)$', Path(name).stem)
    return int(m.group(1)) if m else fallback
if all(x is not None for x in times):
    t = np.array(times, dtype=float)
else:
    t = np.array([(frame_num(f, i + 1) - 1) / fps for i, f in enumerate(files)])

def contact(X):
    h = X[:, :, 2] - X[:, :, 2].min(0)
    v = np.zeros(h.shape)
    v[1:-1] = np.linalg.norm(X[2:, :, :2] - X[:-2, :, :2], axis=2) / (t[2:] - t[:-2])[:, None]
    v[0], v[-1] = v[1], v[-2]
    return (h < H_TOL) & (v < V_TOL)
def slide(X, C):
    """Ardışık iki basma karesi arasında yatay hız, cm/s."""
    both = C[1:] & C[:-1]
    sp = np.linalg.norm(X[1:, :, :2] - X[:-1, :, :2], axis=2) / (t[1:] - t[:-1])[:, None] * 100
    return sp[both]
CG, CS = contact(G), contact(S)
lines = [f"KUKLA ayak kayması ({SRC}): {len(files)} kare, {fps:g} fps",
         f"  gerçeğin basma kareleri: sol {CG[:, 0].sum()}, sağ {CG[:, 1].sum()}; kaynağın kendi basma kareleri: sol {CS[:, 0].sum()}, sağ {CS[:, 1].sum()}"]
if not HAS_TRUTH: lines[1] = f"  gerçek yok; kaynağın kendi basma kareleri: sol {CS[:, 0].sum()}, sağ {CS[:, 1].sum()}"
for name, X, C in ((('gerçek, gerçeğin basışında', G, CG), (f'{SRC}, gerçeğin basışında', S, CG)) if HAS_TRUTH else ()) + ((f'{SRC}, kendi basışında', S, CS),):
    sp = slide(X, C)
    if len(sp):
        lines.append(f"  {name:<30} kayma ort {sp.mean():5.1f} cm/s, medyan {np.median(sp):5.1f}, %90 {np.percentile(sp, 90):5.1f} ({len(sp)} kare çifti)")
    else:
        lines.append(f"  {name:<30} basma kare çifti yok (0)")
print('\n'.join(lines))
