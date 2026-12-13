import UIKit
import CoreImage
import CoreText

final class RepostiumCardRenderer {

    static let outW: CGFloat = 1080
    static let outH: CGFloat = 1920
    static let boxSliceTop: CGFloat = 1400
    static let boxSliceHeight: CGFloat = outH - boxSliceTop // 520px

    private static let tabTextX1: CGFloat = 118
    private static let tabTextX2: CGFloat = 237
    private static let tabY1: CGFloat = 1459
    private static let tabY2: CGFloat = 1495

    private static let textX1: CGFloat = 88
    private static let textX2: CGFloat = 992
    private static let textY1: CGFloat = 1516
    private static let textY2: CGFloat = 1744
    private static let maxLines: Int = 5

    private lazy var titleCGFont: CGFont? = loadBundledCGFont(named: "PlusJakartaSans-ExtraBold")
    private lazy var labelCGFont: CGFont? = loadBundledCGFont(named: "NotoSans-Bold")

    private lazy var baseTemplateSlice: UIImage = {
        guard let path = Bundle.main.path(forResource: "repostium_textbox", ofType: "png"),
              let raw = UIImage(contentsOfFile: path) else {
            return fallbackBlankTemplate()
        }
        let format = UIGraphicsImageRendererFormat()
        format.scale = 1.0
        format.opaque = false
        let renderer = UIGraphicsImageRenderer(size: CGSize(width: Self.outW, height: Self.boxSliceHeight), format: format)
        return renderer.image { _ in
            raw.draw(in: CGRect(x: 0, y: -Self.boxSliceTop, width: Self.outW, height: Self.outH))
        }
    }()

    private func fallbackBlankTemplate() -> UIImage {
        let format = UIGraphicsImageRendererFormat()
        format.scale = 1.0
        format.opaque = false
        return UIGraphicsImageRenderer(size: CGSize(width: Self.outW, height: Self.boxSliceHeight), format: format).image { ctx in
            UIColor(red: 254/255, green: 216/255, blue: 21/255, alpha: 1).setFill()
            ctx.fill(CGRect(x: 40, y: 60, width: Self.outW - 80, height: Self.boxSliceHeight - 100))
        }
    }

    private func loadBundledCGFont(named name: String) -> CGFont? {
        let url = Bundle.main.url(forResource: name, withExtension: "ttf", subdirectory: "fonts")
            ?? Bundle.main.url(forResource: name, withExtension: "ttf")
        guard let fontUrl = url,
              let provider = CGDataProvider(url: fontUrl as CFURL),
              let cgFont = CGFont(provider) else {
            return nil
        }
        CTFontManagerRegisterGraphicsFont(cgFont, nil)
        return cgFont
    }

    private func makeFont(cgFont: CGFont?, size: CGFloat, fallbackWeight: UIFont.Weight) -> UIFont {
        if let cg = cgFont {
            let ct = CTFontCreateWithGraphicsFont(cg, size, nil, nil)
            return ct as UIFont
        }
        return UIFont.systemFont(ofSize: size, weight: fallbackWeight)
    }

    func renderCardStripCI(text: String, sourceLabel: String) -> CIImage {
        let img = renderCardStripUI(text: text, sourceLabel: sourceLabel)
        return CIImage(image: img) ?? CIImage(color: .clear).cropped(to: CGRect(x: 0, y: 0, width: Self.outW, height: Self.boxSliceHeight))
    }

    func renderCardStripUI(text: String, sourceLabel: String) -> UIImage {
        let format = UIGraphicsImageRendererFormat()
        format.scale = 1.0
        format.opaque = false
        let renderer = UIGraphicsImageRenderer(size: CGSize(width: Self.outW, height: Self.boxSliceHeight), format: format)

        return renderer.image { _ in
            baseTemplateSlice.draw(in: CGRect(x: 0, y: 0, width: Self.outW, height: Self.boxSliceHeight))

            let yShift = -Self.boxSliceTop

            // 1. Source label in dark tab
            let src = sourceLabel.trimmingCharacters(in: .whitespacesAndNewlines)
            if !src.isEmpty {
                let maxTabW = Self.tabTextX2 - Self.tabTextX1
                var lblSize: CGFloat = 15
                var lblFont = makeFont(cgFont: labelCGFont, size: lblSize * 1.15, fallbackWeight: .bold)
                while lblSize >= 9 {
                    lblFont = makeFont(cgFont: labelCGFont, size: lblSize * 1.15, fallbackWeight: .bold)
                    let w = (src as NSString).size(withAttributes: [.font: lblFont]).width
                    if w <= maxTabW { break }
                    lblSize -= 1
                }
                var drawSrc = src
                while (drawSrc as NSString).size(withAttributes: [.font: lblFont]).width > maxTabW && drawSrc.count > 4 {
                    drawSrc = String(drawSrc.dropLast(2)) + "…"
                }
                let attrs: [NSAttributedString.Key: Any] = [
                    .font: lblFont,
                    .foregroundColor: UIColor.white
                ]
                let sz = (drawSrc as NSString).size(withAttributes: attrs)
                let tx = Self.tabTextX1 + max(0, (maxTabW - sz.width) / 2.0)
                let tabCenterY = ((Self.tabY1 + Self.tabY2) / 2.0) + yShift
                let ty = tabCenterY - sz.height / 2.0
                (drawSrc as NSString).draw(at: CGPoint(x: tx, y: ty), withAttributes: attrs)
            }

            // 2. Centered ALL-CAPS text inside yellow box
            let titleUp = text.trimmingCharacters(in: .whitespacesAndNewlines).uppercased()
            if !titleUp.isEmpty {
                let innerW = Self.textX2 - Self.textX1
                let innerH = Self.textY2 - Self.textY1
                let paragraph = NSMutableParagraphStyle()
                paragraph.alignment = .center
                paragraph.lineHeightMultiple = 1.08

                var chosenAttrs: [NSAttributedString.Key: Any] = [:]
                var chosenHeight: CGFloat = innerH

                for sizePt in stride(from: 60, through: 24, by: -1) {
                    let f = makeFont(cgFont: titleCGFont, size: CGFloat(sizePt) * 1.12, fallbackWeight: .heavy)
                    let attrs: [NSAttributedString.Key: Any] = [
                        .font: f,
                        .foregroundColor: UIColor(red: 11/255, green: 13/255, blue: 17/255, alpha: 1),
                        .paragraphStyle: paragraph
                    ]
                    let bounding = (titleUp as NSString).boundingRect(
                        with: CGSize(width: innerW, height: .greatestFiniteMagnitude),
                        options: [.usesLineFragmentOrigin, .usesFontLeading],
                        attributes: attrs,
                        context: nil
                    )
                    let estLines = Int(ceil(bounding.height / max(1, f.lineHeight * 1.08)))
                    if estLines <= Self.maxLines && bounding.height <= innerH {
                        chosenAttrs = attrs
                        chosenHeight = bounding.height
                        break
                    }
                }

                if chosenAttrs.isEmpty {
                    let f = makeFont(cgFont: titleCGFont, size: 24, fallbackWeight: .heavy)
                    chosenAttrs = [
                        .font: f,
                        .foregroundColor: UIColor(red: 11/255, green: 13/255, blue: 17/255, alpha: 1),
                        .paragraphStyle: paragraph
                    ]
                    chosenHeight = (titleUp as NSString).boundingRect(
                        with: CGSize(width: innerW, height: .greatestFiniteMagnitude),
                        options: [.usesLineFragmentOrigin, .usesFontLeading],
                        attributes: chosenAttrs,
                        context: nil
                    ).height
                }

                let topY = (Self.textY1 + yShift) + max(0, (innerH - chosenHeight) / 2.0)
                let drawRect = CGRect(x: Self.textX1, y: topY, width: innerW, height: ceil(chosenHeight) + 8)
                (titleUp as NSString).draw(with: drawRect, options: [.usesLineFragmentOrigin, .usesFontLeading], attributes: chosenAttrs, context: nil)
            }
        }
    }
}
