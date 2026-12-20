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
"$BLENDER" -b --factory-startup -P blender/render_truth.py -- --char "$CHAR" --clip "$1" --out "$3" --azim "$2" 2>&1 | awk '/KUKLA|Error|Traceback/'
vision/pose3d "$3/frames" "$3/vision.json"
"$BPY" blender/compare.py "$3" > /dev/null
"$BPY" blender/compare.py "$3" 1.5 > /dev/null
head -3 "$3/report.txt" | tail -2; head -3 "$3/report_s1.5.txt" | tail -2 | sed 's/^/  süzgeçli: /'
