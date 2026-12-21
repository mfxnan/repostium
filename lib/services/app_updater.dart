import 'dart:convert';
import 'dart:io';

class AppUpdateInfo {
  final String version;
  final String notes;
  final String releaseUrl;
  final String apkUrl;

  const AppUpdateInfo({
    required this.version,
    required this.notes,
    required this.releaseUrl,
    required this.apkUrl,
  });
}

class AppUpdateCheckResult {
  final AppUpdateInfo? update;
  final String latestTag;
  final String error;

  const AppUpdateCheckResult({
    this.update,
    this.latestTag = '',
    this.error = '',
  });

  bool get hasUpdate => update != null;
  bool get hasError => error.isNotEmpty;
}

class AppUpdater {
  static const String latestReleaseApi =
      'https://api.github.com/repos/mfxnan/repostium/releases/latest';

  static List<int> _parseSemver(String raw) {
    final clean = raw.trim().toLowerCase().replaceFirst(RegExp(r'^v'), '').split('+').first.split('-').first;
    final parts = clean.split('.');
    return List.generate(3, (i) => i < parts.length ? (int.tryParse(parts[i]) ?? 0) : 0);
  }

  static bool isNewerVersion(String latest, String current) {
    final a = _parseSemver(latest);
    final b = _parseSemver(current);
    for (int i = 0; i < 3; i++) {
      if (a[i] > b[i]) return true;
      if (a[i] < b[i]) return false;
    }
    return false;
  }

  static Future<AppUpdateInfo?> checkLatest(String currentVersion) async {
    final res = await checkLatestDetailed(currentVersion);
    return res.update;
  }

  static Future<AppUpdateCheckResult> checkLatestDetailed(String currentVersion) async {
    final client = HttpClient()..connectionTimeout = const Duration(seconds: 8);
    try {
      final req = await client.getUrl(Uri.parse(latestReleaseApi));
      req.headers.set('Accept', 'application/vnd.github+json');
      req.headers.set('User-Agent', 'RepostiumStudio/$currentVersion');
      final resp = await req.close().timeout(const Duration(seconds: 10));
      if (resp.statusCode != 200) {
        return AppUpdateCheckResult(error: 'Gagal cek rilis GitHub (HTTP ${resp.statusCode}).');
      }
      final body = await resp.transform(utf8.decoder).join();
      final data = jsonDecode(body) as Map<String, dynamic>;
      final tag = (data['tag_name'] ?? '').toString().trim();
      if (tag.isEmpty) {
        return const AppUpdateCheckResult(error: 'Data versi rilis tidak ditemukan.');
      }
      if (!isNewerVersion(tag, currentVersion)) {
        return AppUpdateCheckResult(latestTag: tag);
      }

      final releaseUrl = (data['html_url'] ?? 'https://github.com/mfxnan/repostium/releases/latest').toString();
      final notes = (data['body'] ?? '').toString().trim();
      String apkUrl = '';
      final assets = data['assets'] as List? ?? [];
      for (final a in assets) {
        if (a is Map) {
          final name = (a['name'] ?? '').toString().toLowerCase();
          final dl = (a['browser_download_url'] ?? '').toString();
          if (name.endsWith('.apk') && dl.isNotEmpty) {
            apkUrl = dl;
            break;
          }
        }
      }
      return AppUpdateCheckResult(
        latestTag: tag,
        update: AppUpdateInfo(
          version: tag,
          notes: notes,
          releaseUrl: releaseUrl,
          apkUrl: apkUrl,
        ),
      );
    } catch (e) {
      return AppUpdateCheckResult(error: 'Tidak dapat terhubung ke server rilis ($e).');
    } finally {
      client.close(force: true);
    }
  }
}
