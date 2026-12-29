#!/bin/zsh
# kukla — bir videonun gerçek hareketin tutarlı bir görüntüsü olup olmadığını ölç: kareler, Apple 2D, gerçeği zamana
# eşleme; kaydırma/esneme ızgarasında TEK kameranın en iyi açıkladığı eşleme seçilir (fit_camera.py).
#   ./run_view.sh <video.mp4> <gerçeğin kaynak klasörü> <çıktı klasörü>
set -eo pipefail
cd "$(dirname "$0")"
BLENDER=${BLENDER:-/Applications/Blender.app/Contents/MacOS/Blender}
BPY=${BPY:-/Applications/Blender.app/Contents/Resources/5.2/python/bin/python3.13}
VID=$1; SRC=$2; OUT=$3
[ -x vision/pose2d ] || swiftc -O vision/pose2d.swift -o vision/pose2d
if [ ! -f "$OUT/vision2d.json" ]; then
  rm -rf "$OUT"; mkdir -p "$OUT"
  "$BLENDER" -b --factory-startup --python-exit-code 1 -P blender/video.py -- decode "$VID" "$OUT/frames" 2>&1 | grep "KUKLA video" | sed -E 's/.* ([0-9]+) fps.*/\1/' > "$OUT/fps.txt"
  [ -s "$OUT/fps.txt" ] && [ -n "$(ls -A "$OUT/frames" 2>/dev/null)" ] || { echo "KUKLA view HATA: video decode çıktı üretmedi" >&2; exit 1; }
  vision/pose2d "$OUT/frames" "$OUT/vision2d.json" > /dev/null
fi
FPS=$(cat "$OUT/fps.txt")
best=""; bestv=99999
for st in 0.8 0.85 0.9 0.95 1.0 1.05 1.1 1.15 1.2; do
  for off in -12 -9 -6 -3 0 3 6 9 12; do
    rt=$("$BPY" blender/retime_truth.py "$SRC" "$OUT" "$FPS" --offset "$off" --stretch "$st")
    [[ "$rt" == *" 0/"* ]] && continue
    fc=$("$BPY" blender/fit_camera.py "$OUT") && rc=0 || rc=$?
    if [ "$rc" -eq 2 ]; then continue; elif [ "$rc" -ne 0 ]; then exit "$rc"; fi
    v=$(printf '%s\n' "$fc" | sed -E 's/.*medyan ([0-9.]+) px.*/\1/')
    if (( v < bestv )); then bestv=$v; best="$off $st"; fi
  done
done
[ -n "$best" ] || { echo "KUKLA view HATA: hiçbir (offset, stretch) adayı örtüşmedi" >&2; exit 1; }
set -- ${=best}
"$BPY" blender/retime_truth.py "$SRC" "$OUT" "$FPS" --offset "$1" --stretch "$2"
"$BPY" blender/fit_camera.py "$OUT"
