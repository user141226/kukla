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
files = sorted(p.name for p in (dst / 'frames').iterdir() if p.suffix.lower() in ('.png', '.jpg', '.jpeg'))
T = truth['frames']; tfps = truth['fps']
def img_wh(p):
    with open(p, 'rb') as f:
        h = f.read(24)
        if h[:8] == b'\x89PNG\r\n\x1a\n': return int.from_bytes(h[16:20], 'big'), int.from_bytes(h[20:24], 'big')
        if h[:2] == b'\xff\xd8':
            f.seek(2)
            while True:
                b = f.read(1)
                while b == b'\xff': b = f.read(1)
                if not b: break
                m = b[0]
                if m in (0xd8, 0xd9) or 0xd0 <= m <= 0xd7 or m == 0x01: continue
                ln = int.from_bytes(f.read(2), 'big')
                if m in (0xc0, 0xc1, 0xc2, 0xc3, 0xc5, 0xc6, 0xc7, 0xc9, 0xca, 0xcb, 0xcd, 0xce, 0xcf):
                    seg = f.read(5); return int.from_bytes(seg[3:5], 'big'), int.from_bytes(seg[1:3], 'big')
                f.seek(ln - 2, 1)
    return truth.get('res', 960), truth.get('res_y', truth.get('res', 960))
res_w, res_h = img_wh(dst / 'frames' / files[0]) if files else (truth.get('res', 960), truth.get('res_y', truth.get('res', 960)))
out = []
for i, f in enumerate(files):
    k = round(i / fps * stretch * tfps + offset)
    if 0 <= k < len(T): out.append({**T[k], 'file': f, 'truth_frame': k})
json.dump({**truth, 'fps': fps, 'res': res_w, 'res_y': res_h, 'frames': out,
           'retime': {'fps': fps, 'source_fps': tfps, 'offset': offset, 'stretch': stretch}},
          open(dst / 'truth.json', 'w'), indent=1)
print(f'KUKLA retime: {len(out)}/{len(files)} kare eşlendi (offset {offset:g}, stretch {stretch:g})')
