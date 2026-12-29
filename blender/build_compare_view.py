"""kukla — compare_view.html şablonundan bağımsız karşılaştırma sayfası üretir.

  <Blender python> blender/build_compare_view.py [--alt lift|tri|kukla] <çıktı.html> <klasör[:etiket]> [...]

Her klasörde compare.py'nin ürettiği aligned.npy, aligned_<alt>.npy, truth*.npy ve kare kimliği eşlemesi için
files*.json (veya report*.json içindeki 'files') beklenir. Bir kaynak ortadan kare atladığında satırlar kare adına
göre hizalanır, kayma olmaz.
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


def load_source(d, tag):
    arr = np.load(d / f'aligned{tag}.npy')
    fp, rp = d / f'files{tag}.json', d / f'report{tag}.json'
    files = None
    if fp.exists():
        files = json.load(open(fp))
    elif rp.exists():
        files = json.load(open(rp)).get('files')
    tp = d / f'truth{tag}.npy'
    tr = np.load(tp) if tp.exists() else None
    return arr, tr, files


data, labels = {}, {}
for spec in A[1:]:
    d_s, _, lbl = spec.partition(':')
    d = Path(d_s); key = d.name
    a, tr_a, fa = load_source(d, '')
    l, tr_l, fl = load_source(d, f'_{ALT}')
    if fa is not None and fl is not None:
        ia = {f: i for i, f in enumerate(fa)}
        il = {f: i for i, f in enumerate(fl)}
        common = [f for f in fa if f in il]
        if not common:
            sys.exit(f'KUKLA compare_view HATA: {d} içinde ortak kare bulunamadı')
        a_sel = a[[ia[f] for f in common]]
        l_sel = l[[il[f] for f in common]]
        if tr_a is not None and len(tr_a) == len(fa):
            g_sel = tr_a[[ia[f] for f in common]]
        elif tr_l is not None and len(tr_l) == len(fl):
            g_sel = tr_l[[il[f] for f in common]]
        else:
            tr = np.load(d / 'truth.npy')
            if len(tr) == len(fa): g_sel = tr[[ia[f] for f in common]]
            elif len(tr) == len(fl): g_sel = tr[[il[f] for f in common]]
            else: sys.exit(f'KUKLA compare_view HATA: {d}/truth.npy kare sayısı eşleşmiyor; compare.py yeniden çalıştırılmalı')
    else:
        tr = np.load(d / 'truth.npy')
        if not (len(tr) == len(a) == len(l)):
            sys.exit(f'KUKLA compare_view HATA: {d} içinde files*.json yok ve kare sayıları farklı ({len(tr)}, {len(a)}, {len(l)}); compare.py yeniden çalıştırılmalı')
        g_sel, a_sel, l_sel = tr, a, l
    pack = lambda arr: np.rint(arr * 100).astype(int).reshape(-1).tolist()
    data[key] = {'g': pack(g_sel), 'a': pack(a_sel), 'l': pack(l_sel)}
    labels[key] = lbl or key
html = TPL.replace('__DATA__', json.dumps(data, separators=(',', ':'))) \
          .replace('__LABELS__', json.dumps(labels, ensure_ascii=False))
OUT.parent.mkdir(parents=True, exist_ok=True)
OUT.write_text(html, encoding='utf-8')
print(f'KUKLA compare_view: {len(data)} klip → {OUT}')
