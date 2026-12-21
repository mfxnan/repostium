import 'dart:async';
import 'package:flutter/services.dart';
import '../models/studio_models.dart';

class NativeBridge {
  static const MethodChannel _ch = MethodChannel('id.repostium.studio/native');
  static const EventChannel _ev = EventChannel('id.repostium.studio/events');

  static Stream<Map<String, dynamic>> get events {
    return _ev.receiveBroadcastStream().map((e) {
      if (e is Map) {
        return Map<String, dynamic>.from(e);
      }
      return <String, dynamic>{};
    }).handleError((_) {});
  }

  static Future<List<MediaItem>> pickMedia({bool useFiles = false}) async {
    try {
      final res = await _ch.invokeMethod(useFiles ? 'pickMediaFiles' : 'pickMedia');
      if (res is List) {
        return res.whereType<Map>().map((m) {
          return MediaItem(
            name: (m['name'] ?? 'media').toString(),
            uri: (m['uri'] ?? '').toString(),
            mimeType: (m['mimeType'] ?? 'video/mp4').toString(),
            isImage: (m['isImage'] as bool?) ?? false,
            dur: (m['dur'] as num?)?.toDouble() ?? 5.0,
            thumb: (m['thumb'] ?? '').toString(),
          );
        }).toList();
      }
    } catch (_) {}
    return [];
  }

  static Future<Map<String, dynamic>?> pickAudio() async {
    try {
      final res = await _ch.invokeMethod('pickAudio');
      if (res is Map) return Map<String, dynamic>.from(res);
    } catch (_) {}
    return null;
  }

  static Future<Map<String, dynamic>?> pickOverlayImage() async {
    try {
      final res = await _ch.invokeMethod('pickOverlayImage');
      if (res is Map) return Map<String, dynamic>.from(res);
    } catch (_) {}
    return null;
  }

  static Future<Map<String, dynamic>?> pickBannerImage(String kind) async {
    try {
      final res = await _ch.invokeMethod('pickBannerImage', {'kind': kind});
      if (res is Map) return Map<String, dynamic>.from(res);
    } catch (_) {}
    return null;
  }

  static Future<void> videoLoad({
    required String uri,
    required double sec,
    required bool play,
    required bool muted,
  }) async {
    try {
      await _ch.invokeMethod('videoLoad', {
        'uri': uri,
        'sec': sec,
        'play': play,
        'muted': muted,
      });
    } catch (_) {}
  }

  static Future<void> videoSeek(double sec) async {
    try {
      await _ch.invokeMethod('videoSeek', {'sec': sec});
    } catch (_) {}
  }

  static Future<void> videoPause() async {
    try {
      await _ch.invokeMethod('videoPause');
    } catch (_) {}
  }

  static Future<bool> previewAudio(String mood, String uri, double volume) async {
    try {
      final ok = await _ch.invokeMethod('previewAudio', {
        'mood': mood,
        'uri': uri,
        'volume': volume,
      });
      return ok == true;
    } catch (_) {
      return false;
    }
  }

  static Future<void> stopAudio() async {
    try {
      await _ch.invokeMethod('stopAudio');
    } catch (_) {}
  }

  static Future<Map<String, dynamic>> parseScript(String raw) async {
    try {
      final res = await _ch.invokeMethod('parseScript', {'raw': raw});
      if (res is Map) return Map<String, dynamic>.from(res);
    } catch (_) {}
    // Pure Dart fallback for tests & offline
    final lines = raw
        .split('\n')
        .map((l) => l.trim())
        .where((l) => l.isNotEmpty)
        .toList();
    final cards = <Map<String, dynamic>>[];
    final tsReg = RegExp(
      r'^\s*[\*\[\(]*\s*(\d{1,2})\s*[-–—]\s*(\d{1,2})\s*(?:detik|dtk|sec|s)\b[\*\]\)]*\s*[:\-|]?\s*(.*)$',
      caseSensitive: false,
    );
    double pendingDur = 5.0;
    for (final line in lines) {
      final m = tsReg.firstMatch(line);
      if (m != null) {
        final s0 = int.tryParse(m.group(1) ?? '0') ?? 0;
        final s1 = int.tryParse(m.group(2) ?? '5') ?? 5;
        pendingDur = (s1 - s0).clamp(1, 60).toDouble();
        final rest = (m.group(3) ?? '').trim();
        if (rest.isNotEmpty) {
          cards.add({'text': rest.toUpperCase(), 'dur': pendingDur});
          pendingDur = 5.0;
        }
      } else {
        cards.add({'text': line.toUpperCase(), 'dur': pendingDur});
        pendingDur = 5.0;
      }
    }
    return {
      'title': cards.isNotEmpty ? cards.first['text'] : 'BERITA REPOSTIUM',
      'slug': 'berita_repostium',
      'source': _detectSourceFallback(raw),
      'cards': cards,
    };
  }

  static Future<String> detectSource(String raw) async {
    try {
      final res = await _ch.invokeMethod('detectSource', {'raw': raw});
      if (res is String && res.isNotEmpty) return res;
    } catch (_) {}
    return _detectSourceFallback(raw);
  }

  static String _detectSourceFallback(String raw) {
    final m1 = RegExp(r'\b(sc\/[A-Za-z0-9._-]+)', caseSensitive: false).firstMatch(raw);
    if (m1 != null) return m1.group(1)!.toLowerCase();
    final m2 = RegExp(r'@([A-Za-z0-9._]{3,})').firstMatch(raw);
    if (m2 != null) return 'sc/${m2.group(1)!.toLowerCase()}';
    return 'sc/';
  }

  static Future<List<MetaIssue>> checkMeta(String source, String text) async {
    try {
      final res = await _ch.invokeMethod('checkMeta', {'source': source, 'text': text});
      if (res is List) {
        return res.whereType<Map>().map((m) {
          return MetaIssue(
            (m['found'] ?? '').toString(),
            (m['label'] ?? '').toString(),
            (m['suggestion'] ?? '').toString(),
          );
        }).toList();
      }
    } catch (_) {}
    return [];
  }

  static Future<String> softenMeta(String text) async {
    try {
      final res = await _ch.invokeMethod('softenMeta', {'text': text});
      if (res is String) return res;
    } catch (_) {}
    return text;
  }

  static Future<void> startGpuRender(String payloadJson) async {
    try {
      await _ch.invokeMethod('startGpuRender', {'payload': payloadJson});
    } catch (_) {}
  }

  static Future<void> cancelGpuRender() async {
    try {
      await _ch.invokeMethod('cancelGpuRender');
    } catch (_) {}
  }

  static Future<void> shareLastRender() async {
    try {
      await _ch.invokeMethod('shareLastRender');
    } catch (_) {}
  }

  static Future<void> openLastRender() async {
    try {
      await _ch.invokeMethod('openLastRender');
    } catch (_) {}
  }

  static Future<void> saveDraft(String json) async {
    try {
      await _ch.invokeMethod('saveDraft', {'json': json});
    } catch (_) {}
  }

  static Future<String> loadDraft() async {
    try {
      final res = await _ch.invokeMethod('loadDraft');
      return (res as String?) ?? '';
    } catch (_) {
      return '';
    }
  }

  static Future<String> getAppVersion() async {
    try {
      final res = await _ch.invokeMethod('getAppVersion');
      if (res is String && res.trim().isNotEmpty) return res.trim();
    } catch (_) {}
    return '3.0.8';
  }

  static Future<void> openUrl(String url) async {
    try {
      await _ch.invokeMethod('openUrl', {'url': url});
    } catch (_) {}
  }

  static Future<bool> downloadAndInstallApk(String url) async {
    try {
      final res = await _ch.invokeMethod('downloadAndInstallApk', {'url': url});
      return res == true;
    } catch (_) {
      return false;
    }
  }
}
