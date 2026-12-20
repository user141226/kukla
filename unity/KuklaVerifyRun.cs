using System;
using System.Collections.Generic;
using System.Globalization;
using System.IO;
using System.Linq;
using System.Text;
using Duellum.Feel;
using UnityEditor;
using UnityEditor.SceneManagement;
using UnityEngine;
using UnityEngine.Animations;
using UnityEngine.Playables;
using Object = UnityEngine.Object;

namespace Duellum.EditorTools
{
    /// <summary>
    /// Kukla — oyunda doğrulama. Duellum'un KOPYASINDA çalışır (run_unity_check.sh kopyalar); asıl projeye girmez.
    /// Assets/_Project/Art/Animations/Kukla/*.fbx kliplerini Duellum'un yaptığı gibi Humanoid alır (Paladin avatarı,
    /// CopyFromOther), oyundaki şövalyenin üzerinde 30 fps'te örnekler ve kemik konumlarını, kılıç ucunu (oyunun
    /// kendi kılıcı: SwordRibbon.TipWorld) animatör kökünün çerçevesinde KuklaVerify/&lt;klip&gt;_&lt;ayar&gt;.json'a yazar.
    /// İki kök ayarı: "kilic" = kılıcın Attack_Top_Quick ayarı (dönüş ve XZ poza gömülü değil; oyunda root motion
    /// atıldığı için ikisi de düşer), "gomulu" = mızrak Riposte ayarı (dönüş, Y, XZ poza gömülü, aslına göre).
    /// Ayrıca "gomulu" için yandan, çaprazdan ve omuz arkasından (oyun) görüntüler; yan ve oyun görünüşünde bütün kareler. Batch: -executeMethod Duellum.EditorTools.KuklaVerifyRun.Run
    /// (-quit verme; kendisi çıkar).
    /// </summary>
    public static class KuklaVerifyRun
    {
        const string Dir = "Assets/_Project/Art/Animations/Kukla";
        const string Clips = "Assets/_Project/Art/Mixamo/Clips";
        const string SwordQuick = "Assets/_Project/Art/Animations/Sword/Attack_Top_Quick.fbx";
        const string Out = "KuklaVerify";
        static readonly HumanBodyBones[] Bones =
        {
            HumanBodyBones.Hips, HumanBodyBones.Head,
            HumanBodyBones.LeftUpperArm, HumanBodyBones.LeftLowerArm, HumanBodyBones.LeftHand,
            HumanBodyBones.RightUpperArm, HumanBodyBones.RightLowerArm, HumanBodyBones.RightHand, HumanBodyBones.RightMiddleProximal,
            HumanBodyBones.LeftUpperLeg, HumanBodyBones.LeftLowerLeg, HumanBodyBones.LeftFoot,
            HumanBodyBones.RightUpperLeg, HumanBodyBones.RightLowerLeg, HumanBodyBones.RightFoot,
        };
        static readonly float[] Shots = { 0f, .2f, .3f, .36f, .4f, .44f, .5f, .62f, .75f, .85f, .95f };

        public static void Run()
        {
            int code = 0;
            try { Body(); }
            catch (Exception e) { Debug.LogError("[KuklaVerify] HATA " + e); code = 1; }
            if (Application.isBatchMode) EditorApplication.Exit(code);
        }

        static void Body()
        {
            Directory.CreateDirectory(Out);
            var avatar = ((ModelImporter)AssetImporter.GetAtPath($"{Clips}/Attack_Side_Heavy.fbx")).sourceAvatar;
            var sq = (ModelImporter)AssetImporter.GetAtPath(SwordQuick);
            var swordRoot = (sq.clipAnimations.Length > 0 ? sq.clipAnimations : sq.defaultClipAnimations)[0];
            var clips = new List<(string name, string variant, AnimationClip clip)>();
            foreach (var path in Directory.GetFiles(Dir, "*.fbx").Select(p => p.Replace('\\', '/')).OrderBy(p => p))
            {
                string name = Path.GetFileNameWithoutExtension(path);
                AssetDatabase.ImportAsset(path, ImportAssetOptions.ForceSynchronousImport);
                var imp = (ModelImporter)AssetImporter.GetAtPath(path);
                imp.animationType = ModelImporterAnimationType.Human;
                imp.avatarSetup = ModelImporterAvatarSetup.CopyFromOther;
                imp.sourceAvatar = avatar;
                imp.materialImportMode = ModelImporterMaterialImportMode.None;
                imp.importCameras = false; imp.importLights = false; imp.importAnimation = true;
                imp.animationCompression = ModelImporterAnimationCompression.Off;
                imp.SaveAndReimport();
                var take = imp.defaultClipAnimations[0];
                ModelImporterClipAnimation Make(string n, bool rot, bool y, bool xz, bool keepRot, bool keepY, bool keepXZ, bool feet) => new ModelImporterClipAnimation
                {
                    name = n, takeName = take.takeName, firstFrame = take.firstFrame, lastFrame = take.lastFrame, loopTime = false, mirror = false,
                    lockRootRotation = rot, lockRootHeightY = y, lockRootPositionXZ = xz,
                    keepOriginalOrientation = keepRot, keepOriginalPositionY = keepY, keepOriginalPositionXZ = keepXZ, heightFromFeet = feet,
                };
                imp.clipAnimations = new[]
                {
                    Make(name + "_kilic", swordRoot.lockRootRotation, swordRoot.lockRootHeightY, swordRoot.lockRootPositionXZ,
                         swordRoot.keepOriginalOrientation, swordRoot.keepOriginalPositionY, swordRoot.keepOriginalPositionXZ, swordRoot.heightFromFeet),
                    Make(name + "_gomulu", true, true, true, true, true, true, false),
                };
                imp.SaveAndReimport();
                foreach (var v in new[] { "kilic", "gomulu" })
                {
                    var clip = AssetDatabase.LoadAllAssetsAtPath(path).OfType<AnimationClip>().FirstOrDefault(c => c.name == name + "_" + v);
                    if (clip == null) throw new InvalidOperationException($"klip yok: {path} {v}");
                    clips.Add((name, v, clip));
                }
                Debug.Log($"[KuklaVerify] içe alındı: {name}, kare {take.firstFrame}-{take.lastFrame}, kılıç kök ayarı dönüş={swordRoot.lockRootRotation} Y={swordRoot.lockRootHeightY} XZ={swordRoot.lockRootPositionXZ}");
            }

            if (clips.Count == 0) throw new InvalidOperationException($"FBX klibi bulunamadı: {Dir}");
            EditorSceneManager.OpenScene(SpearArtSetup.Scene);
            var player = GameObject.Find("Player_GreyBox");
            var anim = player.GetComponentInChildren<Animator>();
            var ribbon = player.GetComponentInChildren<SwordRibbon>();
            var curler = anim.GetComponent("FingerCurler");
            PlayableGraph graph = default;
            void Pose(AnimationClip clip, float time)
            {
                if (graph.IsValid()) graph.Destroy();
                anim.Rebind(); anim.applyRootMotion = false;
                graph = PlayableGraph.Create("Kukla sample");
                var output = AnimationPlayableOutput.Create(graph, "pose", anim);
                var playable = AnimationClipPlayable.Create(graph, clip); playable.SetApplyFootIK(false);
                output.SetSourcePlayable(playable); playable.SetTime(time); graph.Evaluate(0f);
            }
            var ci = CultureInfo.InvariantCulture;
            string V(Vector3 p) { var q = anim.transform.InverseTransformPoint(p); return $"[{q.x.ToString("F5", ci)},{q.y.ToString("F5", ci)},{q.z.ToString("F5", ci)}]"; }
            var camGo = new GameObject("Kukla review camera"); var cam = camGo.AddComponent<Camera>(); cam.fieldOfView = 40;
            // Aynı editör karesinde art arda çizimde gövde ağı ilk pozda kalıyordu (kemikler ve ele bağlı kılıç doğru,
            // zırh eski pozda): her çizimde yeniden hesaplat.
            foreach (var smr in player.GetComponentsInChildren<SkinnedMeshRenderer>(true)) { smr.forceMatrixRecalculationPerRender = true; smr.updateWhenOffscreen = true; }
            try
            {
                Pose(clips[0].clip, 0f);   // ısınma: sahne açılışından sonraki ilk değerlendirmede kök aşağıda kalıyor
                foreach (var (name, variant, clip) in clips)
                {
                    int n = Mathf.RoundToInt(clip.length * 30f);
                    var sb = new StringBuilder();
                    sb.Append($"{{\"clip\":\"{name}\",\"variant\":\"{variant}\",\"length\":{clip.length.ToString("F5", ci)},\"fps\":30,\"frames\":[");
                    for (int i = 0; i <= n; i++)
                    {
                        Pose(clip, Mathf.Min(i / 30f, clip.length));
                        sb.Append(i > 0 ? "," : "").Append($"{{\"tip\":{V(ribbon.TipWorld)}");
                        foreach (var b in Bones) sb.Append($",\"{b}\":{V(anim.GetBoneTransform(b).position)}");
                        sb.Append("}");
                    }
                    sb.Append("]}");
                    File.WriteAllText($"{Out}/{name}_{variant}.json", sb.ToString());
                    if (variant != "gomulu") continue;
                    var feet = anim.transform.position; var fwd = player.transform.forward; var right = player.transform.right;
                    var center = feet + Vector3.up * 1.0f + fwd * 1.1f;
                    foreach (var (view, pos) in new[] { ("yan", center + right * 4.6f + Vector3.up * .3f), ("capraz", center + fwd * 3.4f + right * 3.0f + Vector3.up * .5f),
                                                        ("oyun", feet - fwd * 3.2f + right * .9f + Vector3.up * 1.9f) })
                    {
                        cam.transform.position = pos; cam.transform.LookAt(view == "oyun" ? feet + Vector3.up * 1.2f + fwd * 2.0f : center);
                        Pose(clip, 0f); SpearArtSetup.Render(cam, $"{Out}/_warmup.png"); File.Delete($"{Out}/_warmup.png");
                        foreach (float t in Shots)
                        {
                            Pose(clip, clip.length * t);
                            curler?.GetType().GetMethod("ApplyNow")?.Invoke(curler, null);
                            SpearArtSetup.Render(cam, $"{Out}/{name}_{view}_{Mathf.RoundToInt(t * 100):000}.png");
                        }
                        if (view == "capraz") continue;                // yan ve oyun görünüşünden bütün kareler (videoya çevrilir)
                        Directory.CreateDirectory($"{Out}/{name}_{view}_kareler");
                        for (int i = 0; i <= n; i++)
                        {
                            Pose(clip, Mathf.Min(i / 30f, clip.length));
                            curler?.GetType().GetMethod("ApplyNow")?.Invoke(curler, null);
                            SpearArtSetup.Render(cam, $"{Out}/{name}_{view}_kareler/{i + 1:00000}.png");
                        }
                    }
                }
            }
            finally
            {
                if (graph.IsValid()) graph.Destroy();
                Object.DestroyImmediate(camGo);
            }
            Debug.Log($"[KuklaVerify] bitti: {clips.Count} klip-ayar → {Path.GetFullPath(Out)}");
        }
    }
}
