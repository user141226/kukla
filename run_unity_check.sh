#!/bin/zsh
# kukla — oyunda doğrulama: klibi Duellum'un KOPYASINDA (APFS klon, work/unity_mirror) Humanoid alır, oyundaki
# şövalyede örnekler ve Blender'daki kliple karşılaştırır. Asıl Duellum klasörüne yazmaz.
#   ./run_unity_check.sh <kukla klasörü: kukla.fbx (+ puppet.json)> [...]
# Çıktı: work/unity_mirror/Duellum/KuklaVerify/ (json + png), rapor ekrana. Kopya yoksa oluşturulur (anında, disk
# yemez); varsa Duellum'da değişen dosyalar her koşuda kopyaya alınır.
set -eo pipefail
cd "$(dirname "$0")"
[ $# -ge 1 ] || { echo "kullanım: ./run_unity_check.sh <kukla klasörü> [...]" >&2; exit 1; }
DUELLUM=${DUELLUM:-../duellum}
[ -d "$DUELLUM/Duellum" ] || { echo "Unity project not found at $DUELLUM/Duellum (set DUELLUM=/path/to/repo)" >&2; exit 1; }
UNITY=${UNITY:-/Applications/Unity/Hub/Editor/$(sed -n 's/^m_EditorVersion: //p' "$DUELLUM/Duellum/ProjectSettings/ProjectVersion.txt")/Unity.app/Contents/MacOS/Unity}
BLENDER=${BLENDER:-/Applications/Blender.app/Contents/MacOS/Blender}
BPY=${BPY:-/Applications/Blender.app/Contents/Resources/5.2/python/bin/python3.13}
M=work/unity_mirror/Duellum
if [ ! -d "$M" ]; then mkdir -p work/unity_mirror; cp -Rc "$DUELLUM/Duellum" "$M"; rm -rf "$M/Temp"; echo "KUKLA unity: kopya oluşturuldu → $M"
else   # kopya bayatlamasın: Duellum'da değişen dosyalar her koşuda kopyaya alınır (yalnız Duellum'dan okunur, kopyaya yazılır)
  X=(--exclude Kukla --exclude Kukla.meta --exclude 'KuklaVerifyRun.cs*')
  for p in Assets Packages ProjectSettings; do
    n=$({ diff -rq -x Kukla -x Kukla.meta -x 'KuklaVerifyRun.cs*' "$DUELLUM/Duellum/$p" "$M/$p" 2>/dev/null || true; } | wc -l | tr -d ' ')
    [ "$n" = 0 ] && continue
    rsync -ac --delete "${X[@]}" "$DUELLUM/Duellum/$p/" "$M/$p/"
    # ProjectSettings'i Unity her başsız koşuda kopyada yeniden yazar (QualitySettings); o fark haber değildir
    [ "$p" = ProjectSettings ] || echo "KUKLA unity: kopyada $p içinde $n dosya Duellum'dan farklıydı, güncellendi"
  done
fi
A=$M/Assets/_Project/Art/Animations/Kukla
rm -rf "$A" "$A.meta" "$M/KuklaVerify"; mkdir -p "$A"
cp unity/KuklaVerifyRun.cs "$M/Assets/_Project/Scripts/Editor/KuklaVerifyRun.cs"
for d in "$@"; do cp "$d/kukla.fbx" "$A/$(basename "$d").fbx"; done
"$UNITY" -batchmode -projectPath "$M" -executeMethod Duellum.EditorTools.KuklaVerifyRun.Run -logFile work/unity_mirror/verify.log || { echo "KUKLA unity: Unity hata verdi, work/unity_mirror/verify.log"; grep -E "error CS|\[KuklaVerify\] HATA|Exception" work/unity_mirror/verify.log | head -20; exit 1; }
{ grep "\[KuklaVerify\]" work/unity_mirror/verify.log || true; } | sort -u
for d in "$@"; do
  n=$(basename "$d")
  "$BLENDER" -b --factory-startup --python-exit-code 1 -P blender/unity_ref.py -- "$d/kukla.fbx" "$M/KuklaVerify/${n}_blender.json" 2>&1 | awk '/KUKLA|Error|Traceback/'
  [ -f "$M/KuklaVerify/${n}_blender.json" ] || { echo "KUKLA unity HATA: unity_ref çıktı üretmedi ($n)" >&2; exit 1; }
  W=$("$BPY" -c "import json,sys; t=json.load(open(sys.argv[1])).get('thrust'); print('--window %d,%d' % tuple(t['frames']) if t else '')" "$d/puppet.json" 2>/dev/null || true)
  for v in gomulu kilic; do "$BPY" blender/unity_compare.py "$M/KuklaVerify/${n}_blender.json" "$M/KuklaVerify/${n}_$v.json" ${=W}; done
  for view in yan oyun; do
    "$BLENDER" -b --factory-startup --python-exit-code 1 -P blender/video.py -- encode "$M/KuklaVerify/${n}_${view}_kareler" "$M/KuklaVerify/${n}_$view.mp4" --fps 30 2>&1 | awk '/KUKLA|Error|Traceback/'
  done
done
