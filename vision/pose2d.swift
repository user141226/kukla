// kukla — ikinci göz: Apple Vision'ın 2D poz modeli (VNDetectHumanBodyPoseRequest). Yalnız görüntü düzlemi.
//
//   swiftc -O vision/pose2d.swift -o vision/pose2d
//   vision/pose2d <kare klasörü> <çıktı.json> [--plain]
//
// Noktalar normalize (sol alt köşe 0,0), her eklemin güveni ile.
//
// Varsayılan (13 Kas 2026): kırpma + ayna. Model sabit boyutlu bir girdiyle çalışır; kişi karede küçükse eklem
// kaba okunur. Önce tam karede kişi bulunur, sonra kişinin çevresi iki farklı payla (eklem kutusunun %25'i ve %50'si)
// kırpılır ve her kırpma bir de aynalanmış olarak okunur (aynada sol/sağ adları takas edilir). Dört okumanın eklem
// başına medyanı alınır: tek bir okumanın kopması sonucu bozmaz. "spread" dört okumanın medyandan en çok ne kadar
// ayrıştığıdır (normalize birim); güven, okuması eksik kalan eklemde düşer.
// Ölçüm (Blender çizimleri, iki kamera, kemik açısı hatası): README "Gövde hatası".
// --plain: tek okuma, tam kare (eski davranış; eski sayıları yeniden üretmek için).
import CoreGraphics
import Foundation
import ImageIO
import Vision

var args = CommandLine.arguments
let plain = args.contains("--plain")
args.removeAll { $0 == "--plain" }
guard args.count == 3 else {
    FileHandle.standardError.write("kullanım: pose2d <kare klasörü> <çıktı.json> [--plain]\n".data(using: .utf8)!)
    exit(1)
}
let files = try FileManager.default.contentsOfDirectory(at: URL(fileURLWithPath: args[1]).resolvingSymlinksInPath(), includingPropertiesForKeys: nil)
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
typealias Pts = [String: (x: Double, y: Double, conf: Double)]
let MARGINS = [0.25, 0.50]      // kırpma payı: eklem kutusunun büyük kenarının oranı, her yana
let MIN_JOINTS = 6              // tam karede bundan az eklem bulunduysa kutuya güvenilmez, kırpılmaz

func detect(_ img: CGImage) -> Pts? {
    let request = VNDetectHumanBodyPoseRequest()
    guard (try? VNImageRequestHandler(cgImage: img, options: [:]).perform([request])) != nil,
          let obs = request.results?.first else { return nil }
    var out: Pts = [:]
    for (name, j) in joints {
        if let p = try? obs.recognizedPoint(j), p.confidence > 0 {
            out[name] = (Double(p.location.x), Double(p.location.y), Double(p.confidence))
        }
    }
    return out
}
// Kırpılan görüntü yeni bir belleğe çizilir: CGImage.cropping(to:) ana görüntünün belleğine bakan bir alt görüntü
// verir ve Vision onda çöker (CIImage içinde SIGBUS; 13 Kas 2026, macOS 27).
func redraw(_ img: CGImage, flip: Bool) -> CGImage? {
    guard let ctx = CGContext(data: nil, width: img.width, height: img.height, bitsPerComponent: 8, bytesPerRow: 0,
                              space: CGColorSpaceCreateDeviceRGB(), bitmapInfo: CGImageAlphaInfo.premultipliedLast.rawValue) else { return nil }
    if flip { ctx.translateBy(x: CGFloat(img.width), y: 0); ctx.scaleBy(x: -1, y: 1) }
    ctx.draw(img, in: CGRect(x: 0, y: 0, width: img.width, height: img.height))
    return ctx.makeImage()
}
func mirrorName(_ n: String) -> String {
    if n.hasPrefix("left") { return "right" + n.dropFirst(4) }
    if n.hasPrefix("right") { return "left" + n.dropFirst(5) }
    return n
}
func unflip(_ p: Pts) -> Pts {
    var o: Pts = [:]
    for (k, v) in p { o[mirrorName(k)] = (1 - v.x, v.y, v.conf) }
    return o
}
// Eklemlerin kutusu + pay, kare; görüntünün dışına taşan kısım kesilir. Piksel, köken sol üst.
func cropRect(_ p: Pts, _ W: Int, _ H: Int, _ margin: Double) -> CGRect {
    let xs = p.values.map { $0.x * Double(W) }, ys = p.values.map { (1 - $0.y) * Double(H) }
    let cx = (xs.min()! + xs.max()!) / 2, cy = (ys.min()! + ys.max()!) / 2
    let side = max(xs.max()! - xs.min()!, ys.max()! - ys.min()!) * (1 + 2 * margin)
    return CGRect(x: cx - side / 2, y: cy - side / 2, width: side, height: side).integral
        .intersection(CGRect(x: 0, y: 0, width: W, height: H))
}
func toFull(_ p: Pts, _ r: CGRect, _ W: Int, _ H: Int) -> Pts {
    var o: Pts = [:]
    for (k, v) in p {
        let px = Double(r.minX) + v.x * Double(r.width), pyTop = Double(r.minY) + (1 - v.y) * Double(r.height)
        o[k] = (px / Double(W), 1 - pyTop / Double(H), v.conf)
    }
    return o
}
func median(_ v: [Double]) -> Double {
    let s = v.sorted(); return s.count % 2 == 1 ? s[s.count / 2] : (s[s.count / 2 - 1] + s[s.count / 2]) / 2
}

var frames: [[String: Any]] = []
var found = 0, cropped = 0
for f in files { autoreleasepool {
    var rec: [String: Any] = ["file": f.lastPathComponent]
    guard let src = CGImageSourceCreateWithURL(f as CFURL, nil),
          let img = CGImageSourceCreateImageAtIndex(src, 0, nil) else { frames.append(rec); return }
    guard let full = detect(img) else { frames.append(rec); return }
    found += 1
    var reads: [Pts] = []
    if !plain && full.count >= MIN_JOINTS {
        for m in MARGINS {
            let r = cropRect(full, img.width, img.height, m)
            guard r.width >= 16, r.height >= 16, let sub = img.cropping(to: r) else { continue }
            if let c = redraw(sub, flip: false), let p = detect(c) { reads.append(toFull(p, r, img.width, img.height)) }
            if let c = redraw(sub, flip: true), let p = detect(c) { reads.append(toFull(unflip(p), r, img.width, img.height)) }
        }
    }
    var out: [String: Any] = [:]
    if reads.isEmpty {                                           // --plain, ya da kırpmalarda kişi bulunamadı
        for (name, p) in full { out[name] = ["img": [p.x, p.y], "conf": p.conf] }
    } else {
        cropped += 1
        let total = Double(2 * MARGINS.count)
        for (name, _) in joints {
            let ps = reads.compactMap { $0[name] }
            if ps.isEmpty { continue }
            let mx = median(ps.map { $0.x }), my = median(ps.map { $0.y })
            let spread = ps.map { (($0.x - mx) * ($0.x - mx) + ($0.y - my) * ($0.y - my)).squareRoot() }.max()!
            let conf = ps.map { $0.conf }.reduce(0, +) / Double(ps.count) * Double(ps.count) / total
            out[name] = ["img": [mx, my], "conf": conf, "spread": spread, "reads": ps.count]
        }
    }
    rec["joints"] = out
    frames.append(rec)
} }
try JSONSerialization.data(withJSONObject: ["frames": frames, "mode": plain ? "plain" : "crop+flip"], options: [.prettyPrinted, .sortedKeys])
    .write(to: URL(fileURLWithPath: args[2]))
print("KUKLA vision2d: \(found)/\(files.count) karede insan bulundu" + (plain ? " (--plain)" : ", \(cropped) karede kırpma + ayna") + " → \(args[2])")
