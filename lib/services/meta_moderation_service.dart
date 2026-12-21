import 'dart:convert';
import 'dart:io';
import '../models/studio_models.dart';

enum AiModerationErrorKind {
  none,
  invalidKey,
  networkOrService,
}

class AiMetaResult {
  final bool ok;
  final bool safe;
  final String summary;
  final List<MetaIssue> issues;
  final List<String> rewrittenCards;
  final String error;
  final AiModerationErrorKind errorKind;

  const AiMetaResult({
    required this.ok,
    required this.safe,
    required this.summary,
    required this.issues,
    required this.rewrittenCards,
    this.error = '',
    this.errorKind = AiModerationErrorKind.none,
  });
}

/// Hybrid Meta Moderation Service:
/// 1) Context-Aware Offline Engine (instant, zero-latency, understands safe phrases & topic context)
/// 2) Gemini AI Contextual Moderator (deep sentence-level Meta Community Standards & YT Shorts check)
class MetaModerationService {
  static const String compileTimeGeminiKey = String.fromEnvironment('GEMINI_API_KEY');

  static String resolveApiKey(String userSavedKey) {
    final u = userSavedKey.trim();
    if (u.isNotEmpty) return u;
    return compileTimeGeminiKey.trim();
  }

  // Safe context phrases that should NOT trigger false positives
  static final List<RegExp> _safeContextPatterns = [
    RegExp(r'\b(donor|cek|tes|golongan|tekanan|gula|pembuluh|transfusi)\s+darah\b', caseSensitive: false),
    RegExp(r'\bpelaku\s+(umkm|usaha|ekonomi|seni|sejarah|pasar|industri|kreatif)\b', caseSensitive: false),
    RegExp(r'\b(foto|gambar|video|cctv|rekaman|kamera|mata|pandangan|penglihatan)\s+(terlihat\s+)?kabur\b', caseSensitive: false),
    RegExp(r'\bmati\s+(lampu|listrik|mesin|total|rasa|kutu|langkah)\b|\bharga\s+mati\b', caseSensitive: false),
    RegExp(r'\b(membunuh|bunuh)\s+(waktu|hama|kuman|bakteri|virus|nyamuk)\b', caseSensitive: false),
  ];

  static final RegExp _trafficCtx = RegExp(
    r'\b(jalan|tol|motor|mobil|truk|bus|angkot|lalin|lalu\s+lintas|kendaraan|pengendara|tabrak|serempet|simpang|perempatan)\b',
    caseSensitive: false,
  );
  static final RegExp _disasterCtx = RegExp(
    r'\b(banjir|gempa|kebakaran|longsor|angin|puting\s+beliung|erupsi|tsunami|bencana|rumah\s+warga)\b',
    caseSensitive: false,
  );
  static final RegExp _crimeScamCtx = RegExp(
    r'\b(tipu|penipuan|curi|pencurian|maling|jambret|begal|hipnotis|gelap|penggelapan|scam)\b',
    caseSensitive: false,
  );

  static String _maskSafeContexts(String text) {
    var masked = text;
    for (final p in _safeContextPatterns) {
      masked = masked.replaceAllMapped(p, (m) => ' ' * m.group(0)!.length);
    }
    return masked;
  }

  static String _contextualVictimReplacement(String fullText) {
    if (_trafficCtx.hasMatch(fullText)) return 'pengendara';
    if (_disasterCtx.hasMatch(fullText)) return 'warga terdampak';
    if (_crimeScamCtx.hasMatch(fullText)) return 'warga yang dirugikan';
    return 'pihak terdampak';
  }

  /// Context-aware offline check: skips safe phrases (e.g. "donor darah", "pelaku UMKM")
  /// and adapts suggestions to the topic of the sentence.
  static List<MetaIssue> checkContextAwareOffline(
    String source,
    String text, {
    Set<String> ignoredWords = const {},
  }) {
    final full = '$source $text'.trim();
    if (full.isEmpty) return [];
    final masked = _maskSafeContexts(full);
    final victimRep = _contextualVictimReplacement(full);

    final rules = <({RegExp pat, String label, String suggestion})>[
      (
        pat: RegExp(r'\btabrak\s+lari\b', caseSensitive: false),
        label: 'tabrak lari',
        suggestion: 'meninggalkan lokasi usai insiden',
      ),
      (
        pat: RegExp(r'\bkecelakaan\s+maut\b', caseSensitive: false),
        label: 'kecelakaan maut',
        suggestion: 'insiden lalu lintas serius',
      ),
      (
        pat: RegExp(r'\bkecelakaan\b', caseSensitive: false),
        label: 'kecelakaan',
        suggestion: 'insiden lalu lintas',
      ),
      (
        pat: RegExp(r'\bterkapar\b', caseSensitive: false),
        label: 'terkapar',
        suggestion: 'terjatuh di lokasi',
      ),
      (
        pat: RegExp(r'\bsekarat\b', caseSensitive: false),
        label: 'sekarat',
        suggestion: 'membutuhkan penanganan medis segera',
      ),
      (
        pat: RegExp(r'\bberdarah\b', caseSensitive: false),
        label: 'berdarah',
        suggestion: 'mengalami luka dan ditangani medis',
      ),
      (
        pat: RegExp(r'\bdarah\b', caseSensitive: false),
        label: 'darah',
        suggestion: 'kondisi medis (hindari detail grafis)',
      ),
      (
        pat: RegExp(r'\bluka\s+parah\b', caseSensitive: false),
        label: 'luka parah',
        suggestion: 'mendapatkan penanganan medis',
      ),
      (
        pat: RegExp(r'\btewas\b', caseSensitive: false),
        label: 'tewas',
        suggestion: 'dinyatakan meninggal dunia (jika resmi)',
      ),
      (
        pat: RegExp(r'\bmati\b', caseSensitive: false),
        label: 'mati',
        suggestion: 'meninggal dunia',
      ),
      (
        pat: RegExp(r'\bkabur\b', caseSensitive: false),
        label: 'kabur',
        suggestion: 'meninggalkan lokasi',
      ),
      (
        pat: RegExp(r'\bpelaku\b', caseSensitive: false),
        label: 'pelaku',
        suggestion: 'pihak yang diduga terlibat',
      ),
      (
        pat: RegExp(r'\bkorban\b', caseSensitive: false),
        label: 'korban',
        suggestion: victimRep,
      ),
      (
        pat: RegExp(r'\bmengerikan\b', caseSensitive: false),
        label: 'mengerikan',
        suggestion: 'memprihatinkan',
      ),
      (
        pat: RegExp(r'\btragis\b', caseSensitive: false),
        label: 'tragis',
        suggestion: 'memprihatinkan',
      ),
      (
        pat: RegExp(r'\b(membunuh|bunuh)\b', caseSensitive: false),
        label: 'bunuh/membunuh',
        suggestion: 'tindakan fatal (hindari kata eksplisit)',
      ),
      (
        pat: RegExp(r'\b(membacok|bacok)\b', caseSensitive: false),
        label: 'bacok/membacok',
        suggestion: 'tindakan kekerasan fisik',
      ),
    ];

    final out = <MetaIssue>[];
    final seen = <String>{};
    for (final r in rules) {
      for (final m in r.pat.allMatches(masked)) {
        final found = m.group(0)!.trim();
        final norm = found.toLowerCase();
        if (ignoredWords.contains(norm)) continue;
        if (seen.add('${r.label}|$norm')) {
          out.add(MetaIssue(found, r.label, r.suggestion));
        }
      }
    }
    return out;
  }

  /// Replaces only unsafe occurrences (respecting safe phrases & ignored words)
  /// using topic-aware replacements.
  static String softenContextAware(String text, {Set<String> ignoredWords = const {}}) {
    if (text.trim().isEmpty) return text;

    // Protect safe phrases with placeholders
    final saved = <String, String>{};
    var working = text;
    int idx = 0;
    for (final p in _safeContextPatterns) {
      working = working.replaceAllMapped(p, (m) {
        final token = '__SAFE_PHRASE_${idx++}__';
        saved[token] = m.group(0)!;
        return token;
      });
    }

    final victimRep = _contextualVictimReplacement(text);
    final replacements = <(RegExp, String)>[
      (RegExp(r'\btabrak\s+lari\b', caseSensitive: false), 'meninggalkan lokasi usai insiden'),
      (RegExp(r'\bkecelakaan\s+maut\b', caseSensitive: false), 'insiden lalu lintas serius'),
      (RegExp(r'\bkecelakaan\b', caseSensitive: false), 'insiden lalu lintas'),
      (RegExp(r'\bterkapar\b', caseSensitive: false), 'terjatuh di lokasi'),
      (RegExp(r'\bsekarat\b', caseSensitive: false), 'membutuhkan penanganan medis'),
      (RegExp(r'\bluka\s+parah\b', caseSensitive: false), 'mendapatkan penanganan medis'),
      (RegExp(r'\bkabur\b', caseSensitive: false), 'meninggalkan lokasi'),
      (RegExp(r'\bpelaku\b', caseSensitive: false), 'pihak yang diduga terlibat'),
      (RegExp(r'\bkorban\b', caseSensitive: false), victimRep),
      (RegExp(r'\bmengerikan\b', caseSensitive: false), 'memprihatinkan'),
      (RegExp(r'\btragis\b', caseSensitive: false), 'memprihatinkan'),
    ];

    for (final (pat, rep) in replacements) {
      working = working.replaceAllMapped(pat, (m) {
        final word = m.group(0)!.toLowerCase();
        if (ignoredWords.contains(word)) return m.group(0)!;
        return rep;
      });
    }

    for (final entry in saved.entries) {
      working = working.replaceAll(entry.key, entry.value);
    }
    return working;
  }

  /// Calls Google Gemini API to evaluate full journalistic context against latest
  /// Meta (Instagram/Facebook Reels/Threads) & YouTube Shorts safety guidelines.
  static Future<AiMetaResult> analyzeWithGemini({
    required String apiKey,
    required String source,
    required List<String> cards,
  }) async {
    final key = apiKey.trim();
    if (key.isEmpty) {
      return const AiMetaResult(
        ok: false,
        safe: false,
        summary: '',
        issues: [],
        rewrittenCards: [],
        error: 'API Key Gemini belum diisi.',
      );
    }

    final numbered = cards
        .asMap()
        .entries
        .map((e) => '[${e.key + 1}] ${e.value.trim()}')
        .join('\n');

    final prompt = '''
Kamu adalah editor kepatuhan konten (Content Policy & Safety Moderator) untuk Repostium Media (@repostium.id) yang mempublikasikan video berita singkat ke Meta (Instagram Reels, Facebook Reels, Threads) dan YouTube Shorts.

Tugasmu:
1. Evaluasi KONTEKS KALIMAT secara menyeluruh (bukan sekadar pencocokan kata mentah) terhadap kebijakan terbaru Meta Community Standards & YouTube Shorts Advertiser-Friendly / Restricted Content:
   - Kekerasan grafis, darah/luka eksplisit, jenazah, bunuh diri/self-harm.
   - Tuduhan kriminal tanpa asas praduga tak bersalah / pencemaran nama baik (misal menyebut "pelaku" atau "pembunuh" sebelum putusan resmi — ubah ke "pihak yang diduga terlibat").
   - Kata sensasional/clickbait berlebihan yang memicu shadowban ("mengerikan", "tragis", "sadis", "brutal", "tewas mengenaskan").
   - Ujaran kebencian, diskriminasi, disinformasi medis.
2. JANGAN menandai frasa yang konteksnya aman (contoh: "donor darah", "cek darah", "pelaku UMKM", "pelaku usaha", "rekaman CCTV kabur", "mati lampu", "membunuh hama").
3. Jika ada bagian yang berisiko, berikan alasan spesifik & padanan bahasa jurnalistik Indonesia yang netral, faktual, tidak mengarang fakta baru, dan tetap ringkas (cocok untuk textbox berita).
4. Berikan `rewritten_cards` dengan jumlah elemen SAMA PERSIS (${cards.length} kartu), ALL-CAPS, siap pakai.

Label sumber: $source
Daftar kartu teks:
$numbered

Balas HANYA dengan JSON valid tanpa markdown fence, format persis:
{
  "safe": true/false,
  "summary": "Ringkasan singkat 1 kalimat dalam bahasa Indonesia",
  "issues": [
    {"found": "kata/frasa berisiko", "reason": "alasan kebijakan Meta", "suggestion": "pengganti aman sesuai konteks"}
  ],
  "rewritten_cards": ["KARTU 1 AMAN", "KARTU 2 AMAN"]
}
''';

    final models = ['gemini-3.5-flash-lite', 'gemini-3.8-flash', 'gemini-2.5-flash'];
    String lastErr = 'Gagal menghubungi Gemini API.';
    AiModerationErrorKind lastKind = AiModerationErrorKind.networkOrService;

    for (final model in models) {
      try {
        final uri = Uri.parse(
          'https://generativelanguage.googleapis.com/v1beta/models/$model:generateContent?key=${Uri.encodeQueryComponent(key)}',
        );
        final client = HttpClient()..connectionTimeout = const Duration(seconds: 12);
        try {
          final req = await client.postUrl(uri);
          req.headers.contentType = ContentType.json;
          req.write(jsonEncode({
            'contents': [
              {
                'parts': [
                  {'text': prompt}
                ]
              }
            ],
            'generationConfig': {
              'temperature': 0.2,
              'responseMimeType': 'application/json',
            },
          }));
          final resp = await req.close().timeout(const Duration(seconds: 25));
          final body = await resp.transform(utf8.decoder).join();
          if (resp.statusCode < 200 || resp.statusCode >= 300) {
            String msg = 'HTTP ${resp.statusCode}';
            try {
              final errJson = jsonDecode(body) as Map<String, dynamic>;
              final m = (errJson['error']?['message'] ?? '').toString();
              if (m.isNotEmpty) msg = m;
            } catch (_) {}
            final low = msg.toLowerCase();
            if (resp.statusCode == 401 ||
                resp.statusCode == 403 ||
                low.contains('api key') ||
                low.contains('api_key') ||
                low.contains('permission_denied')) {
              lastKind = AiModerationErrorKind.invalidKey;
            } else {
              lastKind = AiModerationErrorKind.networkOrService;
            }
            lastErr = '$model: $msg';
            continue;
          }

          final parsed = jsonDecode(body) as Map<String, dynamic>;
          final candidates = parsed['candidates'] as List? ?? [];
          if (candidates.isEmpty) {
            lastKind = AiModerationErrorKind.networkOrService;
            lastErr = '$model: respons kosong.';
            continue;
          }
          final parts = candidates[0]['content']?['parts'] as List? ?? [];
          final rawText = parts
              .whereType<Map>()
              .where((p) => p['thought'] != true && (p['text']?.toString().trim().isNotEmpty ?? false))
              .map((p) => p['text'].toString())
              .join('')
              .trim();
          final cleaned = rawText
              .replaceAll(RegExp(r'^```json\s*', caseSensitive: false), '')
              .replaceAll(RegExp(r'^```\s*'), '')
              .replaceAll(RegExp(r'\s*```$'), '')
              .trim();
          final data = jsonDecode(cleaned) as Map<String, dynamic>;
          final safe = data['safe'] == true;
          final summary = (data['summary'] ?? '').toString().trim();
          final rawIssues = data['issues'] as List? ?? [];
          final issues = rawIssues.whereType<Map>().map((m) {
            final found = (m['found'] ?? '').toString().trim();
            final reason = (m['reason'] ?? 'Kebijakan Meta').toString().trim();
            final suggestion = (m['suggestion'] ?? '').toString().trim();
            return MetaIssue(found, reason, suggestion);
          }).where((e) => e.found.isNotEmpty).toList();

          final rewritten = (data['rewritten_cards'] as List? ?? [])
              .map((e) => e.toString().trim().toUpperCase())
              .where((e) => e.isNotEmpty)
              .toList();

          return AiMetaResult(
            ok: true,
            safe: safe && issues.isEmpty,
            summary: summary.isEmpty
                ? (issues.isEmpty
                    ? 'Gemini AI: Konteks kalimat aman dari pelanggaran Meta & YouTube Shorts.'
                    : 'Gemini AI menemukan ${issues.length} frasa yang berisiko melanggar kebijakan Meta.')
                : summary,
            issues: issues,
            rewrittenCards: rewritten,
          );
        } finally {
          client.close(force: true);
        }
      } catch (e) {
        lastKind = AiModerationErrorKind.networkOrService;
        lastErr = '$model: $e';
      }
    }

    return AiMetaResult(
      ok: false,
      safe: false,
      summary: '',
      issues: const [],
      rewrittenCards: const [],
      error: lastErr,
      errorKind: lastKind,
    );
  }
}
