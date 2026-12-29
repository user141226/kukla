"""kukla — ortak görüntü boyutu ve kamera iç parametreleri (PNG/JPEG başlığı + Blender AUTO sensör odağı)."""
import sys
from pathlib import Path


def img_wh(path):
    """PNG veya JPEG görüntünün (genişlik, yükseklik) boyutunu okur; bilinmiyorsa None."""
    with open(path, 'rb') as f:
        h = f.read(24)
        if h[:8] == b'\x89PNG\r\n\x1a\n':
            return int.from_bytes(h[16:20], 'big'), int.from_bytes(h[20:24], 'big')
        if h[:2] == b'\xff\xd8':
            f.seek(2)
            while True:
                b = f.read(1)
                while b == b'\xff':
                    b = f.read(1)
                if not b:
                    break
                m = b[0]
                if m in (0xd8, 0xd9) or 0xd0 <= m <= 0xd7 or m == 0x01:
                    continue
                ln = int.from_bytes(f.read(2), 'big')
                if m in (0xc0, 0xc1, 0xc2, 0xc3, 0xc5, 0xc6, 0xc7, 0xc9, 0xca, 0xcb, 0xcd, 0xce, 0xcf):
                    seg = f.read(5)
                    return int.from_bytes(seg[3:5], 'big'), int.from_bytes(seg[1:3], 'big')
                f.seek(ln - 2, 1)
    return None


def dir_wh(d, fallback=(960, 960), strict=False):
    """Klasördeki frames/ içinden ilk PNG/JPEG görüntünün (W, H) boyutunu döndürür."""
    fdir = Path(d) / 'frames'
    if not fdir.exists():
        return fallback
    imgs = sorted(p for p in fdir.iterdir() if p.suffix.lower() in ('.png', '.jpg', '.jpeg'))
    if not imgs:
        if strict and any(fdir.iterdir()):
            sys.exit(f'KUKLA HATA: {d}/frames içinde PNG veya JPEG yok; görüntünün en-boy oranı okunamıyor')
        return fallback
    wh = img_wh(imgs[0])
    if wh is None:
        if strict:
            sys.exit(f'KUKLA HATA: {imgs[0]} okunamadı; görüntünün en-boy oranı belirlenemiyor')
        return fallback
    return wh


def focal_wh(lens_mm, sensor_mm, w, h):
    """Blender AUTO sensör sığdırmasında (sensor_mm → max(W, H)) iç parametreler.

    Döndürür: (f_w, ku, kv, asp)
      f_w : görüntü genişliği biriminde odak (f_px / W; yatay ve dikey videoda P2w için doğru odak)
      ku  : normalize u ekseni (0..1) odağı (f_px / W)
      kv  : normalize v ekseni (0..1) odağı (f_px / H)
      asp : en-boy oranı (H / W)
    """
    k = float(lens_mm) / float(sensor_mm)
    asp = float(h) / float(w)
    f_w = k * max(1.0, asp)
    return f_w, f_w, k * max(1.0, 1.0 / asp), asp
