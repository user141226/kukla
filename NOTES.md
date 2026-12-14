# Kukla

Videodan oyun animasyonu çıkaran hat. İlk müşterisi Duellum'un kılıç + hançer silahı.

```
video ──► göz (Apple Vision, 3D eklem noktaları) ──► kuklacı (Blender: kemik açıları, süzgeç, ayak kilidi,
          Mixamo iskeleti) ──► Duellum'un klip hattı (silah ele, zamanlama oyuna)
```

Kaynak video Higgsfield'dan üretilmiş bir video da olabilir, telefonla çekilmiş gerçek bir insan da.

Bugünkü iş (12 Kas 2026): Duellum'un "baskı zinciri" combo klipleri: kılıç saplaması ve vuruşlar arası akış. Kukla
hibrit çalışır: gövde ve bacak videodan, silah kolu ve ucun hattı IK'dan (aşağıda "Saplama: hibrit" ve "Yol haritası").

## Aşamalar

1. **Ölçüm:** doğru cevabı bilinen bir Mixamo klibi Blender'da Duellum karakteriyle videoya çevrilir,
   Vision'dan geçirilir, çıkan hareket orijinalle karşılaştırılır. Asıl ölçü kemik açısı hatası (derece).
   Sonuç (30 Eyl 2026): tek kamera ~20–28°; iki açı (önden + saniye saniye prompt'la üretilmiş yandan video) +
   gerçeksiz kamera kestirimi ~15° / 11° (ortalama / medyan). 13 Kas 2026: Blender'da çizilmiş (gerçeği tam bilinen)
   yedi klipte iki kamera 8–14° → 5–8° (aşağıda "Gövde hatası").
2. **Kuklacı** (`puppet.py`, 30 Eyl 2026 ilk sürüm): eklem noktalarından Mixamo iskeletine kemik dönüşleri, zaman
   süzgeci, ayak kilidi, Duellum'un FBX ayarlarıyla klip. Aynı ölçümle: aktarılan klip orijinale ne kadar yakın. Açık:
   baş, el ve ayak yönü (Apple 2D'de verisi yok).
3. **Gerçek kaynak:** ağır çekim Higgsfield videosu ya da telefon çekimi → hançer klibi → Duellum.

## Kullanım

```
./run_test.sh <klip.fbx> <kamera açısı> work/<ad>     # çiz + Apple 3D + ölç (ham ve süzgeçli)
vision/pose3d <kareler> <çıktı.json>                  # Apple 3D modeli
vision/pose2d <kareler> <çıktı.json> [--plain]        # Apple 2D modeli (kırpma + ayna; --plain: eski tek okuma)
<bpy> blender/lift.py work/<ad> [--ortho] [--calib c.json]   # kendi kaldırıcımız: 2D + kemik boyu → 3D
<bpy> blender/compare.py work/<ad> [sigma] [vision|lift]     # kemik açısı hatası
<bpy> blender/diag2d.py work/<ad>                     # hata görüntüde mi derinlikte mi
<bpy> blender/calibrate.py c.json work/<ad> ...       # Apple 2D eklem tanımı ↔ Mixamo farkı
<bpy> blender/triangulate.py work/tri_x work/<a> work/<b> [...]   # çok kamera: üçgenleme (kaynak 'tri')
<bpy> blender/selfcal.py work/tri_x work/<a> work/<b>             # öz-kalibrasyon: zaman eşlemesi + iki kamera, gerçeksiz
<bpy> blender/triangulate.py work/tri_x work/<a> work/<b> --cams work/tri_x/selfcal.json [--plain]   # --plain: 13 Kas öncesi yöntem
<bpy> blender/budget.py work/b_x work/<a> work/<b>     # hata bütçesi: hangi aşama kaç derece (gerçeği bilinen çizimlerde)
```

`selfcal.py` her klasörde `frames/`, `vision2d.json` ve `fps.txt` ister (Blender çizimleri 30 fps).

Kuklacı (`<blender>` = `Blender -b --factory-startup -P`, karakter Duellum'un Paladin T-poz FBX'i):
```
<blender> blender/calibrate_rig.py -- --char <karakter.fbx> --out rig_calib.json <mocap klipleri...>   # bir kez
<blender> blender/puppet.py -- --char <karakter.fbx> --points work/tri_x/tri.json --fps <video fps> \
    --out work/puppet_x --sigma 0 --rig-calib rig_calib.json --foot-lock   # → kukla.fbx, kukla.json, kukla_pose.json
                                                                         # (üçgenleme artık kendi düzgünleştirir; ek süzgeç hatayı artırır)
    [--thrust right [--thrust-aim 0,0]]                                  # saplama katmanı: silah kolu IK, uç düz hatta
<blender> blender/thrust_metric.py -- [--window 52,63] <klip.fbx> [...]   # saplama ölçütü: uç hattan kaç cm, bıçak kaç derece (kare 1'den sayılır)
./run_unity_check.sh work/puppet_x [...]                                 # oyunda doğrulama: Duellum'un kopyasında Unity ↔ Blender
<bpy> blender/footslide.py work/puppet_x                                 # ayak kayması (gerçek yoksa kendi basışında; fps: fps.txt ya da puppet.json)
vision/blade2d <kareler> <çıktı.json> sag:300 sol:120                  # renkli bıçak çizgisi (ton derece)
<bpy> blender/blade3d.py work/x work/<a> work/<b> [--cams selfcal.json --tri tri.json]   # bıçak yönü 3D
<bpy> blender/compare.py work/puppet_x 0 kukla                           # kemik yönü (gerçek varsa)
<blender> blender/compare_rot.py -- --char <karakter.fbx> --a <asıl.fbx> --b work/puppet_x/kukla.fbx   # burulma dahil
<blender> blender/render_compare.py -- --char <karakter.fbx> --a <asıl.fbx> --b work/puppet_x/kukla.fbx \
    --out work/cmp --azim 30 [--sword 1.10]                              # yan yana çizim (B mavimsi; kılıç çubuğu)
```
`rig_calib.json` Duellum'un 25 mocap klibinden ölçüldü (Guard_*, BlockHit_* IK'lı oldukları için ve test klibi
Pack_SlashCombo hariç).

Kamera açısı: 0 önden, 90 karakterin sağından tam yandan.

## Bulgular

(Bu bölümdeki, "Kuklacı"daki ve "Saplama"daki gövde sayıları 13 Kas 2026 öncesi yöntemledir: `pose2d --plain`,
`triangulate.py --plain`. Bugünkü yöntem ve sayılar "Gövde hatası" bölümünde.)

29 Eyl 2026, Duellum'un Paladin karakteri (koyu zırh), 3 Mixamo klibi × 3 kamera açısı. Ortalama / medyan kemik
açısı hatası (derece; 0 = birebir):

| koşu | Apple 3D | lift, dik | lift, persp. | lift, persp. + ayar |
|---|---|---|---|---|
| down 0° | 18.9 / 13.2 | 22.3 / 14.3 | 27.9 / 21.2 | 21.6 / 12.8 |
| down 45° | 15.8 / 9.9 | 13.5 / 9.7 | 18.3 / 14.0 | 18.2 / 13.6 |
| down 90° | 23.9 / 14.9 | 26.4 / 21.2 | 32.0 / 24.6 | 28.1 / 21.4 |
| combo 0° | 26.9 / 17.3 | 22.9 / 13.3 | 26.9 / 17.0 | 24.4 / 15.4 |
| combo 45° | 36.3 / 26.2 | 31.5 / 21.1 | 33.5 / 22.9 | 31.6 / 19.8 |
| combo 90° | 33.3 / 23.3 | 33.9 / 22.6 | 36.1 / 23.8 | 32.1 / 20.8 |
| side 0° | 20.5 / 14.7 | 24.9 / 16.3 | 26.9 / 19.2 | 25.4 / 17.1 |
| side 45° | 23.8 / 16.0 | 23.4 / 15.8 | 24.4 / 16.0 | 27.1 / 18.5 |
| side 90° | 28.9 / 20.8 | 34.1 / 22.4 | 35.5 / 23.7 | 30.3 / 20.5 |

(down = Standing Melee Attack Downward, combo = Pack_SlashCombo, side = Attack_Side_Quick; ayar yalnız down'dan öğrenildi)

- Bacaklar iyi (6–12°), kollar kötü (ortalama ~30°, arkadan görünen ya da gövdenin önünden geçen karelerde 100°+:
  kol ters tarafa atlıyor).
- Apple 2D modeli görüntüde eklemi iyi buluyor (down 60°: ortalama 14 px / 960; Apple 3D'nin kendi görüntü noktaları
  42 px). Yani asıl sorun gözde değil, tek kameradan derinlik kestirmede.
- İlk kaldırıcımız (Taylor yöntemi + Apple 3D işaret ipucu + Viterbi) Apple 3D'yle aynı düzeyde: bazı koşularda iyi,
  bazılarında kötü. Perspektif, kök derinliği kestirimi zayıf olduğu için dik izdüşümden kötü.
- Süzgeç (Gauss, σ 1,5 kare) ortalamayı 1–3° düşürüyor; hata titreme değil, sistematik.
- **Çok kamera (üçgenleme, Apple 2D + bilinen kameralar):** aynı klip 2–3 açıdan. Sol/sağ karışmasını kameralar
  arası çelişki ve süreklilik düzeltiyor.

  | klip | 0°+90° | 0°+45° | 0°+45°+90° | tek kamera en iyisi |
  |---|---|---|---|---|
  | down | 7.9 / 5.3 | 8.0 / 5.1 | 5.7 / 4.3 | 13.5 / 9.7 |
  | combo | 12.5 / 7.3 | 14.2 / 7.7 | 11.0 / 7.2 | 22.9 / 13.3 |
  | side | 11.2 / 6.7 | 12.6 / 8.2 | 9.1 / 6.2 | 20.5 / 14.7 |

  Medyan hata 2–3 kat düşüyor. Kameralar bilindiği için bu bir üst sınır; gerçek çekimde kamera kalibrasyonu ve
  zaman eşlemesi gerekir. Kalan uç değerler (100°+) birkaç karede kolun iki kamerada birden yanlış görüldüğü an.
- **Gerçekçi insan, tek kamera (29 Eyl 2026):** combo 0° çizimi Higgsfield Genjutsu (hareket aktarımı, 480p, 12 kredi)
  ile keten tunikli gerçekçi bir adama giydirildi (görsel GPT Image 2.5, 0,25 kredi). Aktarım pozları kare kare
  sadık kopyalıyor (zıplama, diz çökme); gerçek zamana göre eşlendi (24 fps, kaydırma 0, esneme 1). Sonuç:

  | kaynak | Apple 3D | kaldırıcı (dik) |
  |---|---|---|
  | CG şövalye (mp4) | 26.4 / 17.3 | 22.4 / 13.3 |
  | gerçekçi insan (Genjutsu) | 28.0 / 19.8 | 25.7 / 17.9 |

  Gerçekçi görüntü tek kamerayı kurtarmıyor: darboğaz görünüş değil, derinlik. (Aktarımın kendi sapması da
  hataya katılıyor; yine de iyileşme yok.) Yapay zekâ videosu yolu tek kamerada ~20–28° kalıyor.

- **Yapay zekâyla ikinci açı (29 Eyl 2026):** gerçekçi adam videosu referans verilip "aynı hareket, kamera 90° sağda"
  istendi. `fit_camera.py` tutarlılığı ölçer: tek bir kamera bütün kareleri açıklıyorsa video gerçek hareketin bir
  görüntüsüdür (bizim çizimler 8 px / 960, Genjutsu videosu 10 px / 640).
  - MiniMax H3 Max (7,5 kredi, saniyeler içinde): 7 px / 480 tutarlı ama kamera **aynı** (iki kamera arası açı 0°).
    Model referansı kopyaladı, açı isteğini yok saydı; sona kendinden bir devam ekledi. Üçgenleme için işe yaramaz.
  - Seedance 2.0 (4 kredi, ~1 saatte bitti): 9,8 px / 640 tutarlı ama kamera yine **aynı** (1°).
  - İki model de referans videonun kamerasını kopyalıyor; "başka açıdan çek" isteğini uygulamıyor. Denenmemiş fikir:
    yandan başlangıç görseli (görüntü referansı) + hareket için video referansı birlikte.
  - Dreamina CLI (Seedance 2.5) denendi: hesap VIP olmadığı için tuval açılamadı (vip_membership_required).
  - 30 Eyl, Dreamina aboneliğiyle: GPT Image 2.5 yan başlangıç karesi (22 kr) doğru çıktı (yandan profil, doğru poz).
    Seedance 2.5 m2v 480p (336 kr), başlangıç karesi + hareket videosu + prompt: 8,8 px / 640 tutarlı ama kamera yine
    **aynı** (1°); ilk kare bile önden. m2v'de görsel "ilk kare" değil referans; model videonun kamerasını izliyor.
    Prompt'u `prompts/ikinci_kamera.md` v1.
  - Sert prompt (v2: kamera kuralı başta/sonda büyük harfle, "referansa benzeyen kare yanlıştır", açı çevirisi
    örnekleri) + Seedance 2.0 Fast 720p (192 kr): ilk kare yandan (başlangıç karesi bu sefer tuttu) ama ~0,3 s içinde
    adamı kameraya döndürüp referansın önden görüntüsüne geçiyor. Açı 4°, tutarlılık 23 px / 960 (karışık görüntü).
  - Sonuç: dört model (MiniMax H3 Max, Seedance 2.0 / 2.0 Fast / 2.5) referans videonun kamerasına kilitleniyor;
    prompt ve başlangıç karesi bunu kırmıyor (v1, v2).
  - **v3, saniye saniye prompt** (`prompts/ikinci_kamera_v3_prompt.txt`; her yarım saniyede "SIDE VIEW" + o anda
    yandan ne göründüğü, kadrajdaki yol, son kare kuralı) + Seedance 2.0 Fast 720p (192 kr): **ilk kez farklı açı,
    57°**. Tutarlılık 24,7 px / 960 (model pozları yanda serbest yorumluyor). Eşleme kaydırma −3, esneme 1,05.
    Önden (Genjutsu) + v3 yan video üçgenleme: **14,9° / 11,0°** (tek kamera 25,7–28,0° / 17,9–19,8°): hata ~yarıya
    iniyor. Kameralar gerçekten kestirildiği için üst sınır; sıradaki iş gerçeksiz kamera kestirimi (öz-kalibrasyon).
    Dreamina toplam 742 kr (22 + 336 + 192 + 192).

- **Öz-kalibrasyon (30 Eyl 2026, `selfcal.py`):** zaman eşlemesi ve iki kamera gerçeği kullanmadan, yalnız iki
  videonun Apple 2D noktalarından. Zaman: t_B = a·t_A + b ızgarası, epipolar hatanın en küçük olduğu eşleme.
  Kamera: optik merkez görüntü ortası varsayılır; odak ızgarası + kemik boyu tutarlılığı (kareler boyunca sabit,
  sol = sağ) + izdüşüm hatası birlikte en küçüklenir (Nelder–Mead). Bir çift ~1 dk.

  | çift | zaman a, b (gerçek) | kamera açısı (gerçek) | odak (gerçek 1,39) | öz-kalibrasyon | bilinen kameralar |
  |---|---|---|---|---|---|
  | combo 0°+45° | 1,000, 0,000 s (1, 0) | 48° (45°) | 1,32 / 1,21 | 14.9 / 8.2 | 14.2 / 7.7 |
  | combo 0°+90° | 1,005, −0,008 s | 87° (90°) | 1,42 / 1,17 | 12.3 / 7.2 | 12.5 / 7.3 |
  | down 0°+45° | 1,005, −0,008 s | 46° (45°) | 1,42 / 1,17 | 8.1 / 5.3 | 8.0 / 5.1 |
  | down 0°+90° | 1,020, −0,017 s | 84° (90°) | 1,23 / 1,43 | 8.2 / 5.4 | 7.9 / 5.3 |
  | side 0°+45° | 0,970, +0,017 s | 52° (45°) | 1,13 / 1,65 | 13.5 / 9.3 | 12.6 / 8.2 |
  | side 0°+90° | 0,995, 0,000 s | 91° (90°) | 1,68 / 1,32 | 11.3 / 6.9 | 11.2 / 6.7 |
  | YZ önden + v3 yan | 0,975, +0,108 s (gerçekle 0,952, +0,095) | 63° (gerçekle 55°) | 1,09 / 4,34 | 15.5 / 11.2 | 14.9 / 11.0 |

  - Gerçeksiz kameralar bilinen kameralar kadar iyi: fark 0–1°. Açı 1–7° sapıyor, odak ±%20; kemik açısı bundan
    pek etkilenmiyor.
  - Klasik odak ölçütü (temel matristen çıkan E'nin iki tekil değerinin eşitliği) burada çözümsüz: iki kamera aynı
    yükseklikten aynı noktaya bakınca odaklar yalnız epipolar geometriden bulunamaz (bilinen dejenere durum).
    Boşluğu kemik boyu tutarlılığı dolduruyor: yanlış odak gövdeyi çarpıtır, hareket ettikçe kemikler uzar kısalır.
  - YZ yan videonun odağı 4,34 çıktı (çok dar görüş); YZ videosu tam bir iğne deliği kamera değil ve odak zayıf
    belirleniyor. Kemik açısını etkilemedi.
  - Yol baştan sona gerçeksiz çalışıyor: YZ önden video + saniye saniye prompt'la YZ yan video → 15.5° / 11.2°
    (tek kamera 25.7–28.0° / 17.9–19.8°). Kalan hata çoğunlukla kollarda (ön kol medyan 16–17°).

- **Üçüncü açı, sol yan (30 Eyl 2026):** aynı saniye saniye yöntemle sol yan prompt'u
  (`prompts/ikinci_kamera_sol_prompt.txt`). Her yarım saniyedeki görünüş, sol kameradan hesaplandı (`facing.py`:
  göğüs / profil / sırt, kadrajdaki yer, zıplama ve çömelme). GPT Image 2.5 sol başlangıç karesi (22 kr) +
  Seedance 2.0 Fast 720p (192 kr). Video gerçekten soldan (öz-kalibrasyonla önden videoya 84°), ama gerçek hareketle
  tutarlılığı zayıf: 47,6 px / 960 (sağ yan 24,7 px). Ayna görüntüsü değil (sol/sağ takasıyla 148 px).

  | kameralar | öz-kalibrasyon | gerçekle kestirilen kameralar |
  |---|---|---|
  | önden + sağ | 15.5 / 11.2 | 14.9 / 11.0 |
  | önden + sol | 15.8 / 12.3 | 66.2 / 62.6 (sol kamera gerçekle kestirilemiyor) |
  | önden + sağ + sol | 15.0 / 12.3 | 14.0 / 10.8 |

  - Üçüncü video uç değerleri düşürüyor (en kötü kare: sağ ön kol 78° → 64°, omuz hattı 111° → 59°; sol ön kol
    ortalaması 28° → 23°) ama tipik hatayı düşürmüyor (medyan 11.2 → 12.3).
  - Neden: üç yapay zekâ videosu birbirine tam uymuyor, her biri hareketi biraz farklı oynuyor. Üçü birlikte
    kestirilince izdüşüm hatası çift başına 4–6 px'ten ~20 px / 960'a çıkıyor. Yeni açı aynı hareketi daha iyi
    ölçmüyor, biraz farklı bir hareketi ortalamaya katıyor.
  - Sonuç: daha çok yapay zekâ videosu tipik hatayı düşürmüyor. Darboğaz artık açı sayısı değil, videoların
    birbirine sadakati; ölçüm, önden videonun kendisinin Mixamo klibinden sapmasını da sayıyor.
    Dreamina toplam 956 kr (742 + 22 + 192).


## Kuklacı (30 Eyl 2026)

Nokta → kemik: kalça ve göğüs çerçevesi (kalça/omuz hattı + omurga), aradaki dönüş üç omurga kemiğine; kol ve bacakta
kemik yönü eklemlerden, burulma bükülme düzleminden (dirsek/diz ekseni `rig_calib.json`'dan). El, baş, köprücük ve
parmaklar üst kemiği izler; ayak yere paralel, dizin yönünde. Zemin yere basan ayak bileklerinden, yön ilk karenin
kalçasından; ölçek bacak boyundan.

| girdi | kemik yönü (compare.py) | burulma medyan: üst kol / ön kol / uyluk / baldır |
|---|---|---|
| gerçek eklemler (kuklacının kendi kaybı) | 0.9 / 1.0 | 7–17° / 10–11° / 4–11° / 6–11° |
| gerçek eklemler, iskelet ayarsız | 0.9 / 1.0 | 9–18° / 23–36° / 6–8° / 5–12° |
| YZ önden + sağ yan (öz-kalibrasyon), süzgeçsiz | 15.6 / 11.4 | |
| YZ önden + sağ yan, süzgeç σ 1,5 | 14.7 / 11.5 | 14–21° / 9–16° / 8–12° / 14–16° |

- Kuklacı kayıpsız: yön hatası üçgenlemeninkiyle aynı (15.5 / 11.2). İskelet ayarı ön kol burulmasını 23–36°'den
  10–11°'e indirdi.
- Verisi olmayan kemikler (gerçek eklemlerle bile): baş ~45°, el 26–43°, ayak ~40° (ayak hep yere paralel), kalça
  kemiği yönü ~10° (leğen eğimi omurga çizgisinden alınıyor).
- Ayak kilidi (`--foot-lock`, 30 Eyl): karakterin bacak boylarıyla ayak bileği yavaş (< 0,35 m/s) ve alçakken
  (zeminin < 10 cm üstü, en az 0,1 s) basış sayılır; o basış boyunca tek noktaya ve zemine sabitlenir, diz iki
  kemikli IK ile bükülme yönü korunarak kurulur, giriş/çıkış 0,1 s. Ölçü `blender/footslide.py`: gerçeğin basma
  karelerinde ayak bileğinin yatay hızı (cm/s, ortalama / medyan).

  | girdi | kilitsiz | kilitli | kemik yönü kilitli (kilitsiz) |
  |---|---|---|---|
  | gerçek eklemler (mocap'in kendi kayması 4.8 / 1.0) | 4.8 / 1.0 | 0.5 / 0.0 | 1.1 / 1.1 (0.9 / 1.0) |
  | YZ önden + sağ, σ 1,5 (mocap 5.6 / 0.9) | 22.1 / 14.2 | 12.4 / 0.0 | 14.9 / 11.6 (14.7 / 11.5) |

  Kalan kayma kuklanın basış saymadığı gerçek basış kareleri (kukla 59, gerçek 66 kare). Ara karelerdeki 4 cm
  sapma kilitten değil, 24 fps anahtarların 30 fps'e örneklenmesinden (kilitsizde de aynı).
- Göz: `work/real/kukla_compare_AF_30.mp4`, `_90.mp4` (sol asıl, sağ mavimsi kukla). Hareket sırası ve zamanlama
  aynı; en belirgin fark çömelme (YZ videosu daha az iniyor).
- Tuzaklar: Paladin FBX'i kendi T-poz eylemiyle gelir (anahtarları onun üstüne yazınca 2. karede dinlenme pozu
  kalıyordu; kuklacı boş eylemle başlar). Blender FBX'i geri yüklerken klibi bir kare geç başlatır. Geri yüklenen
  kukla FBX'inin kemik eksenleri Paladin'inkinden farklı: eylemi doğrudan Paladin'e takmak pozu bozar;
  `render_compare.py` / `compare_rot.py` karakterin kemiklerine klip iskeletini kopyalatır. Unity'de henüz denenmedi
  (Duellum'un balta klipleri aynı dışa aktarma ayarlarını kullanıyor).

## Bıçak takibi (30 Eyl 2026)

Soru: el ve hançer yönü videodan okunabilir mi? Apple'ın el modeli (`VNDetectHumanHandPoseRequest`) YZ videolarında
eli ~%80 karede buluyor ama el 11–16 px; 3D'de el boyu 4,9–10,6 cm oynuyor, yönü komşu karelerde medyan 14° zıplıyor
(ön kol 7°). Bu yüzden elin yerine bıçağın kendisi izlendi: uzun çubuk, aynı piksel hatasıyla çok daha az şaşar.

- `render_truth.py --blades`: sağ ele 80 cm eflatun, sol ele 32 cm yeşil bıçak (el kemiğine bağlı); gerçeğe bıçak
  dibi/ucu ve ön kol dönüşü yazılır. `vision/blade2d`: renge göre ayıklama, bıçağın görüntüdeki çizgisi.
  `blender/blade3d.py`: her kameradaki çizgi kamera merkeziyle bir düzlem; bıçak yönü düzlemlerin kesişimi (uçların
  eşleşmesi gerekmez), dip/uç seçimi bilek yakınlığı + süreklilik. İç tutarlılık (gerçeksiz): 3D bıçak boyu,
  uçların izdüşüm hatası, yön titremesi. `blender/blade_puppet.py`: kuklacının eli (ön kolu izler) bıçağı nereye tutar.

Bıçak yönü hatası, gerçeğe göre (derece, ortalama / medyan; kılıç = sağ, hançer = sol):

| veri | videodan bıçak | kuklanın eli ön kolu izlerken |
|---|---|---|
| gerçek eklemler (kuklacının kendi kaybı) | | kılıç 33.5 / 30.8, hançer 28.3 / 22.8 |
| Blender, önden + sağ, bilinen kameralar | kılıç 1.2 / 0.1, hançer 1.2 / 0.6 | kılıç 45.6 / 36.6, hançer 48.4 / 37.2 |
| Blender, önden + sağ, öz-kalibrasyon | kılıç 3.4 / 1.0, hançer 1.8 / 1.2 | kılıç 45.4 / 35.7, hançer 47.6 / 37.1 |
| YZ önden + sağ (Seedance 2.0 Fast, renkli idman bıçakları) | kılıç 38.5 / 40.0, hançer 67.6 / 42.4 | kılıç 37.0 / 30.9, hançer 55.6 / 58.6 |

İç tutarlılık: Blender'da 3D bıçak boyu çeyrekler arası %4–5, uçlarda iki kamera 1,5 px, yön titremesi medyan ~2°;
YZ çiftinde boy %29–37, uçlar 6–7 px, titreme medyan ~3° (%90 18–34°).

- Yöntem çalışıyor: gerçek geometride (Blender) bıçak 1–3°, eli ön kola bağlamak ~36°.
- YZ çiftinde kazanç yok. Bu çift zayıf: önden video referans hareketi kötü kopyaladı (gövde 32.6 / 25.4; önceki
  çift 15.5 / 11.2; Blender referansına izdüşüm 53 px, önceki 15 px), yan video 49°'ye kaydı (1,5 s'den sonra önden
  görünüyor), iki videodaki bıçak aynı katı çubuğu anlatmıyor (boy ±%30). YZ bıçağı temiz çiziyor (bulunma %92–100,
  başlangıç karelerinde açı rehberle 0,3–9° içinde), sorun iki videonun birbirine sadakati.
- Yol: iki telefonla gerçek çekim (renkli çubukla) Blender'daki gibi tutarlı geometri verir; YZ videosundan hançer
  yönü şimdilik IK ile (Duellum'da).
- Yan bulgu, düzeltildi: `triangulate.py` bütün kameraların sol/sağ etiketini birlikte çevirebiliyordu (izdüşümü
  değiştirmez, yalnız adları takas eder; süreklilik o durumu koruyordu). Bıçaklı Blender çiftinde 79 kamera-kare,
  gövde 42.9 / 14.9 → düzeltmeyle 16.1 / 8.2. Artık ilk kameranın etiketi esas. YZ çiftleri etkilenmedi; bıçaksız
  Blender çifti 12.5 / 7.3 → 13.0 / 7.5.
- Dreamina: başlangıç kareleri 2 × 22, videolar 2 × 192 = 428 kr (toplam 1384 kr). Prompt'lar `prompts/bicak_*.txt`,
  videolar `work/real/blade_front_v1.mp4`, `blade_side_v1.mp4`.

## Saplama: hibrit (12 Kas 2026)

Soru: Duellum'un kılıç saplaması (zincir bitiricisi) için Kukla, Mixamo + IK'dan iyi sonuç verebilir mi?
Ölçü `blender/thrust_metric.py`: vuruş penceresinde (kolun uzandığı kareler) kılıç ucunun en iyi oturan doğrudan
sapması (cm) ve bıçağın o doğruyla açısı. Kılıç Duellum'un tutuşuyla (el → orta parmak kökü, 1,13 m).

**Mixamo'da kılıç saplaması yok.** Duellum'un elindeki 11 klip ölçüldü (Stabbing ×2, Sword and Shield attack 1–4 ve
slash 5, Downward, One Hand Sword Combo, Stable Sword Inward / Outward Slash): hepsinde bıçak gittiği yöne en az 55°
açılı (55–112°), yani savuruş ya da hançer saplaması. Ayırt eden ölçü açıdır; kısa bir pencerede uç yana doğru düz
de gidebilir. En yakını "Stabbing" (arka el): uç hattan 23,7 / 45,2 cm (rms / en çok), bıçak–hat 55,5°, kalça 5 cm
ilerliyor (hamle adımı yok), hat 26° yukarı.

**Aynı klip Kukla'dan** (önden + yandan Blender çizimi, öz-kalibrasyon; test klibi Stabbing):

| girdi | gövde, kılıç kolu hariç (ort °) | kılıç kolu üst / ön (ort °) | ayak kayması cm/s | uç hattan rms / en çok cm | bıçak–hat ° |
|---|---|---|---|---|---|
| Mixamo klibinin kendisi | 0 | 0 | 4,0 | 23,7 / 45,2 | 55,5 |
| tek kamera önden / yandan (Apple 3D, bütün gövde) | 19,4 / 35,4 | | | | |
| iki kamera, kuklacı, kilitsiz | 9,0 | 6,9 / 12,3 | 7,7 | | |
| iki kamera, kuklacı, ayak kilidi | 9,4 | 7,0 / 12,3 | 0,0 | 11,0 / 17,7 | 43,5 |
| **hibrit: + saplama katmanı (videodaki hat, 23°)** | 9,3 | 12,8 / 10,9 | 0,0 | **0,0 / 0,0** | **0,0** |
| hibrit, hat yataya çevrili (`--thrust-aim 0,0`) | 9,5 | 13,5 / 17,4 | 0,0 | 0,0 / 0,0 | 0,0 |
| gerçek eklemler + saplama katmanı (katmanın kendi kaybı) | 1,1 | 9,0 / 6,9 | 0,0 | 0,0 / 0,0 | 0,0 |

(Hibrit satırları 13 Kas'taki katmanla yeniden ölçüldü: giriş 1 s'ye kadar, tutuş videodan, bilek sınırı.)

- Kılıç kolunun "hatası" hibritte bilerek büyür: kol artık videoyu değil hattı izler.
- Bıçak takibi aynı çiftte kılıç 2,6° / 2,6°, hançer 2,6° / 3,0° (ort / medyan): tutarlı görüntüde bıçak videodan okunuyor. Saplamada
  gerek yok (hat kuralla kurulur), akış kliplerinde kullanılacak.
- Tek kamera saplamada da yetmiyor; "saplama yandan bakınca düzlemde, tek yan video yeter" fikri tutmadı (35,4°).
- Kalan en kötü kemik sol ön kol (19°): Duellum'da kalkan kolu, orada IK ile tutulur.
- Ayak kilidi sağ baldıra ~6° ekliyor (5,3 → 11,0): asıl klipte arka ayak topuğu kalkık, kilit ayağı düz basıyor.

**Saplama katmanı** (`puppet.py --thrust right`): gövde ve bacak videodan kalır, silah kolu IK ile yeniden kurulur.
- Pencere videodaki kolun kendi uzanışından bulunur (omuz–bilek uzaklığının en hızlı arttığı aralık).
- Bilek o aralıkta gittiği yolun kirişine izdüşürülür: ilerleme videonun zamanlamasıyla, yol düz. Bu "hareket
  önceliğiyle düzeltme"nin işe yarayan hali: gürültülü ölçüm atılmıyor, kurala oturtuluyor.
- El, bıçağı hatta yatıracak kadar bilekten döner; dirsek ön kolu hatta yatıran yana geçer (bilek az kırılsın).
- Klip saplamanın gittiği yöne döndürülür (yan duruşta ilk karedeki kalça önü rakibe bakmaz; Stabbing'de 68–71°).
- `--thrust-aim yükseliş,sapma` hattı yolun ortasından yeniden yönlendirir; kolun yetişmediği yerde bilek hat boyunca
  geri kayar (uç hatta kalır).
- Ölçüm anahtarlanmış pozdan ve FBX geri yüklenerek ayrı ayrı yapıldı: ikisinde de 0,0 cm / 0,0°.
- Zamanlama videodan (13 Kas): hatta giriş pencereden önceki 1 s boyunca (en az 0,4 s), kol videoda uzanmış kaldıkça
  hat korunur, sonra 0,5 s'de çıkış. Pencerenin dışında bilek dünyaya çakılmaz, videodaki bileğin hatta izdüşümünü izler.
- Bilek: pencerenin dışında en çok 50° bükülür (sınır); pencerede bıçak hatta tam yatar, orada ölçülen en çok 44°
  (gerçek eklemlerde hat yataya çevrilince 61°). Neden: hazırlıkta el kalçadayken ön kol hatta 80° kadar dik durur;
  Duellum'un tutuşunda bıçak ön kolun devamıdır, gerçek tutuşta ise ön kola diktir.

**Yukarı yönü hatası (bulundu, düzeltildi).** Zemin, yere basan ayak bileklerine oturtulan düzlemdi; ayaklar
yerinden oynamayınca noktalar bir öbek, düzlemin normali rastgele: Stabbing'de 75,5°, Downward'da 95,9°, Attack_Side'da
13,9° yanlış (kemik açısı ölçüsü bunu görmez, kılıç yere saplanıyordu). Artık ayakların gezdiği alan dar ise
(dar kenar < bacak boyunun %12'si) yukarı yönü kameraların ufkundan alınır: kameralar yatay tutulmuş sayılır, yukarı
her kameranın yatay eksenine diktir (`selfcal.json`). Hata: Blender çiftlerinde 0,2–0,8°, üç YZ çiftinde 1,3 / 4,4 / 6,2°
(düzlem, ayakların gezdiği iki YZ çiftinde 2,5 / 4,3°; ayaklar gezdiğinde düzlem kalır). Kamera yoksa denge (kalça iki ayağın
üstünde): 2,6–10,3°. `--up x,y,z` ile elle verilir. Eski koşular (ayaklar geziyor) birebir aynı: 14,9° / 11,6°, 1,1°.

**Duellum bağlantısı.** `kukla.fbx` Blender'a geri yüklenince kemik eksenleri Paladin'inkinden farklı (medyan 88°;
Duellum'un kendi dışa aktardığı klipler de öyle, 74°); Duellum hattının `load()`'u eylemi doğrudan Paladin'e taktığı
için FBX kaynak olamaz. Kuklacı artık `kukla_pose.json` da yazar: 30 fps tam karelerde bütün kemiklerin yerel dönüşü
(`rotation_quaternion`, w x y z) ve kalça konumu, Paladin'in kendi kemik uzayında. Duellum'un yüklediği gibi
(`automatic_bone_orientation=False, ignore_leaf_bones=True`) taze yüklenen Paladin'e uygulanınca eklemler 0,00 cm
tutuyor. Okuyan taraf (Duellum, `build_sword.py` içine):

```python
def load_pose(key, path):   # kukla_pose.json → SRC[key]
    d = json.loads(Path(path).read_text()); act = bpy.data.actions.new('SRC_' + key); act.use_fake_user = True; use(act)
    for f in range(d['frames']):
        for n, e in d['bones'].items():
            pb = char.pose.bones[n]; pb.rotation_quaternion = e['quat'][f]; pb.keyframe_insert('rotation_quaternion', frame=1 + f)
            if 'loc' in e: pb.location = e['loc'][f]; pb.keyframe_insert('location', frame=1 + f)
    SRC[key] = act
```

Göz: `work/real/kukla_saplama_olculen.mp4` (sol asıl Mixamo, sağ mavimsi hibrit, videodaki hat) ve
`kukla_saplama_yatay.mp4` (hat yataya çevrili). Turuncu çubuk kılıç.

## YZ saplama videosu (13 Kas 2026)

İlk gerçek deneme: hareket Dreamina'da üretildi (Mixamo'da olmayan hamleli kılıç saplaması), iki açıdan, Kukla'dan
geçti. Doğru cevap yok; ölçüler iç tutarlılık ve saplama ölçütü.

**Tarif** (Seedance 2.0 Fast 720p; toplam 404 kredi, tekrar gerekmedi):
1. Önden başlangıç karesi: GPT Image 2.5, kimlik görseli + yazıyla poz ve kadraj (`prompts/saplama_onden_baslangic.txt`,
   22 kr). Adam küçük tutulur, önünde boş zemin: hamlede kameraya yaklaşınca kadrajdan taşmasın.
2. Önden video: başlangıç karesinden, saniye saniye yazılmış hareket (`saplama_onden_video.txt`; 5 s, 120 kr).
3. Önden video ölçülür (Apple 2D): hamle adımının, tutuşun ve toparlanmanın gerçek zamanları. Yan prompt'un
   zaman çizelgesi istenen değil, **ölçülen** zamanlarla yazılır.
4. Yan başlangıç karesi: önden başlangıç karesi referans, "aynı an, sağ yandaki ikinci kamera" (`saplama_yan_baslangic.txt`, 22 kr).
5. Yan video: yan başlangıç karesi + önden video referans, saniye saniye `SIDE VIEW` kalıbı (`saplama_yan_video.txt`;
   5 s, 240 kr). Videoyu referans vermek fiyatı ikiye katlıyor (aynı model referanssız 120).

**Sonuç, kapılara göre** (videolar 60 fps, 301 kare; `work/real/saplama_front_v1.mp4`, `saplama_side_v1.mp4`):

| ölçü | kapı | sonuç |
|---|---|---|
| Apple 2D'nin insanı bulduğu kare | | 301 / 301, iki videoda da |
| öz-kalibrasyon izdüşümü, medyan | ≤ 6 px / 960 | 4,2 px / 1112 ve 3,8 px / 1280 (960'a göre 3,6 ve 2,9) |
| kemik boyu sapması, medyan | ≤ %8 | %4,5 |
| kameralar arası açı | 45–100° | 93° |
| sol / sağ düzeltilen kamera-kare | | 0 / 550 |
| zaman eşlemesi | | t_yan = 1,095·t_ön − 0,225 s (yan video hareketi ~%10 farklı hızda oynuyor; eşleme bunu alıyor) |
| ayak kayması, kilitli (kilitsiz) | ≤ 5 cm/s | 0,9 (8,8) |
| uç hattan sapma, hibrit (katmansız) | ≤ 2 cm | 0,0 / 0,0 (9,0 / 24,1) |
| bıçak–hat açısı, hibrit (katmansız) | ≤ 5° | 0,0° (43,0°) |
| bilek bükülmesi | ≤ 40° | **44°** vuruş penceresinde, 50° dışında (sınır); en çok hazırlıkta |
| vuruş dışında tek karede uç adımı | sıçrama yok | 21 cm (katmansız klipte doğal hareket 25 cm; düzeltmeden önce 67 cm) |
| kalça ileri (hamle) | ≥ 30 cm | 109 cm (vuruş penceresinde 58); Mixamo Stabbing 5 cm |

- Şimdiye kadarki en tutarlı YZ çifti (eski iyi çift: çift başına 4–6 px ama gövde 15,5°; kötü çift ~20 px). Fark:
  yan prompt'un çizelgesi önden videodan ölçüldü, hareket tek ve yalın (bir hamle), kadraj geniş.
- Hareketin kendisi: kalça 109 cm ilerliyor ve 0,83 → 0,60 m alçalıyor; hazırlıkta omuz hattı −31° sarılıyor, vuruşta
  kalça +94°, omuz +96° dönüyor (sarılmadan uzanmaya omuz 127°); 2,1–3,4 s derin hamlede tutuş; klip başladığı yere
  dönüyor (kök farkı 1 cm). Vuruş penceresi 1,70–2,08 s; uç yolu 1,45 m, tepe uç hızı 5,1 m/s; uzanmada uç kalçadan
  1,73 m ileride, yerden 1,16 m (yatay hat).
- Ayaklar tek doğrultuda gezdiği için (dar kenar bacak boyunun %2'si) yukarı yönü kameraların ufkundan alındı.
- Gerçek olmadığı için gövdenin kemik açısı hatası bilinmiyor; Blender testindeki 9,4° burada ölçülemez. Kullanıcı
  onayı (yan yana çizim) ve oyunda doğrulama bekliyor.
- **Teslim klibi değişti (kullanıcı kararı, 13 Kas 2026):** Duellum'a `work/sap_puppet_govde/` gider (yeni gövde yöntemi;
  "Gövde hatası → Gerileme denetimi"). Aşağıdaki `work/sap_puppet_aim/` ilk teslimdir, yedek olarak duruyor.
- Çıktı: `work/sap_puppet_aim/` (`kukla_pose.json`, `kukla.fbx`; 144 kare, 4,8 s). Göz:
  `work/real/kukla_yz_saplama_yan.mp4`, `kukla_yz_saplama_karsi.mp4` (sol: kol videodaki gibi; sağ, mavimsi: hibrit).
- `footslide.py` artık gerçek yokken de çalışır (kaynağın kendi basma kareleri).

## YZ balta yarması videosu (15 Kas 2026)

Duellum'un savaş baltası zincir bitiricisi "alttan yukarı yarma" (kullanıcı seçimi; Mixamo Great Sword paketinde yok, mocap
denemesi sağ hızlı vuruşla aynı düzlemde okundu). Kullanıcı kararı: Dreamina, Seedance 2.5 ("bütçe sıkıntısı yok").

**Tarif ve fiyat** (tuval "Balta alttan yukari yarma", iş kaydı `work/real/dreamina_job_balta.json`, prompt'lar `prompts/balta_*`):

| adım | model | kredi | sonuç |
|---|---|---|---|
| önden başlangıç karesi | GPT Image 2.5, 4:3 1K | 22 | iki elde tahta balta, adam küçük, üstte boşluk |
| önden video, 5 s | **Seedance 2.5** 720p, first_last_frame | 555 | hareket yazıldığı gibi; sabit kamera; 301 / 301 kare |
| yandan başlangıç karesi | GPT Image 2.5, 16:9 1K | 22 | yan profil, sol üçte birde |
| yandan video, 5 s | Seedance 2.5 720p, m2v (kare + önden video) | 1.110 | **kullanılamadı:** kamera yanda kaldı ama kadraj yakınlaştı, ayaklar kadraj dışı (ayak bileği 0 / 301); m2v'de başlangıç karesi ilk kare değil, referans |
| yandan video v2, 5 s | Seedance 2.0 Fast 720p, m2v + kadraj kuralı | 240 | bütün gövde kadrajda, ayaklar 301 / 301 |

Toplam 1.949 kredi. Video üretimi ~3 dakika sürdü (30 Eyl'de ~1 saatti).

**Dersler:**
- Seedance 2.5 saniye saniye prompt'la önden videoda hareketi ve zamanları tutturdu (çöküş 0,4–0,9 s, tutuş 1,5 s'ye kadar, adım
  1,75–2,1 s, yarma 2,0–2,2 s, baş üstünde tutuş 4,0 s'ye kadar, toparlanma 4,6 s).
- 2.5 m2v yandan kamerayı tuttu (30 Eyl'deki "önden çekiyor" sonucu saniye saniye prompt'tan önceydi), ama kadrajı korumadı.
  İkinci kamera için bugün güvenilir yol hâlâ 2.0 Fast m2v; prompt'a "bütün gövde, ayaklar dahil, her an kadrajda; kamera
  yaklaşmaz" paragrafı eklendi (`balta_yan_video_v2.txt`).
- Önden video 2.5, yandan video 2.0 Fast olunca da çift tutarlı çıktı.

**Sonuç, kapılara göre** (`work/balta_front`, `work/balta_side2`, `work/balta_tri`, `work/balta_puppet`):

| ölçü | kapı | sonuç |
|---|---|---|
| Apple 2D'nin insanı bulduğu kare | | 301 / 301, iki videoda da |
| öz-kalibrasyon izdüşümü, medyan | ≤ 6 px / 960 | 5,4 px / 1112 ve 4,7 px / 1280 (960'a göre 4,7 ve 3,5) |
| kemik boyu sapması, medyan | ≤ %8 | %3,8 |
| kameralar arası açı | 45–100° | 81° |
| zaman eşlemesi | | t_yan = 1,015·t_ön − 0,033 s |
| ayak kayması, kilitli | ≤ 5 cm/s | 1,2 (medyan 0,0) |

- Hareketin kendisi (kuklada): çöküşte kalça 0,85 → 0,65 m, göğüs 55° sağa sarılır; sağ ayak ~1,1 m öne geçer, adım 39° sola
  çapraz, kalça 70° sola döner; bilekler 0,75 → 1,53 m.
- Silah katmanı Kukla'da değil Duellum'da kuruldu (`ArtSource/axe_tools/build_axe.py` `bake_axe`): sağ bilek videodaki yerinde,
  sapın yönü dikey orta düzlemde kuralla döner, sol el sapta. Kukla'nın teslimi katmansız gövde klibi: `work/balta_puppet/kukla_pose.json`
  (150 kare, 30 fps).

## Oyunda doğrulama (13 Kas 2026)

Kukla klibi ilk kez Unity'de: `./run_unity_check.sh work/sap_puppet_aim`. Betik Duellum'u APFS klonuyla kopyalar
(`work/unity_mirror`, asıl projeye yazmaz), klibi Duellum'un yaptığı gibi Humanoid alır (Paladin avatarı, CopyFromOther),
oyundaki şövalyede (TestArena, `Player_GreyBox`, oyunun kendi kılıcı) 30 fps'te örnekler ve Blender'daki kliple karşılaştırır
(`unity/KuklaVerifyRun.cs`, `blender/unity_ref.py`, `unity_compare.py`).

| ölçü | kapı | kök poza gömülü (mızrak Riposte ayarı) | kılıcın bugünkü ayarı (Attack_Top_Quick) |
|---|---|---|---|
| eklem konumu farkı, Blender ↔ Unity (ort / en çok) | | 0,0 / 0,7 cm | 57,9 / 218 cm |
| uzanmada uç yüksekliği farkı | ±2 cm | 0,0 cm (1,164 m) | 0,0 cm |
| uç hattan sapma, Unity'de (rms / en çok) | ≤ 3 cm | 0,0 / 0,0 cm | 17,3 / 25,7 cm |
| bıçak–hat açısı, Unity'de | | 0,0° | 85,1° |
| kalça ileri yolu (Blender 110 cm) | | 110 cm | 0 cm |
| kalça dönüşü aralığı (Blender 108°) | | 108° | 25° |
| vuruş dışında tek karede uç adımı | ≤ Blender'daki | 21,1 cm (Blender 21,1) | 16,8 cm |
| ayak kayması | ≤ 5 cm/s | 0,8 cm/s (Blender 0,8) | 12,1 cm/s |

- **Humanoid klibi bozmuyor:** kök poza gömülüyken oyundaki şövalye Blender'la birebir (en çok 0,7 cm).
- **Kök ayarı şart.** Kılıcın bugünkü klip ayarında kök dönüşü ve XZ poza gömülü değil; oyun root motion'ı attığı
  için hamle (110 cm) ve kalça dönüşü (108°) silinir, saplama hattı 134° yana savrulur, ayaklar kayar. Kukla klibi
  mızrak Riposte gibi alınmalı: dönüş, Y ve XZ poza gömülü, hepsi aslına göre (`lockRootRotation`, `lockRootHeightY`,
  `lockRootPositionXZ` = true; `keepOriginal*` = true).
- **Ölçüm klipte bir kusur yakaladı, düzeltildi:** saplama katmanının giriş ve çıkışında kılıç ucu tek karede 65–67 cm
  sıçrıyordu (Blender'da ve Unity'de aynı). İki neden: giriş 0,2 s'ydi (bıçak karede 30° dönüyordu) ve çıkışta dirsek
  yanı doğrusal karıştığı için ağırlık 0,5'ten geçerken dirsek tek karede öbür yana atlıyordu; ayrıca tutuşta bilek
  dünyaya çakılıydı, gövde hamleyi sürdürürken kol çöküyordu. Şimdi 21 cm (doğal hareket düzeyi).
- Görüntü: `work/real/kukla_unity_yan_sheet.png`, `kukla_unity_oyun_sheet.png` (omuz arkası, rakip karşıda),
  tek kareler `work/real/unity/`. Derin hamlede kalkan kolu geriye açılıyor (videodaki sol kol); Duellum'da IK ile tutulmalı.
- Tuzak: Unity'de aynı editör karesinde art arda çizimde zırh ağı eski pozda kalıyor, ele bağlı kılıç doğru yerde
  havada duruyor (kemikler ve ölçüm doğru). `SkinnedMeshRenderer.forceMatrixRecalculationPerRender = true` düzeltiyor.
  İlk görünüşün ilk karesi yine de bozuk çıkabiliyor (gövde ~1 m aşağıda); kontak sayfasına alınmadı.
- Bu, klibin çıplak hali: oyunun durum makinesi, geçişleri, iki el IK'sı ve kalkan tutuşu devrede değil. Onlar
  Duellum'un işi (5. adım).

### Kod incelemesi (13 Kas 2026)

`saplama-hibrit` dalında değişen kod (9 dosya, 577 satır) hata için okundu; her bulgu önce ölçümle sınandı, sonra
düzeltildi. Teslim edilen klip (`work/sap_puppet_aim`) ve dört eski koşu (yürüyüş, gerçek eklemler, Stabbing hibrit,
bıçak YZ) düzeltmeden sonra bit bit aynı (kemik dönüşü farkı 0,0); yani bugüne kadar yazılan sayılar değişmedi.

| Bulgu | Ölçüm (önce → sonra) |
|---|---|
| Bilek sınırı (50°) pencere kenarında tek karede açılıyordu; uç adımı ölçüsü de tam o kenarı dışarıda bırakıyordu | nişan 25° yukarı: kenarda uç 96 → 1 cm (ölçü 49 diyordu); nişan 30° yana: 125 → 12 cm. Nişan 0,0 (teslim klibi): 15 → 15 cm, etkilenmiyordu |
| Dikeye yakın saplamada klibin yönü tanımsız (sıfıra bölme) | yatay payı 0,35'in altındaysa klip döndürülmez, satır yazar |
| Bir kareden kısa vuruş penceresi ölçümde çöküyordu | açık hata mesajı, çıkış 1 |
| `--window` `thrust_metric.py`'de 0'dan, `unity_compare.py`'de 1'den sayılıyordu | ikisi de 1'den (`puppet.json` `thrust.frames` ile aynı) |
| Ayak kayması: gerçek ve `fps.txt` yoksa fps sessizce 30 sayılıyordu (60 fps videoda kayma yarısı çıkar) | `puppet.json`'dan okur; o da yoksa hata verir |
| Yukarı yönü, nokta dosyasının yanındaki `selfcal.json` kime ait olduğuna bakılmadan alınıyordu | `triangulate.py` kameraların kimliğini `tri.json`'a yazar; uymuyorsa kamera ufku kullanılmaz, satır yazar |
| Unity kopyası bir kez alınıyor, bayatlığı denetlenmiyordu | her koşuda Duellum'la karşılaştırılır, değişen dosya kopyaya alınır (dünkü doğrulamada `Assets` farkı 0'dı) |

Yeni çıktı: kuklacı pencerede bilek 50°'yi aşarsa `KUKLA saplama UYARI` yazar ve bileğin bir karede en çok kaç
derece döndüğünü raporlar (teslim klibinde 21°). Nişanı videodaki koldan uzağa çevirmek hâlâ geçerli klip vermez
(25° yukarıda bilek 109°); düzeltme yalnız sıçramayı kaldırır ve durumu görünür kılar.

Bilerek dokunulmayanlar: vuruş penceresini bulma ve hat ölçümü üç dosyada ayrı yazılı (kendi bulduğu pencere
`thrust_metric.py`'de 54–63, kuklacıda 52–63); 50° bilek sınırı bir yama (asıl neden: hazırlıkta bıçak son hatta
zorlanıyor); kolun üç eklemi için iskelet iki kez çözülüyor. Üçü de yeniden düzenleme ister, bir klibe hizmet
ettiğinde yapılır.

**Dreamina (13 Kas 2026).** Eski hesapta VIP kapanmış: VIP'siz yalnız Seedance 1.0 Pro Fast 720p (5 s 95 kr, video
referansı almaz) ve Seedream 2K görseller açık. Komut satırı yeni VIP hesaba bağlandı (eski hesabın tuvallerine
komut satırından erişilmiyor); tuval `saplama`, iş durumu `work/real/dreamina_job_saplama.json`. Fiyatlar (4 s video,
referanssız / video referanslı): Seedance 2.0 Mini 68 / 136 · 2.0 Fast 96 / 192 · 2.5 Flash 480p 160 / 320, 720p
340 / 680 · 2.5 480p 204 / 336, 720p 444 / 888 · 2.0 720p 220 / 440 · HappyHorse 1.1 364 · Wan 3.0 372 / 744 ·
Gemini Omni 1.1 Flash 496. Görsel: Seedream 4.7 2K 8 · GPT Image 2.5 1K 22 · Seedream 5.0 Pro 27 · 5.5 30.
Denenmeyen ucuz fikir: tek videoda iki görüş (bölünmüş kadraj), ~142 kr.

## Gövde hatası: bütçe ve düzeltme (13 Kas 2026)

Soru: gövdenin videodan okunma hatası (kemik açısı hatası) nerede doğuyor ve düşürülebilir mi? Kuklacı kayıpsız
olduğu için (gerçek eklemlerle ~1°) hata ondan önce doğuyor. Önce ölçüldü (`blender/budget.py`: hattın her aşaması
sırayla gerçek girdiyle değiştirilir), sonra en büyük kalemler düzeltildi. Dal `govde-hatasi`.

**Sonuç.** Gerçeği tam bilinen (Blender'da çizilmiş) yedi klipte, önden + yandan iki kamera, kameralar gerçeksiz
(öz-kalibrasyon), uçtan uca; ortalama / medyan derece:

| klip | üçgenleme, eski → yeni | kuklacı çıktısı (ayak kilitli), eski → yeni | ayar / sınama |
|---|---|---|---|
| combo (Pack_SlashCombo, dönüşlü üçlü saldırı) | 12,7 / 7,3 → 6,4 / 5,0 | 11,9 / 8,5 → 6,6 / 5,4 | ayar |
| down (Standing Melee Attack Downward, baş üstü vuruş) | 8,2 / 5,4 → 6,3 / 4,5 | 9,3 / 6,0 → 8,1 / 5,7 | ayar |
| stab (Stabbing, saplama) | 9,7 / 6,8 → 6,7 / 5,5 | 9,5 / 7,9 → 7,0 / 5,8 | ayar |
| side (Attack_Side_Quick, yan vuruş) | 13,1 / 7,1 → 6,6 / 5,4 | 11,7 / 8,9 → 6,8 / 5,5 | **saklı** |
| topheavy (Attack_Top_Heavy, baş üstü ağır vuruş) | 14,0 / 6,7 → 8,1 / 5,4 | 13,2 / 8,3 → 8,0 / 5,2 | **saklı** |
| dodgef (Dodge_Forward_Mixamo, ileri kaçış) | 9,7 / 5,1 → 4,7 / 4,0 | 9,3 / 5,5 → 4,6 / 4,3 | **saklı** |
| kick (Kick, tekme) | 9,0 / 5,8 → 6,8 / 5,5 | 9,2 / 7,3 → 7,5 / 6,7 | **saklı** |
| **yedi klibin ortalaması** | **10,9 → 6,5** | **10,6 → 6,9** | |

- "Eski": `pose2d --plain` + `triangulate.py --plain`, kuklacı `--sigma 1.5`. "Yeni": varsayılanlar, kuklacı `--sigma 0`.
- Saklı klipler ayar sırasında hiç koşulmadı (üçü bu iş için yeni çizildi; ayarlar yalnız combo, down ve stab'da
  yapıldı, sonra donduruldu). Saklı dört klipte üçgenleme 11,5 → 6,6, kuklacı çıktısı 10,9 → 6,7: ayar kliplerindeki
  kazançla aynı, aşırı uydurma yok. En kötü tek kemik-kare 57–173° → 15–60°.
- Dar açılı çiftte (önden + 45°): combo 14,9 → 8,6; down 8,1 → 6,0; side 15,4 → 8,6; topheavy 15,7 → 10,7; dodgef
  5,8 → 4,1; kick 8,1 → 6,7. Üç kamera (combo, 0° + 45° + 90°): 10,8 → 5,6.
- Saplama testinde (stab) kılıç kolu hariç gövde, kuklacı + ayak kilidi: 9,4 → 6,7 (kalkan kolunun ön kolu 19,1 → 10,3).
- Eski YZ çifti (gerçekçi adam, önden + v3 yan; gerçek yaklaşık): 15,5 / 11,2 → 14,1 / 11,1 (en kötü 120° → 76°).
  Orada hata hattan değil videolardan: iki YZ videosu aynı hareketi oynamıyor, "gerçek" de videoyla tam örtüşmüyor.
  Bu yüzden YZ videosunda beklenen kazanç Blender çizimindekinden küçüktür ve gerçeksiz ölçülemez.

**Tanım düzeltmesi.** 14,9° / 11,6° Blender çizimi çiftinin değil, YZ çiftinin (önden Genjutsu + v3 yan; gerçek,
Mixamo klibinin zamana göre eşlenmiş hali, yani yaklaşık) kuklacı çıktısıdır (σ 1,5, ayak kilitli, ortalama / medyan).
Blender çizimi çiftlerinin eski hattaki sayıları yukarıdaki "eski" sütunudur. "Bulgular"daki 0° + 90° tablosu
30 Eyl'deki sol/sağ düzeltmesinden önceki koddandır: o düzeltmeden sonra eski kod side'da 11,3 → 13,1, combo'da
12,3 → 12,7 veriyordu (tablo güncellenmemişti).

### Hata bütçesi (eski hat)

Her satır aynı iki görüşün (0° + 90°) üçgenlemesi, süzgeçsiz; yalnız girdi değişir. Ortalama / medyan derece.

| aşama | combo | down | stab | side |
|---|---|---|---|---|
| gerçek 3D eklemler → kuklacı (kilitsiz / kilitli) | 0,9 / 1,1 | | 0,6 / 1,8 | |
| gerçek 2D + gerçek kamera → üçgenleme | 0,0 / 0,0 | 0,0 / 0,0 | 0,0 / 0,0 | 0,0 / 0,0 |
| gerçek 2D + öz-kalibrasyon (kamera kestiriminin payı) | 0,0 / 0,0 | 0,0 / 0,0 | 0,0 / 0,0 | 0,1 / 0,1 |
| gerçek 2D, ikinci video %9,5 hızlı ve 0,225 s kaymış + öz-kalibrasyon (zaman eşlemesinin payı) | 1,1 / 0,6 | 0,5 / 0,2 | 0,5 / 0,2 | |
| **Vision 2D + gerçek kamera (2D okumanın payı)** | **13,0 / 7,5** | **7,9 / 5,3** | **9,3 / 6,5** | **13,0 / 7,0** |
| Vision 2D + öz-kalibrasyon (eski hattın tamamı) | 12,7 / 7,3 | 8,2 / 5,4 | 9,7 / 6,8 | 13,1 / 7,1 |
| 2D'nin içi: kaba hatalar gerçekle değiştirilirse (gerçekten > 40 px / 960) | 9,4 / 6,5 | 5,0 / 4,6 | 7,9 / 6,4 | 10,0 / 6,4 |
| sol/sağ etiketi gerçeğe göre düzeltilirse | 11,9 / 7,2 | 7,7 / 5,3 | 9,1 / 6,4 | 10,0 / 6,6 |
| bulunamayan eklem gerçekle doldurulursa | 12,9 / 7,5 | 7,3 / 5,1 | 9,2 / 6,6 | 12,9 / 7,0 |
| yalnız gürültü (kabasız, eklem başına ortalama kayma çıkarılmış) | 7,8 / 5,2 | 4,4 / 3,6 | 5,7 / 3,9 | 8,4 / 5,1 |
| yalnız kayma (gerçek + Vision'ın eklem başına ortalama kayması) | 4,5 / 4,0 | 2,9 / 2,6 | 4,7 / 3,9 | 4,2 / 3,6 |
| süzgeç, kuklacıda σ 1 / 1,5 / 2,5 kare (Vision 2D + gerçek kamera) | 11,9 / 11,9 / 12,8 | 7,5 / 7,5 / 7,8 | 8,5 / 8,4 / 8,8 | 11,1 / 11,6 / 14,2 |
| ayak kilidinin eklediği (yeni noktalarda, ortalama) | +0,1 | +1,9 | +0,3 | +0,2 |

Kemik bazında (dört klibin ortalaması, ortalama derece):

| aşama | üst kol | ön kol | uyluk | baldır | omuz hattı | kalça hattı | omurga |
|---|---|---|---|---|---|---|---|
| gerçek 2D + öz-kalibrasyon | 0,0 | 0,1 | 0,0 | 0,0 | 0,1 | 0,0 | 0,0 |
| Vision 2D + gerçek kamera | 12,3 | 17,5 | 6,7 | 5,1 | 10,9 | 13,8 | 2,8 |
| Vision 2D + öz-kalibrasyon | 12,5 | 17,9 | 7,2 | 4,9 | 10,6 | 13,5 | 2,7 |
| yalnız omuzlar Vision'dan, gerisi gerçek | 9,4 | 0,3 | 0,3 | 0,4 | 13,0 | 0,3 | 2,8 |
| yalnız dirsekler | 16,1 | 15,6 | 0,3 | 0,3 | 0,4 | 0,4 | 0,3 |
| yalnız bilekler | 0,9 | 17,8 | 0,7 | 0,7 | 1,1 | 1,1 | 0,5 |
| yalnız kalçalar | 0,7 | 0,6 | 6,9 | 0,7 | 0,6 | 17,3 | 3,0 |
| yalnız dizler | 0,1 | 0,1 | 6,2 | 6,3 | 0,1 | 0,1 | 0,2 |
| yalnız ayak bilekleri | 0,3 | 0,3 | 0,3 | 5,3 | 0,3 | 0,3 | 0,3 |
| kaba hatalar gerçekle değiştirilirse | 8,1 | 9,5 | 6,0 | 4,3 | 8,4 | 16,5 | 2,6 |
| yalnız gürültü | 7,6 | 8,3 | 4,3 | 3,1 | 7,0 | 12,2 | 2,3 |
| yalnız kayma | 3,2 | 3,7 | 3,9 | 3,6 | 3,7 | 8,4 | 0,8 |

(Omurga = kalça ortası → omuz ortası; `compare.py`'nin on kemiklik ortalamasına girmez, bilgi olarak yazılır.)

Okuması:
- **Hatanın tamamı Vision'ın 2D okumasında.** Üçgenleme 0,0°, kamera kestirimi ≤ 0,1°, zaman eşlemesi 0,5–1,1°
  (yalnız iki videonun hızı farklıysa). Kuklacının kendi kaybı ~1°.
- 2D okumada üç kalem var. **Gürültü** (4,4–8,4°): Vision eklemi görüntüde medyan 10–14 px / 960 (~5 cm) şaşırıyor;
  bu titreme değil, poza bağlı yavaş bir sapma, o yüzden süzgeç az kazandırıyor (en çok 1–2°) ve σ büyüyünce hızlı
  hareketi yiyip zarar veriyor. **Kaba hatalar** (1,4–3,6°, hemen hepsi kollarda): eklem-karelerin %5–10'unda kol
  gövdenin önünden geçerken ya da arkada kalırken nokta bambaşka yere düşüyor. **Eklem tanımı kayması** (2,9–4,7°):
  Vision'ın "kalça"sı Mixamo'nun kalça ekleminin 5,4 cm üstünde (klip klip 4,1–6,1), "diz"i 3 cm kalçaya yakın,
  "omuz"u 2 cm yukarıda; ama sabit kısım kadar değişken kısım da var (artık 3–6 cm).
- En duyarlı kemikler kısa olanlar: kalça hattı (20 cm) ve omuz hattı aynı santimlik hatadan 2–3 kat çok açı üretir.
- Ölçüm betiği hatayı gizlemiyor: bütün klip için tek dönüş + ölçek hizalaması ile hizalamasız ölçü aynı (13,0 ↔ 12,9).
  Eksikleri: kaynağın attığı kareler sayılmıyordu (eski üçgenleme baştan 0–2 kare atıyordu), omurga ölçüde yoktu.

### Düzeltme

1. **Vision kırpılmış karede okur, aynasıyla birlikte** (`vision/pose2d.swift`). Model sabit boyutlu bir girdiyle
   çalışır; kişi karede küçükse eklem kaba okunur. Önce tam karede kişi bulunur, sonra çevresi iki payla kırpılır,
   her kırpma bir de aynalanmış okunur; dört okumanın medyanı alınır. 2D hata combo'da medyan 11,0 → 8,3 px, kaba
   nokta 187 → 130; kişi kareyi zaten dolduruyorsa (down) kazanç yok.
2. **Sol/sağ, bütün klip birlikte** (`triangulate.py`). Eskiden kare kare ve ilk kamera esas alınarak seçiliyordu:
   ilk kameranın yanlış etiketi düzeltilemiyordu. Şimdi her kameranın her karede "doğru / ters" durumu bütün klip
   için en ucuz yol olarak seçilir (Viterbi: kare başına maliyet + kareler arası geçiş maliyetinin en küçük toplamı).
3. **Sağlam, zamanda düzgün üçgenleme.** Eskiden her eklem her karede tek başına, iki kameranın ışınlarının kesişimi
   olarak bulunuyordu: bir kamera yanlış gördüyse sonuç yanlıştı, iki kamera göremediyse önceki kare tekrarlanıyordu.
   Şimdi her eklemin bütün klipteki yolu birlikte çözülür: izdüşüm hatası büyük olan gözlemin ağırlığı kendiliğinden
   düşer (sağlam ağırlık), eklem bir kareden ötekine ışınlanamaz (ivme cezası; kalça ve omuz ağır, bilek hafif),
   kemik boyları klip boyunca sabittir ve sol = sağdır. Kopuk gözlemin yerini öteki kameranın ışını ve komşu kareler doldurur.
4. **İkinci video kareler arasında örneklenir.** Eskiden ana videonun karesine ikinci videonun en yakın karesi
   eşleniyordu (yarım kareye kadar kayma). Hızı farklı çiftte zaman eşlemesinin payı 1,1 → 0,6°.
5. **Kuklacıda ek süzgeç gereksiz:** yeni noktalarda `--sigma 0` / 1,5 / 3 → combo 6,6 / 7,2 / 9,6; down 8,1 / 8,3 /
   9,3; stab 7,0 / 7,2 / 8,2 (30 fps'te kare).

Katkılar (üç ayar klibi, gerçek kamera, ortalama): eski 10,1 → yalnız yeni üçgenleme 7,6 → kırpmalı Vision ile 6,2.

Yeni hatta kalan hata (bütçe, aynı satırlar; ortalama / medyan):

| aşama | combo | down | stab | side |
|---|---|---|---|---|
| gerçek 2D + gerçek kamera (düzgünleştirmenin kendi bedeli) | 0,5 / 0,3 | 0,3 / 0,1 | 0,5 / 0,2 | 1,3 / 0,8 |
| gerçek 2D, ikinci video farklı hızda + öz-kalibrasyon | 0,6 / 0,4 | 0,4 / 0,2 | 0,6 / 0,2 | 1,5 / 1,0 |
| Vision 2D + gerçek kamera | 6,3 / 4,7 | 6,0 / 4,3 | 6,3 / 5,4 | 6,4 / 5,3 |
| Vision 2D + öz-kalibrasyon (yeni hattın tamamı) | 6,4 / 5,0 | 6,3 / 4,5 | 6,7 / 5,5 | 6,6 / 5,4 |
| kaba hatalar gerçekle değiştirilirse | 5,0 / 4,2 | 4,2 / 3,7 | 6,1 / 5,2 | 6,3 / 5,2 |
| yalnız gürültü | 4,0 / 3,4 | 3,5 / 3,0 | 4,3 / 3,2 | 5,1 / 4,0 |
| yalnız kayma | 3,2 / 3,0 | 3,1 / 2,7 | 4,4 / 4,4 | 3,3 / 3,0 |

Kemik bazında yeni hat (Vision 2D + öz-kalibrasyon, dört klip): üst kol 7,6 · ön kol 9,0 · uyluk 5,1 · baldır 3,7 ·
omuz hattı 5,7 · kalça hattı 8,6 · omurga 2,7 (eski: 12,5 · 17,9 · 7,2 · 4,9 · 10,6 · 13,5 · 2,7).

**Bu yöntemin tabanı ve ötesi** (ölçüme dayalı):
- Bugünkü 2D okuyucuyla taban ~4–5° (kaba hatasız ve kaymasız satır: 3,5–5,1); bugün 6,3–6,7 (öz-kalibrasyonla). Kuklacı ~1°.
- Üçüncü kamera: combo'da 6,4 → 5,6 (−0,8°). YZ videosunda üçüncü video geçmişte tipik hatayı düşürmedi (videolar
  birbirini tutmuyor); bu kazanç gerçek çekim ya da tutarlı görüntü içindir.
- Kaba hataları kusursuz ayıklamak: −0,2 … −1,8°.
- Eklem tanımı kayması, **denendi, alınmadı:** sabit 3B kayma (kalça / omuz gövde çerçevesinde, diz / dirsek / bilek
  kemik ekseni boyunca; öteki kliplerden öğrenilip sınandı) combo 6,8 → 7,1, down 6,1 → 6,3, stab 6,2 → 5,9; yalnız
  bacak eklemleri 6,8 → 6,8, 6,1 → 6,1, 6,2 → 5,6; omuz düzeltmesi her klipte zarar. Görüntüde (2D) kamera başına
  kayma, öteki kliplerden: 6,3 → 5,8, 6,0 → 5,9, 6,3 → 5,5 (bacaklarda 1–2°, kollarda karışık). Kazanç küçük ve
  kararsız; asıl engel, ölçümün zırhlı şövalye çiziminde yapılması: üretim videosundaki karakter tunikli bir adam,
  Vision'ın onda eklemi nereye koyduğu bilinmiyor. Gerçekçi bir karakterle gerçeği bilinen bir çizim gerekir.
- Ayak kilidi bacağa hata ekliyor (down'da arka bacağın baldırı 3,9 → 15,9°: topuğu kalkık ayağı yere düz basıyor).
  Bilinen bedel; düzeltmesi ayak yönü verisi ister (kapsam dışı, kemik açısı yerine ayak kayması seçilmiş).
- Başka 2D okuyucu (MediaPipe) ölçülmedi.
- Test çizimi Vision için üretim videosundan zor olabilir (koyu zırh, düz gri fon); YZ videosunda okuma daha iyi de
  daha kötü de olabilir, gerçeksiz bilinemiyor.

### Gerileme denetimi

| denetim | önce | sonra |
|---|---|---|
| kuklacının kaybı, gerçek eklemler (combo; kilitsiz / kilitli) | 0,9 / 1,1 | 0,9 / 1,1 (kuklacıya dokunulmadı) |
| eski yöntem (`--plain`) teslim klibini yeniden üretiyor mu (`work/sap_puppet_aim/kukla_pose.json`) | | bit bit aynı (144 kare, kemik dönüşü farkı 0,0) |
| YZ saplama, öz-kalibrasyon izdüşümü medyan (önden / yandan) | 4,2 / 3,8 px | 3,9 / 3,6 px |
| kemik boyu sapması, öz-kalibrasyonda (üçgenlemeden sonra) | %4,5 | %4,2 (%0,8) |
| kameralar arası açı | 93° | 93° |
| uç hattan sapma / bıçak–hat açısı | 0,0 cm / 0,0° | 0,0 cm / 0,0° |
| ayak kayması, kilitli | 0,9 cm/s | 0,6 cm/s |
| bilek bükülmesi, vuruş penceresinde (kapı 40°) | 44° | 29° |
| vuruş dışında tek karede uç adımı | 21 cm | 24 cm |
| kalça ileri / kalça yüksekliği / kalça dönüşü | 109 cm / 0,83 → 0,60 m / 108° | 108 cm / 0,82 → 0,61 m / 106° |
| uzanmada uç (kalçaya göre sağ, ileri; yerden) | 0,24, 1,73, 1,16 m | 0,26, 1,72, 1,16 m |
| kare (30 fps) | 144 | 151 (ikinci video klibin sonuna dek kullanılıyor) |

- **Kullanıcı kararı (13 Kas 2026): Duellum'a yeni klip gider.** Kaynak `work/sap_puppet_govde/kukla_pose.json` (151 kare,
  30 fps, 5,0 s). Vuruş penceresi 1,77–2,12 s = kare 54–64 (eski 52–63); hatta giriş 1 s, hat 2,68 s'ye dek, çıkış 0,5 s;
  uzanmada uç kalçadan 1,72 m ileride, yerden 1,16 m; tepe uç hızı 5,0 m/s; klip saplama yönüne 51° çevrili. İçe alma
  ayarı aynı (kök poza gömülü). Eski klip `work/sap_puppet_aim/` yedek.
- Yeni klip `work/sap_puppet_govde/` (teslim edilen `work/sap_puppet_aim/` değişmedi; komut aynı: `--foot-lock
  --thrust right --thrust-aim 0,0 --sigma 3 --fps 60`). Noktalar `work/sap_tri_govde/`.
- Eski ve yeni klibin gövdesi arasındaki fark 8,6° / 6,2° (ortalama / medyan kemik yönü). Gerçek olmadığı için hangisinin
  doğru olduğu ölçülemez; Blender testlerinde yeni yöntem her klipte daha yakın. Göz: `work/real/kukla_govde_saplama_yan.mp4`,
  `kukla_govde_saplama_karsi.mp4` (sol eski, sağ mavimsi yeni).
- **Oyunda doğrulama** (`./run_unity_check.sh work/sap_puppet_aim work/sap_puppet_govde`, kök poza gömülü; eski → yeni):
  Blender ↔ Unity eklem farkı en çok 0,7 → 0,8 cm; uzanmada uç yüksekliği farkı 0,0 → 0,0 cm (1,164 → 1,158 m); uç
  hattan 0,0 / 0,0 → 0,0 / 0,0 cm, bıçak–hat 0,0°; kalça ileri 110 → 108 cm, dönüş 108° → 106° (Unity = Blender);
  vuruş dışında uç adımı 21,1 → 23,7 cm; ayak kayması 0,8 → 0,7 cm/s. Dört kapı da geçiyor. Kılıcın bugünkü kök
  ayarıyla yeni klip de bozuluyor (hamle 0 cm, hat 140° yana): kök ayarı şartı aynen geçerli. Görüntü:
  `work/real/kukla_unity_govde_saplama_oyun.mp4`, `kukla_unity_govde_saplama_yan.mp4`.
- Zaman eşlemesi değişti: t_yan = 1,025·t_ön − 0,133 s (eski 1,095·t − 0,225). Bu çiftte hız oranı zayıf belirleniyor:
  epipolar hata 1,02–1,12 arasında bir vadi boyunca 4,4–5,0 px; iki eşleme vuruş anında (1,5–2 s) aynı yere düşüyor,
  klibin başında ve sonunda 0,1–0,25 s ayrılıyor. Yeni 2D ile en küçük nokta daha belirgin (4,4'e karşı 5,0 px).
- Yukarı yönü artık zemin düzleminden (iki ayak da düzleme giriyor, dar kenar %22); kamera ufkuyla farkı 1,4°.
- σ 0 ile: ayak kayması 0,3 cm/s, bilek 23°, uç adımı 31 cm (saplama katmanının ucu σ 3'te daha düzgün).

Yeni kod bağımsız bir incelemeden geçti: eski yolda (`--plain`) ve yeni çekirdeğin matematiğinde hata bulunmadı; dört
kenar durumu düzeltildi (komşu iki karede sol/sağ etiketi farklıysa araları karıştırılmaz, PNG olmayan karede ve üç
kareden kısa ortak aralıkta açık hata, `fps.txt` yoksa gerçeğin kare hızı). Saplama noktaları düzeltmeden sonra bit
bit aynı; combo 6,6 → 6,4.

### Bulunan kod hataları

| yer (13556c6) | hata | ölçülen etki | durum |
|---|---|---|---|
| `triangulate.py:72` | sol/sağ seçiminde ilk kamera hep doğru sayılıyor, seçim kare kare; ilk kameranın yanlış etiketi düzeltilemez | bu kural 30 Eyl'de girince side 11,3 → 13,1, combo 12,3 → 12,7 (README tablosu eski kaldı); kusursuz etiketle side 13,0 → 10,0 | Viterbi, bütün kameralar |
| `triangulate.py:88` | iki kameranın göremediği eklem önceki karede donuyor; ilk karelerde eklem eksikse kare atılıyor (`:89`) ve ölçüme girmiyor | kaba hata payının parçası (1,4–3,6°); down'da 69 kareden 67'si ölçülüyordu | ışın + süreklilik; kare atılmaz |
| `triangulate.py:33–35`, `selfcal.py:214` | ikinci videodan en yakın kare alınıyor (yarım kareye dek kayma); `keys` dosya → kare sözlüğü olduğu için ikinci video yavaşken (a·fps_B / fps_A < 1) aynı kareye düşen iki ana kareden biri gözlemsiz kalıyor | gerçek 2D'de 0,5–1,1° (a = 1,095); yinelenen kare mevcut koşularda oluşmadı | kareler arası örnekleme |
| `triangulate.py:53, 60` | kare olmayan görüntüde izdüşüm hatasının y bileşeni yükseklik biriminde (saplama videoları 1112×834 ve 1280×720): düşey hata %25–44 hafif tartılıyor | ayrıca ölçülmedi (kare olmayan gerçekli test yok) | en-boy oranı uygulanıyor |
| `README.md` "Bulgular" | 0° + 90° tablosu sol/sağ düzeltmesinden önceki kodun sayıları | side 11,3 ↔ 13,1 | not düşüldü |
| `compare.py` | hata bulunmadı; kaynağın attığı kare ölçüye girmiyor, omurga ölçülmüyordu | hizalamanın gizlediği hata 0,1° | omurga ve hizalamasız ölçü `report*.json`'da |
| `pose2d.swift:39` | karede birden çok insan varsa Vision'ın ilk verdiği alınır | tek kişilik videolarda etkisiz | dokunulmadı |

## Yol haritası (12 Kas 2026)

Kullanıcı kararları (12 Kas 2026): önce hibrit saplama; asıl kliplerin hareket kaynağı YZ videosu (Dreamina), gerçek
çekim değil. Sıra getiri / emek ölçümüne göre; her adımın kapısı sayıyla.

| # | Adım | Kabul ölçütü | Durum |
|---|---|---|---|
| 1 | Hibrit saplama katmanı + ölçüt + Duellum poz dosyası (Blender'da, doğru cevabı bilinen kliple) | uç hattan ≤ 2 cm; bıçak–hat ≤ 5°; gövde (kılıç kolu hariç) ≤ 10° ort.; ayak kayması ≤ 5 cm/s; poz dosyası Paladin'de ≤ 0,1 cm | **yapıldı:** 0,0 cm; 0,0°; 9,4°; 0,0 cm/s; 0,00 cm |
| 2 | Oyunda doğrulama: hibrit klip Duellum'un bir kopyasında (APFS klon) Humanoid'e girer, oyundaki kemikler kaydedilir | Blender ↔ Unity uç yüksekliği ±2 cm; uç hattan ≤ 3 cm; vuruş dışında uç sıçraması yok (Blender'dakini aşmaz); ayak kayması ≤ 5 cm/s | **yapıldı (13 Kas):** 0,0 cm; 0,0 cm; 21 cm (Blender 21); 0,8 cm/s; kök poza gömülü olmak şartıyla |
| 3 | YZ saplama videosu: önden + saniye saniye prompt'la yandan (hamle adımı, kalça ve omuz dönüşü); hibritten geçer | gerçek yok, iç tutarlılık: öz-kalibrasyon izdüşümü medyan ≤ 6 px / 960, kemik boyu sapması ≤ %8, kameralar arası 45–100°; kilitli ayak kayması ≤ 5 cm/s; saplama: uç ≤ 2 cm, bilek ≤ 40°, kalça ileri ≥ 30 cm; yan yana çizimde kullanıcı onayı | **ilk çift yapıldı (13 Kas, 404 kr):** 3,6 / 2,9 px; %4,5; 93°; 0,9 cm/s; 0,0 cm; kalça 109 cm. Açık: bilek 44° (kapı 40°), kullanıcı onayı |
| 4 | Akış klipleri: zincirin üç vuruşu tek videoda; savuruşta kural "bıçak bir düzlemde" (saplamadaki hat gibi) | bıçağın düzlemden sapması ≤ 5 cm rms; geçişte el sıçraması ≤ 15 cm / kare; savuruşta uç hızı ≥ 20 m/s | 3'ten sonra |
| 5 | Duellum'a teslim: `load_pose` ile kaynak, zamanlama ve temas karesi Duellum hattında, telefonda eski / yeni | Duellum'un kendi kapıları (temas ≤ 1 kare, telefonda his) | Duellum oturumunda; kaynak klip `work/sap_puppet_govde/` (13 Kas kararı) |

Sırada olmayanlar ve nedeni:
- **Gerçek çekim (iki telefon):** ölçülen en iyi yol (tutarlı görüntüde gövde 9°, bıçak 2,6°), ama kullanıcı YZ'yi
  seçti. 3. adım iki denemede kapıdan geçmezse ilk yedek. Eksik: `selfcal.py` zaman kaymasını ±0,6 s arıyor (iki
  telefon için el çırpma ya da geniş arama), dikey video ve 60 fps denenmedi.
- **Yalnız hareket önceliği (bıçak takibini kuralla düzeltmek):** saplamada katman zaten kuralı uyguluyor. Savuruş
  düzlemi 4. adımda aynı kalıpla gelir.
- **Gövde hatasında sıradaki adımlar** ("Gövde hatası" bölümü): üçüncü kamera −0,8° (yalnız tutarlı görüntüde);
  gerçekçi karakterle gerçeği bilinen çizim (eklem tanımı kayması ve YZ videosuna daha yakın bir test); başka 2D
  okuyucu (ölçülmedi). Hiçbiri bugünkü saplama klibine şart değil.
- **Tek video + daha iyi derinlik:** tek kamera 19–35°; ticari kullanıma açık yeni bir kaldırıcı ölçülmedi
  (MediaPipe denenebilir). Getirisi belirsiz, en sonda.
- **Dürüst sınır:** yalnız saplama için Kukla şart değil; Duellum mızrak dürtmesini elle kurulmuş gövde + IK ile
  yaptı. Kukla'nın farkı videodan gelen adım, ağırlık aktarımı ve vuruşlar arası akış. Bugünkü deneme klibinde
  (Mixamo Stabbing) hamle adımı yok: kalça 3–5 cm ilerliyor; bu fark ancak 3. adımdaki videoyla görülecek.

