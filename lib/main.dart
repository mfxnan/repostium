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

  void _showUpdateDialog(BuildContext context) {
    if (ctrl.availableUpdate == null && !ctrl.isCheckingUpdate) {
      ctrl.checkForAppUpdate(manual: true);
    }
    showDialog<void>(
      context: context,
      builder: (ctx) => AnimatedBuilder(
        animation: ctrl,
        builder: (_, __) {
          final upd = ctrl.availableUpdate;
          final isAndroid = Theme.of(ctx).platform == TargetPlatform.android;
          return AlertDialog(
            title: Text(
              upd != null ? 'Update Tersedia (${upd.version})' : 'Pembaruan Aplikasi',
              style: const TextStyle(fontSize: 16, fontWeight: FontWeight.w800),
            ),
            content: SingleChildScrollView(
              child: Column(
                mainAxisSize: MainAxisSize.min,
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  Text('Versi terpasang: v${ctrl.currentAppVersion}', style: const TextStyle(fontSize: 12, fontWeight: FontWeight.w600)),
                  const SizedBox(height: 8),
                  if (ctrl.isCheckingUpdate && upd == null)
                    const Row(
                      children: [
                        SizedBox(width: 16, height: 16, child: CircularProgressIndicator(strokeWidth: 2)),
                        SizedBox(width: 10),
                        Expanded(child: Text('Memeriksa pembaruan terbaru...', style: TextStyle(fontSize: 12))),
                      ],
                    )
                  else if (upd != null) ...[
                    if (upd.notes.isNotEmpty)
                      Text(
                        upd.notes.length > 600 ? '${upd.notes.substring(0, 600)}…' : upd.notes,
                        style: const TextStyle(fontSize: 12),
                      ),
                  ] else if (ctrl.updateCheckMessage.isNotEmpty) ...[
                    Text(ctrl.updateCheckMessage, style: const TextStyle(fontSize: 12)),
                  ] else ...[
                    const Text(
                      'Ketuk "Cek Update" untuk memeriksa versi terbaru dari GitHub Releases.',
                      style: TextStyle(fontSize: 12),
                    ),
                  ],
                  if (ctrl.isUpdatingApp) ...[
                    const SizedBox(height: 12),
                    LinearProgressIndicator(value: ctrl.updateProgress / 100.0),
                    const SizedBox(height: 6),
                    Text('Mengunduh APK... ${ctrl.updateProgress}%', style: const TextStyle(fontSize: 12, fontWeight: FontWeight.w700)),
                  ],
                  if (ctrl.updateError.isNotEmpty) ...[
                    const SizedBox(height: 8),
                    Text(ctrl.updateError, style: const TextStyle(color: Colors.redAccent, fontSize: 12)),
                  ],
                ],
              ),
            ),
            actions: [
              TextButton(
                onPressed: () => Navigator.of(ctx).pop(),
                child: Text(upd != null ? 'Nanti' : 'Tutup'),
              ),
              if (upd != null)
                ElevatedButton.icon(
                  style: ElevatedButton.styleFrom(
                    backgroundColor: const Color(0xFFFED815),
                    foregroundColor: const Color(0xFF0B0D11),
                  ),
                  onPressed: ctrl.isUpdatingApp ? null : ctrl.startAppUpdate,
                  icon: Icon(isAndroid ? Icons.download_rounded : Icons.open_in_new, size: 16),
                  label: Text(
                    isAndroid ? 'Unduh & Pasang' : 'Unduh IPA',
                    style: const TextStyle(fontWeight: FontWeight.w800),
                  ),
                )
              else
                ElevatedButton.icon(
                  style: ElevatedButton.styleFrom(
                    backgroundColor: const Color(0xFFFED815),
                    foregroundColor: const Color(0xFF0B0D11),
                  ),
                  onPressed: ctrl.isCheckingUpdate ? null : () => ctrl.checkForAppUpdate(manual: true),
                  icon: const Icon(Icons.refresh, size: 16),
                  label: const Text('Cek Update', style: TextStyle(fontWeight: FontWeight.w800)),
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
            // 1. CLEAN TOPBAR: Logo + Repostium | Update / Undo / Redo / Theme Toggle (NO GPU/1080p/Ekspor!)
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
                  if (ctrl.availableUpdate != null) ...[
                    InkWell(
                      key: const ValueKey('update_badge_btn'),
                      onTap: () => _showUpdateDialog(context),
                      borderRadius: BorderRadius.circular(18),
                      child: Container(
                        padding: const EdgeInsets.symmetric(horizontal: 8, vertical: 5),
                        decoration: BoxDecoration(
                          color: const Color(0xFFFED815),
                          borderRadius: BorderRadius.circular(18),
                        ),
                        child: Row(
                          mainAxisSize: MainAxisSize.min,
                          children: [
                            const Icon(Icons.system_update_alt, size: 13, color: Color(0xFF0B0D11)),
                            const SizedBox(width: 4),
                            Text(
                              ctrl.isUpdatingApp ? '${ctrl.updateProgress}%' : 'Update',
                              style: const TextStyle(
                                color: Color(0xFF0B0D11),
                                fontSize: 10.5,
                                fontWeight: FontWeight.w800,
                              ),
                            ),
                          ],
                        ),
                      ),
                    ),
                    const SizedBox(width: 4),
                  ] else ...[
                    IconButton(
                      key: const ValueKey('check_update_btn'),
                      style: IconButton.styleFrom(
                        tapTargetSize: MaterialTapTargetSize.shrinkWrap,
                        padding: EdgeInsets.zero,
                        minimumSize: const Size(30, 30),
                        fixedSize: const Size(30, 30),
                      ),
                      constraints: const BoxConstraints.tightFor(width: 30, height: 30),
                      onPressed: () => _showUpdateDialog(context),
                      icon: Icon(Icons.system_update_alt, size: 17, color: fg.withValues(alpha: 0.72)),
                      tooltip: 'Cek Update Aplikasi (v${ctrl.currentAppVersion})',
                    ),
                  ],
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
        _ctxBtn(Icons.content_cut, 'Bagi', ctrl.splitSelectedClip, accent: true),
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
