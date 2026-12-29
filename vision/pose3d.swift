// kukla — göz: Apple Vision ile her karede insanın 3D eklem noktalarını çıkarır (macOS 14+).
//
//   swiftc -O vision/pose3d.swift -o vision/pose3d
//   vision/pose3d <kare klasörü> <çıktı.json>
//
// Kareler ada göre sıralanır ve birbirinden bağımsız işlenir (zaman süzgeci yok; o iş Blender tarafında).
// Konumlar metre. "pos": köke (kalça ortası) göre, gövde yönü sabitlenmiş; "cam": kameraya göre, gövdenin
// dönüşünü de taşır; "img": normalize görüntü noktası (sol alt köşe 0,0).
import Foundation
import ImageIO
import Vision

let args = CommandLine.arguments
guard args.count == 3 else {
    FileHandle.standardError.write("kullanım: pose3d <kare klasörü> <çıktı.json>\n".data(using: .utf8)!)
    exit(1)
}
let dir = URL(fileURLWithPath: args[1]).resolvingSymlinksInPath()
let outURL = URL(fileURLWithPath: args[2])
let files = try FileManager.default.contentsOfDirectory(at: dir, includingPropertiesForKeys: nil)
    .filter { ["png", "jpg", "jpeg"].contains($0.pathExtension.lowercased()) }
    .sorted { $0.lastPathComponent < $1.lastPathComponent }

typealias J = VNHumanBodyPose3DObservation.JointName
let joints: [(String, J)] = [
    ("root", .root), ("spine", .spine), ("centerShoulder", .centerShoulder),
    ("centerHead", .centerHead), ("topHead", .topHead),
    ("leftShoulder", .leftShoulder), ("leftElbow", .leftElbow), ("leftWrist", .leftWrist),
    ("rightShoulder", .rightShoulder), ("rightElbow", .rightElbow), ("rightWrist", .rightWrist),
    ("leftHip", .leftHip), ("leftKnee", .leftKnee), ("leftAnkle", .leftAnkle),
    ("rightHip", .rightHip), ("rightKnee", .rightKnee), ("rightAnkle", .rightAnkle),
]

func flat(_ m: simd_float4x4) -> [Float] {   // sütun sütun 16 sayı
    [m.columns.0, m.columns.1, m.columns.2, m.columns.3].flatMap { [$0.x, $0.y, $0.z, $0.w] }
}

var frames: [[String: Any]] = []
var found = 0
for f in files { autoreleasepool {
    var rec: [String: Any] = ["file": f.lastPathComponent]
    guard let src = CGImageSourceCreateWithURL(f as CFURL, nil),
          let img = CGImageSourceCreateImageAtIndex(src, 0, nil) else {
        rec["error"] = "görüntü okunamadı"; frames.append(rec); return
    }
    let request = VNDetectHumanBodyPose3DRequest()
    do {
        try VNImageRequestHandler(cgImage: img, options: [:]).perform([request])
        if let obs = request.results?.first {
            rec["confidence"] = obs.confidence
            rec["bodyHeight"] = obs.bodyHeight
            rec["heightMeasured"] = obs.heightEstimation == .measured
            rec["cameraOrigin"] = flat(obs.cameraOriginMatrix)
            var out: [String: Any] = [:]
            for (name, j) in joints {
                guard let p = try? obs.recognizedPoint(j),
                      let ip = try? obs.pointInImage(j),
                      let cam = try? obs.cameraRelativePosition(j) else { continue }
                out[name] = ["pos": flat(p.position), "local": flat(p.localPosition), "cam": flat(cam),
                             "img": [ip.x, ip.y]]
            }
            if !out.isEmpty {
                found += 1
                rec["joints"] = out
            }
        }
    } catch {
        rec["error"] = "\(error)"
    }
    frames.append(rec)
} }
let data = try JSONSerialization.data(withJSONObject: ["frames": frames], options: [.prettyPrinted, .sortedKeys])
try data.write(to: outURL)
print("KUKLA vision: \(found)/\(files.count) karede insan bulundu → \(outURL.path)")
