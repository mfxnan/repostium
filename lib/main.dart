import 'package:flutter/material.dart';
import 'models/studio_models.dart';
import 'widgets/bottom_sheets.dart';
import 'widgets/capcut_timeline.dart';
import 'widgets/preview_stage.dart';

void main() {
  WidgetsFlutterBinding.ensureInitialized();
  runApp(const RepostiumStudioApp());
}

class RepostiumStudioApp extends StatefulWidget {
  final StudioController? controller;

  const RepostiumStudioApp({super.key, this.controller});

  @override
  State<RepostiumStudioApp> createState() => _RepostiumStudioAppState();
}

class _RepostiumStudioAppState extends State<RepostiumStudioApp> {
  late final StudioController _ctrl;
  late final bool _ownsController;

  @override
  void initState() {
    super.initState();
    _ownsController = widget.controller == null;
    _ctrl = widget.controller ?? StudioController();
  }

  @override
  void dispose() {
    if (_ownsController) _ctrl.dispose();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    return AnimatedBuilder(
      animation: _ctrl,
      builder: (context, _) {
        final isDark = _ctrl.isDark;
        return MaterialApp(
          title: 'Repostium Studio',
          debugShowCheckedModeBanner: false,
          themeMode: isDark ? ThemeMode.dark : ThemeMode.light,
          darkTheme: ThemeData(
            brightness: Brightness.dark,
            scaffoldBackgroundColor: const Color(0xFF09090B),
            colorScheme: const ColorScheme.dark(
              primary: Color(0xFFFED815),
              secondary: Color(0xFF42A5FF),
              surface: Color(0xFF111113),
            ),
            fontFamily: 'Inter',
          ),
          theme: ThemeData(
            brightness: Brightness.light,
            scaffoldBackgroundColor: const Color(0xFFF9FAFB),
            colorScheme: const ColorScheme.light(
              primary: Color(0xFF0B0D11),
              secondary: Color(0xFF2563EB),
              surface: Colors.white,
            ),
            fontFamily: 'Inter',
          ),
          home: StudioHomePage(ctrl: _ctrl),
        );
      },
    );
  }
}

class StudioHomePage extends StatelessWidget {
  final StudioController ctrl;

  const StudioHomePage({super.key, required this.ctrl});

  void _showAboutDialog(BuildContext context) {
    if (ctrl.availableUpdate == null && !ctrl.isCheckingUpdate) {
      ctrl.checkForAppUpdate(manual: true);
    }
    showDialog<void>(
      context: context,
      builder: (ctx) => AnimatedBuilder(
        animation: ctrl,
        builder: (_, __) {
          final upd = ctrl.availableUpdate;
          final isDark = ctrl.isDark;
          final isAndroid = Theme.of(ctx).platform == TargetPlatform.android;
          final subColor = isDark ? Colors.white60 : Colors.black54;
          final cardBg = isDark ? const Color(0xFF1B1B21) : const Color(0xFFF3F4F6);
          final cardBorder = upd != null
              ? const Color(0xFFFED815).withValues(alpha: 0.7)
              : (isDark ? Colors.white12 : Colors.black12);

          return AlertDialog(
            titlePadding: const EdgeInsets.fromLTRB(20, 18, 20, 10),
            contentPadding: const EdgeInsets.fromLTRB(20, 4, 20, 12),
            title: Row(
              children: [
                ClipRRect(
                  borderRadius: BorderRadius.circular(9),
                  child: Image.asset(
                    'assets/logo.png',
                    width: 36,
                    height: 36,
                    errorBuilder: (_, __, ___) => Container(
                      width: 36,
                      height: 36,
                      color: const Color(0xFFFED815),
                      child: const Icon(Icons.play_arrow, size: 20, color: Colors.black),
                    ),
                  ),
                ),
                const SizedBox(width: 10),
                Expanded(
                  child: Column(
                    crossAxisAlignment: CrossAxisAlignment.start,
                    mainAxisSize: MainAxisSize.min,
                    children: [
                      const Text(
                        'Repostium Studio',
                        style: TextStyle(fontSize: 15.5, fontWeight: FontWeight.w800),
                      ),
                      const SizedBox(height: 2),
                      Text(
                        'Versi saat ini: v${ctrl.currentAppVersion}',
                        key: const ValueKey('about_current_version'),
                        style: TextStyle(fontSize: 11.5, color: subColor, fontWeight: FontWeight.w600),
                      ),
                    ],
                  ),
                ),
              ],
            ),
            content: SingleChildScrollView(
              child: Column(
                mainAxisSize: MainAxisSize.min,
                crossAxisAlignment: CrossAxisAlignment.stretch,
                children: [
                  Text(
                    'Editor video berita vertikal 9:16 untuk @repostium.id dengan GPU Render & Moderasi Meta AI.',
                    style: TextStyle(fontSize: 12, color: subColor),
                  ),
                  const SizedBox(height: 12),
                  Container(
                    padding: const EdgeInsets.all(12),
                    decoration: BoxDecoration(
                      color: upd != null
                          ? const Color(0xFFFED815).withValues(alpha: isDark ? 0.12 : 0.18)
                          : cardBg,
                      borderRadius: BorderRadius.circular(12),
                      border: Border.all(color: cardBorder),
                    ),
                    child: Column(
                      crossAxisAlignment: CrossAxisAlignment.stretch,
                      children: [
                        Row(
                          children: [
                            Icon(
                              upd != null ? Icons.new_releases_rounded : Icons.system_update_alt,
                              size: 18,
                              color: upd != null
                                  ? (isDark ? const Color(0xFFFED815) : const Color(0xFFB45309))
                                  : subColor,
                            ),
                            const SizedBox(width: 8),
                            Expanded(
                              child: Text(
                                upd != null
                                    ? 'Update Tersedia (${upd.version})'
                                    : 'Pembaruan Aplikasi',
                                key: const ValueKey('about_update_status_title'),
                                style: const TextStyle(fontSize: 13, fontWeight: FontWeight.w800),
                              ),
                            ),
                            if (upd != null)
                              Container(
                                padding: const EdgeInsets.symmetric(horizontal: 6, vertical: 2),
                                decoration: BoxDecoration(
                                  color: Colors.redAccent,
                                  borderRadius: BorderRadius.circular(10),
                                ),
                                child: const Text(
                                  'BARU',
                                  style: TextStyle(
                                    color: Colors.white,
                                    fontSize: 9.5,
                                    fontWeight: FontWeight.w800,
                                  ),
                                ),
                              ),
                          ],
                        ),
                        const SizedBox(height: 8),
                        if (ctrl.isCheckingUpdate && upd == null)
                          const Row(
                            children: [
                              SizedBox(width: 15, height: 15, child: CircularProgressIndicator(strokeWidth: 2)),
                              SizedBox(width: 8),
                              Expanded(
                                child: Text(
                                  'Memeriksa rilis terbaru di GitHub...',
                                  style: TextStyle(fontSize: 11.5),
                                ),
                              ),
                            ],
                          )
                        else if (upd != null) ...[
                          if (upd.notes.isNotEmpty)
                            Text(
                              upd.notes.length > 500 ? '${upd.notes.substring(0, 500)}…' : upd.notes,
                              style: const TextStyle(fontSize: 11.5, height: 1.35),
                            ),
                        ] else if (ctrl.updateCheckMessage.isNotEmpty) ...[
                          Text(
                            ctrl.updateCheckMessage,
                            style: TextStyle(
                              fontSize: 11.5,
                              fontWeight: FontWeight.w600,
                              color: isDark ? Colors.greenAccent : Colors.green.shade800,
                            ),
                          ),
                        ] else ...[
                          Text(
                            'Ketuk "Cek Update" untuk memeriksa versi terbaru dari GitHub Releases.',
                            style: TextStyle(fontSize: 11.5, color: subColor),
                          ),
                        ],
                        if (ctrl.isUpdatingApp) ...[
                          const SizedBox(height: 10),
                          LinearProgressIndicator(
                            value: ctrl.updateProgress / 100.0,
                            color: const Color(0xFFFED815),
                          ),
                          const SizedBox(height: 5),
                          Text(
                            'Mengunduh APK... ${ctrl.updateProgress}%',
                            style: const TextStyle(fontSize: 11.5, fontWeight: FontWeight.w700),
                          ),
                        ],
                        if (ctrl.updateError.isNotEmpty) ...[
                          const SizedBox(height: 8),
                          Text(
                            ctrl.updateError,
                            style: const TextStyle(color: Colors.redAccent, fontSize: 11.5),
                          ),
                        ],
                        const SizedBox(height: 10),
                        if (upd != null)
                          ElevatedButton.icon(
                            key: const ValueKey('about_install_update_btn'),
                            style: ElevatedButton.styleFrom(
                              backgroundColor: const Color(0xFFFED815),
                              foregroundColor: const Color(0xFF0B0D11),
                              padding: const EdgeInsets.symmetric(vertical: 10),
                            ),
                            onPressed: ctrl.isUpdatingApp ? null : ctrl.startAppUpdate,
                            icon: Icon(isAndroid ? Icons.download_rounded : Icons.open_in_new, size: 16),
                            label: Text(
                              ctrl.isUpdatingApp
                                  ? 'Mengunduh ${ctrl.updateProgress}%...'
                                  : (isAndroid ? 'Unduh & Pasang ${upd.version}' : 'Unduh IPA ${upd.version}'),
                              style: const TextStyle(fontWeight: FontWeight.w800, fontSize: 12.5),
                            ),
                          )
                        else
                          OutlinedButton.icon(
                            key: const ValueKey('about_check_update_btn'),
                            onPressed: ctrl.isCheckingUpdate
                                ? null
                                : () => ctrl.checkForAppUpdate(manual: true),
                            icon: const Icon(Icons.refresh, size: 15),
                            label: const Text(
                              'Cek Update Sekarang',
                              style: TextStyle(fontWeight: FontWeight.w700, fontSize: 12),
                            ),
                          ),
                      ],
                    ),
                  ),
                ],
              ),
            ),
            actions: [
              TextButton(
                onPressed: () => Navigator.of(ctx).pop(),
                child: const Text('Tutup'),
              ),
            ],
          );
        },
      ),
    );
  }

  String _fmtTime(double sec) {
    final s = sec.isFinite && sec > 0 ? sec : 0.0;
    final mm = (s ~/ 60).toString().padLeft(2, '0');
    final rem = s % 60;
    final ss = rem.floor().toString().padLeft(2, '0');
    final d = ((rem - rem.floor()) * 10).floor();
    return '$mm:$ss.$d';
  }

  @override
  Widget build(BuildContext context) {
    final isDark = ctrl.isDark;
    final barBg = isDark ? const Color(0xFF111113) : Colors.white;
    final fg = isDark ? Colors.white : const Color(0xFF0B0D11);
    final border = isDark ? Colors.white10 : Colors.black12;

    return Scaffold(
      resizeToAvoidBottomInset: true,
      body: SafeArea(
        child: Column(
          children: [
            // 1. CLEAN TOPBAR: Logo + Repostium | Undo / Redo / Theme Toggle / About (with Update dot)
            Container(
              height: 48,
              padding: const EdgeInsets.symmetric(horizontal: 12),
              decoration: BoxDecoration(
                color: barBg,
                border: Border(bottom: BorderSide(color: border)),
              ),
              child: Row(
                children: [
                  ClipRRect(
                    borderRadius: BorderRadius.circular(7),
                    child: Image.asset(
                      'assets/logo.png',
                      width: 26,
                      height: 26,
                      errorBuilder: (_, __, ___) => Container(
                        width: 26,
                        height: 26,
                        color: const Color(0xFFFED815),
                        child: const Icon(Icons.play_arrow, size: 16, color: Colors.black),
                      ),
                    ),
                  ),
                  const SizedBox(width: 8),
                  Flexible(
                    child: Text(
                      'Repostium',
                      maxLines: 1,
                      overflow: TextOverflow.ellipsis,
                      style: TextStyle(
                        color: fg,
                        fontSize: 15.5,
                        fontWeight: FontWeight.w800,
                        letterSpacing: -0.2,
                      ),
                    ),
                  ),
                  const Spacer(),
                  IconButton(
                    style: IconButton.styleFrom(
                      tapTargetSize: MaterialTapTargetSize.shrinkWrap,
                      padding: EdgeInsets.zero,
                      minimumSize: const Size(30, 30),
                      fixedSize: const Size(30, 30),
                    ),
                    constraints: const BoxConstraints.tightFor(width: 30, height: 30),
                    onPressed: ctrl.canUndo ? ctrl.undo : null,
                    icon: Icon(Icons.undo, size: 18, color: ctrl.canUndo ? fg : fg.withValues(alpha: 0.25)),
                    tooltip: 'Undo',
                  ),
                  IconButton(
                    style: IconButton.styleFrom(
                      tapTargetSize: MaterialTapTargetSize.shrinkWrap,
                      padding: EdgeInsets.zero,
                      minimumSize: const Size(30, 30),
                      fixedSize: const Size(30, 30),
                    ),
                    constraints: const BoxConstraints.tightFor(width: 30, height: 30),
                    onPressed: ctrl.canRedo ? ctrl.redo : null,
                    icon: Icon(Icons.redo, size: 18, color: ctrl.canRedo ? fg : fg.withValues(alpha: 0.25)),
                    tooltip: 'Redo',
                  ),
                  const SizedBox(width: 4),
                  InkWell(
                    onTap: ctrl.toggleTheme,
                    borderRadius: BorderRadius.circular(18),
                    child: Container(
                      padding: const EdgeInsets.symmetric(horizontal: 9, vertical: 5),
                      decoration: BoxDecoration(
                        color: isDark ? Colors.white10 : Colors.black.withValues(alpha: 0.06),
                        borderRadius: BorderRadius.circular(18),
                        border: Border.all(color: border),
                      ),
                      child: Row(
                        mainAxisSize: MainAxisSize.min,
                        children: [
                          Icon(
                            isDark ? Icons.wb_sunny_outlined : Icons.dark_mode_outlined,
                            size: 14,
                            color: fg,
                          ),
                          const SizedBox(width: 4),
                          Text(
                            isDark ? 'Terang' : 'Gelap',
                            style: TextStyle(color: fg, fontSize: 11, fontWeight: FontWeight.w700),
                          ),
                        ],
                      ),
                    ),
                  ),
                  const SizedBox(width: 4),
                  // Far top-right About button with live update notification dot
                  Tooltip(
                    message: ctrl.availableUpdate != null
                        ? 'Tentang & Update (${ctrl.availableUpdate!.version} tersedia)'
                        : 'Tentang Aplikasi (v${ctrl.currentAppVersion})',
                    child: InkWell(
                      key: const ValueKey('about_topbar_btn'),
                      onTap: () => _showAboutDialog(context),
                      borderRadius: BorderRadius.circular(16),
                      child: SizedBox(
                        width: 32,
                        height: 32,
                        child: Stack(
                          alignment: Alignment.center,
                          children: [
                            Icon(
                              Icons.info_outline_rounded,
                              size: 20,
                              color: ctrl.availableUpdate != null
                                  ? (isDark ? const Color(0xFFFED815) : const Color(0xFFB45309))
                                  : fg.withValues(alpha: 0.8),
                            ),
                            if (ctrl.availableUpdate != null)
                              Positioned(
                                top: 4,
                                right: 4,
                                child: Container(
                                  key: const ValueKey('about_update_dot'),
                                  width: 9,
                                  height: 9,
                                  decoration: BoxDecoration(
                                    color: Colors.redAccent,
                                    shape: BoxShape.circle,
                                    border: Border.all(color: barBg, width: 1.5),
                                  ),
                                ),
                              ),
                          ],
                        ),
                      ),
                    ),
                  ),
                ],
              ),
            ),

            // 2. FULL-BLEED 9:16 MONITOR STAGE — ALWAYS UNCOVERED & BRIGHT!
            Expanded(
              flex: 50,
              child: Container(
                width: double.infinity,
                color: isDark ? const Color(0xFF09090B) : const Color(0xFFE5E7EB),
                padding: const EdgeInsets.symmetric(vertical: 6),
                child: PreviewStage(
                  ctrl: ctrl,
                  onTapAddMedia: () => ctrl.openTab('media'),
                ),
              ),
            ),

            // 3. LOWER WORKSPACE (50%): EITHER [Transport + Timeline] OR [Inline Tool Panel]
            //    Aligned pixel-for-pixel to the timeline top border — NEVER covers the 9:16 preview!
            Expanded(
              flex: 50,
              child: ctrl.activeTab != null
                  ? StudioToolPanel(
                      ctrl: ctrl,
                      tab: ctrl.activeTab!,
                      onClose: () => ctrl.openTab(null),
                    )
                  : Column(
                      children: [
                        // 42dp PLAYBACK TRANSPORT BAR
                        Container(
                          height: 42,
                          padding: const EdgeInsets.symmetric(horizontal: 10),
                          decoration: BoxDecoration(
                            color: barBg,
                            border: Border.symmetric(horizontal: BorderSide(color: border)),
                          ),
                          child: Row(
                            children: [
                              Text(
                                _fmtTime(ctrl.playheadSec),
                                key: const ValueKey('playheadTimeLbl'),
                                style: TextStyle(
                                  color: fg,
                                  fontSize: 11.5,
                                  fontWeight: FontWeight.w800,
                                  fontFeatures: const [FontFeature.tabularFigures()],
                                ),
                              ),
                              const Spacer(),
                              IconButton(
                                style: IconButton.styleFrom(
                                  tapTargetSize: MaterialTapTargetSize.shrinkWrap,
                                  padding: EdgeInsets.zero,
                                  minimumSize: const Size(30, 30),
                                ),
                                onPressed: () => ctrl.stepFrame(-1),
                                icon: Icon(Icons.skip_previous, size: 18, color: fg),
                                tooltip: 'Frame Sebelumnya',
                              ),
                              IconButton(
                                style: IconButton.styleFrom(
                                  tapTargetSize: MaterialTapTargetSize.shrinkWrap,
                                  padding: EdgeInsets.zero,
                                  minimumSize: const Size(34, 34),
                                ),
                                onPressed: ctrl.togglePlay,
                                icon: Icon(
                                  ctrl.isPlaying ? Icons.pause_circle_filled : Icons.play_circle_filled,
                                  size: 25,
                                  color: ctrl.isPlaying ? const Color(0xFFFED815) : fg,
                                ),
                                tooltip: 'Putar / Jeda',
                              ),
                              IconButton(
                                style: IconButton.styleFrom(
                                  tapTargetSize: MaterialTapTargetSize.shrinkWrap,
                                  padding: EdgeInsets.zero,
                                  minimumSize: const Size(30, 30),
                                ),
                                onPressed: () => ctrl.stepFrame(1),
                                icon: Icon(Icons.skip_next, size: 18, color: fg),
                                tooltip: 'Frame Berikutnya',
                              ),
                              const Spacer(),
                              Text(
                                _fmtTime(ctrl.totalTimelineDur),
                                style: TextStyle(
                                  color: fg.withValues(alpha: 0.55),
                                  fontSize: 11,
                                  fontWeight: FontWeight.w600,
                                  fontFeatures: const [FontFeature.tabularFigures()],
                                ),
                              ),
                              const SizedBox(width: 2),
                              IconButton(
                                style: IconButton.styleFrom(
                                  tapTargetSize: MaterialTapTargetSize.shrinkWrap,
                                  padding: EdgeInsets.zero,
                                  minimumSize: const Size(28, 28),
                                ),
                                onPressed: ctrl.toggleSnap,
                                icon: Icon(
                                  Icons.grid_on,
                                  size: 16,
                                  color: ctrl.snapEnabled ? const Color(0xFF42A5FF) : fg.withValues(alpha: 0.4),
                                ),
                                tooltip: 'Magnetic Snap',
                              ),
                              IconButton(
                                style: IconButton.styleFrom(
                                  tapTargetSize: MaterialTapTargetSize.shrinkWrap,
                                  padding: EdgeInsets.zero,
                                  minimumSize: const Size(28, 28),
                                ),
                                onPressed: ctrl.toggleMarker,
                                icon: Icon(Icons.flag_outlined, size: 16, color: fg.withValues(alpha: 0.7)),
                                tooltip: 'Tambah Marker',
                              ),
                            ],
                          ),
                        ),
                        // 120fps CAPCUT MULTI-TRACK TIMELINE
                        Expanded(
                          child: CapCutTimeline(
                            ctrl: ctrl,
                            onOpenMedia: () => ctrl.openTab('media'),
                            onOpenText: () => ctrl.openTab('teks'),
                            onOpenAudio: () => ctrl.openTab('audio'),
                          ),
                        ),
                      ],
                    ),
            ),

            // 4. DUAL-MODE BOTTOM DOCK (Main 6-Tab Dock OR Contextual Selection Dock)
            _buildBottomDock(barBg, fg, border),
          ],
        ),
      ),
    );
  }

  Widget _buildBottomDock(Color barBg, Color fg, Color border) {
    if (ctrl.activeTab == null && ctrl.selType != SelectionType.none) {
      return _buildContextualDock(barBg, fg, border);
    }

    return Container(
      height: 58,
      decoration: BoxDecoration(
        color: barBg,
        border: Border(top: BorderSide(color: border)),
      ),
      child: Row(
        children: [
          _dockTab(Icons.video_library_outlined, 'Media', 'media', fg),
          _dockTab(Icons.crop_free, 'Frame', 'frame', fg),
          _dockTab(Icons.title, 'Teks', 'teks', fg),
          _dockTab(Icons.music_note_outlined, 'Audio', 'audio', fg),
          _dockTab(
            Icons.upload_rounded,
            'Ekspor',
            'export',
            ctrl.isDark ? const Color(0xFFFED815) : const Color(0xFFB45309),
            isAccent: true,
          ),
        ],
      ),
    );
  }

  Widget _dockTab(IconData icon, String label, String tab, Color baseColor, {bool isAccent = false}) {
    final isActive = ctrl.activeTab == tab;
    final activeColor = ctrl.isDark ? const Color(0xFFFED815) : const Color(0xFF2563EB);
    final color = isActive ? activeColor : baseColor;
    return Expanded(
      child: InkWell(
        onTap: () => ctrl.openTab(tab),
        child: Container(
          decoration: isActive
              ? BoxDecoration(
                  border: Border(top: BorderSide(color: activeColor, width: 2.5)),
                )
              : null,
          child: Column(
            mainAxisAlignment: MainAxisAlignment.center,
            children: [
              Icon(icon, size: 20, color: color),
              const SizedBox(height: 3),
              Text(
                label,
                style: TextStyle(
                  color: color,
                  fontSize: 10.5,
                  fontWeight: (isAccent || isActive) ? FontWeight.w800 : FontWeight.w600,
                ),
              ),
            ],
          ),
        ),
      ),
    );
  }

  Widget _buildContextualDock(Color barBg, Color fg, Color border) {
    final actions = <Widget>[];
    if (ctrl.selType == SelectionType.clip && ctrl.selectedClipIdx >= 0 && ctrl.selectedClipIdx < ctrl.clips.length) {
      final cl = ctrl.clips[ctrl.selectedClipIdx];
      actions.addAll([
        _ctxBtn(Icons.content_cut, 'Bagi', ctrl.splitSelectedClip, accent: ctrl.canSplitAtPlayhead),
        _ctxBtn(cl.muteAudio ? Icons.volume_up : Icons.volume_off, cl.muteAudio ? 'Aktifkan' : 'Bisukan', ctrl.toggleSelectedClipMute),
        _ctxBtn(Icons.crop_free, 'Frame', () => ctrl.openTab('frame')),
        _ctxBtn(Icons.chevron_left, 'Kiri', () => ctrl.moveSelectedClip(-1)),
        _ctxBtn(Icons.chevron_right, 'Kanan', () => ctrl.moveSelectedClip(1)),
        _ctxBtn(Icons.copy, 'Duplikat', ctrl.duplicateSelectedClip),
        _ctxBtn(Icons.delete_outline, 'Hapus', () => ctrl.removeClip(ctrl.selectedClipIdx), danger: true),
      ]);
    } else if (ctrl.selType == SelectionType.overlay && ctrl.selectedOverlayIdx >= 0 && ctrl.selectedOverlayIdx < ctrl.overlays.length) {
      actions.addAll([
        _ctxBtn(Icons.crop, ctrl.isCroppingOverlay ? 'Selesai Crop' : 'Crop', () {
          if (ctrl.isCroppingOverlay) {
            ctrl.confirmOverlayCrop();
          } else {
            ctrl.enterOverlayCrop();
          }
        }, accent: true),
        _ctxBtn(Icons.add_box_outlined, '+ Overlay', ctrl.pickOverlayImage),
        if (ctrl.selectedOverlayIdx < ctrl.overlays.length - 1)
          _ctxBtn(Icons.flip_to_front, 'Maju', () => ctrl.moveOverlayLayer(1)),
        if (ctrl.selectedOverlayIdx > 0)
          _ctxBtn(Icons.flip_to_back, 'Mundur', () => ctrl.moveOverlayLayer(-1)),
        _ctxBtn(Icons.restart_alt, 'Reset', ctrl.resetOverlayTransform),
        _ctxBtn(Icons.copy, 'Duplikat', ctrl.duplicateSelectedOverlay),
        _ctxBtn(Icons.delete_outline, 'Hapus', ctrl.deleteSelectedOverlay, danger: true),
      ]);
    } else if (ctrl.selType == SelectionType.card && ctrl.selectedCardIdx >= 0 && ctrl.selectedCardIdx < ctrl.cards.length) {
      final cd = ctrl.cards[ctrl.selectedCardIdx];
      actions.addAll([
        _ctxBtn(Icons.edit_outlined, 'Edit #${ctrl.selectedCardIdx + 1}', () => ctrl.openTab('teks'), accent: true),
        _ctxBtn(Icons.remove_circle_outline, '-0.5s (${cd.dur.toStringAsFixed(1)}s)', () {
          ctrl.pushUndo();
          ctrl.resizeCard(ctrl.selectedCardIdx, -0.5);
          ctrl.saveDraft();
        }),
        _ctxBtn(Icons.add_circle_outline, '+0.5s', () {
          ctrl.pushUndo();
          ctrl.resizeCard(ctrl.selectedCardIdx, 0.5);
          ctrl.saveDraft();
        }),
        _ctxBtn(Icons.copy, 'Duplikat', ctrl.duplicateSelectedCard),
        _ctxBtn(Icons.delete_outline, 'Hapus', ctrl.deleteSelectedCard, danger: true),
      ]);
    } else if (ctrl.selType == SelectionType.audio) {
      actions.addAll([
        _ctxBtn(Icons.music_note, 'Ganti BGM', () => ctrl.openTab('audio'), accent: true),
        _ctxBtn(Icons.volume_down, 'Vol -10%', () => ctrl.nudgeBgmVolume(-0.10)),
        _ctxBtn(Icons.volume_up, 'Vol +10%', () => ctrl.nudgeBgmVolume(0.10)),
        _ctxBtn(Icons.delete_outline, 'Hapus BGM', () {
          ctrl.pushUndo();
          ctrl.bgmMood = 'none';
          ctrl.bgmStartSec = 0;
          ctrl.bgmEndSec = 0;
          ctrl.clearSelection();
          ctrl.saveDraft();
        }, danger: true),
      ]);
    }

    return Container(
      height: 58,
      decoration: BoxDecoration(
        color: barBg,
        border: Border(top: BorderSide(color: border)),
      ),
      child: Row(
        children: [
          InkWell(
            onTap: ctrl.clearSelection,
            child: Container(
              width: 44,
              height: 58,
              decoration: BoxDecoration(border: Border(right: BorderSide(color: border))),
              child: Icon(Icons.chevron_left, color: fg, size: 22),
            ),
          ),
          Expanded(
            child: ListView(
              scrollDirection: Axis.horizontal,
              padding: const EdgeInsets.symmetric(horizontal: 6),
              children: actions,
            ),
          ),
        ],
      ),
    );
  }

  Widget _ctxBtn(IconData icon, String label, VoidCallback onTap, {bool accent = false, bool danger = false}) {
    final accentColor = ctrl.isDark ? const Color(0xFFFED815) : const Color(0xFFB45309);
    final c = danger
        ? Colors.redAccent
        : (accent ? accentColor : (ctrl.isDark ? Colors.white : Colors.black87));
    return InkWell(
      onTap: onTap,
      borderRadius: BorderRadius.circular(10),
      child: Padding(
        padding: const EdgeInsets.symmetric(horizontal: 11, vertical: 6),
        child: Column(
          mainAxisAlignment: MainAxisAlignment.center,
          children: [
            Icon(icon, size: 19, color: c),
            const SizedBox(height: 3),
            Text(label, style: TextStyle(color: c, fontSize: 10, fontWeight: FontWeight.w700)),
          ],
        ),
      ),
    );
  }
}
