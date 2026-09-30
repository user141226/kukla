# Kukla

Videodan oyun animasyonu çıkaran hat. İlk müşterisi Duellum'un kılıç + hançer silahı.

```
video ──► göz (Apple Vision, 3D eklem noktaları) ──► kuklacı (Blender: kemik açıları, süzgeç, ayak kilidi,
          Mixamo iskeleti) ──► Duellum'un klip hattı (silah ele, zamanlama oyuna)
```

Kaynak video Higgsfield'dan üretilmiş bir video da olabilir, telefonla çekilmiş gerçek bir insan da.

## Aşamalar

1. **Ölçüm:** doğru cevabı bilinen bir Mixamo klibi Blender'da Duellum karakteriyle videoya çevrilir,
   Vision'dan geçirilir, çıkan hareket orijinalle karşılaştırılır. Asıl ölçü kemik açısı hatası (derece).
   Sonuç (30 Eyl 2026): tek kamera ~20–28°; iki açı (önden + saniye saniye prompt'la üretilmiş yandan video) +
   gerçeksiz kamera kestirimi ~15° / 11° (ortalama / medyan).
2. **Kuklacı** (`puppet.py`, 30 Eyl 2026 ilk sürüm): eklem noktalarından Mixamo iskeletine kemik dönüşleri, zaman
   süzgeci, ayak kilidi, Duellum'un FBX ayarlarıyla klip. Aynı ölçümle: aktarılan klip orijinale ne kadar yakın. Açık:
   baş, el ve ayak yönü (Apple 2D'de verisi yok).
3. **Gerçek kaynak:** ağır çekim Higgsfield videosu ya da telefon çekimi → hançer klibi → Duellum.

## Kullanım

```
./run_test.sh <klip.fbx> <kamera açısı> work/<ad>     # çiz + Apple 3D + ölç (ham ve süzgeçli)
vision/pose3d <kareler> <çıktı.json>                  # Apple 3D modeli
vision/pose2d <kareler> <çıktı.json>                  # Apple 2D modeli
<bpy> blender/lift.py work/<ad> [--ortho] [--calib c.json]   # kendi kaldırıcımız: 2D + kemik boyu → 3D
<bpy> blender/compare.py work/<ad> [sigma] [vision|lift]     # kemik açısı hatası
<bpy> blender/diag2d.py work/<ad>                     # hata görüntüde mi derinlikte mi
<bpy> blender/calibrate.py c.json work/<ad> ...       # Apple 2D eklem tanımı ↔ Mixamo farkı
<bpy> blender/triangulate.py work/tri_x work/<a> work/<b> [...]   # çok kamera: üçgenleme (kaynak 'tri')
<bpy> blender/selfcal.py work/tri_x work/<a> work/<b>             # öz-kalibrasyon: zaman eşlemesi + iki kamera, gerçeksiz
<bpy> blender/triangulate.py work/tri_x work/<a> work/<b> --cams work/tri_x/selfcal.json
```

`selfcal.py` her klasörde `frames/`, `vision2d.json` ve `fps.txt` ister (Blender çizimleri 30 fps).

Kuklacı (`<blender>` = `Blender -b --factory-startup -P`, karakter Duellum'un Paladin T-poz FBX'i):
```
<blender> blender/calibrate_rig.py -- --char <karakter.fbx> --out rig_calib.json <mocap klipleri...>   # bir kez
<blender> blender/puppet.py -- --char <karakter.fbx> --points work/tri_x/tri.json --fps <video fps> \
    --out work/puppet_x --sigma 1.5 --rig-calib rig_calib.json --foot-lock   # → kukla.fbx, kukla.json
<bpy> blender/footslide.py work/puppet_x                                 # ayak kayması (gerçek + fps.txt gerekir)
vision/blade2d <kareler> <çıktı.json> sag:300 sol:120                  # renkli bıçak çizgisi (ton derece)
<bpy> blender/blade3d.py work/x work/<a> work/<b> [--cams selfcal.json --tri tri.json]   # bıçak yönü 3D
<bpy> blender/compare.py work/puppet_x 0 kukla                           # kemik yönü (gerçek varsa)
<blender> blender/compare_rot.py -- --char <karakter.fbx> --a <asıl.fbx> --b work/puppet_x/kukla.fbx   # burulma dahil
<blender> blender/render_compare.py -- --char <karakter.fbx> --a <asıl.fbx> --b work/puppet_x/kukla.fbx \
    --out work/cmp --azim 30                                             # yan yana çizim (B mavimsi)
```
`rig_calib.json` Duellum'un 25 mocap klibinden ölçüldü (Guard_*, BlockHit_* IK'lı oldukları için ve test klibi
Pack_SlashCombo hariç).

Kamera açısı: 0 önden, 90 karakterin sağından tam yandan.

## Bulgular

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
