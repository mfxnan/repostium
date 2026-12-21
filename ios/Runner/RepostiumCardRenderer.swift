import UIKit
import CoreImage
import CoreText

final class RepostiumCardRenderer {

    static let outW: CGFloat = 1080
    static let outH: CGFloat = 1920
    static let boxSliceTop: CGFloat = 1400
    static let boxSliceHeight: CGFloat = outH - boxSliceTop // 520px

    private static let tabTextX1: CGFloat = 142
    private static let tabTextX2: CGFloat = 256
    private static let tabY1: CGFloat = 1469
    private static let tabY2: CGFloat = 1502

    private static let textX1: CGFloat = 104
    private static let textX2: CGFloat = 976
    private static let textY1: CGFloat = 1518
    private static let textY2: CGFloat = 1738
    private static let maxLines: Int = 5

    private lazy var titleCGFont: CGFont? = loadBundledCGFont(named: "PlusJakartaSans-ExtraBold")
    private lazy var labelCGFont: CGFont? = loadBundledCGFont(named: "NotoSans-Bold")
    private var titleFontCache: [String: CGFont] = [:]

    private func resolveTitleCGFont(for key: String) -> CGFont? {
        let k = key.trimmingCharacters(in: .whitespacesAndNewlines).lowercased()
        if k.isEmpty || k == "default" { return titleCGFont }
        if let cached = titleFontCache[k] { return cached }
        let name: String
        switch k {
        case "steady": name = "SteadyCapCut-Black"
        case "bebas": name = "BebasNeue-Regular"
        case "anton": name = "Anton-Regular"
        case "oswald": name = "Oswald-Bold"
        case "archivo": name = "ArchivoBlack-Regular"
        case "spartan": name = "LeagueSpartan-Bold"
        case "montserrat": name = "Montserrat-SemiBold"
        case "montserrat_bold": name = "Montserrat-Bold"
        case "sora": name = "Sora-Bold"
        case "space": name = "SpaceGrotesk-Bold"
        case "barlow": name = "BarlowCondensed-Bold"
        case "playfair": name = "PlayfairDisplay-Bold"
        case "inter": name = "Inter-Bold"
        case "inter_reg": name = "Inter-Regular"
        default: return titleCGFont
        }
        if let loaded = loadBundledCGFont(named: name) {
            titleFontCache[k] = loaded
            return loaded
        }
        return titleCGFont
    }

    private lazy var baseTemplateFull: UIImage = {
        let path = Bundle.main.path(forResource: "repostium_textbox", ofType: "png")
            ?? RepostiumNativePlugin.findFlutterAsset("repostium_textbox.png")?.path
        guard let p = path,
              let raw = UIImage(contentsOfFile: p) else {
            return fallbackBlankTemplate()
        }
        let format = UIGraphicsImageRendererFormat()
        format.scale = 1.0
        format.opaque = false
        let renderer = UIGraphicsImageRenderer(size: CGSize(width: Self.outW, height: Self.outH), format: format)
        return renderer.image { _ in
            raw.draw(in: CGRect(x: 0, y: 0, width: Self.outW, height: Self.outH))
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
            ?? RepostiumNativePlugin.findFlutterAsset("fonts/\(name).ttf")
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

    func renderCardStripCI(text: String, sourceLabel: String, banner: BannerStyle = .default) -> CIImage {
        let img = renderCardStripUI(text: text, sourceLabel: sourceLabel, banner: banner)
        return CIImage(image: img) ?? CIImage(color: .clear).cropped(to: CGRect(x: 0, y: 0, width: Self.outW, height: Self.boxSliceHeight))
    }

    private func parseHexColor(_ hex: String, alphaScale: CGFloat = 1.0, fallback: UIColor) -> UIColor {
        var s = hex.trimmingCharacters(in: .whitespacesAndNewlines).replacingOccurrences(of: "#", with: "")
        if s.count == 3 {
            s = s.map { "\($0)\($0)" }.joined()
        }
        guard s.count == 6 || s.count == 8, let val = UInt64(s, radix: 16) else {
            return fallback.withAlphaComponent(max(0, min(1, alphaScale)))
        }
        let r, g, b, a: CGFloat
        if s.count == 6 {
            r = CGFloat((val >> 16) & 0xFF) / 255.0
            g = CGFloat((val >> 8) & 0xFF) / 255.0
            b = CGFloat(val & 0xFF) / 255.0
            a = 1.0
        } else {
            r = CGFloat((val >> 24) & 0xFF) / 255.0
            g = CGFloat((val >> 16) & 0xFF) / 255.0
            b = CGFloat((val >> 8) & 0xFF) / 255.0
            a = CGFloat(val & 0xFF) / 255.0
        }
        return UIColor(red: r, green: g, blue: b, alpha: max(0, min(1, a * alphaScale)))
    }

    private func loadBannerImage(raw: String) -> UIImage? {
        let s = raw.trimmingCharacters(in: .whitespacesAndNewlines)
        if s.isEmpty { return nil }
        if s == "__app_logo__" {
            let path = Bundle.main.path(forResource: "logo", ofType: "png")
                ?? RepostiumNativePlugin.findFlutterAsset("logo.png")?.path
            if let p = path {
                return UIImage(contentsOfFile: p)
            }
            return nil
        }
        return UIImage(contentsOfFile: s)
    }

    private func drawSourceLabel(srcRaw: String, tabTextColor: UIColor, x1: CGFloat, x2: CGFloat, y1: CGFloat, y2: CGFloat) {
        let src = srcRaw.trimmingCharacters(in: .whitespacesAndNewlines)
        guard !src.isEmpty else { return }
        let maxTabW = x2 - x1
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
            .foregroundColor: tabTextColor
        ]
        let sz = (drawSrc as NSString).size(withAttributes: attrs)
        let tx = x1 + max(0, (maxTabW - sz.width) / 2.0)
        let ty = (y1 + y2) / 2.0 - sz.height / 2.0
        (drawSrc as NSString).draw(at: CGPoint(x: tx, y: ty), withAttributes: attrs)
    }

    private func drawFooterBrand(
        brandText: String,
        textColor: UIColor,
        cy: CGFloat,
        logoImg: UIImage?,
        fontSize: CGFloat = 26,
        alignRightX: CGFloat? = nil
    ) {
        let txt = brandText.trimmingCharacters(in: .whitespacesAndNewlines)
        if txt.isEmpty && logoImg == nil { return }
        let fnt = makeFont(cgFont: labelCGFont, size: fontSize * 1.05, fallbackWeight: .bold)
        let attrs: [NSAttributedString.Key: Any] = [.font: fnt, .foregroundColor: textColor]
        let sz = txt.isEmpty ? .zero : (txt as NSString).size(withAttributes: attrs)
        let logoSz: CGFloat = logoImg != nil ? 34.0 : 0.0
        let gap: CGFloat = (logoImg != nil && !txt.isEmpty) ? 10.0 : 0.0
        let totalW = logoSz + gap + sz.width
        let startX = alignRightX != nil ? (alignRightX! - totalW) : ((Self.outW - totalW) / 2.0)
        if let lg = logoImg, let cg = UIGraphicsGetCurrentContext() {
            let rect = CGRect(x: startX, y: cy - logoSz / 2.0, width: logoSz, height: logoSz)
            cg.saveGState()
            UIBezierPath(ovalIn: rect).addClip()
            lg.draw(in: rect)
            cg.restoreGState()
        }
        if !txt.isEmpty {
            (txt as NSString).draw(at: CGPoint(x: startX + logoSz + gap, y: cy - sz.height / 2.0), withAttributes: attrs)
        }
    }

    private func drawProceduralBanner(in ctx: CGContext, sourceLabel: String, banner: BannerStyle, logoImg: UIImage?) {
        let shape = banner.shape.trimmingCharacters(in: .whitespacesAndNewlines).lowercased()
        let opacity = CGFloat(max(0.35, min(1.0, banner.opacity)))
        let radius = CGFloat(max(0, min(48, banner.cornerRadius)))
        let bgColor = parseHexColor(banner.bgColor, alphaScale: opacity, fallback: UIColor(red: 254/255, green: 216/255, blue: 21/255, alpha: 1))
        let textColor = parseHexColor(banner.textColor, alphaScale: 1.0, fallback: UIColor(red: 11/255, green: 13/255, blue: 17/255, alpha: 1))
        let accentColor = parseHexColor(banner.accentColor, alphaScale: 1.0, fallback: UIColor(red: 17/255, green: 20/255, blue: 27/255, alpha: 1))
        let tabBgColor = parseHexColor(banner.tabBgColor, alphaScale: 1.0, fallback: UIColor(red: 14/255, green: 17/255, blue: 23/255, alpha: 1))
        let tabTextColor = parseHexColor(banner.tabTextColor, alphaScale: 1.0, fallback: .white)
        let shadowColor = UIColor(white: 0, alpha: 0.35 * opacity)

        let src = sourceLabel.trimmingCharacters(in: .whitespacesAndNewlines)
        let hasSrc = banner.showSourceTab && !src.isEmpty
        let hasBrand = banner.showBrand && (!banner.brandText.trimmingCharacters(in: .whitespacesAndNewlines).isEmpty || logoImg != nil)

        switch shape {
        case "minimal":
            shadowColor.setFill()
            UIBezierPath(roundedRect: CGRect(x: 62, y: 86, width: 968, height: 358), cornerRadius: radius).fill()
            bgColor.setFill()
            let cardPath = UIBezierPath(roundedRect: CGRect(x: 56, y: 78, width: 968, height: 360), cornerRadius: radius)
            cardPath.fill()
            UIColor(white: 1, alpha: 0.27).setStroke()
            cardPath.lineWidth = 2
            cardPath.stroke()
            if hasSrc {
                tabBgColor.setFill()
                UIBezierPath(roundedRect: CGRect(x: 88, y: 90, width: 162, height: 36), cornerRadius: 14).fill()
                accentColor.setFill()
                UIBezierPath(ovalIn: CGRect(x: 100, y: 102, width: 12, height: 12)).fill()
                drawSourceLabel(srcRaw: src, tabTextColor: tabTextColor, x1: 118, x2: 242, y1: 90, y2: 126)
            }
            if hasBrand {
                drawFooterBrand(brandText: banner.brandText, textColor: textColor.withAlphaComponent(0.82), cy: 396, logoImg: logoImg, fontSize: 22)
            }

        case "breaking":
            let rb = min(10.0, radius)
            shadowColor.setFill()
            UIBezierPath(roundedRect: CGRect(x: 46, y: 56, width: 1000, height: 420), cornerRadius: rb).fill()
            bgColor.setFill()
            UIBezierPath(roundedRect: CGRect(x: 40, y: 50, width: 1000, height: 420), cornerRadius: rb).fill()
            accentColor.setFill()
            ctx.fill(CGRect(x: 40, y: 50, width: 1000, height: 12))
            ctx.fill(CGRect(x: 40, y: 50, width: 16, height: 420))
            if hasSrc {
                tabBgColor.setFill()
                UIBezierPath(roundedRect: CGRect(x: 84, y: 70, width: 168, height: 36), cornerRadius: 6).fill()
                accentColor.setFill()
                UIBezierPath(ovalIn: CGRect(x: 98, y: 82, width: 12, height: 12)).fill()
                drawSourceLabel(srcRaw: src, tabTextColor: tabTextColor, x1: 116, x2: 244, y1: 70, y2: 106)
            }
            if hasBrand {
                textColor.withAlphaComponent(0.28).setStroke()
                let line = UIBezierPath()
                line.move(to: CGPoint(x: 88, y: 366))
                line.addLine(to: CGPoint(x: 992, y: 366))
                line.lineWidth = 2
                line.stroke()
                drawFooterBrand(brandText: banner.brandText, textColor: textColor, cy: 416, logoImg: logoImg, fontSize: 25)
            }

        case "pill_ribbon":
            shadowColor.setFill()
            UIBezierPath(roundedRect: CGRect(x: 46, y: 98, width: 1000, height: 368), cornerRadius: radius).fill()
            bgColor.setFill()
            let cardPath = UIBezierPath(roundedRect: CGRect(x: 40, y: 92, width: 1000, height: 368), cornerRadius: radius)
            cardPath.fill()
            accentColor.withAlphaComponent(0.55).setStroke()
            cardPath.lineWidth = 3
            cardPath.stroke()
            tabBgColor.setFill()
            UIBezierPath(roundedRect: CGRect(x: 80, y: 48, width: 920, height: 56), cornerRadius: 28).fill()
            if hasSrc {
                accentColor.setFill()
                UIBezierPath(ovalIn: CGRect(x: 102, y: 70, width: 12, height: 12)).fill()
                drawSourceLabel(srcRaw: src, tabTextColor: tabTextColor, x1: 122, x2: 320, y1: 56, y2: 96)
            }
            if hasBrand {
                drawFooterBrand(brandText: banner.brandText, textColor: tabTextColor, cy: 76, logoImg: logoImg, fontSize: 22, alignRightX: 968)
            }

        case "rounded":
            shadowColor.setFill()
            UIBezierPath(roundedRect: CGRect(x: 46, y: 58, width: 1000, height: 418), cornerRadius: radius).fill()
            bgColor.setFill()
            let cardPath = UIBezierPath(roundedRect: CGRect(x: 40, y: 50, width: 1000, height: 420), cornerRadius: radius)
            cardPath.fill()
            UIColor(white: 1, alpha: 0.22).setStroke()
            cardPath.lineWidth = 2
            cardPath.stroke()
            if hasSrc {
                tabBgColor.setFill()
                UIBezierPath(roundedRect: CGRect(x: 86, y: 62, width: 164, height: 36), cornerRadius: 18).fill()
                accentColor.setFill()
                UIBezierPath(ovalIn: CGRect(x: 100, y: 74, width: 12, height: 12)).fill()
                drawSourceLabel(srcRaw: src, tabTextColor: tabTextColor, x1: 118, x2: 242, y1: 62, y2: 98)
            }
            if hasBrand {
                textColor.withAlphaComponent(0.26).setStroke()
                let line = UIBezierPath()
                line.move(to: CGPoint(x: 88, y: 364))
                line.addLine(to: CGPoint(x: 992, y: 364))
                line.lineWidth = 2
                line.stroke()
                drawFooterBrand(brandText: banner.brandText, textColor: textColor, cy: 414, logoImg: logoImg, fontSize: 25)
            }

        default: // classic
            shadowColor.setFill()
            UIBezierPath(roundedRect: CGRect(x: 46, y: 70, width: 999, height: 409), cornerRadius: radius).fill()
            bgColor.setFill()
            let cardPath = UIBezierPath(roundedRect: CGRect(x: 40, y: 62, width: 999, height: 411), cornerRadius: radius)
            cardPath.fill()
            accentColor.setStroke()
            cardPath.lineWidth = 3
            cardPath.stroke()
            if hasSrc {
                tabBgColor.setFill()
                UIBezierPath(roundedRect: CGRect(x: 86, y: 54, width: 162, height: 44), cornerRadius: 16).fill()
                accentColor.setFill()
                UIBezierPath(ovalIn: CGRect(x: 100, y: 70, width: 12, height: 12)).fill()
                drawSourceLabel(srcRaw: src, tabTextColor: tabTextColor, x1: 118, x2: 240, y1: 54, y2: 98)
            }
            accentColor.setStroke()
            for sx in [CGFloat(948), 968, 988] {
                let slash = UIBezierPath()
                slash.move(to: CGPoint(x: sx, y: 92))
                slash.addLine(to: CGPoint(x: sx + 12, y: 74))
                slash.lineWidth = 5
                slash.stroke()
            }
            if hasBrand {
                accentColor.withAlphaComponent(0.47).setStroke()
                let line = UIBezierPath()
                line.move(to: CGPoint(x: 88, y: 363))
                line.addLine(to: CGPoint(x: 992, y: 363))
                line.lineWidth = 2
                line.stroke()
                drawFooterBrand(brandText: banner.brandText, textColor: textColor, cy: 412, logoImg: logoImg, fontSize: 26)
            }
        }
    }

    func renderCardStripUI(text: String, sourceLabel: String, banner: BannerStyle = .default) -> UIImage {
        let mode = banner.mode.trimmingCharacters(in: .whitespacesAndNewlines).lowercased()
        let logoImg = (mode != "official" && banner.showBrand) ? loadBannerImage(raw: banner.brandLogoPath) : nil
        let customTpl = (mode == "custom_png") ? loadBannerImage(raw: banner.customTemplatePath) : nil

        let isFullFrame: Bool
        if mode == "builder" {
            isFullFrame = false
        } else if mode == "custom_png", let tpl = customTpl {
            let ratioDiff = abs((tpl.size.height / max(1, tpl.size.width)) - (Self.outH / Self.outW))
            isFullFrame = ratioDiff < 0.22
        } else {
            isFullFrame = baseTemplateFull.size.height > 1000
        }

        let canvasH = isFullFrame ? Self.outH : Self.boxSliceHeight
        let yShift: CGFloat = isFullFrame ? 0 : -Self.boxSliceTop

        let format = UIGraphicsImageRendererFormat()
        format.scale = 1.0
        format.opaque = false
        let renderer = UIGraphicsImageRenderer(size: CGSize(width: Self.outW, height: canvasH), format: format)

        return renderer.image { rendererCtx in
            let ctx = rendererCtx.cgContext

            if mode == "builder" {
                drawProceduralBanner(in: ctx, sourceLabel: sourceLabel, banner: banner, logoImg: logoImg)
            } else if mode == "custom_png", let tpl = customTpl {
                tpl.draw(in: CGRect(x: 0, y: 0, width: Self.outW, height: canvasH))
                let yOff: CGFloat = isFullFrame ? Self.boxSliceTop : 0
                let src = sourceLabel.trimmingCharacters(in: .whitespacesAndNewlines)
                if banner.showSourceTab && !src.isEmpty {
                    let tabBg = parseHexColor(banner.tabBgColor, alphaScale: 0.92, fallback: UIColor(white: 0.06, alpha: 0.92))
                    let tabTxt = parseHexColor(banner.tabTextColor, alphaScale: 1.0, fallback: .white)
                    tabBg.setFill()
                    UIBezierPath(roundedRect: CGRect(x: 86, y: yOff + 59, width: 158, height: 36), cornerRadius: 14).fill()
                    drawSourceLabel(srcRaw: src, tabTextColor: tabTxt, x1: 98, x2: 234, y1: yOff + 59, y2: yOff + 95)
                }
                if banner.showBrand && (!banner.brandText.trimmingCharacters(in: .whitespacesAndNewlines).isEmpty || logoImg != nil) {
                    let tCol = parseHexColor(banner.textColor, alphaScale: 1.0, fallback: UIColor(red: 11/255, green: 13/255, blue: 17/255, alpha: 1))
                    drawFooterBrand(brandText: banner.brandText, textColor: tCol, cy: yOff + 412, logoImg: logoImg, fontSize: 24)
                }
            } else {
                baseTemplateFull.draw(in: CGRect(x: 0, y: 0, width: Self.outW, height: canvasH))
                drawSourceLabel(srcRaw: sourceLabel, tabTextColor: .white, x1: Self.tabTextX1, x2: Self.tabTextX2, y1: Self.tabY1 + yShift, y2: Self.tabY2 + yShift)
            }

            // Centered ALL-CAPS text inside box
            let titleUp = text.trimmingCharacters(in: .whitespacesAndNewlines).uppercased()
            if !titleUp.isEmpty {
                let clampedOffset = (mode == "official") ? max(-8, min(60, banner.textYOffset)) : max(-60, min(60, banner.textYOffset))
                let offsetY = CGFloat(clampedOffset)
                let shape = banner.shape.trimmingCharacters(in: .whitespacesAndNewlines).lowercased()
                var tx1 = Self.textX1
                var tx2 = Self.textX2
                var ty1 = Self.textY1 + offsetY
                var ty2 = Self.textY2 + offsetY
                if mode == "official" {
                    ty1 = max(Self.tabY2 + 8, ty1)
                }
                if mode == "builder" {
                    switch shape {
                    case "minimal":
                        tx1 = 92; tx2 = 988
                        ty1 = 1542 + offsetY; ty2 = 1756 + offsetY
                    case "pill_ribbon":
                        tx1 = 92; tx2 = 988
                        ty1 = 1536 + offsetY; ty2 = 1786 + offsetY
                    case "breaking":
                        tx1 = 96; tx2 = 992
                        ty1 = 1522 + offsetY; ty2 = 1750 + offsetY
                    default:
                        tx1 = 92; tx2 = 988
                        ty1 = 1518 + offsetY; ty2 = 1746 + offsetY
                    }
                }
                let innerW = tx2 - tx1
                let innerH = max(80, ty2 - ty1)
                let txtColor = (mode == "official")
                    ? UIColor(red: 11/255, green: 13/255, blue: 17/255, alpha: 1)
                    : parseHexColor(banner.textColor, alphaScale: 1.0, fallback: UIColor(red: 11/255, green: 13/255, blue: 17/255, alpha: 1))

                let paragraph = NSMutableParagraphStyle()
                paragraph.alignment = .center
                paragraph.lineHeightMultiple = 1.08

                let activeTitleFont = resolveTitleCGFont(for: banner.fontFamily)
                var chosenAttrs: [NSAttributedString.Key: Any] = [:]
                var chosenHeight: CGFloat = innerH

                for sizePt in stride(from: 60, through: 12, by: -1) {
                    let f = makeFont(cgFont: activeTitleFont, size: CGFloat(sizePt), fallbackWeight: .heavy)
                    let attrs: [NSAttributedString.Key: Any] = [
                        .font: f,
                        .foregroundColor: txtColor,
                        .paragraphStyle: paragraph
                    ]
                    let bounding = (titleUp as NSString).boundingRect(
                        with: CGSize(width: innerW, height: .greatestFiniteMagnitude),
                        options: [.usesLineFragmentOrigin, .usesFontLeading],
                        attributes: attrs,
                        context: nil
                    )
                    let estLines = Int(ceil(bounding.height / max(1, f.lineHeight * 1.08)))
                    let maxL = (sizePt >= 24) ? Self.maxLines : 8
                    if estLines <= maxL && bounding.height <= innerH {
                        chosenAttrs = attrs
                        chosenHeight = bounding.height
                        break
                    }
                }

                if chosenAttrs.isEmpty {
                    let fallbackPara = NSMutableParagraphStyle()
                    fallbackPara.alignment = .center
                    fallbackPara.lineHeightMultiple = 1.04
                    let f = makeFont(cgFont: activeTitleFont, size: 12, fallbackWeight: .heavy)
                    chosenAttrs = [
                        .font: f,
                        .foregroundColor: txtColor,
                        .paragraphStyle: fallbackPara
                    ]
                    chosenHeight = (titleUp as NSString).boundingRect(
                        with: CGSize(width: innerW, height: .greatestFiniteMagnitude),
                        options: [.usesLineFragmentOrigin, .usesFontLeading],
                        attributes: chosenAttrs,
                        context: nil
                    ).height
                }

                let topY = (ty1 + yShift) + max(0, (innerH - chosenHeight) / 2.0)
                let drawRect = CGRect(x: tx1, y: topY, width: innerW, height: ceil(chosenHeight) + 8)
                (titleUp as NSString).draw(with: drawRect, options: [.usesLineFragmentOrigin, .usesFontLeading], attributes: chosenAttrs, context: nil)
            }
        }
    }
}
