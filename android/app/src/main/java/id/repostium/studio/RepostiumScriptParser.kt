package id.repostium.studio

import kotlin.math.max

object RepostiumScriptParser {
    private val ZERO_WIDTH_RE = Regex("[\u200b\u200c\u200d\ufeff\u2060]")
    private val DASH_RE = Regex("[\u2010-\u2015\u2212\uFE58\uFE63\uFF0D~]")

    private val TS_START_RE = Regex(
        """^\s*[\*\[\(\-•]*\s*(?:(\d{1,2}):)?(\d{1,2})\s*-\s*(?:(\d{1,2}):)?(\d{1,2})\s*(?:detik|dtk|sec|s)?\b[\*\]\)]*\s*[:\-|]?\s*(.*)$""",
        RegexOption.IGNORE_CASE
    )

    private val LEADING_TS_STRIP_RE = Regex(
        """^\s*[\*\[\(]*\s*(?:\d{1,2}:)?\d{1,2}\s*-\s*(?:\d{1,2}:)?\d{1,2}\s*(?:detik|dtk|sec|s)\b[\*\]\)]*\s*[:\-|]?\s*""",
        RegexOption.IGNORE_CASE
    )

    private val HAS_UNIT_RE = Regex("""(detik|dtk|sec|s|:)""", RegexOption.IGNORE_CASE)

    private fun cleanText(s: String): String {
        return ZERO_WIDTH_RE.replace(s, "")
            .replace("\u00a0", " ")
            .replace("\r\n", "\n")
            .replace("\r", "\n")
            .let { DASH_RE.replace(it, "-") }
    }

    private fun toSec(mm: String?, ss: String): Float {
        return ((mm?.toIntOrNull() ?: 0) * 60 + (ss.toIntOrNull() ?: 0)).toFloat()
    }

    private fun stripAnyLeadingTs(text: String): String {
        val t = LEADING_TS_STRIP_RE.replace(cleanText(text).trim(), "").trim()
        return t.replace(Regex("""\s+"""), " ")
    }

    fun detectSourceFromText(rawText: String): String {
        val cleaned = cleanText(rawText)
        Regex("""\b(sc/[A-Za-z0-9._-]+)""", RegexOption.IGNORE_CASE).find(cleaned)?.let { m ->
            val valStr = m.groupValues[1].trimEnd('.', ',', ';', ':', '!', '?', ')')
            val handle = valStr.substringAfter('/', "").lowercase()
            return if (handle.isNotEmpty()) "sc/$handle" else "sc/"
        }

        Regex("""(?:^|\n)\s*sumber\s*:\s*([^\n]+)""", RegexOption.IGNORE_CASE).find(cleaned)?.let { m ->
            val valStr = m.groupValues[1].trim().trimEnd('.', ',', ';', ':', '!', '?', ')').trimStart('@').lowercase()
            return if (valStr.startsWith("sc/")) valStr else "sc/$valStr"
        }

        Regex(
            """(instagram|ig|tiktok|tt|youtube|yt|facebook|fb|threads|twitter|x)\s*(?:akun\s*)?@([A-Za-z0-9._]+)""",
            RegexOption.IGNORE_CASE
        ).find(cleaned)?.let { m ->
            val handle = m.groupValues[2].trimEnd('.', ',', ';', ':', '!', '?', ')').lowercase()
            return "sc/$handle"
        }

        Regex("""@([A-Za-z0-9._]{3,})""").find(cleaned)?.let { m ->
            val handle = m.groupValues[1].trimEnd('.', ',', ';', ':', '!', '?', ')').lowercase()
            return "sc/$handle"
        }

        return "sc/"
    }

    fun slugify(text: String): String {
        val clean = stripAnyLeadingTs(text)
        val s = clean.lowercase().replace(Regex("""[^a-z0-9]+"""), "_").trim('_')
        return s.take(36).ifEmpty { "berita_repostium" }
    }

    fun parseTimestampedScript(rawText: String): ParsedScript {
        val cleaned = cleanText(rawText)
        val lines = cleaned.split("\n").map { it.trimEnd() }

        data class MutableCard(val start: Float, val end: Float, var dur: Float, val lines: MutableList<String>)
        val rawCards = mutableListOf<MutableCard>()
        val preHeaderLines = mutableListOf<String>()
        var cur: MutableCard? = null

        for (ln in lines) {
            val s = ln.trim()
            val m = TS_START_RE.matchEntire(s)
            var isTs = false
            var st = 0f
            var en = 0f
            var restTxt = ""
            if (m != null) {
                st = toSec(m.groupValues[1].ifEmpty { null }, m.groupValues[2])
                en = toSec(m.groupValues[3].ifEmpty { null }, m.groupValues[4])
                val hasUnit = HAS_UNIT_RE.containsMatchIn(s.take(24))
                restTxt = m.groupValues[5].trim()
                if (en > st && en <= 300f && (hasUnit || restTxt.isEmpty())) {
                    isTs = true
                }
            }

            if (isTs) {
                if (cur != null && cur.lines.isNotEmpty()) {
                    rawCards.add(cur)
                }
                val dur = max(1.0f, en - st)
                val initLines = if (restTxt.isNotEmpty()) mutableListOf(restTxt) else mutableListOf()
                cur = MutableCard(st, en, dur, initLines)
            } else {
                if (cur == null) {
                    if (s.isNotEmpty()) preHeaderLines.add(s)
                } else {
                    if (s.isNotEmpty()) cur.lines.add(s)
                }
            }
        }
        if (cur != null && cur.lines.isNotEmpty()) {
            rawCards.add(cur)
        }

        if (rawCards.isEmpty()) {
            val blocks = cleaned.trim().split(Regex("""\n\s*\n+""")).map { it.trim() }.filter { it.isNotEmpty() }
            var t = 0f
            for (blk in blocks) {
                val txt = stripAnyLeadingTs(blk)
                if (txt.isNotEmpty()) {
                    rawCards.add(MutableCard(t, t + 5f, 5f, mutableListOf(txt)))
                    t += 5f
                }
            }
        }

        val outCards = mutableListOf<CardItem>()
        for (c in rawCards) {
            val txt = stripAnyLeadingTs(c.lines.joinToString(" "))
            if (txt.isEmpty()) continue
            outCards.add(
                CardItem(
                    text = txt.uppercase(),
                    dur = max(1.0f, c.dur),
                    start = c.start,
                    end = c.end,
                    isTitle = outCards.isEmpty()
                )
            )
        }

        if (preHeaderLines.isNotEmpty() && outCards.isNotEmpty()) {
            val hdr = stripAnyLeadingTs(preHeaderLines.joinToString(" ")).uppercase()
            if (hdr.isNotEmpty() && hdr != outCards[0].text && outCards[0].start >= 5.0f) {
                val updated = outCards.map { it.copy(isTitle = false) }.toMutableList()
                updated.add(0, CardItem(text = hdr, dur = 5.0f, start = 0f, end = 5f, isTitle = true))
                outCards.clear()
                outCards.addAll(updated)
            }
        }

        val title = outCards.firstOrNull()?.text ?: ""
        val source = detectSourceFromText(cleaned)
        val totalScriptDur = ((outCards.sumOf { it.dur.toDouble() }) * 100.0).toInt() / 100f

        return ParsedScript(
            title = title,
            slug = slugify(title),
            source = source,
            cards = outCards,
            totalScriptDur = totalScriptDur
        )
    }

    private val META_RULES = listOf(
        Triple(Regex("""\btabrak\s+lari\b""", RegexOption.IGNORE_CASE), "tabrak lari", "diduga terserempet dan langsung meninggalkan lokasi"),
        Triple(Regex("""\bkecelakaan\s+maut\b""", RegexOption.IGNORE_CASE), "kecelakaan maut", "insiden lalu lintas"),
        Triple(Regex("""\bkecelakaan\b""", RegexOption.IGNORE_CASE), "kecelakaan", "insiden lalu lintas"),
        Triple(Regex("""\bterkapar\b""", RegexOption.IGNORE_CASE), "terkapar", "terjatuh di jalan"),
        Triple(Regex("""\bsekarat\b""", RegexOption.IGNORE_CASE), "sekarat", "membutuhkan penanganan medis segera"),
        Triple(Regex("""\bberdarah\b""", RegexOption.IGNORE_CASE), "berdarah", "(hapus detail grafis; fokus ke evakuasi medis)"),
        Triple(Regex("""\bdarah\b""", RegexOption.IGNORE_CASE), "darah", "(hapus detail grafis)"),
        Triple(Regex("""\bluka\s+parah\b""", RegexOption.IGNORE_CASE), "luka parah", "mendapatkan penanganan medis"),
        Triple(Regex("""\btewas\b""", RegexOption.IGNORE_CASE), "tewas", "dinyatakan tidak tertolong (hanya jika ada konfirmasi resmi)"),
        Triple(Regex("""\bmati\b""", RegexOption.IGNORE_CASE), "mati", "meninggal dunia / tidak tertolong"),
        Triple(Regex("""\bkabur\b""", RegexOption.IGNORE_CASE), "kabur", "meninggalkan lokasi tanpa berhenti"),
        Triple(Regex("""\bpelaku\b""", RegexOption.IGNORE_CASE), "pelaku", "pengemudi kendaraan tersebut / pihak yang diduga terlibat"),
        Triple(Regex("""\bkorban\b""", RegexOption.IGNORE_CASE), "korban", "pengendara / warga yang terdampak"),
        Triple(Regex("""\bmengerikan\b""", RegexOption.IGNORE_CASE), "mengerikan", "memicu keprihatinan warga"),
        Triple(Regex("""\btragis\b""", RegexOption.IGNORE_CASE), "tragis", "memprihatinkan"),
        Triple(Regex("""\bbunuh\b|\bmembunuh\b""", RegexOption.IGNORE_CASE), "bunuh/membunuh", "(hindari kata kekerasan eksplisit)"),
        Triple(Regex("""\bbacok\b|\bmembacok\b""", RegexOption.IGNORE_CASE), "bacok", "tindakan kekerasan fisik")
    )

    private val AUTO_REPLACEMENTS = listOf(
        Regex("""\btabrak\s+lari\b""", RegexOption.IGNORE_CASE) to "meninggalkan lokasi usai insiden",
        Regex("""\bkecelakaan\s+maut\b""", RegexOption.IGNORE_CASE) to "insiden lalu lintas",
        Regex("""\bkecelakaan\b""", RegexOption.IGNORE_CASE) to "insiden lalu lintas",
        Regex("""\bterkapar\b""", RegexOption.IGNORE_CASE) to "terjatuh",
        Regex("""\bsekarat\b""", RegexOption.IGNORE_CASE) to "membutuhkan penanganan medis",
        Regex("""\bluka\s+parah\b""", RegexOption.IGNORE_CASE) to "membutuhkan penanganan medis",
        Regex("""\bkabur\b""", RegexOption.IGNORE_CASE) to "meninggalkan lokasi",
        Regex("""\bpelaku\b""", RegexOption.IGNORE_CASE) to "pihak yang diduga terlibat",
        Regex("""\bkorban\b""", RegexOption.IGNORE_CASE) to "pengendara",
        Regex("""\bmengerikan\b""", RegexOption.IGNORE_CASE) to "memprihatinkan"
    )

    fun checkMetaSafety(text: String): List<MetaFinding> {
        val findings = mutableListOf<MetaFinding>()
        val seen = mutableSetOf<String>()
        for ((pat, label, suggestion) in META_RULES) {
            for (m in pat.findAll(text)) {
                val key = "$label|${m.value.lowercase()}"
                if (seen.add(key)) {
                    findings.add(MetaFinding(found = m.value, label = label, suggestion = suggestion))
                }
            }
        }
        return findings
    }

    fun autoSoftenText(text: String): String {
        var out = text
        for ((pat, rep) in AUTO_REPLACEMENTS) {
            out = pat.replace(out, rep)
        }
        return out
    }

    fun compactSocialPost(caption: String, hashtags: String, limit: Int = 500): String {
        var cap = caption.trim()
        val tags = hashtags.trim().ifEmpty { "#Repostium #RepostiumMedia" }
        val combined = if (cap.isNotEmpty()) "$cap\n\n$tags" else tags
        if (combined.length <= limit) return combined
        val tagBlock = if (tags.isNotEmpty()) "\n\n$tags" else ""
        val budget = max(80, limit - tagBlock.length)
        if (cap.length > budget) {
            val head = cap.take(budget - 1)
            val idx = head.lastIndexOf(' ')
            val trimmed = (if (idx > 20) head.take(idx) else head).trimEnd(' ', ',', ';', ':')
            cap = "$trimmed…"
        }
        return "$cap$tagBlock".trim().take(limit)
    }
}
