#!/bin/zsh
# kukla — dış bir videoyu (ör. hareket aktarımı) ölç: kareler, Apple 2D/3D, kaldırıcı; gerçek, kaynak klibin
# truth.json'undan zamana göre eşlenir ve kaydırma/esneme ızgarasında en iyi eşleşme seçilir (yaklaşık gerçek).
#   ./run_real.sh <video.mp4> <gerçeğin kaynak klasörü> <çıktı klasörü>
set -eo pipefail
cd "$(dirname "$0")"
BLENDER=${BLENDER:-/Applications/Blender.app/Contents/MacOS/Blender}
BPY=${BPY:-/Applications/Blender.app/Contents/Resources/5.2/python/bin/python3.13}
VID=$1; SRC=$2; OUT=$3
[ -x vision/pose3d ] || swiftc -O vision/pose3d.swift -o vision/pose3d
[ -x vision/pose2d ] || swiftc -O vision/pose2d.swift -o vision/pose2d
rm -rf "$OUT"; mkdir -p "$OUT"
FPS=$("$BLENDER" -b --factory-startup --python-exit-code 1 -P blender/video.py -- decode "$VID" "$OUT/frames" 2>&1 | grep "KUKLA video" | sed -E 's/.* ([0-9]+) fps.*/\1/')
[ -n "$FPS" ] && [ -n "$(ls -A "$OUT/frames" 2>/dev/null)" ] || { echo "KUKLA real HATA: video decode çıktı üretmedi" >&2; exit 1; }
echo "$FPS" > "$OUT/fps.txt"
echo "kare hızı $FPS, $(ls "$OUT/frames" | wc -l | tr -d ' ') kare"
vision/pose3d "$OUT/frames" "$OUT/vision.json"
vision/pose2d "$OUT/frames" "$OUT/vision2d.json"
best=""; bestv=999
for st in 0.9 0.95 1.0 1.05 1.1; do
  for off in -8 -6 -4 -2 0 2 4 6 8; do
    rt=$("$BPY" blender/retime_truth.py "$SRC" "$OUT" "$FPS" --offset "$off" --stretch "$st")
    [[ "$rt" == *" 0/"* ]] && continue
    cmp_v=$("$BPY" blender/compare.py "$OUT" 0 vision) && rc=0 || rc=$?
    if [ "$rc" -eq 2 ]; then continue; elif [ "$rc" -ne 0 ]; then exit "$rc"; fi
    v=$(printf '%s\n' "$cmp_v" | sed -n 2p | awk '{print $5}' | tr -d '°')
    "$BPY" blender/lift.py "$OUT" --ortho > /dev/null
    cmp_l=$("$BPY" blender/compare.py "$OUT" 0 lift) && rc=0 || rc=$?
    if [ "$rc" -eq 2 ]; then continue; elif [ "$rc" -ne 0 ]; then exit "$rc"; fi
    l=$(printf '%s\n' "$cmp_l" | sed -n 2p | awk '{print $5}' | tr -d '°')
    m=$(echo "($v + $l) / 2" | bc -l)
    if (( m < bestv )); then bestv=$m; best="$off $st"; fi
  done
done
[ -n "$best" ] || { echo "KUKLA real HATA: hiçbir (offset, stretch) adayı örtüşmedi" >&2; exit 1; }
set -- ${=best}
"$BPY" blender/retime_truth.py "$SRC" "$OUT" "$FPS" --offset "$1" --stretch "$2"
"$BPY" blender/compare.py "$OUT" 0 vision | sed -n 2,3p | sed 's/^/Apple 3D:  /'
"$BPY" blender/lift.py "$OUT" --ortho > /dev/null
"$BPY" blender/compare.py "$OUT" 0 lift | sed -n 2,3p | sed 's/^/kaldırıcı: /'
