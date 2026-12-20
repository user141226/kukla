#!/bin/zsh
# kukla — tek ölçüm: klibi çiz, Vision'dan geçir, gerçekle karşılaştır.
#   ./run_test.sh <klip.fbx> <kamera açısı> <çıktı klasörü>
set -eo pipefail
cd "$(dirname "$0")"
DUELLUM=${DUELLUM:-../duellum}
CHAR=${CHAR:-$DUELLUM/Duellum/Assets/_Project/Art/Mixamo/Character/Paladin_J_Nordstrom_TPose.fbx}
BLENDER=${BLENDER:-/Applications/Blender.app/Contents/MacOS/Blender}
BPY=${BPY:-/Applications/Blender.app/Contents/Resources/5.2/python/bin/python3.13}
[ -f "$CHAR" ] || { echo "CHAR character FBX not found: $CHAR (set CHAR=/path/to/character.fbx)" >&2; exit 1; }
[ -x vision/pose3d ] || swiftc -O vision/pose3d.swift -o vision/pose3d
rm -rf "$3/frames" "$3/truth.json" "$3/vision.json" "$3/report.txt" "$3/report_s1.5.txt"
"$BLENDER" -b --factory-startup --python-exit-code 1 -P blender/render_truth.py -- --char "$CHAR" --clip "$1" --out "$3" --azim "$2" 2>&1 | awk '/KUKLA|Error|Traceback/'
[ -f "$3/truth.json" ] && [ -n "$(ls -A "$3/frames" 2>/dev/null)" ] || { echo "KUKLA test HATA: render_truth çıktı üretmedi ($3)" >&2; exit 1; }
vision/pose3d "$3/frames" "$3/vision.json"
[ -f "$3/vision.json" ] || { echo "KUKLA test HATA: pose3d çıktı üretmedi ($3/vision.json)" >&2; exit 1; }
"$BPY" blender/compare.py "$3" > /dev/null
"$BPY" blender/compare.py "$3" 1.5 > /dev/null
[ -f "$3/report.txt" ] && [ -f "$3/report_s1.5.txt" ] || { echo "KUKLA test HATA: compare rapor üretmedi ($3)" >&2; exit 1; }
head -3 "$3/report.txt" | tail -2; head -3 "$3/report_s1.5.txt" | tail -2 | sed 's/^/  süzgeçli: /'
