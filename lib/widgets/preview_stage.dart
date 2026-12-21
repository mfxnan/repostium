import 'dart:math' as math;
import 'dart:ui' as ui;
import 'package:flutter/foundation.dart';
import 'package:flutter/material.dart';
import 'package:flutter/services.dart';
import '../models/studio_models.dart';

class PreviewStage extends StatelessWidget {
  final StudioController ctrl;
  final VoidCallback onTapAddMedia;

  const PreviewStage({
    super.key,
    required this.ctrl,
    required this.onTapAddMedia,
  });

  /// Computes the largest font size (scaled to stage) where the wrapped text fits
  /// completely inside [maxWidth] x [maxHeight] without overflowing or truncating.
  double _computeAutoFitFontSize({
    required String text,
    required String fontFamily,
    required FontWeight fontWeight,
    required double maxWidth,
    required double maxHeight,
    required double maxFontSize,
    required double minFontSize,
    double lineHeight = 1.14,
  }) {
    if (text.trim().isEmpty || maxWidth <= 4 || maxHeight <= 4) {
      return minFontSize;
    }
    double lo = minFontSize;
    double hi = maxFontSize;
    double best = minFontSize;
    for (int iter = 0; iter < 14; iter++) {
      final mid = (lo + hi) * 0.5;
      final tp = TextPainter(
        text: TextSpan(
          text: text,
          style: TextStyle(
            inherit: false,
            fontFamily: fontFamily,
            fontWeight: fontWeight,
            fontSize: mid,
            height: lineHeight,
            letterSpacing: 0.0,
            wordSpacing: 0.0,
            decoration: TextDecoration.none,
          ),
        ),
        textAlign: TextAlign.center,
        textDirection: TextDirection.ltr,
        textScaler: TextScaler.noScaling,
      )..layout(maxWidth: maxWidth);
      if (tp.height <= maxHeight && tp.width <= maxWidth + 0.5) {
        best = mid;
        lo = mid;
      } else {
        hi = mid;
      }
    }
    return best;
  }

  Widget _buildNativeVideoLayer() {
    if (kIsWeb) return const SizedBox.shrink();
    if (defaultTargetPlatform == TargetPlatform.android) {
      return const IgnorePointer(
        child: AndroidView(
          viewType: 'repostium/video_preview',
          creationParamsCodec: StandardMessageCodec(),
        ),
      );
    }
    if (defaultTargetPlatform == TargetPlatform.iOS) {
      return const IgnorePointer(
        child: UiKitView(
          viewType: 'repostium/video_preview',
          creationParamsCodec: StandardMessageCodec(),
        ),
      );
    }
    return const SizedBox.shrink();
  }

  @override
  Widget build(BuildContext context) {
    final hit = ctrl.clipAt(ctrl.playheadSec);
    final activeClip = hit?.clip;
    final activeMedia = activeClip != null ? ctrl.mediaForClip(activeClip) : null;
    final hasClips = ctrl.clips.isNotEmpty;

    final cardIdx = ctrl.cards.isEmpty
        ? 0
        : ctrl.selectedCardIdx.clamp(0, ctrl.cards.length - 1);
    final cardText = ctrl.cards.isEmpty
        ? 'JUDUL UTAMA BERITA REPOSTIUM DI SINI'
        : ctrl.cards[cardIdx].text.toUpperCase();
    final fontOpt = findFontOption(ctrl.fontFamily);

    final activeOverlays = ctrl.overlays
        .asMap()
        .entries
        .where((e) =>
            ctrl.playheadSec >= e.value.start - 0.02 &&
            ctrl.playheadSec <= e.value.end + 0.02)
        .toList();

    return Center(
      child: AspectRatio(
        aspectRatio: 9 / 16,
        child: LayoutBuilder(
          builder: (context, constraints) {
            final stageW = constraints.maxWidth;
            final stageH = constraints.maxHeight;
            final isFit = activeClip?.fitMode == 'fit';
            final zoom = (activeClip?.videoZoom ?? 1.0).clamp(0.5, 2.5);
            final panX = (activeClip?.panX ?? 0.0).clamp(-0.5, 0.5);
            final panY = (activeClip?.panY ?? 0.0).clamp(-0.5, 0.5);
            final blurSigma = ((activeClip?.bgBlur ?? 65.0) / 100.0) * 16.0;

            return ClipRRect(
              borderRadius: BorderRadius.circular(10),
              child: Container(
                color: Colors.black,
                child: Stack(
                  fit: StackFit.expand,
                  children: [
                    // 0. Tap empty stage area to deselect overlay / exit crop mode
                    GestureDetector(
                      behavior: HitTestBehavior.translucent,
                      onTap: () {
                        if (ctrl.selType != SelectionType.none || ctrl.isCroppingOverlay) {
                          ctrl.clearSelection();
                        }
                      },
                      child: const SizedBox.expand(),
                    ),

                    // 1. Background blur layer (when Fit+Blur mode)
                    if (hasClips && isFit && activeMedia?.thumbBytes != null)
                      IgnorePointer(
                        child: ImageFiltered(
                          imageFilter: ui.ImageFilter.blur(
                            sigmaX: blurSigma,
                            sigmaY: blurSigma,
                          ),
                          child: Transform.scale(
                            scale: 1.15,
                            child: Image.memory(
                              activeMedia!.thumbBytes!,
                              fit: BoxFit.cover,
                              gaplessPlayback: true,
                            ),
                          ),
                        ),
                      ),

                    // 2. Main video / image layer
                    if (hasClips && activeClip != null)
                      IgnorePointer(
                        child: Transform(
                          alignment: Alignment.center,
                          transform: Matrix4.identity()
                            ..translate(panX * stageW, panY * stageH)
                            ..scale(zoom),
                          child: activeClip.isImage
                              ? (activeMedia?.thumbBytes != null
                                  ? Image.memory(
                                      activeMedia!.thumbBytes!,
                                      fit: isFit ? BoxFit.contain : BoxFit.cover,
                                      gaplessPlayback: true,
                                    )
                                  : const SizedBox.shrink())
                              : Stack(
                                  fit: StackFit.expand,
                                  children: [
                                    if (activeMedia?.thumbBytes != null)
                                      Image.memory(
                                        activeMedia!.thumbBytes!,
                                        fit: isFit ? BoxFit.contain : BoxFit.cover,
                                        gaplessPlayback: true,
                                      ),
                                    _buildNativeVideoLayer(),
                                  ],
                                ),
                        ),
                      ),

                    // 3. Empty state hint
                    if (!hasClips)
                      GestureDetector(
                        onTap: onTapAddMedia,
                        child: Center(
                          child: Container(
                            padding: const EdgeInsets.symmetric(horizontal: 14, vertical: 10),
                            decoration: BoxDecoration(
                              color: Colors.black54,
                              borderRadius: BorderRadius.circular(12),
                              border: Border.all(color: Colors.white12),
                            ),
                            child: const Column(
                              mainAxisSize: MainAxisSize.min,
                              children: [
                                Icon(Icons.video_library_outlined, color: Color(0xFFFED815), size: 26),
                                SizedBox(height: 6),
                                Text(
                                  'Ketuk + atau Tab Media',
                                  style: TextStyle(color: Colors.white70, fontSize: 11, fontWeight: FontWeight.w600),
                                ),
                              ],
                            ),
                          ),
                        ),
                      ),

                    // 4. O1 PiP Overlay Layer (beneath permanent news banner)
                    ...activeOverlays.map((entry) {
                      final idx = entry.key;
                      final ov = entry.value;
                      final isSel = ctrl.selType == SelectionType.overlay &&
                          ctrl.selectedOverlayIdx == idx;
                      return _InteractiveOverlayWidget(
                        key: ValueKey('stage_ov_${ov.id}_$idx'),
                        ctrl: ctrl,
                        idx: idx,
                        ov: ov,
                        isSelected: isSel,
                        isCropping: isSel && ctrl.isCroppingOverlay,
                        stageW: stageW,
                        stageH: stageH,
                      );
                    }),

                    // 5. Permanent Repostium Official News Banner (always visible, non-customizable)
                    _buildOfficialBanner(stageW, stageH, cardText, fontOpt),
                  ],
                ),
              ),
            );
          },
        ),
      ),
    );
  }

  /// Permanent Official Repostium Banner on 1080x1920 virtual canvas:
  /// - Dark source tab: x=142..256 (w=114), y=1469..1502 (h=33)
  /// - Safe text box:   x=104..976 (w=872), y=1518..1738 (h=220)
  Widget _buildOfficialBanner(double stageW, double stageH, String cardText, FontOption fontOpt) {
    const double canvasW = 1080.0;
    const double canvasH = 1920.0;
    const double boxX1 = 104.0;
    const double boxW = 872.0;
    const double boxY1 = 1518.0;
    const double boxH = 220.0;
    const double padH = 12.0;
    const double padV = 6.0;
    const double innerW = boxW - padH * 2;
    const double innerH = boxH - padV * 2;

    final fittedFontSize = _computeAutoFitFontSize(
      text: cardText,
      fontFamily: fontOpt.family,
      fontWeight: fontOpt.weight,
      maxWidth: innerW,
      maxHeight: innerH,
      maxFontSize: 58.0,
      minFontSize: 12.0,
      lineHeight: 1.12,
    );

    return IgnorePointer(
      child: FittedBox(
        fit: BoxFit.contain,
        child: SizedBox(
          width: canvasW,
          height: canvasH,
          child: Stack(
            fit: StackFit.expand,
            children: [
              Image.asset(
                'assets/repostium_textbox.png',
                fit: BoxFit.fill,
                errorBuilder: (_, __, ___) => const SizedBox.shrink(),
              ),
              // SC/<akun> dark tab (exact native coordinates: x: 142..256, y: 1469..1502)
              Positioned(
                left: 142.0,
                top: 1469.0,
                width: 114.0,
                height: 33.0,
                child: Center(
                  child: FittedBox(
                    fit: BoxFit.scaleDown,
                    child: Text(
                      ctrl.sourceLabel.trim().isEmpty ? 'sc/' : ctrl.sourceLabel.trim(),
                      key: const ValueKey('official_banner_source'),
                      textScaler: TextScaler.noScaling,
                      style: const TextStyle(
                        inherit: false,
                        color: Colors.white,
                        fontSize: 17.0,
                        fontWeight: FontWeight.w700,
                        fontFamily: 'Inter',
                        letterSpacing: 0.0,
                      ),
                    ),
                  ),
                ),
              ),
              // ALL-CAPS centered headline strictly inside safe yellow box (x: 104..976, y: 1518..1738)
              Positioned(
                left: boxX1,
                top: boxY1,
                width: boxW,
                height: boxH,
                child: Padding(
                  padding: const EdgeInsets.symmetric(horizontal: padH, vertical: padV),
                  child: Center(
                    child: FittedBox(
                      fit: BoxFit.scaleDown,
                      alignment: Alignment.center,
                      child: SizedBox(
                        width: innerW,
                        child: Text(
                          cardText,
                          key: const ValueKey('official_banner_text'),
                          textAlign: TextAlign.center,
                          softWrap: true,
                          textScaler: TextScaler.noScaling,
                          style: TextStyle(
                            inherit: false,
                            color: const Color(0xFF0B0D11),
                            fontFamily: fontOpt.family,
                            fontWeight: fontOpt.weight,
                            fontSize: fittedFontSize,
                            height: 1.12,
                            letterSpacing: 0.0,
                            wordSpacing: 0.0,
                            decoration: TextDecoration.none,
                          ),
                        ),
                      ),
                    ),
                  ),
                ),
              ),
            ],
          ),
        ),
      ),
    );
  }
}

/// CapCut-style direct-on-preview interactive PiP / Overlay box:
/// - Tap to select
/// - Drag body to move (x, y)
/// - Drag 4 corner handles to resize (preserving aspect ratio)
/// - Drag top rotation handle to rotate around center + live angle badge
/// - Crop mode with dimmed outside region, 4 crop edge handles, and Batal / Selesai pills
class _InteractiveOverlayWidget extends StatefulWidget {
  final StudioController ctrl;
  final int idx;
  final OverlayItem ov;
  final bool isSelected;
  final bool isCropping;
  final double stageW;
  final double stageH;

  const _InteractiveOverlayWidget({
    super.key,
    required this.ctrl,
    required this.idx,
    required this.ov,
    required this.isSelected,
    required this.isCropping,
    required this.stageW,
    required this.stageH,
  });

  @override
  State<_InteractiveOverlayWidget> createState() => _InteractiveOverlayWidgetState();
}

class _InteractiveOverlayWidgetState extends State<_InteractiveOverlayWidget> {
  bool _isRotating = false;

  @override
  Widget build(BuildContext context) {
    final ov = widget.ov;
    final w = widget.stageW * ov.scale.clamp(0.10, 0.95);
    final aspect = widget.isCropping ? ov.naturalAspect.clamp(0.2, 5.0) : ov.croppedAspect;
    final h = (w / aspect).clamp(24.0, widget.stageH * 0.85);
    final cx = widget.stageW * ov.x;
    final cy = widget.stageH * ov.y;
    final bytes = ov.bytes;

    // Extra padding around bounding box so corner & rotate handles remain tappable
    const double pad = 26.0;
    final totalW = w + pad * 2;
    final totalH = h + pad * 2 + 24.0; // extra top space for rotation handle

    final cw = (ov.cropRight - ov.cropLeft).clamp(0.15, 1.0);
    final ch = (ov.cropBottom - ov.cropTop).clamp(0.15, 1.0);

    return Positioned(
      left: cx - totalW / 2,
      top: cy - (h / 2 + pad + 24.0),
      width: totalW,
      height: totalH,
      child: Transform.rotate(
        angle: widget.isCropping ? 0.0 : ov.rotation * math.pi / 180.0,
        alignment: Alignment(0.0, (24.0 / totalH) * 0.5),
        child: Stack(
          clipBehavior: Clip.none,
          children: [
            // Main overlay image / body
            Positioned(
              left: pad,
              top: pad + 24.0,
              width: w,
              height: h,
              child: GestureDetector(
                key: ValueKey('ov_drag_${widget.idx}'),
                behavior: HitTestBehavior.opaque,
                onTap: () {
                  if (!widget.isSelected) {
                    widget.ctrl.selectOverlay(widget.idx);
                  }
                },
                onPanStart: widget.isCropping
                    ? null
                    : (_) {
                        if (!widget.isSelected) {
                          widget.ctrl.selectOverlay(widget.idx);
                        }
                        widget.ctrl.pushUndo();
                      },
                onPanUpdate: widget.isCropping
                    ? null
                    : (d) {
                        final rad = ov.rotation * math.pi / 180.0;
                        final dxStage = d.delta.dx * math.cos(rad) - d.delta.dy * math.sin(rad);
                        final dyStage = d.delta.dx * math.sin(rad) + d.delta.dy * math.cos(rad);
                        widget.ctrl.setOverlayTransform(
                          widget.idx,
                          x: ov.x + dxStage / widget.stageW,
                          y: ov.y + dyStage / widget.stageH,
                        );
                      },
                onPanEnd: widget.isCropping ? null : (_) => widget.ctrl.saveDraft(),
                child: Opacity(
                  opacity: ov.opacity.clamp(0.10, 1.0),
                  child: Container(
                    decoration: widget.isSelected && !widget.isCropping
                        ? BoxDecoration(
                            border: Border.all(color: const Color(0xFFFED815), width: 1.8),
                            borderRadius: BorderRadius.circular(4),
                          )
                        : null,
                    child: bytes != null
                        ? (widget.isCropping
                            ? _buildCropPreviewBody(bytes, w, h, ov)
                            : ClipRRect(
                                borderRadius: BorderRadius.circular(3),
                                child: SizedBox(
                                  width: w,
                                  height: h,
                                  child: OverflowBox(
                                    minWidth: w / cw,
                                    maxWidth: w / cw,
                                    minHeight: h / ch,
                                    maxHeight: h / ch,
                                    alignment: Alignment(
                                      cw >= 0.999 ? 0.0 : -1.0 + 2.0 * (ov.cropLeft / (1.0 - cw)),
                                      ch >= 0.999 ? 0.0 : -1.0 + 2.0 * (ov.cropTop / (1.0 - ch)),
                                    ),
                                    child: Image.memory(bytes, fit: BoxFit.fill, gaplessPlayback: true),
                                  ),
                                ),
                              ))
                        : Container(
                            color: const Color(0xFF594A82),
                            alignment: Alignment.center,
                            child: Text(
                              ov.name,
                              style: const TextStyle(color: Colors.white, fontSize: 10),
                            ),
                          ),
                  ),
                ),
              ),
            ),

            // Selection Transform Controls: 4 Corner Resize Handles + Top Rotate Handle
            if (widget.isSelected && !widget.isCropping) ...[
              // Top-center rotation handle + live angle badge
              Positioned(
                left: totalW / 2 - 14,
                top: 2,
                child: GestureDetector(
                  key: ValueKey('ov_rotate_${widget.idx}'),
                  behavior: HitTestBehavior.opaque,
                  onPanStart: (_) {
                    widget.ctrl.pushUndo();
                    setState(() => _isRotating = true);
                  },
                  onPanUpdate: (d) {
                    final box = context.findRenderObject() as RenderBox?;
                    if (box == null) return;
                    final centerGlobal = box.localToGlobal(Offset(totalW / 2, pad + 24.0 + h / 2));
                    final vec = d.globalPosition - centerGlobal;
                    // Handle is at top (-90 deg), so +90 shifts 0 deg to straight up
                    final angleDeg = (math.atan2(vec.dy, vec.dx) * 180.0 / math.pi) + 90.0;
                    widget.ctrl.setOverlayTransform(widget.idx, rotation: angleDeg);
                  },
                  onPanEnd: (_) {
                    setState(() => _isRotating = false);
                    widget.ctrl.saveDraft();
                  },
                  child: Container(
                    width: 28,
                    height: 28,
                    decoration: BoxDecoration(
                      color: const Color(0xFF0E1117),
                      shape: BoxShape.circle,
                      border: Border.all(color: const Color(0xFFFED815), width: 1.8),
                    ),
                    child: const Icon(Icons.rotate_right, size: 15, color: Color(0xFFFED815)),
                  ),
                ),
              ),
              if (_isRotating || ov.rotation.abs() > 0.5)
                Positioned(
                  left: totalW / 2 - 22,
                  top: pad + 24.0 + h + 6,
                  child: Container(
                    padding: const EdgeInsets.symmetric(horizontal: 6, vertical: 2),
                    decoration: BoxDecoration(
                      color: Colors.black87,
                      borderRadius: BorderRadius.circular(8),
                      border: Border.all(color: const Color(0xFFFED815), width: 1),
                    ),
                    child: Text(
                      '${ov.rotation.round()}°',
                      style: const TextStyle(color: Color(0xFFFED815), fontSize: 9.5, fontWeight: FontWeight.w800),
                    ),
                  ),
                ),

              // 4 Corner Resize Handles
              _buildCornerHandle('tl', pad - 10, pad + 24.0 - 10, -1, -1, ov),
              _buildCornerHandle('tr', pad + w - 10, pad + 24.0 - 10, 1, -1, ov),
              _buildCornerHandle('bl', pad - 10, pad + 24.0 + h - 10, -1, 1, ov),
              _buildCornerHandle('br', pad + w - 10, pad + 24.0 + h - 10, 1, 1, ov),
            ],

            // In-preview Crop Mode Confirm / Cancel floating bar
            if (widget.isSelected && widget.isCropping)
              Positioned(
                left: 0,
                right: 0,
                top: pad + 24.0 + h + 6,
                child: Row(
                  mainAxisAlignment: MainAxisAlignment.center,
                  children: [
                    _cropPillBtn('Batal', Colors.black87, Colors.white, widget.ctrl.cancelOverlayCrop),
                    const SizedBox(width: 8),
                    _cropPillBtn('Selesai', const Color(0xFFFED815), const Color(0xFF0B0D11), widget.ctrl.confirmOverlayCrop),
                  ],
                ),
              ),
          ],
        ),
      ),
    );
  }

  Widget _buildCornerHandle(String id, double left, double top, int sx, int sy, OverlayItem ov) {
    return Positioned(
      left: left,
      top: top,
      child: GestureDetector(
        key: ValueKey('ov_resize_${id}_${widget.idx}'),
        behavior: HitTestBehavior.opaque,
        onPanStart: (_) => widget.ctrl.pushUndo(),
        onPanUpdate: (d) {
          final delta = (d.delta.dx * sx + d.delta.dy * sy) * 0.5;
          widget.ctrl.setOverlayTransform(
            widget.idx,
            scale: ov.scale + (delta * 2.0) / widget.stageW,
          );
        },
        onPanEnd: (_) => widget.ctrl.saveDraft(),
        child: Container(
          width: 20,
          height: 20,
          alignment: Alignment.center,
          child: Container(
            width: 11,
            height: 11,
            decoration: BoxDecoration(
              color: Colors.white,
              shape: BoxShape.circle,
              border: Border.all(color: const Color(0xFF0B0D11), width: 1.8),
            ),
          ),
        ),
      ),
    );
  }

  Widget _buildCropPreviewBody(Uint8List bytes, double w, double h, OverlayItem ov) {
    final cl = ov.cropLeft * w;
    final ct = ov.cropTop * h;
    final cr = ov.cropRight * w;
    final cb = ov.cropBottom * h;
    return SizedBox(
      width: w,
      height: h,
      child: Stack(
        clipBehavior: Clip.none,
        children: [
          Positioned.fill(child: Image.memory(bytes, fit: BoxFit.fill, gaplessPlayback: true)),
          // Dim outside crop bounds
          Positioned(left: 0, top: 0, right: 0, height: ct, child: Container(color: Colors.black54)),
          Positioned(left: 0, top: cb, right: 0, bottom: 0, child: Container(color: Colors.black54)),
          Positioned(left: 0, top: ct, width: cl, height: cb - ct, child: Container(color: Colors.black54)),
          Positioned(left: cr, top: ct, right: 0, height: cb - ct, child: Container(color: Colors.black54)),
          // Active crop border
          Positioned(
            left: cl,
            top: ct,
            width: math.max(8.0, cr - cl),
            height: math.max(8.0, cb - ct),
            child: Container(
              decoration: BoxDecoration(
                border: Border.all(color: const Color(0xFFFED815), width: 2),
              ),
            ),
          ),
          // 4 edge crop handles (Left, Top, Right, Bottom — kept inside SizedBox bounds for hit-testing)
          _cropEdgeHandle('l', cl.clamp(0.0, w - 22), ((ct + cb) / 2 - 12).clamp(0.0, h - 24), 22, 24, (d) {
            widget.ctrl.updateOverlayCrop(left: ov.cropLeft + d.delta.dx / w);
          }),
          _cropEdgeHandle('r', (cr - 22).clamp(0.0, w - 22), ((ct + cb) / 2 - 12).clamp(0.0, h - 24), 22, 24, (d) {
            widget.ctrl.updateOverlayCrop(right: ov.cropRight + d.delta.dx / w);
          }),
          _cropEdgeHandle('t', ((cl + cr) / 2 - 12).clamp(0.0, w - 24), ct.clamp(0.0, h - 22), 24, 22, (d) {
            widget.ctrl.updateOverlayCrop(top: ov.cropTop + d.delta.dy / h);
          }),
          _cropEdgeHandle('b', ((cl + cr) / 2 - 12).clamp(0.0, w - 24), (cb - 22).clamp(0.0, h - 22), 24, 22, (d) {
            widget.ctrl.updateOverlayCrop(bottom: ov.cropBottom + d.delta.dy / h);
          }),
        ],
      ),
    );
  }

  Widget _cropEdgeHandle(
    String id,
    double left,
    double top,
    double width,
    double height,
    ValueChanged<DragUpdateDetails> onDrag,
  ) {
    return Positioned(
      left: left,
      top: top,
      width: width,
      height: height,
      child: GestureDetector(
        key: ValueKey('ov_crop_${id}_${widget.idx}'),
        behavior: HitTestBehavior.opaque,
        onPanUpdate: onDrag,
        child: Center(
          child: Container(
            width: width > height ? 16 : 5,
            height: height > width ? 16 : 5,
            decoration: BoxDecoration(
              color: const Color(0xFFFED815),
              borderRadius: BorderRadius.circular(3),
              border: Border.all(color: Colors.black, width: 1),
            ),
          ),
        ),
      ),
    );
  }

  Widget _cropPillBtn(String label, Color bg, Color fg, VoidCallback onTap) {
    return GestureDetector(
      onTap: onTap,
      child: Container(
        padding: const EdgeInsets.symmetric(horizontal: 10, vertical: 4),
        decoration: BoxDecoration(
          color: bg,
          borderRadius: BorderRadius.circular(12),
          border: Border.all(color: const Color(0xFFFED815), width: 1),
        ),
        child: Text(label, style: TextStyle(color: fg, fontSize: 10, fontWeight: FontWeight.w800)),
      ),
    );
  }
}
