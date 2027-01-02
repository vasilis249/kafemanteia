import UIKit

/// Turns a photo into the plain pixels that See works on. Everything happens in memory.
enum Photo {
    static let smallest = 400.0, longest = 1600.0

    /// The photo the right way up, at most 1600 pixels long.
    static func upright(_ image: UIImage) -> UIImage? {
        let w = image.size.width * image.scale, h = image.size.height * image.scale
        guard min(w, h) >= smallest else { return nil }
        let k = min(1, longest / max(w, h)), size = CGSize(width: (w * k).rounded(), height: (h * k).rounded()), format = UIGraphicsImageRendererFormat()
        format.scale = 1; format.opaque = true; format.preferredRange = .standard
        return UIGraphicsImageRenderer(size: size, format: format).image { c in
            c.cgContext.interpolationQuality = .high
            image.draw(in: CGRect(origin: .zero, size: size))
        }
    }

    /// Draws so that the point `from` of the picture lands on `to`, enlarged k times. Returns rows from the top, four bytes a pixel.
    static func pixels(_ image: CGImage, width: Int, height: Int, k: Double, from: CGPoint = .zero, to: CGPoint = .zero) -> [UInt8]? {
        var out = [UInt8](repeating: 0, count: width * height * 4)
        let w = Double(image.width) * k, h = Double(image.height) * k
        let drawn = out.withUnsafeMutableBytes { bytes -> Bool in
            guard let c = CGContext(data: bytes.baseAddress, width: width, height: height, bitsPerComponent: 8, bytesPerRow: width * 4, space: CGColorSpace(name: CGColorSpace.sRGB)!,
                                    bitmapInfo: CGImageAlphaInfo.premultipliedLast.rawValue | CGBitmapInfo.byteOrder32Big.rawValue) else { return false }
            c.interpolationQuality = .high
            c.draw(image, in: CGRect(x: to.x - from.x * k, y: Double(height) - (to.y - from.y * k) - h, width: w, height: h)) // Core Graphics counts from the bottom
            return true
        }
        return drawn ? out : nil
    }

    static func image(_ rgba: [UInt8], _ width: Int, _ height: Int) -> UIImage? {
        guard let data = CGDataProvider(data: Data(rgba) as CFData), let cg = CGImage(width: width, height: height, bitsPerComponent: 8, bitsPerPixel: 32, bytesPerRow: width * 4, space: CGColorSpace(name: CGColorSpace.sRGB)!,
            bitmapInfo: CGBitmapInfo(rawValue: CGImageAlphaInfo.noneSkipLast.rawValue | CGBitmapInfo.byteOrder32Big.rawValue), provider: data, decode: nil, shouldInterpolate: true, intent: .defaultIntent) else { return nil }
        return UIImage(cgImage: cg)
    }

    static func findCup(_ image: CGImage) -> Circle {
        let s = 240 / Double(max(image.width, image.height)), w = Int((Double(image.width) * s).rounded()), h = Int((Double(image.height) * s).rounded())
        guard let small = pixels(image, width: w, height: h, k: s) else { return Circle(x: Double(image.width) / 2, y: Double(image.height) / 2, r: Double(min(image.width, image.height)) * 0.42, sure: 0) }
        let c = See.findCup(small, w, h)
        return Circle(x: c.x / s, y: c.y / s, r: c.r / s, sure: c.sure)
    }

    /// The inside of the cup, always the same size, with the rim at radius See.r.
    static func cup(_ image: CGImage, _ circle: Circle) -> [UInt8]? {
        let middle = Double(See.r + See.pad)
        return pixels(image, width: See.size, height: See.size, k: Double(See.r) / circle.r, from: CGPoint(x: circle.x, y: circle.y), to: CGPoint(x: middle, y: middle))
    }
}
