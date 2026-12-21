import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:repostium_studio/main.dart';
import 'package:repostium_studio/models/studio_models.dart';
import 'package:repostium_studio/services/app_updater.dart';

const String _kTinyPng =
    'data:image/png;base64,iVBORw0KGgoAAAANSUhEUgAAAAQAAAAECAYAAACp8Z5+AAAAF0lEQVR42mP8z8BQz0AEYBxVSF+FABJADveWkH6oAAAAAElFTkSuQmCC';

void main() {
  testWidgets('Repostium Studio v3.0 Flutter UI, 15 fonts, O1 PiP & native GestureDetector trim handles', (tester) async {
    tester.view.physicalSize = const Size(390, 844);
    tester.view.devicePixelRatio = 1.0;
    addTearDown(tester.view.resetPhysicalSize);
    addTearDown(tester.view.resetDevicePixelRatio);

    final ctrl = StudioController();
    addTearDown(ctrl.dispose);

    ctrl.zoomPx = 14.0;
    ctrl.bahan.add(MediaItem(name: 'klip1.mp4', uri: 'vid1.mp4', mimeType: 'video/mp4', isImage: false, dur: 15.0));
    ctrl.clips.add(ClipItem(name: 'klip1.mp4', uri: 'vid1.mp4', isImage: false, t0: 2.0, t1: 10.0, dur: 8.0));
    ctrl.bgmMood = 'berita';
    ctrl.bgmStartSec = 0.0;
    ctrl.bgmEndSec = 8.0;

    await tester.pumpWidget(RepostiumStudioApp(controller: ctrl));
    await tester.pumpAndSettle();

    // 1. Clean Topbar + 15 Offline Bundled Fonts check
    expect(find.text('Repostium'), findsOneWidget);
    expect(find.text('Terang'), findsOneWidget);
    expect(find.text('Ekspor'), findsOneWidget);
    expect(kBundledFonts.length, 15);
    expect(kBundledFonts.any((f) => f.id == 'steady'), isTrue);

    // 2. V1 Native GestureDetector Trim Out & Trim In
    ctrl.selectClip(0);
    await tester.pumpAndSettle();
    await tester.drag(find.byKey(const ValueKey('v1_trim_right_0')), const Offset(56, 0));
    await tester.pumpAndSettle();
    expect(ctrl.clips[0].dur, greaterThan(9.5));

    final durBeforeIn = ctrl.clips[0].dur;
    await tester.drag(find.byKey(const ValueKey('v1_trim_left_0')), const Offset(42, 0));
    await tester.pumpAndSettle();
    expect(ctrl.clips[0].t0, greaterThan(2.5));
    expect(ctrl.clips[0].dur, lessThan(durBeforeIn));

    // 3. T1 Card Native Trim Out
    ctrl.selectCard(0);
    await tester.pumpAndSettle();
    await tester.drag(find.byKey(const ValueKey('t1_trim_right_0')), const Offset(56, 0));
    await tester.pumpAndSettle();
    expect(ctrl.cards[0].dur, greaterThan(6.5));

    // 4. O1 Overlay PiP add + Contextual Dock + Native Trim Out
    ctrl.setPlayhead(1.0, syncVideo: false);
    ctrl.addOverlayItem('Bukti', _kTinyPng);
    await tester.pumpAndSettle();
    expect(find.text('+ Overlay'), findsOneWidget);
    expect(find.text('Besar'), findsOneWidget);

    final ovEndBefore = ctrl.overlays[0].end;
    await tester.drag(find.byKey(const ValueKey('o1_trim_right_0')), const Offset(56, 0));
    await tester.pumpAndSettle();
    expect(ctrl.overlays[0].end, greaterThan(ovEndBefore + 1.5));

    // 5. A1 Audio BGM Native Trim Out
    ctrl.selectAudio();
    await tester.pumpAndSettle();
    await tester.drag(find.byKey(const ValueKey('a1_trim_right')), const Offset(-56, 0));
    await tester.pumpAndSettle();
    expect(ctrl.bgmEndSec, lessThan(7.0));

    // 6. Verify Inline CapCut Panel never covers 9:16 PreviewStage (aligned to timeline top)
    ctrl.clearSelection();
    await tester.pumpAndSettle();
    final previewRectBefore = tester.getRect(find.byType(AspectRatio).first);
    await tester.tap(find.text('Frame'));
    await tester.pumpAndSettle();
    expect(find.text('Crop, Zoom, Geser & Blur'), findsOneWidget);
    final previewRectWithPanel = tester.getRect(find.byType(AspectRatio).first);
    final panelHeaderRect = tester.getRect(find.text('Crop, Zoom, Geser & Blur'));
    // Preview size must remain identical and panel top must stay BELOW the preview bottom!
    expect(previewRectWithPanel.height, closeTo(previewRectBefore.height, 2.0));
    expect(panelHeaderRect.top, greaterThanOrEqualTo(previewRectWithPanel.bottom - 2.0));

    // 7. Verify long Indonesian news text auto-fits cleanly + Light Mode + Bersihkan button + Galeri button
    ctrl.cards[0].text =
        'SITUASI BERUBAH KETIKA SALAH SATU PELAKU MELEMPAR TAS HINGGA MENGENAI KABINA PENUMPANG';
    ctrl.rawScript = '00-05 DETIK CONTOH NASKAH';
    ctrl.toggleTheme(); // switch to Light Mode
    await tester.pumpAndSettle();
    expect(find.text('Gelap'), findsOneWidget);

    await tester.tap(find.text('Teks'));
    await tester.pumpAndSettle();
    expect(find.text('Bersihkan'), findsOneWidget);
    await tester.tap(find.text('Bersihkan'));
    await tester.pumpAndSettle();
    expect(ctrl.rawScript, isEmpty);

    await tester.tap(find.text('Media'));
    await tester.pumpAndSettle();
    expect(find.text('Galeri Video & Foto'), findsOneWidget);
    expect(find.text('File'), findsOneWidget);

    await tester.tap(find.text('Selesai'));
    await tester.pumpAndSettle();
    expect(find.text('Media & Klip'), findsNothing);
  });

  test('Target duration engine matches 60s/90s script (looping short 30s video), 59.5s highlights, orig, and custom', () {
    final ctrl = StudioController();
    addTearDown(ctrl.dispose);

    // 1 video mentah 30 detik + naskah 1 menit (12 kartu x 5 detik = 60 detik)
    ctrl.bahan.add(MediaItem(name: 'clip30.mp4', uri: 'clip30.mp4', mimeType: 'video/mp4', isImage: false, dur: 30.0));
    ctrl.cards
      ..clear()
      ..addAll(List.generate(12, (i) => TextCardItem(text: 'KARTU ${i + 1}', dur: 5.0)));

    // Case A: Ikuti Durasi Teks Naskah (60s) dengan video 30s -> harus otomatis loop jadi 60.0s!
    ctrl.setTargetDurMode('cards');
    expect(ctrl.totalCardsDur, closeTo(60.0, 0.05));
    expect(ctrl.totalClipsDur, closeTo(60.0, 0.1));
    expect(ctrl.clips.length, 2); // 30s + 30s = 60s
    expect(ctrl.allowsOver60, isTrue);

    // Case B: Naskah 90 detik (>1 menit) dengan video 30s -> otomatis loop jadi 90.0s!
    ctrl.cards.addAll(List.generate(6, (i) => TextCardItem(text: 'EXTRA ${i + 1}', dur: 5.0)));
    ctrl.syncClipsIfAuto();
    expect(ctrl.totalCardsDur, closeTo(90.0, 0.05));
    expect(ctrl.totalClipsDur, closeTo(90.0, 0.1));
    expect(ctrl.clips.length, 3); // 30s + 30s + 30s = 90s

    // Case C: Custom 75s dengan video 30s -> 30s + 30s + 15s = 75.0s!
    ctrl.setTargetDurMode('custom');
    ctrl.setCustomDurSec(75.0, commit: true);
    expect(ctrl.totalClipsDur, closeTo(75.0, 0.1));
    expect(ctrl.allowsOver60, isTrue);

    // Case D: Ikuti Durasi Klip Video Asli -> kembali tepat 30.0s!
    ctrl.setTargetDurMode('orig');
    expect(ctrl.totalClipsDur, closeTo(30.0, 0.1));
    expect(ctrl.clips.length, 1);

    // Case E: Video panjang 90s dengan target ~1 Menit (59.5s) -> tepat 59.5s (2 segmen sorotan)
    ctrl.bahan
      ..clear()
      ..add(MediaItem(name: 'long90.mp4', uri: 'long90.mp4', mimeType: 'video/mp4', isImage: false, dur: 90.0));
    ctrl.setTargetDurMode('59.5');
    expect(ctrl.totalClipsDur, closeTo(59.5, 0.1));
    expect(ctrl.clips.length, 2);
    expect(ctrl.allowsOver60, isFalse);
  });

  testWidgets('Official banner text never clips on 4-line news cards (IMG_4368 & IMG_4369 regression)', (tester) async {
    tester.view.physicalSize = const Size(390, 844);
    tester.view.devicePixelRatio = 1.0;
    addTearDown(tester.view.resetPhysicalSize);
    addTearDown(tester.view.resetDevicePixelRatio);

    final ctrl = StudioController();
    addTearDown(ctrl.dispose);

    final samples = [
      'BERDASARKAN PERCAKAPAN DI KOLOM KOMENTAR, PRIA TERSEBUT DIDUGA TERLIBAT AKSI PENCURIAN UANG',
      'NAMUN, HUBUNGAN KEDUA WILAYAH TERSEBUT DENGAN LOKASI KEJADIAN MASIH BELUM DAPAT DIPASTIKAN',
    ];

    await tester.pumpWidget(RepostiumStudioApp(controller: ctrl));
    await tester.pumpAndSettle();

    final stageRect = tester.getRect(find.byType(AspectRatio).first);
    final sc = stageRect.width / 1080.0;
    final safeTop = stageRect.top + 1510.0 * sc;
    final safeBottom = stageRect.top + 1738.0 * sc;

    // Even if user previously saved textYOffset = -80, text MUST NOT overlap sc/ black pill!
    ctrl.banner.textYOffset = -80;
    for (final sample in samples) {
      ctrl.cards[0].text = sample;
      ctrl.refresh();
      await tester.pumpAndSettle();

      final srcRect = tester.getRect(find.byKey(const ValueKey('official_banner_source')));
      final textRect = tester.getRect(find.byKey(const ValueKey('official_banner_text')));
      expect(textRect.top, greaterThan(srcRect.bottom));
      expect(textRect.top, greaterThanOrEqualTo(safeTop - 1.0));
      expect(textRect.bottom, lessThanOrEqualTo(safeBottom + 1.0));
    }
  });

  test('Context-Aware Meta Moderation avoids false positives & adapts replacements to topic', () {
    final ctrl = StudioController();
    addTearDown(ctrl.dispose);

    // Safe phrases must NOT trigger false positives
    ctrl.cards[0].text = 'AKSI DONOR DARAH PELAKU UMKM DI ALUN-ALUN SAAT MATI LAMPU DAN REKAMAN CCTV KABUR';
    ctrl.checkMetaLive();
    expect(ctrl.metaIssues, isEmpty);

    // Disaster context: "korban" -> "warga terdampak" (NOT "pengendara")
    ctrl.cards[0].text = 'RATUSAN KORBAN BANJIR MENGUNGSI KE POSKO DARURAT';
    ctrl.checkMetaLive();
    expect(ctrl.metaIssues.length, 1);
    expect(ctrl.metaIssues.first.suggestion, 'warga terdampak');

    ctrl.softenAllCards();
    expect(ctrl.cards[0].text, contains('WARGA TERDAMPAK BANJIR'));
    expect(ctrl.metaIssues, isEmpty);

    // Ignore per-word works
    ctrl.cards[0].text = 'WARGA MENGERUMUNI LOKASI KECELAKAAN';
    ctrl.checkMetaLive();
    expect(ctrl.metaIssues.length, 1);
    ctrl.ignoreMetaIssue('KECELAKAAN');
    expect(ctrl.metaIssues, isEmpty);
  });

  testWidgets('In-app updater compares semver and renders Update badge + dialog when newer release exists', (tester) async {
    tester.view.physicalSize = const Size(390, 844);
    tester.view.devicePixelRatio = 1.0;
    addTearDown(tester.view.resetPhysicalSize);
    addTearDown(tester.view.resetDevicePixelRatio);

    expect(AppUpdater.isNewerVersion('v3.0.8', '3.0.7'), isTrue);
    expect(AppUpdater.isNewerVersion('v3.1.0', '3.0.9'), isTrue);
    expect(AppUpdater.isNewerVersion('v3.0.7', '3.0.7'), isFalse);
    expect(AppUpdater.isNewerVersion('v3.0.6', '3.0.7'), isFalse);

    final ctrl = StudioController();
    addTearDown(ctrl.dispose);
    ctrl.currentAppVersion = '3.0.7';
    ctrl.availableUpdate = const AppUpdateInfo(
      version: 'v3.0.8',
      notes: 'Update langsung dari dalam aplikasi Android',
      releaseUrl: 'https://github.com/mfxnan/repostium/releases/tag/v3.0.8',
      apkUrl: 'https://github.com/mfxnan/repostium/releases/download/v3.0.8/RepostiumStudio-GPU-v3.0.8.apk',
    );

    await tester.pumpWidget(RepostiumStudioApp(controller: ctrl));
    await tester.pumpAndSettle();

    expect(find.byKey(const ValueKey('update_badge_btn')), findsOneWidget);
    await tester.tap(find.byKey(const ValueKey('update_badge_btn')));
    await tester.pumpAndSettle();
    expect(find.text('Update Tersedia (v3.0.8)'), findsOneWidget);
    await tester.tap(find.text('Nanti'));
    await tester.pumpAndSettle();
  });
}

