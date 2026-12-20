# Kukla

**Markerless multi-view video-to-game-animation pipeline built with Apple Vision and headless Blender.**

[English](#english) · [Türkçe](#türkçe) · [Research & Experiment Log (TR)](NOTES.md)

```text
multi-angle videos (real cameras or AI-generated views)
  └─► vision/pose2d (macOS Apple Vision, multi-crop + mirror fusion)
        └─► blender/selfcal.py (ground-truth-free time sync + camera calibration)
              └─► blender/triangulate.py (Viterbi L/R fix + robust whole-clip 3D solve)
                    └─► blender/puppet.py (Mixamo rig retargeting, foot lock, optional thrust IK)
                          └─► kukla.fbx + kukla_pose.json
```

---

<a id="english"></a>
## English

### Overview

**Kukla** extracts 3D humanoid game animations from multi-view videos (recorded with real cameras or generated as multi-angle videos) without proprietary mocap hardware or non-commercial ML models.

Every component in the pipeline is commercially usable:
- **2D/3D Pose Detection:** Apple Vision (`VNDetectHumanBodyPoseRequest` / `VNDetectHumanBodyPose3DRequest`) via lightweight native Swift CLIs on macOS 14+.
- **Self-Calibration & Triangulation:** Pure NumPy (bundled with Blender) — no SMPL/GVHMR/WHAM dependencies.
- **Retargeting & Export:** Headless Blender 5 Python scripts targeting Mixamo humanoid armatures.

### Key Capabilities

- **Multi-crop + mirrored 2D pose fusion (`vision/pose2d.swift`):** Detects the subject in the full frame, re-runs Apple Vision on two padded square crops and their horizontal mirrors, and fuses all four reads per joint via median. Cut 2-camera bone-angle error on 7 ground-truth clips from **8–14° down to 5–8°**.
- **Ground-truth-free self-calibration (`blender/selfcal.py`):** Estimates linear time synchronization ($t_B = a \cdot t_A + b$) via Cauchy-weighted epipolar Sampson error, then jointly solves focal lengths and relative camera poses using reprojection error and constant/symmetric bone-length constraints.
- **Whole-clip robust 3D triangulation (`blender/triangulate.py`):** Fixes left/right joint swaps across all cameras globally using Viterbi dynamic programming, performs sub-frame interpolation across mismatched frame rates, and optimizes 3D joint trajectories with Cauchy reprojection weights, acceleration smoothness, and bone-length consistency.
- **Mixamo retargeting (`blender/puppet.py`):** Maps 3D joint positions onto a Mixamo armature with automatic ground-plane / camera-horizon up-axis detection, limb twist reconstruction from bend planes (`calibrate_rig.py` / `rig_calib.json`), ankle foot-locking with knee IK (`--foot-lock`), and an optional hybrid weapon-thrust IK layer (`--thrust`). Outputs both `kukla.fbx` and bone-space `kukla_pose.json`.
- **Quantitative measurement & diagnostics:** Includes ground-truth rendering (`render_truth.py`), error-budget attribution (`budget.py`), bone direction & twist comparison (`compare.py`, `compare_rot.py`), foot-slide metrics (`footslide.py`), straight-line thrust metrics (`thrust_metric.py`), side-by-side comparison renderer (`render_compare.py`), interactive stick-figure viewer (`compare_view.html` / `build_compare_view.py`), and optional 2D/3D colored blade tracking (`vision/blade2d.swift`, `blender/blade3d.py`).

### Measured Results

| Stage / Setup | Mean / Median Bone Angle Error |
|---|---|
| Single camera (Apple 3D / Taylor 2D-to-3D lifter) | ~19–35° / 13–26° |
| 2-view AI-generated video pair + self-calibration (pre-Nov 13 pipeline) | 15.5° / 11.2° |
| 2-view rendered ground-truth clips + self-calibration (7 clips, current pipeline) | **5–8°** (6.3–6.7° on core benchmark clips) |
| Puppet retargeter intrinsic loss (on exact ground-truth 3D joints) | **0.9° / 1.0°** |

Full tables, error-budget breakdowns, AI multi-angle prompting findings, and Unity Humanoid validation logs are documented in [NOTES.md](NOTES.md) (in Turkish).

### Requirements

- **macOS 14+** (for Apple Vision `VNDetectHumanBodyPoseRequest` & `VNDetectHumanBodyPose3DRequest`)
- **Xcode Command Line Tools** (`swiftc`)
- **Blender 5.2+** (headless CLI + Blender's bundled Python with NumPy)
- *(Optional)* **Unity** if using the reference Humanoid verification harness (`run_unity_check.sh`, `unity/KuklaVerifyRun.cs`)

### Quick Start

#### 1. Build the macOS Vision CLI tools

```zsh
swiftc -O vision/pose2d.swift -o vision/pose2d
swiftc -O vision/pose3d.swift -o vision/pose3d
swiftc -O vision/blade2d.swift -o vision/blade2d   # optional: colored weapon tracking
```

#### 2. Set Blender shortcuts

```zsh
BLENDER=/Applications/Blender.app/Contents/MacOS/Blender
BPY=/Applications/Blender.app/Contents/Resources/5.2/python/bin/python3.13
```

#### 3. Decode two camera videos & extract 2D poses

```zsh
mkdir -p work/cam_a work/cam_b

# Decode frames (prints detected FPS)
$BLENDER -b --factory-startup -P blender/video.py -- decode front.mp4 work/cam_a/frames
$BLENDER -b --factory-startup -P blender/video.py -- decode side.mp4  work/cam_b/frames

# Record each video's FPS (e.g. 30)
echo 30 > work/cam_a/fps.txt
echo 30 > work/cam_b/fps.txt

# Extract 2D joint tracks (multi-crop + mirror fusion)
vision/pose2d work/cam_a/frames work/cam_a/vision2d.json
vision/pose2d work/cam_b/frames work/cam_b/vision2d.json
```

#### 4. Self-calibrate cameras & triangulate 3D joints

```zsh
$BPY blender/selfcal.py     work/tri work/cam_a work/cam_b
$BPY blender/triangulate.py work/tri work/cam_a work/cam_b --cams work/tri/selfcal.json
```

#### 5. Retarget onto a Mixamo character

```zsh
# Optional: calibrate limb bend-plane axes once for your Mixamo rig
$BLENDER -b --factory-startup -P blender/calibrate_rig.py -- \
  --char /path/to/character_tpose.fbx --out rig_calib.json /path/to/mocap_*.fbx

# Generate animation (kukla.fbx + kukla_pose.json)
$BLENDER -b --factory-startup -P blender/puppet.py -- \
  --char /path/to/character_tpose.fbx \
  --points work/tri/tri.json \
  --fps 30 \
  --out work/puppet_out \
  --sigma 0 \
  --rig-calib rig_calib.json \
  --foot-lock
```

Add `--thrust right --thrust-aim 0,0` for hybrid straight-line weapon thrust IK (body from video, weapon arm solved via IK).

### Repository Layout

| Path | Description |
|---|---|
| `vision/` | Native macOS Swift CLIs (`pose2d.swift`, `pose3d.swift`, `blade2d.swift`) |
| `blender/` | Self-calibration, triangulation, Mixamo retargeting, rendering, and metric scripts |
| `prompts/` | Multi-angle AI video generation prompt experiments |
| `unity/` | Reference Unity Editor verification script (`KuklaVerifyRun.cs`) |
| `rig_calib.json` | Pre-measured Mixamo Paladin limb bend-plane calibration |
| `run_test.sh`, `run_real.sh`, `run_view.sh`, `run_unity_check.sh` | Convenience benchmark and verification wrappers |
| `NOTES.md` | Full Turkish research journal, error-budget tables, and experiment history |

---

<a id="türkçe"></a>
## Türkçe

### Genel Bakış

**Kukla**, birden fazla açıdan çekilmiş (veya yapay zekâ ile üretilmiş) videolardan ticari kullanıma tamamen açık bileşenlerle 3B oyun animasyonu çıkaran bir hattır.

- **Göz (`vision/`):** macOS 14+ üzerinde Apple Vision (`pose2d.swift`, `pose3d.swift`) ile 2B/3B eklem tespiti; `pose2d` varsayılan olarak iki kırpma + ayna birleşimi (medyan) kullanır.
- **Öz-kalibrasyon ve Üçgenleme (`blender/selfcal.py`, `blender/triangulate.py`):** Gerçek kamera bilgisi olmadan iki ya da daha fazla videonun zaman eşlemesini ($t_B = a \cdot t_A + b$), odak uzaklıklarını ve göreli kamera konumlarını kestirir; ardından tüm klibi Viterbi sol/sağ düzeltmesi, Cauchy ağırlıklı izdüşüm hatası, ivme sürekliliği ve sabit kemik boylarıyla birlikte çözer.
- **Kuklacı (`blender/puppet.py`):** 3B eklem noktalarını başsız Blender 5 üzerinden Mixamo iskeletine aktarır; otomatik zemin/ufuk tespiti, bükülme düzleminden kemik burulması (`rig_calib.json`), ayak kilidi (`--foot-lock`) ve isteğe bağlı hibrit silah saplama IK katmanı (`--thrust`) içerir. `kukla.fbx` ve kemik uzayında `kukla_pose.json` üretir.
- **Ölçüm araçları:** Hata bütçesi (`budget.py`), kemik yönü ve burulma karşılaştırması (`compare.py`, `compare_rot.py`), ayak kayması (`footslide.py`), saplama doğruluğu (`thrust_metric.py`) ve yan yana görsel karşılaştırma (`render_compare.py`, `compare_view.html` / `build_compare_view.py`).

### Ölçülen Sonuçlar

- **Tek kamera** (Apple 3D / 2B→3B kaldırıcı): ~19–35° ortalama kemik açısı hatası.
- **İki açı + öz-kalibrasyon** (güncel kırpmalı Vision + bütün klip üçgenleme): gerçeği bilinen 7 Blender test klibinde **5–8°** ortalama kemik açısı hatası (temel kıyaslama kliplerinde 6,3–6,7°).
- **Kuklacının kendi aktarım kaybı** (gerçek 3B eklem noktalarıyla): **0,9° / 1,0°**.

Tüm deney kayıtları, hata bütçesi tabloları, YZ çoklu kamera prompt bulguları ve Unity Humanoid doğrulama ölçümleri için [NOTES.md](NOTES.md) dosyasına bakabilirsiniz.

### Gereksinimler ve Hızlı Başlangıç

- macOS 14+, Xcode Command Line Tools (`swiftc`) ve Blender 5.2+ (kendi NumPy'lı Python'u ile).
- Derleme ve örnek komutlar yukarıdaki [Quick Start](#quick-start) bölümünde verilmiştir.
- Doğrulama betiklerinde (`run_test.sh`, `run_unity_check.sh`) kendi karakter/proje yollarınızı `CHAR=/yol/karakter.fbx` ve `DUELLUM=/yol/proje` ortam değişkenleriyle verebilirsiniz.

---

## License

This project is licensed under the [MIT License](LICENSE).
