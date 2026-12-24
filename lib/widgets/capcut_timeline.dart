import 'dart:math' as math;
import 'package:flutter/material.dart';
import '../models/studio_models.dart';

class CapCutTimeline extends StatefulWidget {
  final StudioController ctrl;
  final VoidCallback onOpenMedia;
  final VoidCallback onOpenText;
  final VoidCallback onOpenAudio;

  const CapCutTimeline({
    super.key,
    required this.ctrl,
    required this.onOpenMedia,
    required this.onOpenText,
    required this.onOpenAudio,
  });

  @override
  State<CapCutTimeline> createState() => _CapCutTimelineState();
}

class _CapCutTimelineState extends State<CapCutTimeline> {
  final ScrollController _scrollCtrl = ScrollController();
  bool _programmaticScroll = false;
  bool _isDraggingHandle = false;
  String _dragTip = '';
  double _lastSyncedSec = -1;
  double _lastSyncedZoom = -1;

  StudioController get ctrl => widget.ctrl;

  @override
  void initState() {
    super.initState();
    _lastSyncedZoom = ctrl.zoomPx;
    _scrollCtrl.addListener(_onTimelineScroll);
    ctrl.addListener(_onCtrlChanged);
  }

  @override
  void dispose() {
    ctrl.removeListener(_onCtrlChanged);
    _scrollCtrl.removeListener(_onTimelineScroll);
    _scrollCtrl.dispose();
    super.dispose();
  }

  void _onCtrlChanged() {
    if (!mounted || !_scrollCtrl.hasClients || _isDraggingHandle) return;
    final zoomChanged = (ctrl.zoomPx - _lastSyncedZoom).abs() > 0.01;
    final secChanged = (ctrl.playheadSec - _lastSyncedSec).abs() > 0.015;
    if (!zoomChanged && !secChanged) return;

    void applyScroll() {
      if (!mounted || !_scrollCtrl.hasClients || _isDraggingHandle) return;
      final targetOffset = (ctrl.playheadSec * ctrl.zoomPx)
          .clamp(0.0, _scrollCtrl.position.maxScrollExtent);
      _lastSyncedSec = ctrl.playheadSec;
      _lastSyncedZoom = ctrl.zoomPx;
      if ((_scrollCtrl.offset - targetOffset).abs() > 1.0) {
        _programmaticScroll = true;
        _scrollCtrl.jumpTo(targetOffset);
        WidgetsBinding.instance.addPostFrameCallback((_) {
          _programmaticScroll = false;
        });
      }
    }

    if (zoomChanged) {
      _lastSyncedZoom = ctrl.zoomPx;
      WidgetsBinding.instance.addPostFrameCallback((_) => applyScroll());
    } else {
      applyScroll();
    }
  }

  void _onTimelineScroll() {
    if (_programmaticScroll || _isDraggingHandle || !_scrollCtrl.hasClients) return;
    if (ctrl.isPlaying) ctrl.stopPlay();
    final sec = (_scrollCtrl.offset / ctrl.zoomPx).clamp(0.0, ctrl.totalTimelineDur);
    _lastSyncedSec = sec;
    _lastSyncedZoom = ctrl.zoomPx;
    if ((sec - ctrl.playheadSec).abs() > 0.008) {
      ctrl.setPlayhead(sec, syncVideo: true);
    }
  }

  @override
  Widget build(BuildContext context) {
    final isDark = ctrl.isDark;
    final bg = isDark ? const Color(0xFF0D0D0F) : const Color(0xFFF3F4F6);
    final railBg = isDark ? const Color(0xFF111113) : const Color(0xFFE5E7EB);
    final border = isDark ? Colors.white10 : Colors.black12;

    return Container(
      color: bg,
      child: Stack(
        children: [
          Row(
            children: [
              // Sticky Left Rail (48dp)
              Container(
                width: 48,
                decoration: BoxDecoration(
                  color: railBg,
                  border: Border(right: BorderSide(color: border)),
                ),
                child: Column(
                  children: [
                    // Lock V1 button (aligns with 30dp ruler)
                    _railButton(
                      height: 30,
                      icon: ctrl.v1Locked ? Icons.lock : Icons.lock_open,
                      color: ctrl.v1Locked ? const Color(0xFFFED815) : Colors.grey,
                      tooltip: 'Kunci Track V1',
                      onTap: ctrl.toggleV1Lock,
                    ),
                    // Mute All V1 (aligns with 58dp V1 track)
                    _railButton(
                      height: 58,
                      icon: ctrl.clips.isNotEmpty && ctrl.clips.every((c) => c.muteAudio)
                          ? Icons.volume_off
                          : Icons.volume_up,
                      label: 'Bisukan',
                      color: ctrl.clips.isNotEmpty && ctrl.clips.every((c) => c.muteAudio)
                          ? Colors.redAccent
                          : Colors.grey,
                      tooltip: 'Bisukan Semua Klip V1',
                      onTap: ctrl.toggleAllClipsMute,
                    ),
                    // O1 PiP Overlay (aligns with 38dp O1 track)
                    _railButton(
                      height: 38,
                      icon: Icons.layers_outlined,
                      label: 'PiP',
                      color: const Color(0xFFA78BFA),
                      tooltip: 'Tambah Overlay / PiP (O1)',
                      onTap: ctrl.pickOverlayImage,
                    ),
                    // T1 Text (aligns with 38dp T1 track)
                    _railButton(
                      height: 38,
                      icon: Icons.title,
                      color: const Color(0xFFF59E0B),
                      tooltip: 'Teks Berita (T1)',
                      onTap: widget.onOpenText,
                    ),
                    // A1 Audio (aligns with 42dp A1 track)
                    _railButton(
                      height: 42,
                      icon: Icons.music_note,
                      color: const Color(0xFF55D6A5),
                      tooltip: 'Audio & BGM (A1)',
                      onTap: widget.onOpenAudio,
                    ),
                  ],
                ),
              ),

              // Main Scrollable Multi-Track Canvas with FIXED-CENTER Playhead!
              Expanded(
                child: LayoutBuilder(
                  builder: (context, constraints) {
                    final vpWidth = constraints.maxWidth;
                    final halfPad = vpWidth / 2.0;
                    final spanSec = math.max(ctrl.totalTimelineDur, math.max(ctrl.totalCardsDur, 10.0));
                    final contentW = math.max(vpWidth, spanSec * ctrl.zoomPx + 100.0);

                    return Stack(
                      children: [
                        // Scrollable track lanes
                        SingleChildScrollView(
                          controller: _scrollCtrl,
                          scrollDirection: Axis.horizontal,
                          physics: _isDraggingHandle
                              ? const NeverScrollableScrollPhysics()
                              : const BouncingScrollPhysics(),
                          child: Padding(
                            padding: EdgeInsets.symmetric(horizontal: halfPad),
                            child: SizedBox(
                              width: contentW,
                              child: Column(
                                crossAxisAlignment: CrossAxisAlignment.start,
                                children: [
                                  // 1. Time Ruler (30dp)
                                  _buildRuler(contentW),
                                  // 2. Track V1 — Video & Foto (58dp)
                                  _buildV1Track(contentW),
                                  // 3. Track O1 — Overlay / PiP (38dp)
                                  _buildO1Track(contentW),
                                  // 4. Track T1 — Teks Berita (38dp)
                                  _buildT1Track(contentW),
                                  // 5. Track A1 — Audio / BGM (42dp)
                                  _buildA1Track(contentW),
                                ],
                              ),
                            ),
                          ),
                        ),

                        // FIXED-CENTER CAPCUT MOBILE PLAYHEAD (dead-center left: 50%)
                        Positioned(
                          left: halfPad - 1,
                          top: 0,
                          bottom: 0,
                          child: IgnorePointer(
                            child: Column(
                              children: [
                                Container(
                                  width: 12,
                                  height: 12,
                                  transform: Matrix4.translationValues(-5, 0, 0),
                                  decoration: BoxDecoration(
                                    color: isDark ? Colors.white : const Color(0xFF11141B),
                                    borderRadius: const BorderRadius.vertical(
                                      top: Radius.circular(3),
                                      bottom: Radius.circular(6),
                                    ),
                                    boxShadow: [
                                      BoxShadow(color: isDark ? Colors.black54 : Colors.white70, blurRadius: 4),
                                    ],
                                  ),
                                ),
                                Expanded(
                                  child: Container(
                                    width: 2,
                                    decoration: BoxDecoration(
                                      color: isDark ? Colors.white : const Color(0xFF11141B),
                                      boxShadow: [
                                        BoxShadow(color: isDark ? Colors.black45 : Colors.white70, blurRadius: 3),
                                      ],
                                    ),
                                  ),
                                ),
                              ],
                            ),
                          ),
                        ),

                        // Live Drag Tooltip Badge
                        if (_dragTip.isNotEmpty)
                          Positioned(
                            top: 4,
                            left: halfPad - 58,
                            child: Container(
                              padding: const EdgeInsets.symmetric(horizontal: 10, vertical: 4),
                              decoration: BoxDecoration(
                                color: const Color(0xFF42A5FF),
                                borderRadius: BorderRadius.circular(12),
                              ),
                              child: Text(
                                _dragTip,
                                style: const TextStyle(
                                  color: Colors.white,
                                  fontSize: 10.5,
                                  fontWeight: FontWeight.w800,
                                ),
                              ),
                            ),
                          ),

                        // Floating Zoom Controls (- | Fit | +)
                        Positioned(
                          right: 8,
                          bottom: 6,
                          child: Container(
                            decoration: BoxDecoration(
                              color: Colors.black.withValues(alpha: 0.72),
                              borderRadius: BorderRadius.circular(16),
                              border: Border.all(color: Colors.white12),
                            ),
                            child: Row(
                              mainAxisSize: MainAxisSize.min,
                              children: [
                                _zoomBtn('−', () => ctrl.zoomBy(0.75)),
                                _zoomBtn('Fit', () => ctrl.fitZoom(vpWidth)),
                                _zoomBtn('+', () => ctrl.zoomBy(1.35)),
                              ],
                            ),
                          ),
                        ),
                      ],
                    );
                  },
                ),
              ),
            ],
          ),
        ],
      ),
    );
  }

  Widget _railButton({
    required double height,
    required IconData icon,
    String? label,
    required Color color,
    required String tooltip,
    required VoidCallback onTap,
  }) {
    return SizedBox(
      height: height,
      width: 48,
      child: InkWell(
        onTap: onTap,
        child: Tooltip(
          message: tooltip,
          child: Column(
            mainAxisAlignment: MainAxisAlignment.center,
            children: [
              Icon(icon, size: 15, color: color),
              if (label != null)
                Text(
                  label,
                  style: TextStyle(fontSize: 8.5, color: color, fontWeight: FontWeight.w600),
                ),
            ],
          ),
        ),
      ),
    );
  }

  Widget _zoomBtn(String label, VoidCallback onTap) {
    return InkWell(
      onTap: onTap,
      borderRadius: BorderRadius.circular(12),
      child: Padding(
        padding: const EdgeInsets.symmetric(horizontal: 9, vertical: 5),
        child: Text(
          label,
          style: const TextStyle(color: Colors.white70, fontSize: 11, fontWeight: FontWeight.w700),
        ),
      ),
    );
  }

  Widget _buildRuler(double contentW) {
    return Container(
      height: 30,
      width: contentW,
      color: ctrl.isDark ? const Color(0xFF151517) : const Color(0xFFE5E7EB),
      child: Stack(
        children: [
          CustomPaint(
            size: Size(contentW, 30),
            painter: _RulerPainter(zoomPx: ctrl.zoomPx, isDark: ctrl.isDark),
          ),
          ...ctrl.markers.map((m) {
            return Positioned(
              left: m * ctrl.zoomPx - 5,
              top: 14,
              child: GestureDetector(
                onTap: () => ctrl.setPlayhead(m),
                child: const Icon(Icons.flag, size: 13, color: Color(0xFFFED815)),
              ),
            );
          }),
        ],
      ),
    );
  }

  Widget _buildV1Track(double contentW) {
    double acc = 0.0;
    final children = <Widget>[];
    for (int i = 0; i < ctrl.clips.length; i++) {
      final c = ctrl.clips[i];
      final d = math.max(0.2, c.dur);
      final left = acc * ctrl.zoomPx;
      final width = math.max(36.0, d * ctrl.zoomPx - 2.0);
      acc += d;
      final isSel = !ctrl.v1Locked &&
          ctrl.selType == SelectionType.clip &&
          ctrl.selectedClipIdx == i;
      final media = ctrl.mediaForClip(c);

      children.add(
        Positioned(
          left: left,
          top: 5,
          height: 48,
          width: width,
          child: GestureDetector(
            onTap: () => ctrl.selectClip(i),
            child: Stack(
              clipBehavior: Clip.none,
              children: [
                Container(
                  decoration: BoxDecoration(
                    color: const Color(0xFF315B83),
                    borderRadius: BorderRadius.circular(7),
                    border: Border.all(
                      color: isSel ? Colors.white : Colors.white24,
                      width: isSel ? 2 : 1,
                    ),
                    image: media?.thumbBytes != null
                        ? DecorationImage(
                            image: MemoryImage(media!.thumbBytes!),
                            fit: BoxFit.cover,
                            opacity: 0.45,
                          )
                        : null,
                  ),
                  padding: const EdgeInsets.symmetric(horizontal: 14),
                  alignment: Alignment.centerLeft,
                  child: Text(
                    '${c.muteAudio ? 'Mute · ' : ''}#${i + 1} · ${c.dur.toStringAsFixed(1)}s',
                    maxLines: 1,
                    overflow: TextOverflow.ellipsis,
                    style: const TextStyle(
                      color: Colors.white,
                      fontSize: 10.5,
                      fontWeight: FontWeight.w700,
                      shadows: [Shadow(color: Colors.black87, blurRadius: 3)],
                    ),
                  ),
                ),
                if (isSel) ...[
                  _trimHandle(
                    key: ValueKey('v1_trim_left_$i'),
                    isLeft: true,
                    onStart: () => ctrl.pushUndo(),
                    onDeltaSec: (dSec) {
                      ctrl.trimClip(i, 'left', dSec);
                      setState(() => _dragTip = 'In ${c.t0.toStringAsFixed(1)}s · ${c.dur.toStringAsFixed(1)}s');
                    },
                    onEnd: () => ctrl.saveDraft(),
                  ),
                  _trimHandle(
                    key: ValueKey('v1_trim_right_$i'),
                    isLeft: false,
                    onStart: () => ctrl.pushUndo(),
                    onDeltaSec: (dSec) {
                      ctrl.trimClip(i, 'right', dSec);
                      setState(() => _dragTip = 'Out ${c.t1.toStringAsFixed(1)}s · ${c.dur.toStringAsFixed(1)}s');
                    },
                    onEnd: () => ctrl.saveDraft(),
                  ),
                ],
              ],
            ),
          ),
        ),
      );
    }

    // Add Clip (+) Button
    children.add(
      Positioned(
        left: math.max(6.0, acc * ctrl.zoomPx + 8.0),
        top: 12,
        child: InkWell(
          onTap: widget.onOpenMedia,
          borderRadius: BorderRadius.circular(8),
          child: Container(
            width: 34,
            height: 34,
            decoration: BoxDecoration(
              color: Colors.white12,
              borderRadius: BorderRadius.circular(8),
              border: Border.all(color: Colors.white24),
            ),
            child: const Icon(Icons.add, color: Colors.white, size: 18),
          ),
        ),
      ),
    );

    return SizedBox(
      height: 58,
      width: contentW,
      child: Opacity(
        opacity: ctrl.v1Locked ? 0.55 : 1.0,
        child: Stack(clipBehavior: Clip.none, children: children),
      ),
    );
  }

  Widget _buildO1Track(double contentW) {
    if (ctrl.overlays.isEmpty) {
      return SizedBox(
        height: 38,
        width: contentW,
        child: Align(
          alignment: Alignment.centerLeft,
          child: InkWell(
            onTap: ctrl.pickOverlayImage,
            borderRadius: BorderRadius.circular(7),
            child: Container(
              height: 28,
              width: math.max(200.0, ctrl.totalTimelineDur * ctrl.zoomPx),
              padding: const EdgeInsets.symmetric(horizontal: 10),
              decoration: BoxDecoration(
                color: const Color(0xFF594A82).withValues(alpha: 0.22),
                borderRadius: BorderRadius.circular(7),
                border: Border.all(color: const Color(0xFF594A82).withValues(alpha: 0.55)),
              ),
              child: const Row(
                mainAxisSize: MainAxisSize.min,
                children: [
                  Icon(Icons.add, size: 14, color: Color(0xFFC4B5FD)),
                  SizedBox(width: 6),
                  Flexible(
                    child: Text(
                      'Tambahkan overlay / gambar PiP',
                      maxLines: 1,
                      overflow: TextOverflow.ellipsis,
                      style: TextStyle(color: Color(0xFFC4B5FD), fontSize: 10.5, fontWeight: FontWeight.w600),
                    ),
                  ),
                ],
              ),
            ),
          ),
        ),
      );
    }

    return SizedBox(
      height: 38,
      width: contentW,
      child: Stack(
        clipBehavior: Clip.none,
        children: ctrl.overlays.asMap().entries.map((entry) {
          final i = entry.key;
          final ov = entry.value;
          final dur = math.max(0.3, ov.end - ov.start);
          final left = ov.start * ctrl.zoomPx;
          final width = math.max(40.0, dur * ctrl.zoomPx - 2.0);
          final isSel = ctrl.selType == SelectionType.overlay &&
              ctrl.selectedOverlayIdx == i;

          return Positioned(
            left: left,
            top: 4,
            height: 30,
            width: width,
            child: GestureDetector(
              onTap: () => ctrl.selectOverlay(i),
              onHorizontalDragStart: isSel
                  ? (_) {
                      ctrl.pushUndo();
                      setState(() => _isDraggingHandle = true);
                    }
                  : null,
              onHorizontalDragUpdate: isSel
                  ? (d) {
                      ctrl.trimOverlay(i, 'move', d.delta.dx / ctrl.zoomPx);
                      setState(() => _dragTip = 'PiP ${ov.start.toStringAsFixed(1)}s → ${ov.end.toStringAsFixed(1)}s');
                    }
                  : null,
              onHorizontalDragEnd: isSel
                  ? (_) {
                      setState(() {
                        _isDraggingHandle = false;
                        _dragTip = '';
                      });
                      ctrl.saveDraft();
                    }
                  : null,
              child: Stack(
                clipBehavior: Clip.none,
                children: [
                  Container(
                    decoration: BoxDecoration(
                      color: const Color(0xFF594A82),
                      borderRadius: BorderRadius.circular(6),
                      border: Border.all(
                        color: isSel ? Colors.white : Colors.white24,
                        width: isSel ? 2 : 1,
                      ),
                    ),
                    padding: const EdgeInsets.symmetric(horizontal: 14),
                    alignment: Alignment.centerLeft,
                    child: Text(
                      'PiP · ${ov.name} (${dur.toStringAsFixed(1)}s)',
                      maxLines: 1,
                      overflow: TextOverflow.ellipsis,
                      style: const TextStyle(color: Colors.white, fontSize: 10, fontWeight: FontWeight.w700),
                    ),
                  ),
                  if (isSel) ...[
                    _trimHandle(
                      key: ValueKey('o1_trim_left_$i'),
                      isLeft: true,
                      onStart: () => ctrl.pushUndo(),
                      onDeltaSec: (dSec) {
                        ctrl.trimOverlay(i, 'left', dSec);
                        setState(() => _dragTip = 'PiP In ${ov.start.toStringAsFixed(1)}s');
                      },
                      onEnd: () => ctrl.saveDraft(),
                    ),
                    _trimHandle(
                      key: ValueKey('o1_trim_right_$i'),
                      isLeft: false,
                      onStart: () => ctrl.pushUndo(),
                      onDeltaSec: (dSec) {
                        ctrl.trimOverlay(i, 'right', dSec);
                        setState(() => _dragTip = 'PiP Out ${ov.end.toStringAsFixed(1)}s');
                      },
                      onEnd: () => ctrl.saveDraft(),
                    ),
                  ],
                ],
              ),
            ),
          );
        }).toList(),
      ),
    );
  }

  Widget _buildT1Track(double contentW) {
    final lay = ctrl.getCardLayout();
    return SizedBox(
      height: 38,
      width: contentW,
      child: Stack(
        clipBehavior: Clip.none,
        children: ctrl.cards.asMap().entries.map((entry) {
          final i = entry.key;
          final c = entry.value;
          final l = i < lay.length ? lay[i] : (start: 0.0, dur: 5.0);
          final left = l.start * ctrl.zoomPx;
          final width = math.max(40.0, l.dur * ctrl.zoomPx - 2.0);
          final isSel = ctrl.selType == SelectionType.card &&
              ctrl.selectedCardIdx == i;

          return Positioned(
            left: left,
            top: 4,
            height: 30,
            width: width,
            child: GestureDetector(
              onTap: () => ctrl.selectCard(i),
              child: Stack(
                clipBehavior: Clip.none,
                children: [
                  Container(
                    decoration: BoxDecoration(
                      color: isSel ? const Color(0xFFA87B36) : const Color(0xFF87642F),
                      borderRadius: BorderRadius.circular(6),
                      border: Border.all(
                        color: isSel ? Colors.white : Colors.white24,
                        width: isSel ? 2 : 1,
                      ),
                    ),
                    padding: const EdgeInsets.symmetric(horizontal: 14),
                    alignment: Alignment.centerLeft,
                    child: Text(
                      c.text.trim().isEmpty ? 'Kartu #${i + 1}' : c.text.trim(),
                      maxLines: 1,
                      overflow: TextOverflow.ellipsis,
                      style: const TextStyle(color: Colors.white, fontSize: 10, fontWeight: FontWeight.w700),
                    ),
                  ),
                  if (isSel) ...[
                    _trimHandle(
                      key: ValueKey('t1_trim_left_$i'),
                      isLeft: true,
                      onStart: () => ctrl.pushUndo(),
                      onDeltaSec: (dSec) {
                        ctrl.resizeCard(i, -dSec);
                        setState(() => _dragTip = 'Kartu #${i + 1}: ${c.dur.toStringAsFixed(1)}s');
                      },
                      onEnd: () => ctrl.saveDraft(),
                    ),
                    _trimHandle(
                      key: ValueKey('t1_trim_right_$i'),
                      isLeft: false,
                      onStart: () => ctrl.pushUndo(),
                      onDeltaSec: (dSec) {
                        ctrl.resizeCard(i, dSec);
                        setState(() => _dragTip = 'Kartu #${i + 1}: ${c.dur.toStringAsFixed(1)}s');
                      },
                      onEnd: () => ctrl.saveDraft(),
                    ),
                  ],
                ],
              ),
            ),
          );
        }).toList(),
      ),
    );
  }

  Widget _buildA1Track(double contentW) {
    final tot = math.max(1.0, ctrl.totalTimelineDur);
    if (ctrl.bgmMood == 'none') {
      return SizedBox(
        height: 42,
        width: contentW,
        child: Align(
          alignment: Alignment.centerLeft,
          child: InkWell(
            onTap: widget.onOpenAudio,
            borderRadius: BorderRadius.circular(7),
            child: Container(
              height: 32,
              width: math.max(200.0, tot * ctrl.zoomPx),
              padding: const EdgeInsets.symmetric(horizontal: 10),
              decoration: BoxDecoration(
                color: const Color(0xFF194A3D).withValues(alpha: 0.3),
                borderRadius: BorderRadius.circular(7),
                border: Border.all(color: const Color(0xFF55D6A5).withValues(alpha: 0.4)),
              ),
              child: const Row(
                mainAxisSize: MainAxisSize.min,
                children: [
                  Icon(Icons.add, size: 14, color: Color(0xFF55D6A5)),
                  SizedBox(width: 6),
                  Flexible(
                    child: Text(
                      'Tambahkan audio / backsound',
                      maxLines: 1,
                      overflow: TextOverflow.ellipsis,
                      style: TextStyle(color: Color(0xFF55D6A5), fontSize: 10.5, fontWeight: FontWeight.w600),
                    ),
                  ),
                ],
              ),
            ),
          ),
        ),
      );
    }

    final aStart = ctrl.bgmStartSec.clamp(0.0, math.max(0.0, tot - 0.5));
    final aEnd = ctrl.bgmEndSec > aStart + 0.4 ? math.min(tot, ctrl.bgmEndSec) : tot;
    final left = aStart * ctrl.zoomPx;
    final width = math.max(64.0, (aEnd - aStart) * ctrl.zoomPx);
    final isSel = ctrl.selType == SelectionType.audio;

    return SizedBox(
      height: 42,
      width: contentW,
      child: Stack(
        clipBehavior: Clip.none,
        children: [
          Positioned(
            left: left,
            top: 4,
            height: 34,
            width: width,
            child: GestureDetector(
              onTap: ctrl.selectAudio,
              child: Stack(
                clipBehavior: Clip.none,
                children: [
                  Container(
                    decoration: BoxDecoration(
                      color: const Color(0xFF194A3D),
                      borderRadius: BorderRadius.circular(7),
                      border: Border.all(
                        color: isSel ? Colors.white : const Color(0xFF55D6A5).withValues(alpha: 0.45),
                        width: isSel ? 2 : 1,
                      ),
                    ),
                    child: Stack(
                      fit: StackFit.expand,
                      children: [
                        CustomPaint(painter: _WaveformPainter()),
                        Padding(
                          padding: const EdgeInsets.symmetric(horizontal: 14),
                          child: Align(
                            alignment: Alignment.centerLeft,
                            child: Text(
                              'BGM ${ctrl.bgmMood == 'custom' ? 'Custom' : ctrl.bgmMood} ${(ctrl.bgmVolume * 100).round()}% (${aStart.toStringAsFixed(1)}s–${aEnd.toStringAsFixed(1)}s)',
                              maxLines: 1,
                              overflow: TextOverflow.ellipsis,
                              style: const TextStyle(color: Colors.white, fontSize: 10, fontWeight: FontWeight.w700),
                            ),
                          ),
                        ),
                      ],
                    ),
                  ),
                  if (isSel) ...[
                    _trimHandle(
                      key: const ValueKey('a1_trim_left'),
                      isLeft: true,
                      onStart: () => ctrl.pushUndo(),
                      onDeltaSec: (dSec) {
                        ctrl.trimAudio('left', dSec);
                        setState(() => _dragTip = 'BGM In ${ctrl.bgmStartSec.toStringAsFixed(1)}s');
                      },
                      onEnd: () => ctrl.saveDraft(),
                    ),
                    _trimHandle(
                      key: const ValueKey('a1_trim_right'),
                      isLeft: false,
                      onStart: () => ctrl.pushUndo(),
                      onDeltaSec: (dSec) {
                        ctrl.trimAudio('right', dSec);
                        setState(() => _dragTip = 'BGM Out ${ctrl.bgmEndSec.toStringAsFixed(1)}s');
                      },
                      onEnd: () => ctrl.saveDraft(),
                    ),
                  ],
                ],
              ),
            ),
          ),
        ],
      ),
    );
  }

  /// Native Flutter GestureDetector Trim Handle:
  /// Wide 34dp touch target + 12dp crisp white pill with dark grip bar.
  /// Wins Flutter's Gesture Arena 100% over the horizontal ScrollView!
  Widget _trimHandle({
    required Key key,
    required bool isLeft,
    required VoidCallback onStart,
    required void Function(double deltaSec) onDeltaSec,
    required VoidCallback onEnd,
  }) {
    return Positioned(
      left: isLeft ? -12 : null,
      right: isLeft ? null : -12,
      top: -6,
      bottom: -6,
      width: 34,
      child: GestureDetector(
        key: key,
        behavior: HitTestBehavior.opaque,
        onHorizontalDragStart: (_) {
          onStart();
          setState(() => _isDraggingHandle = true);
        },
        onHorizontalDragUpdate: (d) {
          onDeltaSec(d.delta.dx / ctrl.zoomPx);
        },
        onHorizontalDragEnd: (_) {
          setState(() {
            _isDraggingHandle = false;
            _dragTip = '';
          });
          onEnd();
        },
        onHorizontalDragCancel: () {
          setState(() {
            _isDraggingHandle = false;
            _dragTip = '';
          });
        },
        child: Center(
          child: Container(
            width: 12,
            margin: const EdgeInsets.symmetric(vertical: 5),
            decoration: BoxDecoration(
              color: Colors.white,
              borderRadius: isLeft
                  ? const BorderRadius.horizontal(left: Radius.circular(5))
                  : const BorderRadius.horizontal(right: Radius.circular(5)),
              boxShadow: const [BoxShadow(color: Colors.black38, blurRadius: 3)],
            ),
            child: Center(
              child: Container(
                width: 2.5,
                height: 14,
                decoration: BoxDecoration(
                  color: const Color(0xFF09090B),
                  borderRadius: BorderRadius.circular(2),
                ),
              ),
            ),
          ),
        ),
      ),
    );
  }
}

class _RulerPainter extends CustomPainter {
  final double zoomPx;
  final bool isDark;

  _RulerPainter({required this.zoomPx, required this.isDark});

  @override
  void paint(Canvas canvas, Size size) {
    final majorStep = zoomPx >= 55 ? 1.0 : (zoomPx >= 26 ? 2.0 : (zoomPx >= 14 ? 5.0 : 10.0));
    final minorStep = majorStep >= 5 ? 1.0 : majorStep / 2.0;
    final maxSec = (size.width / zoomPx).ceil();

    final majorPaint = Paint()
      ..color = isDark ? Colors.white38 : Colors.black38
      ..strokeWidth = 1.0;
    final minorPaint = Paint()
      ..color = isDark ? Colors.white12 : Colors.black12
      ..strokeWidth = 1.0;

    for (double s = 0; s <= maxSec; s = double.parse((s + minorStep).toStringAsFixed(2))) {
      final x = s * zoomPx;
      if (x > size.width) break;
      final isMajor = (s % majorStep).abs() < 0.01;
      canvas.drawLine(
        Offset(x, size.height - (isMajor ? 9 : 5)),
        Offset(x, size.height),
        isMajor ? majorPaint : minorPaint,
      );
      if (isMajor) {
        final mm = (s ~/ 60).toString().padLeft(2, '0');
        final ss = (s.toInt() % 60).toString().padLeft(2, '0');
        final tp = TextPainter(
          text: TextSpan(
            text: '$mm:$ss',
            style: TextStyle(
              color: isDark ? Colors.white54 : Colors.black54,
              fontSize: 9.5,
              fontWeight: FontWeight.w600,
            ),
          ),
          textDirection: TextDirection.ltr,
        )..layout();
        tp.paint(canvas, Offset(x + 3, 5));
      }
    }
  }

  @override
  bool shouldRepaint(covariant _RulerPainter old) =>
      old.zoomPx != zoomPx || old.isDark != isDark;
}

class _WaveformPainter extends CustomPainter {
  @override
  void paint(Canvas canvas, Size size) {
    final p = Paint()
      ..color = const Color(0xFF55D6A5).withValues(alpha: 0.45)
      ..strokeWidth = 2.0
      ..strokeCap = StrokeCap.round;
    final midY = size.height / 2;
    for (double x = 6; x < size.width - 6; x += 5) {
      final amp = 4.0 + (math.sin(x * 0.21).abs() * 7.0) + (math.cos(x * 0.09).abs() * 3.0);
      canvas.drawLine(Offset(x, midY - amp), Offset(x, midY + amp), p);
    }
  }

  @override
  bool shouldRepaint(covariant CustomPainter oldDelegate) => false;
}
