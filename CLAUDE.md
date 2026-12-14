# Kukla — CLAUDE.md

Videodan oyun animasyonu çıkaran hat. İlk müşterisi Duellum: "baskı zinciri" combo klipleri (kılıç saplaması, vuruşlar arası akış; 12 Kas 2026). Genel tanıtım `README.md`'de; ayrıntılı durum, bulgular ve yol haritası `NOTES.md`'de.

## Kapsam
- Hedef dar: Duellum'un ihtiyacı olan klipler. Araç, işini ölçümle kanıtlarsa büyür (kullanıcı kararı, 29 Eyl 2026). Oyun yerine araç yapmaya kaymamak için yeni özellik ancak bir Duellum klibine hizmet ediyorsa girer.
- Duellum dosyaları buradan salt okunur. Kukla'nın çıktısı Duellum'a ancak Duellum'un kendi hattından (`ArtSource/*_tools/build_*.py`) girer; oynanışı değiştiren her klip orada eski/yeni karşılaştırmasıyla telefonda sınanır.

## Kurallar
- Ölçmeden "oldu" deme. Her aşama `run_test.sh` / `blender/compare.py` sayısıyla raporlanır: kemik açısı hatası (derece) asıl ölçü, eklem konumu (cm) ve titreme yardımcı.
- Lisans: yalnız ticari kullanıma açık bileşen. Apple Vision (sistemde), MediaPipe (Apache 2.0) uygun. SMPL tabanlı modeller (GVHMR, WHAM vb.) ticari kullanıma kapalı, kullanılmaz. Higgsfield'daki Meshy kütüphanesinin lisansı gri.
- `work/` git dışı (kareler, json, rapor; Duellum'un Unity kopyası `work/unity_mirror` da orada). Kod `vision/` (Swift, Apple Vision), `blender/` (Blender 5.2 başsız + Blender'ın numpy'lı python'u) ve `unity/` (Duellum kopyasında çalışan doğrulama betiği).
- Blender başsız: `/Applications/Blender.app/Contents/MacOS/Blender -b --factory-startup -P <script> -- ...`. numpy gerekiyorsa `/Applications/Blender.app/Contents/Resources/5.2/python/bin/python3.13` (sistem python'unda numpy yok).

## Bilinen tuzaklar
- Vision'ın `position` konumları gövdeye sabitlenmiş gelir (kalça hep aynı yöne bakar). Gövdenin dönüşü kare başına `cameraOriginMatrix`'te: doğru konum = `cameraOrigin` dönüşü × `position`. `cameraRelativePosition` dönüş uygulamıyor, yalnız öteliyor; kullanma.
- Paladin FBX'i kendi T-poz eylemiyle gelir; üstüne anahtar yazma, boş eylemle başla (puppet.py). Blender FBX'i geri
  yüklerken klibi bir kare geç başlatır; kukla FBX'inin kemik eksenleri Paladin'inkinden farklıdır, eylemi Paladin'e
  doğrudan takma (klip iskeletini COPY_TRANSFORMS ile kopyalat: render_compare.py).
- Blender 5'te FBX'ten gelen eylem iskelet nesnesinin kendi dönüşümünü de anahtarlar; nesneyi taşımak için üst nesne kullan.
- Ayaklar yerinden oynamıyorsa (saplama, baş üstü vuruş) zemin düzlemi belirsizdir, "yukarı" 75–96° yanlış çıkabilir;
  kemik açısı ölçüsü bunu görmez. Kuklacı o durumda yukarıyı kameraların ufkundan alır (`selfcal.json` nokta
  dosyasının yanında olmalı) ve hangi yolu seçtiğini `KUKLA zemin:` satırında yazar; satırı oku.
- `kukla.fbx` Duellum'un klip hattına kaynak olamaz (geri yüklenince kemik eksenleri farklı); kaynak `kukla_pose.json`.
- Unity'de Kukla klibi kök poza gömülü alınmalı (dönüş, Y, XZ; aslına göre). Kılıcın bugünkü klip ayarıyla hamle ve
  kalça dönüşü silinir, saplama hattı yana savrulur. Her yeni klip `./run_unity_check.sh` ile oyundaki şövalyede ölçülür.
- `--thrust-aim` hattı videodaki kolun yönünden uzağa çevirirse bilek kırılır; kuklacı `KUKLA saplama UYARI` yazar, satırı oku.
  Kare pencereleri (`--window`, `thrust.frames`) her araçta 1'den sayılır.
- Mixamo klipleri gövdeyi döndürebilir (Standing Melee Attack Downward ~100°). Kamera açısı klip ortalamasına göre verilir, yine de bazı kareler arkadan görünür.

- Gövde noktaları (13 Kas 2026): `vision/pose2d` varsayılan olarak kırpma + ayna ile okur, `triangulate.py` bütün klibi
  birlikte çözer (sağlam ağırlık, ivme cezası, kemik boyu). Eski sayıları yeniden üretmek için ikisine de `--plain`.
  Yeni noktalarla kuklacıda `--sigma 0`: ek süzgeç hatayı artırır (σ 3'te +2–3°). Ayrıntı README "Gövde hatası".
- Test çizimi zırhlı şövalye, üretim videosu tunikli adam: şövalyede ölçülen eklem kayması (kalça 5 cm yukarıda vb.)
  adama taşınmaz; o düzeltme bilerek alınmadı.
- Vision, `CGImage.cropping(to:)` ile kırpılmış görüntüde çöker (SIGBUS); kırpmayı yeni bir `CGContext`'e çiz (pose2d.swift `redraw`).
- Öz-kalibrasyonun hız oranı (a) tek hamlelik kısa klipte zayıf belirlenir (saplama çifti: 1,02–1,12 arası vadi);
  2D okuma değişince a da değişebilir. İç tutarlılık sayılarına (izdüşüm, kemik boyu) bak, a'nın kendisine değil.
- `work/gh/` gövde hatası işinin ara koşuları (bütçe, uçtan uca eski/yeni, yeni okuyucuyla görüş kopyaları `work/gh/v/`).

## İletişim
Türkçe. Kullanıcının game dev tecrübesi yok: yeni kavramı bir cümleyle açıkla. Önemli kararları seçenekli sor (artı/eksi ve bir "Önerilen").
