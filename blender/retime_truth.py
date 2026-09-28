"""kukla — gerçeği başka bir videonun karelerine eşler (hareket aktarımı videosu gibi: kare hızı ve süre farklı olabilir).

  <Blender python> blender/retime_truth.py <kaynak klasör> <yeni klasör> <video fps> [--offset k] [--stretch s]

<kaynak klasör>/truth.json (render_truth.py) → <yeni klasör>/truth.json; <yeni klasör>/frames/ içindeki her kare
(ada göre sıralı) zamanına göre gerçeğin en yakın karesini alır: t = i / fps × stretch + offset/30.
Aktarım hareketi birebir kopyalamadığı için gerçek burada yaklaşıktır; offset ve stretch küçük bir ızgarada
taranır, en iyi eşleşme raporlanır (compare.py ile).
"""
import json, sys
from pathlib import Path

A = sys.argv[1:]
src, dst, fps = Path(A[0]), Path(A[1]), float(A[2])
offset = float(A[A.index('--offset') + 1]) if '--offset' in A else 0.0
stretch = float(A[A.index('--stretch') + 1]) if '--stretch' in A else 1.0
truth = json.load(open(src / 'truth.json'))
files = sorted(p.name for p in (dst / 'frames').iterdir() if p.suffix.lower() == '.png')
T = truth['frames']; tfps = truth['fps']
out = []
for i, f in enumerate(files):
    k = round(i / fps * stretch * tfps + offset)
    if 0 <= k < len(T): out.append({**T[k], 'file': f, 'truth_frame': k})
json.dump({**truth, 'frames': out, 'retime': {'fps': fps, 'offset': offset, 'stretch': stretch}},
          open(dst / 'truth.json', 'w'), indent=1)
print(f'KUKLA retime: {len(out)}/{len(files)} kare eşlendi (offset {offset:g}, stretch {stretch:g})')
