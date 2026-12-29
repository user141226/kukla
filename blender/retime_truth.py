"""kukla — gerçeği başka bir videonun karelerine eşler (hareket aktarımı videosu gibi: kare hızı ve süre farklı olabilir).

  <Blender python> blender/retime_truth.py <kaynak klasör> <yeni klasör> <video fps> [--offset k] [--stretch s]

<kaynak klasör>/truth.json (render_truth.py) → <yeni klasör>/truth.json; <yeni klasör>/frames/ içindeki her kare
(ada göre sıralı) zamanına göre gerçeğin en yakın karesini alır: t = i / fps × stretch + offset/30.
Aktarım hareketi birebir kopyalamadığı için gerçek burada yaklaşıktır; offset ve stretch küçük bir ızgarada
taranır, en iyi eşleşme raporlanır (compare.py ile).
"""
import json, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
from cam_util import img_wh

A = sys.argv[1:]
src, dst, fps = Path(A[0]), Path(A[1]), float(A[2])
offset = float(A[A.index('--offset') + 1]) if '--offset' in A else 0.0
stretch = float(A[A.index('--stretch') + 1]) if '--stretch' in A else 1.0
truth = json.load(open(src / 'truth.json'))
files = sorted(p.name for p in (dst / 'frames').iterdir() if p.suffix.lower() in ('.png', '.jpg', '.jpeg'))
T = truth['frames']; tfps = truth['fps']
wh = img_wh(dst / 'frames' / files[0]) if files else None
res_w, res_h = wh if wh is not None else (truth.get('res', 960), truth.get('res_y', truth.get('res', 960)))
out = []
for i, f in enumerate(files):
    k = round(i / fps * stretch * tfps + offset)
    if 0 <= k < len(T): out.append({**T[k], 'file': f, 'truth_frame': k})
json.dump({**truth, 'fps': fps, 'res': res_w, 'res_y': res_h, 'frames': out,
           'retime': {'fps': fps, 'source_fps': tfps, 'offset': offset, 'stretch': stretch}},
          open(dst / 'truth.json', 'w'), indent=1)
print(f'KUKLA retime: {len(out)}/{len(files)} kare eşlendi (offset {offset:g}, stretch {stretch:g})')
