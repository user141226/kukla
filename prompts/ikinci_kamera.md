# İkinci kamera (yan açı) üretim promptu — 29 Eyl 2026

Ders: referans video tek başına verilince modeller (MiniMax H3 Max, Seedance 2.0) kamerayı kopyaladı (0–1°).
Çözüm adayı: kamera açısını bir başlangıç karesinden, hareketi videodan al.

## Adım 1 — yandan başlangıç karesi (görsel modeli)
Girdiler: Görsel 1 = work/real/man.png (kimlik), Görsel 2 = work/real/side_pose_guide.png (combo_a90 ilk karesi: poz + kamera).

```
Photorealistic photo. Take the man from image 1 (same face, same short dark hair, same off-white linen tunic, brown leather belt, dark brown trousers and leather boots) and put him in exactly the pose, position in the frame, size and camera angle of the armored figure in image 2. The camera sees him in pure side profile from his right side: his body and face point toward the right edge of the frame, his right shoulder is closest to the camera. Full body visible, standing on the left third of the frame exactly like the figure in image 2. Plain neutral gray studio background, flat gray-brown floor, soft even daylight, sharp focus. No armor, no helmet, no weapon.
```

## Adım 2 — video (start image + video referansı kabul eden model)
Girdiler: start image = adım 1 çıktısı, video referansı = work/real/man_combo.mp4. 4 s, 1:1, ses kapalı, tek çıktı.

```
MOTION: The man performs exactly the same full-body movements as the man in the reference video, with exactly the same timing. Every step, turn, jump, kick, arm swing and the final kneel happens at the same moment and at the same speed as in the reference video. Take ONLY the movement from the reference video.

CAMERA: Do NOT copy the camera of the reference video. Use the camera of the start image: a locked-off tripod camera at chest height, about 4 meters away, standing 90 degrees to the man's right side. At the start he is seen in pure side profile, facing the right edge of the frame. This is the same 3D action as the reference video, filmed at the same moment by a second camera placed at his right side. The camera never moves, never pans, never zooms and never cuts.

When he turns during the movement, the camera stays still, so we see him from whatever angle his own turn produces. Never rotate him to face the camera.

FRAMING: Keep his whole body in frame for the entire video, including the jump and the kneel. Never crop his head or feet.

LOOK: Same man, same clothes, same plain gray studio and floor, soft even daylight, sharp focus, no motion blur. No music, no text, no other people.
```

Ölçüm: `./run_view.sh <video> work/combo_a0 work/view_X`, sonra kamera açısı (view_A'ya göre ~90° olmalı) ve medyan izdüşüm hatası (~10 px / 640).

## v2 — sert prompt (30 Eyl 2026), Dreamina node_dtj0j91gjb
`work/real/video_prompt_v2.txt`. Seedance 2.0 Fast: ilk kare yandan, ~0,3 s sonra önden (4°). İşe yaramadı.
v1 Seedance 2.5 (Dreamina): ilk kareden itibaren önden (1°).

## v3 — saniye saniye (30 Eyl 2026), Dreamina node_7r74ey7n5d — İŞE YARADI
`prompts/ikinci_kamera_v3_prompt.txt`. Seedance 2.0 Fast 720p, 192 kr: açı 57°, üçgenleme 14,9° / 11,0°.
Ders: kamera kuralını başa/sona yazmak yetmiyor; her zaman diliminde "SIDE VIEW" + o anın yandan görünüşü gerekiyor.

## Sol yan — saniye saniye (30 Eyl 2026), Dreamina node_tzd37vc3r1
Başlangıç karesi node_1ecb0mx0v5 (GPT Image 2.5, 22 kr; poz rehberi `work/real/side_pose_guide_left.png` =
combo_am90 ilk karesi). Prompt `prompts/ikinci_kamera_sol_prompt.txt`: v3 kalıbı, her yarım saniyedeki görünüş
`blender/facing.py` ile hesaplandı; önden ↔ sol çeviri kuralı eklendi ("önden videoda yüzü görünüyorsa burada sol
yanı ve sırtı, sağ yanı görünüyorsa burada göğsü"). Seedance 2.0 Fast 720p, 192 kr: gerçekten soldan (84°), ama
tutarlılık 47,6 px / 960. Üç açı (önden + sağ + sol) tipik hatayı düşürmedi (README).
