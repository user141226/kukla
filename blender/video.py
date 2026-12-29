"""kukla — video ↔ kare (ffmpeg yok; Blender'ın video düzenleyicisi).

  Blender -b --factory-startup -P blender/video.py -- encode <kare klasörü> <çıktı.mp4> [--fps 30]
  Blender -b --factory-startup -P blender/video.py -- decode <girdi.mp4> <kare klasörü>

decode, videonun kendi kare hızını ve çözünürlüğünü korur; kareler 00001.png'den başlar.
"""
import bpy, sys
from pathlib import Path

A = sys.argv[sys.argv.index('--') + 1:]
mode, src, dst = A[0], Path(A[1]), Path(A[2])
fps = int(A[A.index('--fps') + 1]) if '--fps' in A else 30
sc = bpy.context.scene
sc.sequence_editor_create()
seqs = sc.sequence_editor.strips if hasattr(sc.sequence_editor, 'strips') else sc.sequence_editor.sequences
sc.view_settings.view_transform = 'Standard'

if mode == 'encode':
    files = sorted(p.name for p in src.iterdir() if p.suffix.lower() in ('.png', '.jpg', '.jpeg'))
    if not files: sys.exit(f'KUKLA video HATA: {src} içinde görüntü dosyası yok')
    strip = seqs.new_image('kareler', str(src / files[0]), channel=1, frame_start=1)
    for f in files[1:]: strip.elements.append(f)
    img = bpy.data.images.load(str(src / files[0])); w, h = img.size
    sc.frame_start, sc.frame_end = 1, len(files)
    sc.render.fps = fps
    if hasattr(sc.render.image_settings, 'media_type'): sc.render.image_settings.media_type = 'VIDEO'   # Blender 5
    sc.render.image_settings.file_format = 'FFMPEG'
    sc.render.ffmpeg.format = 'MPEG4'; sc.render.ffmpeg.codec = 'H264'
    sc.render.ffmpeg.constant_rate_factor = 'HIGH'
    sc.render.filepath = str(dst)
    n = len(files)
elif mode == 'decode':
    strip = seqs.new_movie('video', str(src), channel=1, frame_start=1)
    w, h = strip.elements[0].orig_width, strip.elements[0].orig_height
    sc.render.fps = round(strip.fps) if strip.fps else 30
    sc.frame_start, sc.frame_end = 1, strip.frame_final_duration
    sc.render.image_settings.file_format = 'PNG'
    dst.mkdir(parents=True, exist_ok=True)
    sc.render.filepath = str(dst / '#####')
    n = strip.frame_final_duration
else:
    sys.exit(f'KUKLA video HATA: bilinmeyen mod "{mode}" (encode veya decode olmalı)')
sc.render.resolution_x, sc.render.resolution_y, sc.render.resolution_percentage = w, h, 100
bpy.ops.render.render(animation=True)
print(f'KUKLA video {mode}: {n} kare, {w}x{h}, {sc.render.fps} fps → {dst}')
