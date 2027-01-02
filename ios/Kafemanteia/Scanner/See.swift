// SEEING. The same steps as scan/see.js, in Swift, because JavaScript is too slow inside an iPhone app.
// Finds the cup, separates grounds from china, and says which figures the grounds resemble.
// It knows the names of figures only. Meanings live in tell.js and data.json, and never come in here.
// tests/test_ios.py compares it with see.js. Change both together.
import Foundation

struct Circle { var x, y, r, sure: Double }
struct Candidate: Codable, Equatable { let symbol: String; let likeness: Double }
struct Spot: Codable {
    var x, y, side, angle: Double
    var flip: Bool
    var first = 0.0, likeness = 0.0, stands = 0.0
    var candidates: [Candidate] = []
}
struct Place: Codable, Equatable { let zone: String; let clock: Int? }
struct PhotoLimits: Codable { let min_light, min_sharpness, min_coffee: Double }
enum PhotoProblem: String { case dark, nothing, blurry }

enum See {
    static let r = 300, pad = 10, size = 2 * r + 2 * pad, lookSize = 48, edge = 0.94 // beyond the edge lies the lip, often with a painted line
    static let sides = [84.0, 118, 165, 232] // from a small mark to a figure that fills a third of the cup
    private static let centre = Double(r + pad), rim = Double(r)
    private static func nearest(_ v: Double) -> Int { Int((v + 0.5).rounded(.down)) } // as JavaScript rounds

    /// The picture in one shade, each colour weighed.
    private static func shade(_ p: [UInt8], _ red: Double, _ green: Double, _ blue: Double) -> [Float] {
        var out = [Float](repeating: 0, count: p.count / 4)
        for i in out.indices {
            let warm: Double = red * Double(p[4 * i]) + green * Double(p[4 * i + 1])
            out[i] = Float(warm + blue * Double(p[4 * i + 2]))
        }
        return out
    }

    // MARK: small image tools

    static func boxBlur(_ src: [Float], _ w: Int, _ h: Int, _ radius: Int) -> [Float] {
        var across = [Float](repeating: 0, count: w * h), out = across
        let n = Double(2 * radius + 1)
        src.withUnsafeBufferPointer { s in across.withUnsafeMutableBufferPointer { a in out.withUnsafeMutableBufferPointer { o in
            for y in 0..<h {
                var sum = 0.0; let row = y * w
                for i in -radius...radius { sum += Double(s[row + min(w - 1, max(0, i))]) }
                for x in 0..<w { a[row + x] = Float(sum / n); sum += Double(s[row + min(w - 1, x + radius + 1)]) - Double(s[row + max(0, x - radius)]) }
            }
            for x in 0..<w {
                var sum = 0.0
                for i in -radius...radius { sum += Double(a[min(h - 1, max(0, i)) * w + x]) }
                for y in 0..<h { o[y * w + x] = Float(sum / n); sum += Double(a[min(h - 1, y + radius + 1) * w + x]) - Double(a[max(0, y - radius) * w + x]) }
            }
        } } }
        return out
    }

    /// Gaussian blur. Exact kernel when small, three box blurs when large.
    static func blur(_ src: [Float], _ w: Int, _ h: Int, _ sigma: Double) -> [Float] {
        if sigma < 0.3 { return src }
        if sigma > 6 {
            let r = max(1, nearest(((4 * sigma * sigma + 1).squareRoot() - 1) / 2))
            return boxBlur(boxBlur(boxBlur(src, w, h, r), w, h, r), w, h, r)
        }
        let r = Int((3 * sigma).rounded(.up)), k = (0...(2 * r)).map { exp(-Double(($0 - r) * ($0 - r)) / (2 * sigma * sigma)) }, total = k.reduce(0, +)
        func pass(_ a: [Float], _ dx: Int, _ dy: Int) -> [Float] {
            var out = [Float](repeating: 0, count: w * h)
            a.withUnsafeBufferPointer { a in out.withUnsafeMutableBufferPointer { o in k.withUnsafeBufferPointer { k in
                for y in 0..<h { for x in 0..<w {
                    var v = 0.0
                    for i in -r...r { v += k[i + r] * Double(a[min(h - 1, max(0, y + i * dy)) * w + min(w - 1, max(0, x + i * dx))]) }
                    o[y * w + x] = Float(v / total)
                } }
            } } }
            return out
        }
        return pass(pass(src, 1, 0), 0, 1)
    }

    // MARK: 1. the cup

    /// The warm dark brown of coffee on china.
    private static func brown(_ p: [UInt8], _ i: Int) -> Bool {
        let red = Double(p[i]), green = Double(p[i + 1]), blue = Double(p[i + 2])
        return red > green * 1.12 && green > blue * 1.05 && green > red * 0.38 && red + green + blue < 450
    }

    private struct Edge { let x, y, gx, gy, m: Double }
    /// Which of 72 directions around a centre hold an edge, for each distance, in the order they were met.
    private struct Around {
        var order: [Int] = [], low: [UInt64], high: [UInt64]
        init(_ n: Int) { low = .init(repeating: 0, count: n + 2); high = low }
        mutating func add(_ band: Int, _ part: Int) {
            if low[band] == 0 && high[band] == 0 { order.append(band) }
            if part < 36 { low[band] |= 1 << UInt64(part) } else { high[band] |= 1 << UInt64(part - 36) }
        }
        func count(_ band: Int) -> Int { low[band].nonzeroBitCount + high[band].nonzeroBitCount }
        func wide(_ band: Int) -> Int { (low[band] | low[band + 1]).nonzeroBitCount + (high[band] | high[band + 1]).nonzeroBitCount }
    }
    private static func part(_ ex: Double, _ ey: Double) -> Int { Int(((atan2(ey, ex) / .pi + 1) * 36).rounded(.down)) % 72 }

    /// The rim as a circle, in pixels of the picture given. rgba best about 240 px wide.
    static func findCup(_ rgba: [UInt8], _ w: Int, _ h: Int) -> Circle {
        let grey = blur(shade(rgba, 0.3, 0.5, 0.2), w, h, 1.4)
        let short = Double(min(w, h)), rMin = nearest(short * 0.2), rMax = nearest(short * 0.62)
        var edges: [Edge] = []
        for y in 1..<(h - 1) { for x in 1..<(w - 1) {
            let gx = Double(grey[y * w + x + 1]) - Double(grey[y * w + x - 1]), gy = Double(grey[(y + 1) * w + x]) - Double(grey[(y - 1) * w + x]), m = hypot(gx, gy)
            if m > 5 { edges.append(Edge(x: Double(x), y: Double(y), gx: gx / m, gy: gy / m, m: m)) }
        } }
        let none = Circle(x: Double(w) / 2, y: Double(h) / 2, r: short * 0.42, sure: 0)
        if edges.isEmpty { return none }
        let strong = edges.map(\.m).sorted(by: >)[min(edges.count - 1, Int(Double(w * h) * 0.16))]
        let kept = edges.filter { $0.m >= strong }
        var votes = [Double](repeating: 0, count: w * h)
        // The china is brighter than what lies around it, so the centre is where the edge brightens.
        for e in kept { for r in rMin...rMax {
            let cx = nearest(e.x + e.gx * Double(r)), cy = nearest(e.y + e.gy * Double(r))
            if cx >= 0 && cy >= 0 && cx < w && cy < h { votes[cy * w + cx] = Double(Float(votes[cy * w + cx] + 1 / Double(r))) }
        } }
        let smooth = blur(votes.map { Float($0) }, w, h, max(2, short / 50))
        var centres: [(Int, Int)] = []
        for i in smooth.indices.sorted(by: { smooth[$0] != smooth[$1] ? smooth[$0] > smooth[$1] : $0 < $1 }).prefix(400) {
            let x = i % w, y = i / w
            if centres.allSatisfy({ hypot(Double($0.0 - x), Double($0.1 - y)) > short / 30 }) { centres.append((x, y)) }
            if centres.count == 8 { break }
        }
        var tries: [Circle] = [], best: Circle?
        for (cx, cy) in centres { for dx in stride(from: -4, through: 4, by: 2) { for dy in stride(from: -4, through: 4, by: 2) {
            let x0 = Double(cx + dx), y0 = Double(cy + dy); var around = Around(rMax / 3 + 2)
            for e in kept {
                let ex = x0 - e.x, ey = y0 - e.y, d = hypot(ex, ey)
                if d < Double(rMin) || d > Double(rMax) || (ex * e.gx + ey * e.gy) / d < 0.85 { continue }
                around.add(nearest(d / 3), part(ex, ey))
            }
            for band in around.order { tries.append(Circle(x: x0, y: y0, r: (Double(band) + 0.5) * 3, sure: Double(around.wide(band)) / 72)) }
        } } }
        let most = tries.map(\.sure).max() ?? 0
        // Of the circles seen almost as completely as the best one, the largest is the rim; the inner ones are grounds.
        for t in tries where t.sure >= most * 0.82 { if best == nil || t.r * (0.6 + t.sure) > best!.r * (0.6 + best!.sure) { best = t } }
        guard var best, most > 0.35 else { return none }
        // On a saucer the largest circle is the saucer. Then the ring between it and the cup holds almost no coffee.
        func coffee(_ c: Circle, _ from: Double, _ to: Double) -> Double {
            var n = 0.0, found = 0.0
            for y in 0..<h { for x in 0..<w {
                let d = hypot(Double(x) - c.x, Double(y) - c.y); if d < from || d > to { continue }
                n += 1; if brown(rgba, 4 * (y * w + x)) { found += 1 }
            } }
            return n > 0 ? found / n : 0
        }
        var inner: [Circle] = []
        for dx in stride(from: -8.0, through: 8, by: 2) { for dy in stride(from: -8.0, through: 8, by: 2) {
            let cx = best.x + dx, cy = best.y + dy; var around = Around(Int(best.r * 0.75 / 2) + 2)
            for e in edges { // here the edge may go either way: a cup on a white saucer is darker than what surrounds it
                let ex = cx - e.x, ey = cy - e.y, d = hypot(ex, ey)
                if d < best.r * 0.4 || d > best.r * 0.75 || abs(ex * e.gx + ey * e.gy) / d < 0.85 { continue }
                around.add(nearest(d / 2), part(ex, ey))
            }
            for band in around.order where around.count(band) > 54 { inner.append(Circle(x: cx, y: cy, r: Double(band * 2 + 1), sure: Double(around.count(band)) / 72)) }
        } }
        let cups = stable(inner) { $0.sure > $1.sure }.prefix(40).filter { coffee($0, $0.r * 1.06, best.r * 0.95) < 0.04 && coffee($0, 0, $0.r * 0.95) > 0.15 }
        if let cup = stable(Array(cups), { $0.sure != $1.sure ? $0.sure > $1.sure : $0.r < $1.r }).first { best = cup }
        return best
    }

    /// A sort that keeps the order of equals, as JavaScript does.
    private static func stable<T>(_ list: [T], _ before: (T, T) -> Bool) -> [T] {
        list.enumerated().sorted { before($0.element, $1.element) || (!before($1.element, $0.element) && $0.offset < $1.offset) }.map(\.element)
    }

    // MARK: 2. grounds and china

    /// What the picture inside the rim is like. rgba: size x size, cup centred at radius r.
    static func quality(_ rgba: [UInt8]) -> (light: Double, sharpness: Double, coffee: Double) {
        var lights: [Float] = [], steps: [Float] = [], coffee = 0.0
        let grey = shade(rgba, 0.3, 0.59, 0.11)
        let fine = blur(grey, size, size, 1), coarse = blur(grey, size, size, 4) // what lies between them is detail the eye needs; camera noise is finer
        for y in 1..<(size - 1) { for x in 1..<(size - 1) {
            if hypot(Double(x) - centre, Double(y) - centre) > rim * 0.9 { continue }
            let i = y * size + x; lights.append(grey[i]); steps.append(abs(fine[i] - coarse[i]))
            if brown(rgba, 4 * i) { coffee += 1 }
        } }
        lights.sort(); steps.sort()
        func at(_ list: [Float], _ q: Double) -> Double { Double(list[Int(q * Double(list.count - 1))]) }
        return (at(lights, 0.9), 100 * at(steps, 0.98) / max(1, at(lights, 0.95) - at(lights, 0.05)), coffee / Double(lights.count))
    }

    /// Why this photo cannot be read, or nil. limits: [scan] in config.toml.
    static func problem(_ rgba: [UInt8], _ limits: PhotoLimits) -> PhotoProblem? {
        let q = quality(rgba)
        return q.light < limits.min_light ? .dark : q.coffee < limits.min_coffee ? .nothing : q.sharpness < limits.min_sharpness ? .blurry : nil
    }

    /// Returns 1 for grounds, 0 for china, evened out for shadows.
    static func groundMap(_ rgba: [UInt8]) -> [Float] {
        let n = size * size
        var light = shade(rgba, 0.3, 0.4, 0.6) // coffee is dark and has little blue
        let inside = (0..<n).map { Float(hypot(Double($0 % size) - centre, Double($0 / size) - centre) / rim < edge ? 1 : 0) }
        var total = 0.0
        func hist(_ scale: Double) -> [Double] {
            var b = [Double](repeating: 0, count: 400); total = 0
            for i in 0..<n where inside[i] > 0 { b[min(399, max(0, Int((Double(light[i]) * scale).rounded(.down))))] += 1; total += 1 }
            return b
        }
        let all = hist(1)
        func at(_ q: Double) -> Double { var s = 0.0; for i in 0..<400 { s += all[i]; if s >= q * total { return Double(i) } }; return 399 }
        let hi = at(0.98), lo = min(at(0.02), hi - 40) // on an almost clean cup, the shades of the china are not grounds
        for i in 0..<n { light[i] = Float(min(1, max(0, (Double(light[i]) - lo) / (hi - lo)))) }
        let b = hist(255)
        var sum = 0.0, low = 0.0, count = 0.0, best = -1.0, cut = 0.5
        for i in 0..<256 { sum += Double(i) * b[i] }
        for i in 0..<256 { // Otsu: the level that best splits dark from light
            count += b[i]; low += Double(i) * b[i]
            if count == 0 || count == total { continue }
            let gap = low / count - (sum - low) / (total - count), v = count * (total - count) * gap * gap
            if v > best { best = v; cut = Double(i) / 255 }
        }
        let weighted = blur((0..<n).map { light[$0] * inside[$0] }, size, size, rim * 0.13), weight = blur(inside, size, size, rim * 0.13)
        var out = [Float](repeating: 0, count: n)
        for i in 0..<n where inside[i] > 0 {
            let around: Double = Double(weighted[i]) / max(Double(weight[i]), 1e-3), level: Double = 0.5 * cut + 0.5 * around - 0.015
            out[i] = Float(1 / (1 + exp((Double(light[i]) - level) * 22)))
        }
        return out
    }

    /// One spot as a small square picture, softened the way squinting does. flip: look at the white gaps instead.
    /// Returns false when no figure can be there: a dark figure needs china around it, a white one needs grounds.
    @discardableResult
    static func look(_ soft: [Float], _ x: Double, _ y: Double, _ side: Double, _ angle: Double, _ flip: Bool, _ out: inout [Float]) -> Bool {
        let step = side / Double(lookSize), a = angle * .pi / 180, c = cos(a) * step, s = sin(a) * step, n = Double(lookSize * lookSize), reach = rim * edge
        var mean = 0.0, sq = 0.0, within = 0.0, grounds = 0.0
        soft.withUnsafeBufferPointer { soft in out.withUnsafeMutableBufferPointer { out in
            func g(_ xx: Int, _ yy: Int) -> Double { xx < 0 || yy < 0 || xx >= size || yy >= size ? 0 : Double(soft[yy * size + xx]) }
            for v in 0..<lookSize { for u in 0..<lookSize {
                let du = Double(u - 24), dv = Double(v - 24), px = x + c * du - s * dv, py = y + s * du + c * dv
                let fx0 = px.rounded(.down), fy0 = py.rounded(.down), x0 = Int(fx0), y0 = Int(fy0), fx = px - fx0, fy = py - fy0
                var p = 0.0
                if hypot(px - centre, py - centre) < reach {
                    let top = (1 - fx) * g(x0, y0) + fx * g(x0 + 1, y0), bottom = (1 - fx) * g(x0, y0 + 1) + fx * g(x0 + 1, y0 + 1)
                    p = (1 - fy) * top + fy * bottom
                    within += 1; grounds += p; if flip { p = 1 - p }
                }
                out[v * lookSize + u] = Float(p); mean += p; sq += p * p
            } }
            mean /= n
            let spread = max(0, sq / n - mean * mean).squareRoot()
            for i in 0..<(lookSize * lookSize) { out[i] = Float((Double(out[i]) - mean) / (spread + 0.05)) }
            sq = spread
        } }
        let share = grounds / max(within, 1)
        return within > n * 0.8 && sq > 0.08 && (flip ? share > 0.45 : share > 0.04 && share < 0.75)
    }

    // MARK: 3. the network: four small convolution layers and two dense ones

    struct Net {
        let names: [String]; fileprivate let values: [String: [Float]]
        private struct About: Decodable { struct Layer: Decodable { let key: String; let shape: [Int]; let scale: Double }; let names: [String]; let layers: [Layer] }
        init(bytes: Data, about: Data) throws {
            let about = try JSONDecoder().decode(About.self, from: about), raw = [UInt8](bytes)
            var all: [String: [Float]] = [:], at = 0
            for l in about.layers {
                let n = l.shape.reduce(1, *); guard at + n <= raw.count else { throw CocoaError(.fileReadCorruptFile) }
                all[l.key] = raw[at..<(at + n)].map { Float(Double(Int8(bitPattern: $0)) * l.scale) }; at += n
            }
            names = about.names; values = all
        }
    }

    /// 3x3 convolution, relu, then the largest of each 2x2. Channels are kept together, so the inner loop runs straight through memory.
    private static func layer(_ input: [Float], _ size: Int, _ inCh: Int, _ kernel: [Float], _ bias: [Float]) -> [Float] {
        let outCh = bias.count, half = size / 2
        var out = [Float](repeating: 0, count: half * half * outCh), acc = [Float](repeating: 0, count: outCh) // out starts at 0: this is the relu too
        input.withUnsafeBufferPointer { input in kernel.withUnsafeBufferPointer { kernel in bias.withUnsafeBufferPointer { bias in
            out.withUnsafeMutableBufferPointer { out in acc.withUnsafeMutableBufferPointer { acc in
                for y in 0..<size { for x in 0..<size {
                    for o in 0..<outCh { acc[o] = bias[o] }
                    for ky in 0..<3 {
                        let iy = y + ky - 1; if iy < 0 || iy >= size { continue }
                        for kx in 0..<3 {
                            let ix = x + kx - 1; if ix < 0 || ix >= size { continue }
                            let from = (iy * size + ix) * inCh, ker = (ky * 3 + kx) * inCh * outCh
                            for i in 0..<inCh {
                                let v = input[from + i]; if v == 0 { continue }
                                let k = kernel.baseAddress! + ker + i * outCh
                                for o in 0..<outCh { acc[o] += v * k[o] }
                            }
                        }
                    }
                    let to = ((y >> 1) * half + (x >> 1)) * outCh
                    for o in 0..<outCh where acc[o] > out[to + o] { out[to + o] = acc[o] }
                } }
            } }
        } } }
        return out
    }

    private static func dense(_ input: [Float], _ weights: [Float], _ bias: [Float]) -> [Float] {
        let n = bias.count; var out = bias
        weights.withUnsafeBufferPointer { weights in out.withUnsafeMutableBufferPointer { out in
            for (i, v) in input.enumerated() where v != 0 { for o in 0..<n { out[o] += v * weights[i * n + o] } }
        } }
        return out
    }

    /// How much one spot resembles each figure. The last number is "nothing". They add up to 1.
    static func name(_ net: Net, _ picture: [Float]) -> [Double] {
        var x = picture, size = lookSize, ch = 1; let v = net.values
        for i in 0..<4 { let b = v["b\(i)"]!; x = layer(x, size, ch, v["c\(i)"]!, b); size /= 2; ch = b.count }
        x = dense(x, v["d0"]!, v["e0"]!).map { max(0, $0) }
        x = dense(x, v["d1"]!, v["e1"]!)
        let top = x.max()!, e = x.map { exp(Double($0 - top)) }, sum = e.reduce(0, +)
        return e.map { $0 / sum }
    }

    // MARK: 4. going over the whole cup

    static func spots() -> [Spot] {
        var out: [Spot] = []
        for side in sides {
            let step = side * 0.32, reach = rim * edge - side * 0.36
            var y = centre - reach
            while y <= centre + reach {
                var x = centre - reach
                while x <= centre + reach {
                    let d = hypot(x - centre, y - centre)
                    if d <= reach {
                        let outward = atan2(x - centre, centre - y) * 180 / .pi // the angle at which "up" points to the rim
                        out.append(Spot(x: x, y: y, side: side, angle: 0, flip: false))
                        if d > rim * 0.35 && abs(outward) > 25 { out.append(Spot(x: x, y: y, side: side, angle: outward, flip: false)) }
                    }
                    x += step
                }
                y += step
            }
        }
        return out
    }

    typealias Soft = [Double: [Float]]
    static func softened(_ map: [Float]) -> Soft { Dictionary(uniqueKeysWithValues: sides.map { ($0, blur(map, size, size, 0.55 * $0 / Double(lookSize))) }) }

    /// Looks at every spot, on all cores. tick gets the share done, from any thread.
    static func scan(_ net: Net, _ soft: Soft, tick: @escaping (Double) -> Void = { _ in }) -> [Spot] {
        let all = spots(), lock = NSLock(); var found = [[Spot]](repeating: [], count: all.count), done = 0
        DispatchQueue.concurrentPerform(iterations: all.count) { i in
            let spot = all[i]; var here: [Spot] = [], picture = [Float](repeating: 0, count: lookSize * lookSize)
            for flip in [false, true] where look(soft[spot.side]!, spot.x, spot.y, spot.side, spot.angle, flip, &picture) {
                let p = name(net, picture), best = p.dropLast().max()!
                if best > 0.03 { var s = spot; s.flip = flip; s.first = best; here.append(s) }
            }
            lock.lock(); found[i] = here; done += 1; let now = done; lock.unlock()
            if now % 20 == 0 { tick(Double(now) / Double(all.count)) }
        }
        return found.flatMap { $0 }
    }

    private static let nudges = [(0.0, 0.0, 1.0), (0.07, 0, 1), (-0.07, 0, 1), (0, 0.07, 1), (0, -0.07, 1), (0, 0, 1.12), (0, 0, 0.9)]

    /// A real likeness survives a small nudge, an accident does not: average over a few of them.
    static func lookTwice(_ net: Net, _ soft: Soft, _ spot: Spot) -> Spot {
        let near = sides.dropFirst().reduce(sides[0]) { abs(log($1 / spot.side)) < abs(log($0 / spot.side)) ? $1 : $0 }
        var picture = [Float](repeating: 0, count: lookSize * lookSize), sum = [Double](repeating: 0, count: net.names.count + 1)
        for (dx, dy, zoom) in nudges {
            look(soft[near]!, spot.x + dx * spot.side, spot.y + dy * spot.side, spot.side * zoom, spot.angle, spot.flip, &picture)
            for (i, v) in name(net, picture).enumerated() { sum[i] += v / Double(nudges.count) }
        }
        let order = stable(Array(net.names.indices)) { sum[$0] > sum[$1] }.prefix(3)
        var s = spot; s.likeness = sum[order.first!]; s.candidates = order.map { Candidate(symbol: net.names[$0], likeness: sum[$0]) }
        return s
    }

    private static func disc(_ r: Int) -> [Int] { (-r...r).flatMap { y in (-r...r).compactMap { x in x * x + y * y <= r * r + 1 ? y * size + x : nil } } }
    private static func every(_ m: [UInt8], _ o: [Int]) -> [UInt8] {
        var out = [UInt8](repeating: 0, count: m.count)
        m.withUnsafeBufferPointer { m in out.withUnsafeMutableBufferPointer { out in for i in 0..<m.count where m[i] > 0 && o.allSatisfy({ m[i + $0] > 0 }) { out[i] = 1 } } }
        return out
    }
    private static func any(_ m: [UInt8], _ o: [Int]) -> [UInt8] {
        var out = [UInt8](repeating: 0, count: m.count)
        m.withUnsafeBufferPointer { m in out.withUnsafeMutableBufferPointer { out in for i in 0..<m.count where m[i] > 0 { for k in o { out[i + k] = 1 } } } }
        return out
    }

    /// Marks that stand out whatever they resemble: gaps among dense grounds and grounds on open china, thick and large first.
    static func standouts(_ map: [Float]) -> [Spot] {
        let n = size * size, dark = map.map { Float($0 > 0.5 ? 1 : 0) }, near = boxBlur(dark, size, size, 19), wide = boxBlur(dark, size, size, 60)
        var found: [Spot] = []
        for flip in [true, false] {
            var mask = [UInt8](repeating: 0, count: n)
            for i in 0..<n where hypot(Double(i % size) - centre, Double(i / size) - centre) < rim * edge {
                if flip ? dark[i] == 0 && near[i] > 0.35 && wide[i] > 0.35 : dark[i] > 0 && (near[i] < 0.35 || wide[i] < 0.22) { mask[i] = 1 }
            }
            mask = flip ? any(every(mask, disc(2)), disc(4)) : every(any(mask, disc(3)), disc(3))
            var deep = [Int](repeating: 0, count: n), m = mask, d = 1 // how many times a pixel survives peeling: the thickness
            while d < 40 && m.contains(1) { for i in 0..<n where m[i] > 0 { deep[i] = d }; m = every(m, disc(1)); d += 1 }
            var seen = [Bool](repeating: false, count: n)
            for i in 0..<n where mask[i] > 0 && !seen[i] {
                var todo = [i], area = 0, thick = 0, x0 = size, x1 = 0, y0 = size, y1 = 0; seen[i] = true
                while let j = todo.popLast() {
                    let x = j % size, y = j / size; area += 1; thick = max(thick, deep[j])
                    x0 = min(x0, x); x1 = max(x1, x); y0 = min(y0, y); y1 = max(y1, y)
                    for k in [-1, 1, -size, size] where mask[j + k] > 0 && !seen[j + k] { seen[j + k] = true; todo.append(j + k) }
                }
                let length = Double(max(x1 - x0, y1 - y0))
                if area > 80 && length < rim * 0.9 {
                    found.append(Spot(x: Double(x0 + x1) / 2, y: Double(y0 + y1) / 2, side: min(250, max(70, length * 1.3)), angle: 0, flip: flip, stands: Double(area).squareRoot() * Double(thick)))
                }
            }
        }
        return Array(stable(found) { $0.stands > $1.stands }.prefix(20))
    }

    private static func apart(_ a: Spot, _ b: Spot) -> Double { hypot(a.x - b.x, a.y - b.y) / max(a.side, b.side) }

    /// Up to `most` marks worth asking about, away from the figures already named, each with the three names it is nearest to.
    static func wonder(_ net: Net, _ map: [Float], _ soft: Soft, _ named: [Spot], _ most: Int) -> [Spot] {
        var out: [Spot] = []
        for s in standouts(map) {
            if out.count >= most { break }
            if (named + out).contains(where: { apart($0, s) < 0.55 }) { continue }
            let outward = hypot(s.x - centre, s.y - centre) > rim * 0.35 ? atan2(s.x - centre, centre - s.y) * 180 / .pi : 0
            let looks = (outward == 0 ? [0] : [0, outward]).map { angle -> Spot in var t = s; t.angle = angle; return lookTwice(net, soft, t) }
            out.append(stable(looks) { $0.likeness > $1.likeness }[0])
        }
        return out
    }

    /// The best few that do not lie on top of each other.
    static func choose(_ net: Net, _ soft: Soft, _ found: [Spot], _ limit: Double, _ most: Int) -> [Spot] {
        var picked: [Spot] = [], kept: [Spot] = []
        for s in stable(found, { $0.first > $1.first }) {
            if picked.filter({ apart($0, s) < 0.55 }).count >= 3 { continue }
            picked.append(s); if picked.count == 40 { break }
        }
        var firm = picked; let lock = NSLock()
        DispatchQueue.concurrentPerform(iterations: picked.count) { i in let s = lookTwice(net, soft, picked[i]); lock.lock(); firm[i] = s; lock.unlock() }
        func first(_ s: Spot) -> String { s.candidates[0].symbol }
        for s in stable(firm, { $0.likeness > $1.likeness }) where s.likeness >= limit && kept.count < most {
            if kept.contains(where: { apart($0, s) < (first($0) == first(s) ? 1 : 0.55) }) || kept.filter({ first($0) == first(s) }).count >= 2 { continue } // the same name twice side by side is one figure
            kept.append(s)
        }
        return kept
    }

    // MARK: 5. where it sits

    /// handle: direction of the handle in degrees, 0 = up in the photo, clockwise. Clock positions put the handle at 6.
    static func place(_ x: Double, _ y: Double, _ handle: Double) -> Place {
        let d = hypot(x - centre, y - centre) / rim
        if d < 0.35 { return Place(zone: "bottom", clock: nil) }
        let turn = (atan2(x - centre, centre - y) * 180 / .pi - handle + 180 + 720).truncatingRemainder(dividingBy: 360)
        let hour = nearest(turn / 30) % 12, clock = hour == 0 ? 12 : hour
        return Place(zone: (5...7).contains(clock) ? "handle" : d > 0.78 ? "rim" : "walls", clock: clock)
    }

    /// Which way a pointed figure points, as somebody holding the cup sees it.
    static func features(_ symbol: String, _ angle: Double) -> [String] {
        let a = (angle.truncatingRemainder(dividingBy: 360) + 360).truncatingRemainder(dividingBy: 360)
        let way = a < 45 || a > 315 ? "points_up" : a > 135 && a < 225 ? "points_down" : "points_sideways"
        switch symbol {
        case "arrow": return [way]
        case "triangle": return way == "points_sideways" ? [] : [way]
        case "line": return ["straight"]
        case "cross": return ["upright"]
        default: return []
        }
    }

    static func sizeWord(_ side: Double) -> String { side < 100 ? "small" : side < 150 ? "medium" : "large" }
}
