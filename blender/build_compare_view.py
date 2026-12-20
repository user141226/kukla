"""kukla — compare_view.html şablonundan bağımsız karşılaştırma sayfası üretir.

  <Blender python> blender/build_compare_view.py <çıktı.html> <klasör[:etiket]> [...]

Her klasörde compare.py'nin ürettiği truth.npy, aligned.npy (Apple 3D) ve aligned_lift.npy (veya --alt <kaynak>
için aligned_<kaynak>.npy) beklenir.
"""
import json, sys
import numpy as np
from pathlib import Path

A = sys.argv[1:]
ALT = 'lift'
if '--alt' in A:
    i = A.index('--alt'); ALT = A[i + 1]; del A[i:i + 2]
if len(A) < 2:
    sys.exit('kullanım: build_compare_view.py [--alt lift|tri|kukla] <çıktı.html> <klasör[:etiket]> [...]')
OUT = Path(A[0])
TPL = (Path(__file__).parent / 'compare_view.html').read_text(encoding='utf-8')
data, labels = {}, {}
for spec in A[1:]:
    d_s, _, lbl = spec.partition(':')
    d = Path(d_s); key = d.name
    g = np.load(d / 'truth.npy')
    a = np.load(d / 'aligned.npy')
    l = np.load(d / f'aligned_{ALT}.npy')
    n = min(len(g), len(a), len(l))
    pack = lambda arr: np.rint(arr[:n] * 100).astype(int).reshape(-1).tolist()
    data[key] = {'g': pack(g), 'a': pack(a), 'l': pack(l)}
    labels[key] = lbl or key
html = TPL.replace('__DATA__', json.dumps(data, separators=(',', ':'))) \
          .replace('__LABELS__', json.dumps(labels, ensure_ascii=False))
OUT.parent.mkdir(parents=True, exist_ok=True)
OUT.write_text(html, encoding='utf-8')
print(f'KUKLA compare_view: {len(data)} klip → {OUT}')
