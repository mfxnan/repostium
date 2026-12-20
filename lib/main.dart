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
              primary: Color(0xFFFED815),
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
      body: SafeArea(
        child: Column(
          children: [
            // 1. CLEAN TOPBAR: Logo + Repostium | Undo / Redo / Theme Toggle (NO GPU/1080p/Ekspor!)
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
                  Text(
                    'Repostium',
                    style: TextStyle(
                      color: fg,
                      fontSize: 15.5,
                      fontWeight: FontWeight.w800,
                      letterSpacing: -0.2,
                    ),
                  ),
                  const Spacer(),
                  IconButton(
                    style: IconButton.styleFrom(
                      tapTargetSize: MaterialTapTargetSize.shrinkWrap,
                      padding: EdgeInsets.zero,
                      minimumSize: const Size(32, 32),
                    ),
                    onPressed: ctrl.canUndo ? ctrl.undo : null,
                    icon: Icon(Icons.undo, size: 19, color: ctrl.canUndo ? fg : fg.withValues(alpha: 0.25)),
                    tooltip: 'Undo',
                  ),
                  IconButton(
                    style: IconButton.styleFrom(
                      tapTargetSize: MaterialTapTargetSize.shrinkWrap,
                      padding: EdgeInsets.zero,
                      minimumSize: const Size(32, 32),
                    ),
                    onPressed: ctrl.canRedo ? ctrl.redo : null,
                    icon: Icon(Icons.redo, size: 19, color: ctrl.canRedo ? fg : fg.withValues(alpha: 0.25)),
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

            // 2. FULL-BLEED 9:16 MONITOR STAGE
            Expanded(
              flex: 52,
              child: Container(
                width: double.infinity,
                color: isDark ? const Color(0xFF09090B) : const Color(0xFFE5E7EB),
                padding: const EdgeInsets.symmetric(vertical: 6),
                child: PreviewStage(
                  ctrl: ctrl,
                  onTapAddMedia: () => openStudioSheet(context, ctrl, 'media'),
                ),
              ),
            ),

            // 3. 42dp PLAYBACK TRANSPORT BAR (Current Time | Prev / Play / Next | Total + Snap + Marker)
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

            // 4. SPACIOUS 120fps CAPCUT MULTI-TRACK TIMELINE (Fixed-Center Playhead + 4 Tracks)
            Expanded(
              flex: 48,
              child: CapCutTimeline(
                ctrl: ctrl,
                onOpenMedia: () => openStudioSheet(context, ctrl, 'media'),
                onOpenText: () => openStudioSheet(context, ctrl, 'teks'),
                onOpenAudio: () => openStudioSheet(context, ctrl, 'audio'),
              ),
            ),

            // 5. DUAL-MODE BOTTOM DOCK (Main 6-Tab Dock OR Contextual Selection Dock)
            _buildBottomDock(context, barBg, fg, border),
          ],
        ),
      ),
    );
  }

  Widget _buildBottomDock(BuildContext context, Color barBg, Color fg, Color border) {
    if (ctrl.selType != SelectionType.none) {
      return _buildContextualDock(context, barBg, fg, border);
    }

    return Container(
      height: 58,
      decoration: BoxDecoration(
        color: barBg,
        border: Border(top: BorderSide(color: border)),
      ),
      child: Row(
        children: [
          _dockTab(context, Icons.video_library_outlined, 'Media', 'media', fg),
          _dockTab(context, Icons.crop_free, 'Frame', 'frame', fg),
          _dockTab(context, Icons.title, 'Teks', 'teks', fg),
          _dockTab(context, Icons.style_outlined, 'Banner', 'banner', fg),
          _dockTab(context, Icons.music_note_outlined, 'Audio', 'audio', fg),
          _dockTab(context, Icons.upload_rounded, 'Ekspor', 'export', const Color(0xFFFED815), isAccent: true),
        ],
      ),
    );
  }

  Widget _dockTab(BuildContext context, IconData icon, String label, String tab, Color color, {bool isAccent = false}) {
    return Expanded(
      child: InkWell(
        onTap: () => openStudioSheet(context, ctrl, tab),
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
                fontWeight: isAccent ? FontWeight.w800 : FontWeight.w600,
              ),
            ),
          ],
        ),
      ),
    );
  }

  Widget _buildContextualDock(BuildContext context, Color barBg, Color fg, Color border) {
    final actions = <Widget>[];
    if (ctrl.selType == SelectionType.clip && ctrl.selectedClipIdx >= 0 && ctrl.selectedClipIdx < ctrl.clips.length) {
      final cl = ctrl.clips[ctrl.selectedClipIdx];
      actions.addAll([
        _ctxBtn(Icons.content_cut, 'Bagi', ctrl.splitSelectedClip, accent: true),
        _ctxBtn(cl.muteAudio ? Icons.volume_up : Icons.volume_off, cl.muteAudio ? 'Aktifkan' : 'Bisukan', ctrl.toggleSelectedClipMute),
        _ctxBtn(Icons.crop_free, 'Frame', () => openStudioSheet(context, ctrl, 'frame')),
        _ctxBtn(Icons.chevron_left, 'Kiri', () => ctrl.moveSelectedClip(-1)),
        _ctxBtn(Icons.chevron_right, 'Kanan', () => ctrl.moveSelectedClip(1)),
        _ctxBtn(Icons.copy, 'Duplikat', ctrl.duplicateSelectedClip),
        _ctxBtn(Icons.delete_outline, 'Hapus', () => ctrl.removeClip(ctrl.selectedClipIdx), danger: true),
      ]);
    } else if (ctrl.selType == SelectionType.overlay && ctrl.selectedOverlayIdx >= 0 && ctrl.selectedOverlayIdx < ctrl.overlays.length) {
      final ov = ctrl.overlays[ctrl.selectedOverlayIdx];
      actions.addAll([
        _ctxBtn(Icons.add_box_outlined, '+ Overlay', ctrl.pickOverlayImage, accent: true),
        _ctxBtn(Icons.zoom_out, 'Kecil (${(ov.scale * 100).round()}%)', () => ctrl.nudgeOverlay('scale', -0.06)),
        _ctxBtn(Icons.zoom_in, 'Besar', () => ctrl.nudgeOverlay('scale', 0.06)),
        _ctxBtn(Icons.keyboard_arrow_up, 'Naik', () => ctrl.nudgeOverlay('y', -0.05)),
        _ctxBtn(Icons.keyboard_arrow_down, 'Turun', () => ctrl.nudgeOverlay('y', 0.05)),
        _ctxBtn(Icons.keyboard_arrow_left, 'Kiri', () => ctrl.nudgeOverlay('x', -0.06)),
        _ctxBtn(Icons.keyboard_arrow_right, 'Kanan', () => ctrl.nudgeOverlay('x', 0.06)),
        _ctxBtn(Icons.copy, 'Duplikat', ctrl.duplicateSelectedOverlay),
        _ctxBtn(Icons.delete_outline, 'Hapus', ctrl.deleteSelectedOverlay, danger: true),
      ]);
    } else if (ctrl.selType == SelectionType.card && ctrl.selectedCardIdx >= 0 && ctrl.selectedCardIdx < ctrl.cards.length) {
      final cd = ctrl.cards[ctrl.selectedCardIdx];
      actions.addAll([
        _ctxBtn(Icons.edit_outlined, 'Edit #${ctrl.selectedCardIdx + 1}', () => openStudioSheet(context, ctrl, 'teks'), accent: true),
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
        _ctxBtn(Icons.music_note, 'Ganti BGM', () => openStudioSheet(context, ctrl, 'audio'), accent: true),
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
    final c = danger
        ? Colors.redAccent
        : (accent ? const Color(0xFFFED815) : (ctrl.isDark ? Colors.white : Colors.black87));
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
