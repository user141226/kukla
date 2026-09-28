// kukla — ikinci göz: Apple Vision'ın 2D poz modeli (VNDetectHumanBodyPoseRequest). Yalnız görüntü düzlemi;
// 3D modelin görüntüde eklemi doğru yerde görüp görmediğini ayırmak için.
//
//   swiftc -O vision/pose2d.swift -o vision/pose2d
//   vision/pose2d <kare klasörü> <çıktı.json>
//
// Noktalar normalize (sol alt köşe 0,0), her eklemin güveni ile.
import Foundation
import ImageIO
import Vision

let args = CommandLine.arguments
guard args.count == 3 else {
    FileHandle.standardError.write("kullanım: pose2d <kare klasörü> <çıktı.json>\n".data(using: .utf8)!)
    exit(1)
}
let files = try FileManager.default.contentsOfDirectory(at: URL(fileURLWithPath: args[1]), includingPropertiesForKeys: nil)
    .filter { ["png", "jpg", "jpeg"].contains($0.pathExtension.lowercased()) }
    .sorted { $0.lastPathComponent < $1.lastPathComponent }

typealias J = VNHumanBodyPoseObservation.JointName
let joints: [(String, J)] = [
    ("leftShoulder", .leftShoulder), ("leftElbow", .leftElbow), ("leftWrist", .leftWrist),
    ("rightShoulder", .rightShoulder), ("rightElbow", .rightElbow), ("rightWrist", .rightWrist),
    ("leftHip", .leftHip), ("leftKnee", .leftKnee), ("leftAnkle", .leftAnkle),
    ("rightHip", .rightHip), ("rightKnee", .rightKnee), ("rightAnkle", .rightAnkle),
    ("neck", .neck), ("root", .root), ("nose", .nose),
]

var frames: [[String: Any]] = []
var found = 0
for f in files {
    var rec: [String: Any] = ["file": f.lastPathComponent]
    guard let src = CGImageSourceCreateWithURL(f as CFURL, nil),
          let img = CGImageSourceCreateImageAtIndex(src, 0, nil) else { frames.append(rec); continue }
    let request = VNDetectHumanBodyPoseRequest()
    do {
        try VNImageRequestHandler(cgImage: img, options: [:]).perform([request])
        if let obs = request.results?.first {
            found += 1
            var out: [String: Any] = [:]
            for (name, j) in joints {
                if let p = try? obs.recognizedPoint(j), p.confidence > 0 {
                    out[name] = ["img": [p.location.x, p.location.y], "conf": p.confidence]
                }
            }
            rec["joints"] = out
        }
    } catch { rec["error"] = "\(error)" }
    frames.append(rec)
}
try JSONSerialization.data(withJSONObject: ["frames": frames], options: [.prettyPrinted, .sortedKeys])
    .write(to: URL(fileURLWithPath: args[2]))
print("KUKLA vision2d: \(found)/\(files.count) karede insan bulundu → \(args[2])")
