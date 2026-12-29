// kukla — bıçak takibi: kareleri renge göre ayıklar, her renk için bıçağın görüntüdeki çizgisini çıkarır.
// Apple Vision'da silah bulucu yok; bıçak göze batan bir renkte olmalı (Blender testinde eflatun ve yeşil).
//
//   swiftc -O vision/blade2d.swift -o vision/blade2d
//   vision/blade2d <kare klasörü> <çıktı.json> <ad:ton> [<ad:ton> ...]      (ton derece: eflatun 300, yeşil 120)
//
// Renkli piksellerin en büyük bitişik parçası (ve onun en az beşte biri kadar olan parçalar) alınır; ana eksen
// boyunca %2 ve %98 noktaları bıçağın iki ucu sayılır. Noktalar Vision gibi normalize (sol alt köşe 0,0).
// Kare başına: n (piksel), c (merkez), a ve b (iki uç), len ve width (piksel: uzunluk, eksene dik standart sapma).
import Foundation
import CoreGraphics
import ImageIO

let args = CommandLine.arguments
guard args.count >= 4 else {
    FileHandle.standardError.write("kullanım: blade2d <kare klasörü> <çıktı.json> <ad:ton> ...\n".data(using: .utf8)!)
    exit(1)
}
let colors: [(String, Double)] = args[3...].map {
    let p = $0.split(separator: ":", maxSplits: 1)
    guard p.count == 2, let hue = Double(p[1]) else {
        FileHandle.standardError.write("geçersiz renk tanımı (ad:ton bekleniyor): \($0)\n".data(using: .utf8)!)
        exit(1)
    }
    return (String(p[0]), hue)
}
let HUE_TOL = 22.0, MIN_S = 0.45, MIN_V = 0.2
let files = try FileManager.default.contentsOfDirectory(at: URL(fileURLWithPath: args[1]).resolvingSymlinksInPath(), includingPropertiesForKeys: nil)
    .filter { ["png", "jpg", "jpeg"].contains($0.pathExtension.lowercased()) }
    .sorted { $0.lastPathComponent < $1.lastPathComponent }

func hueDiff(_ a: Double, _ b: Double) -> Double { let d = abs(a - b).truncatingRemainder(dividingBy: 360); return min(d, 360 - d) }

var frames: [[String: Any]] = []
var seen = [Int](repeating: 0, count: colors.count)
for f in files { autoreleasepool {
    var rec: [String: Any] = ["file": f.lastPathComponent]
    guard let src = CGImageSourceCreateWithURL(f as CFURL, nil), let img = CGImageSourceCreateImageAtIndex(src, 0, nil) else {
        frames.append(rec); return
    }
    let w = img.width, h = img.height
    var buf = [UInt8](repeating: 0, count: w * h * 4)
    let ctx = CGContext(data: &buf, width: w, height: h, bitsPerComponent: 8, bytesPerRow: w * 4,
                        space: CGColorSpaceCreateDeviceRGB(), bitmapInfo: CGImageAlphaInfo.premultipliedLast.rawValue)!
    ctx.draw(img, in: CGRect(x: 0, y: 0, width: w, height: h))   // satır 0 = görüntünün üstü
    var label = [Int32](repeating: -1, count: w * h)                // -1 renk değil, yoksa renk indeksi
    for i in 0..<(w * h) {
        let r = Double(buf[4 * i]) / 255, g = Double(buf[4 * i + 1]) / 255, b = Double(buf[4 * i + 2]) / 255
        let mx = max(r, g, b), mn = min(r, g, b)
        guard mx > MIN_V, mx - mn > MIN_S * mx else { continue }
        var hue: Double
        if mx == r { hue = 60 * ((g - b) / (mx - mn)) } else if mx == g { hue = 60 * ((b - r) / (mx - mn) + 2) }
        else { hue = 60 * ((r - g) / (mx - mn) + 4) }
        if hue < 0 { hue += 360 }
        for (ci, c) in colors.enumerated() where hueDiff(hue, c.1) < HUE_TOL { label[i] = Int32(ci); break }
    }
    var out: [String: Any] = [:]
    var comp = [Int32](repeating: -1, count: w * h)
    for (ci, c) in colors.enumerated() {
        var parts: [[Int]] = []
        for start in 0..<(w * h) where label[start] == Int32(ci) && comp[start] < 0 {
            var stack = [start], part: [Int] = []
            comp[start] = Int32(parts.count)
            while let p = stack.popLast() {
                part.append(p)
                let x = p % w, y = p / w
                for dy in -1...1 { for dx in -1...1 {
                    let nx = x + dx, ny = y + dy
                    guard nx >= 0, ny >= 0, nx < w, ny < h else { continue }
                    let q = ny * w + nx
                    if label[q] == Int32(ci) && comp[q] < 0 { comp[q] = Int32(parts.count); stack.append(q) }
                } }
            }
            parts.append(part)
        }
        guard let biggest = parts.map({ $0.count }).max(), biggest >= 12 else { continue }
        let pix = parts.filter { $0.count * 5 >= biggest }.flatMap { $0 }
        let n = Double(pix.count)
        var mx = 0.0, my = 0.0
        for p in pix { mx += Double(p % w) + 0.5; my += Double(p / w) + 0.5 }
        mx /= n; my /= n
        var sxx = 0.0, sxy = 0.0, syy = 0.0
        for p in pix { let dx = Double(p % w) + 0.5 - mx, dy = Double(p / w) + 0.5 - my; sxx += dx * dx; sxy += dx * dy; syy += dy * dy }
        sxx /= n; sxy /= n; syy /= n
        let tr = sxx + syy, diff = (sxx - syy) / 2, rad = sqrt(diff * diff + sxy * sxy)
        let l1 = tr / 2 + rad, l2 = max(tr / 2 - rad, 0)
        var ax = sxx >= syy ? (l1 - syy) : sxy, ay = sxx >= syy ? sxy : (l1 - sxx)
        if abs(ax) + abs(ay) < 1e-9 { (ax, ay) = sxx >= syy ? (1, 0) : (0, 1) }
        let norm = sqrt(ax * ax + ay * ay); ax /= norm; ay /= norm
        let t = pix.map { (Double($0 % w) + 0.5 - mx) * ax + (Double($0 / w) + 0.5 - my) * ay }.sorted()
        let t0 = t[Int(0.02 * Double(t.count - 1))], t1 = t[Int(0.98 * Double(t.count - 1))]
        func img(_ x: Double, _ y: Double) -> [Double] { [x / Double(w), 1 - y / Double(h)] }
        out[c.0] = ["n": pix.count, "c": img(mx, my), "a": img(mx + ax * t0, my + ay * t0), "b": img(mx + ax * t1, my + ay * t1),
                    "len": t1 - t0, "width": sqrt(l2)]
        seen[ci] += 1
    }
    rec["blades"] = out
    frames.append(rec)
} }
try JSONSerialization.data(withJSONObject: ["frames": frames], options: [.sortedKeys])
    .write(to: URL(fileURLWithPath: args[2]))
print("KUKLA blade2d: " + colors.enumerated().map { "\($0.element.0) \(seen[$0.offset])/\(files.count)" }.joined(separator: ", ") + " kare → \(args[2])")
