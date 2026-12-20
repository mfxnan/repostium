import Foundation

enum RepostiumScriptParser {

    static func cleanText(_ s: String) -> String {
        var out = s
        for ch in ["\u{200B}", "\u{200C}", "\u{200D}", "\u{FEFF}", "\u{2060}"] {
            out = out.replacingOccurrences(of: ch, with: "")
        }
        out = out.replacingOccurrences(of: "\u{00A0}", with: " ")
        out = out.replacingOccurrences(of: "\r\n", with: "\n")
        out = out.replacingOccurrences(of: "\r", with: "\n")
        let dashes = CharacterSet(charactersIn: "\u{2010}\u{2011}\u{2012}\u{2013}\u{2014}\u{2015}\u{2212}\u{FE58}\u{FE63}\u{FF0D}~")
        out = String(out.unicodeScalars.map { dashes.contains($0) ? "-" : Character($0) })
        return out
    }

    static func stripAnyLeadingTs(_ text: String) -> String {
        let cleaned = cleanText(text).trimmingCharacters(in: .whitespacesAndNewlines)
        guard let re = try? NSRegularExpression(
            pattern: #"^\s*[\*\[\(]*\s*(?:\d{1,2}:)?\d{1,2}\s*-\s*(?:\d{1,2}:)?\d{1,2}\s*(?:detik|dtk|sec|s)\b[\*\]\)]*\s*[:\-|]?\s*"#,
            options: [.caseInsensitive]
        ) else { return cleaned }
        let range = NSRange(cleaned.startIndex..., in: cleaned)
        let stripped = re.stringByReplacingMatches(in: cleaned, range: range, withTemplate: "")
        return stripped.replacingOccurrences(of: #"\s+"#, with: " ", options: .regularExpression)
            .trimmingCharacters(in: .whitespacesAndNewlines)
    }

    static func slugify(_ text: String) -> String {
        let clean = stripAnyLeadingTs(text).lowercased()
        let slug = clean.replacingOccurrences(of: #"[^a-z0-9]+"#, with: "_", options: .regularExpression)
            .trimmingCharacters(in: CharacterSet(charactersIn: "_"))
        let capped = String(slug.prefix(36))
        return capped.isEmpty ? "berita_repostium" : capped
    }

    static func detectSourceFromText(_ rawText: String) -> String {
        let cleaned = cleanText(rawText)

        if let m = firstMatch(#"\b(sc/[A-Za-z0-9._-]+)"#, in: cleaned, caseInsensitive: true) {
            let trimmed = m.trimmingCharacters(in: CharacterSet(charactersIn: ".,;:!?)"))
            let handle = trimmed.split(separator: "/", maxSplits: 1).dropFirst().first.map(String.init)?.lowercased() ?? ""
            return handle.isEmpty ? "sc/" : "sc/\(handle)"
        }

        if let m = firstMatch(#"(?:^|\n)\s*sumber\s*:\s*([^\n]+)"#, in: cleaned, caseInsensitive: true, group: 1) {
            let val = m.trimmingCharacters(in: .whitespacesAndNewlines)
                .trimmingCharacters(in: CharacterSet(charactersIn: ".,;:!?)"))
                .trimmingCharacters(in: CharacterSet(charactersIn: "@"))
                .lowercased()
            return val.hasPrefix("sc/") ? val : "sc/\(val)"
        }

        if let m = firstMatch(#"(instagram|ig|tiktok|tt|youtube|yt|facebook|fb|threads|twitter|x)\s*(?:akun\s*)?@([A-Za-z0-9._]+)"#, in: cleaned, caseInsensitive: true, group: 2) {
            let handle = m.trimmingCharacters(in: CharacterSet(charactersIn: ".,;:!?)")).lowercased()
            return "sc/\(handle)"
        }

        if let m = firstMatch(#"@([A-Za-z0-9._]{3,})"#, in: cleaned, caseInsensitive: false, group: 1) {
            let handle = m.trimmingCharacters(in: CharacterSet(charactersIn: ".,;:!?)")).lowercased()
            return "sc/\(handle)"
        }

        return "sc/"
    }

    static func compactSocialPost(caption: String, hashtags: String, limit: Int = 500) -> String {
        var cap = caption.trimmingCharacters(in: .whitespacesAndNewlines)
        let tags = hashtags.trimmingCharacters(in: .whitespacesAndNewlines).isEmpty
            ? "#Repostium #RepostiumMedia"
            : hashtags.trimmingCharacters(in: .whitespacesAndNewlines)
        let combined = cap.isEmpty ? tags : "\(cap)\n\n\(tags)"
        if combined.count <= limit {
            return combined
        }
        let tagBlock = tags.isEmpty ? "" : "\n\n\(tags)"
        let budget = max(80, limit - tagBlock.count)
        if cap.count > budget {
            let head = String(cap.prefix(budget - 1))
            let trimmed: String
            if let lastSpace = head.lastIndex(of: " "), head.distance(from: head.startIndex, to: lastSpace) > 20 {
                trimmed = String(head[..<lastSpace])
            } else {
                trimmed = head
            }
            cap = trimmed.trimmingCharacters(in: CharacterSet(charactersIn: " ,;:")) + "…"
        }
        return String("\(cap)\(tagBlock)".trimmingCharacters(in: .whitespacesAndNewlines).prefix(limit))
    }

    private static func firstMatch(_ pattern: String, in text: String, caseInsensitive: Bool, group: Int = 1) -> String? {
        guard let re = try? NSRegularExpression(pattern: pattern, options: caseInsensitive ? [.caseInsensitive] : []) else {
            return nil
        }
        let range = NSRange(text.startIndex..., in: text)
        guard let match = re.firstMatch(in: text, range: range),
              group < match.numberOfRanges,
              let r = Range(match.range(at: group), in: text) else {
            return nil
        }
        return String(text[r])
    }
}
