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

    // 4. Banner tab removed + O1 Overlay PiP add + Contextual Dock + Native Trim Out
    expect(find.text('Banner'), findsNothing);
    expect(find.byKey(const ValueKey('official_banner_text')), findsOneWidget);
    ctrl.setPlayhead(1.0, syncVideo: false);
    ctrl.addOverlayItem('Bukti', _kTinyPng);
    await tester.pumpAndSettle();
    expect(find.text('+ Overlay'), findsOneWidget);
    expect(find.text('Crop'), findsOneWidget);
    expect(find.text('Reset'), findsOneWidget);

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

    // Official banner stays strictly inside safe box without customization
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

  testWidgets('In-app updater compares semver and renders About button + update notif dot & dialog when newer release exists', (tester) async {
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
    ctrl.isCheckingUpdate = true; // prevent network call in widget test
    ctrl.currentAppVersion = '3.1.2';
    ctrl.availableUpdate = const AppUpdateInfo(
      version: 'v3.1.3',
      notes: 'Tombol About dengan notifikasi update di pojok kanan atas',
      releaseUrl: 'https://github.com/mfxnan/repostium/releases/tag/v3.1.3',
      apkUrl: 'https://github.com/mfxnan/repostium/releases/download/v3.1.3/RepostiumStudio-GPU-v3.1.3.apk',
    );

    await tester.pumpWidget(RepostiumStudioApp(controller: ctrl));
    await tester.pumpAndSettle();

    expect(find.byKey(const ValueKey('about_topbar_btn')), findsOneWidget);
    expect(find.byKey(const ValueKey('about_update_dot')), findsOneWidget);
    await tester.tap(find.byKey(const ValueKey('about_topbar_btn')));
    await tester.pumpAndSettle();
    expect(find.text('Repostium Studio'), findsOneWidget);
    expect(find.text('Versi saat ini: v3.1.2'), findsOneWidget);
    expect(find.text('Update Tersedia (v3.1.3)'), findsOneWidget);
    expect(find.byKey(const ValueKey('about_install_update_btn')), findsOneWidget);
    await tester.tap(find.text('Tutup'));
    await tester.pumpAndSettle();
  });

  testWidgets('Direct-on-preview PiP/Overlay drag, resize, rotate, crop, multi-overlay & 5-state moderation status', (tester) async {
    tester.view.physicalSize = const Size(390, 844);
    tester.view.devicePixelRatio = 1.0;
    addTearDown(tester.view.resetPhysicalSize);
    addTearDown(tester.view.resetDevicePixelRatio);

    final ctrl = StudioController();
    addTearDown(ctrl.dispose);
    ctrl.setPlayhead(1.0, syncVideo: false);
    ctrl.addOverlayItem('Layer1', _kTinyPng);
    ctrl.addOverlayItem('Layer2', _kTinyPng);
    ctrl.setOverlayTransform(1, x: 0.78, y: 0.20, scale: 0.22);
    ctrl.selectOverlay(0);

    await tester.pumpWidget(RepostiumStudioApp(controller: ctrl));
    await tester.pumpAndSettle();

    // 1. Move / Drag overlay 0 directly on preview without affecting overlay 1
    final x0 = ctrl.overlays[0].x;
    final y0 = ctrl.overlays[0].y;
    final x1 = ctrl.overlays[1].x;
    await tester.drag(find.byKey(const ValueKey('ov_drag_0')), const Offset(25, 20));
    await tester.pumpAndSettle();
    expect(ctrl.overlays[0].x, greaterThan(x0));
    expect(ctrl.overlays[0].y, greaterThan(y0));
    expect(ctrl.overlays[1].x, equals(x1));

    // 2. Resize via corner handle
    final s0 = ctrl.overlays[0].scale;
    await tester.drag(find.byKey(const ValueKey('ov_resize_br_0')), const Offset(22, 22));
    await tester.pumpAndSettle();
    expect(ctrl.overlays[0].scale, greaterThan(s0));

    // 3. Rotate via top rotation handle
    await tester.drag(find.byKey(const ValueKey('ov_rotate_0')), const Offset(28, 12));
    await tester.pumpAndSettle();
    expect(ctrl.overlays[0].rotation.abs(), greaterThan(5.0));

    // 4. Enter Crop mode directly on preview, drag left crop handle, confirm
    await tester.tap(find.text('Crop'));
    await tester.pumpAndSettle();
    expect(find.byKey(const ValueKey('ov_crop_l_0')), findsOneWidget);
    await tester.drag(find.byKey(const ValueKey('ov_crop_l_0')), const Offset(30, 0));
    await tester.pumpAndSettle();
    expect(ctrl.overlays[0].cropLeft, greaterThan(0.05));
    await tester.tap(find.text('Selesai'));
    await tester.pumpAndSettle();
    expect(ctrl.isCroppingOverlay, isFalse);

    // 5. Moderation status when API key is unset -> builtinOffline (no false red error!)
    ctrl.clearSelection();
    await tester.pumpAndSettle();
    await tester.tap(find.text('Teks'));
    await tester.pumpAndSettle();
    await ctrl.checkMetaWithGemini();
    await tester.pumpAndSettle();
    expect(ctrl.moderationStatus, ModerationStatusKind.builtinOffline);
    expect(ctrl.aiMetaError, isEmpty);
    expect(find.byKey(const ValueKey('meta_status_label')), findsOneWidget);

    // 6. Gemini API Key expander stays open while typing (no collapse on notifyListeners)
    await tester.dragUntilVisible(
      find.byKey(const ValueKey('gemini_key_toggle')),
      find.byType(ListView).first,
      const Offset(0, -150),
    );
    await tester.pumpAndSettle();
    await tester.tap(find.byKey(const ValueKey('gemini_key_toggle')));
    await tester.pumpAndSettle();
    expect(find.byKey(const ValueKey('gemini_key_input')), findsOneWidget);
    await tester.enterText(find.byKey(const ValueKey('gemini_key_input')), 'AIzaTestKey123');
    await tester.pumpAndSettle();
    expect(find.byKey(const ValueKey('gemini_key_input')), findsOneWidget);
    expect(ctrl.geminiApiKey, 'AIzaTestKey123');
  });

  testWidgets('Always-visible About button (no notif dot when up-to-date) & overlay crop Undo restores pre-crop bounds with stable ID', (tester) async {
    tester.view.physicalSize = const Size(390, 844);
    tester.view.devicePixelRatio = 1.0;
    addTearDown(tester.view.resetPhysicalSize);
    addTearDown(tester.view.resetDevicePixelRatio);

    final ctrl = StudioController();
    addTearDown(ctrl.dispose);
    ctrl.isCheckingUpdate = true; // prevent network call in widget test
    ctrl.currentAppVersion = '3.1.3';
    ctrl.availableUpdate = null;

    await tester.pumpWidget(RepostiumStudioApp(controller: ctrl));
    await tester.pump();

    // About button is always visible without red dot when up-to-date
    expect(find.byKey(const ValueKey('about_topbar_btn')), findsOneWidget);
    expect(find.byKey(const ValueKey('about_update_dot')), findsNothing);
    await tester.tap(find.byKey(const ValueKey('about_topbar_btn')));
    await tester.pump();
    expect(find.text('Repostium Studio'), findsOneWidget);
    expect(find.text('Versi saat ini: v3.1.3'), findsOneWidget);
    expect(find.byKey(const ValueKey('about_check_update_btn')), findsOneWidget);
    await tester.tap(find.text('Tutup'));
    await tester.pumpAndSettle();

    // Crop + Confirm + Undo must restore cropLeft to 0.0 and keep same overlay ID
    ctrl.addOverlayItem('CropTest', _kTinyPng);
    final origId = ctrl.overlays[0].id;
    ctrl.selectOverlay(0);
    ctrl.enterOverlayCrop();
    ctrl.updateOverlayCrop(left: 0.25);
    ctrl.confirmOverlayCrop();
    expect(ctrl.overlays[0].cropLeft, closeTo(0.25, 0.001));

    ctrl.undo();
    expect(ctrl.overlays[0].cropLeft, closeTo(0.0, 0.001));
    expect(ctrl.overlays[0].id, equals(origId));
  });

  testWidgets('Selecting clip preserves playhead and Split cuts the exact clip under center playhead line', (tester) async {
    tester.view.physicalSize = const Size(390, 844);
    tester.view.devicePixelRatio = 1.0;
    addTearDown(tester.view.resetPhysicalSize);
    addTearDown(tester.view.resetDevicePixelRatio);

    final ctrl = StudioController();
    addTearDown(ctrl.dispose);
    ctrl.isCheckingUpdate = true;
    ctrl.clips.addAll([
      ClipItem(name: 'a.mp4', uri: 'a.mp4', isImage: false, t0: 1.0, t1: 11.0, dur: 10.0),
      ClipItem(name: 'b.mp4', uri: 'b.mp4', isImage: false, t0: 0.0, t1: 8.0, dur: 8.0),
    ]);

    await tester.pumpWidget(RepostiumStudioApp(controller: ctrl));
    await tester.pumpAndSettle();

    // 1. Place playhead at 13.5s (inside Clip #2: 10.0..18.0), then tap Clip #2
    ctrl.setPlayhead(13.5, syncVideo: false);
    await tester.pumpAndSettle();
    ctrl.selectClip(1);
    await tester.pumpAndSettle();
    expect(ctrl.playheadSec, closeTo(13.5, 0.001));
    expect(ctrl.selectedClipIdx, 1);
    expect(ctrl.canSplitAtPlayhead, isTrue);

    // 2. Tap 'Bagi' button in contextual dock -> cuts Clip #2 at exact 13.5s (3.5s + 4.5s)
    await tester.tap(find.text('Bagi'));
    await tester.pumpAndSettle();
    expect(ctrl.clips.length, 3);
    expect(ctrl.clips[1].t0, closeTo(0.0, 0.001));
    expect(ctrl.clips[1].t1, closeTo(3.5, 0.001));
    expect(ctrl.clips[1].dur, closeTo(3.5, 0.001));
    expect(ctrl.clips[2].t0, closeTo(3.5, 0.001));
    expect(ctrl.clips[2].t1, closeTo(8.0, 0.001));
    expect(ctrl.clips[2].dur, closeTo(4.5, 0.001));
    expect(ctrl.playheadSec, closeTo(13.5, 0.001));

    // 3. With Clip #2 selected, move playhead to 2.3s (inside Clip #0) and Split -> splits Clip #0 at 2.3s!
    ctrl.setPlayhead(2.3, syncVideo: false);
    await tester.pumpAndSettle();
    ctrl.splitSelectedClip();
    expect(ctrl.clips.length, 4);
    expect(ctrl.clips[0].t0, closeTo(1.0, 0.001));
    expect(ctrl.clips[0].t1, closeTo(3.3, 0.001));
    expect(ctrl.clips[0].dur, closeTo(2.3, 0.001));
    expect(ctrl.clips[1].t0, closeTo(3.3, 0.001));
    expect(ctrl.clips[1].t1, closeTo(11.0, 0.001));
    expect(ctrl.clips[1].dur, closeTo(7.7, 0.001));

    // 4. Playhead right on seam (2.3s) -> must NOT split silently into the middle
    expect(ctrl.canSplitAtPlayhead, isFalse);
    ctrl.splitSelectedClip();
    expect(ctrl.clips.length, 4);

    // 5. Tapping a clip directly does not move playhead back to clip start
    ctrl.setPlayhead(5.0, syncVideo: false);
    await tester.pumpAndSettle();
    ctrl.selectClip(0);
    await tester.pumpAndSettle();
    expect(ctrl.playheadSec, closeTo(5.0, 0.001));
  });
}

