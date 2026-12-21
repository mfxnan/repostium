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

  Color _parseHex(String hex, Color fallback) {
    final s = hex.trim().replaceAll('#', '');
    if (s.length == 6) {
      final v = int.tryParse('FF$s', radix: 16);
      if (v != null) return Color(v);
    } else if (s.length == 8) {
      final v = int.tryParse(s, radix: 16);
      if (v != null) return Color(v);
    }
    return fallback;
  }

  /// Computes the largest font size (scaled to stage) where the wrapped text fits
  /// completely inside [maxWidth] x [maxHeight] without overflowing or truncating.
  /// Uses `inherit: false` and explicit `letterSpacing: 0` so Material 3's
  /// DefaultTextStyle can never cause width/line-wrap drift between TextPainter and Text.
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
    final fontOpt = findFontOption(ctrl.banner.fontFamily);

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
                    // 1. Background blur layer (when Fit+Blur mode)
                    if (hasClips && isFit && activeMedia?.thumbBytes != null)
                      ImageFiltered(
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

                    // 2. Main video / image layer
                    if (hasClips && activeClip != null)
                      Transform(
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

                    // 4. O1 PiP Overlay Layer (beneath news banner)
                    ...activeOverlays.map((entry) {
                      final idx = entry.key;
                      final ov = entry.value;
                      final isSel = ctrl.selType == SelectionType.overlay &&
                          ctrl.selectedOverlayIdx == idx;
                      final w = stageW * ov.scale.clamp(0.12, 0.95);
                      final bytes = ov.bytes;
                      return Positioned(
                        left: stageW * ov.x - w / 2,
                        top: stageH * ov.y - w / 2,
                        width: w,
                        child: Opacity(
                          opacity: ov.opacity.clamp(0.1, 1.0),
                          child: Container(
                            decoration: isSel
                                ? BoxDecoration(
                                    borderRadius: BorderRadius.circular(6),
                                    border: Border.all(color: const Color(0xFF42A5FF), width: 2),
                                  )
                                : null,
                            child: bytes != null
                                ? ClipRRect(
                                    borderRadius: BorderRadius.circular(5),
                                    child: Image.memory(bytes, fit: BoxFit.contain, gaplessPlayback: true),
                                  )
                                : Container(
                                    height: w * 0.65,
                                    color: const Color(0xFF594A82),
                                    alignment: Alignment.center,
                                    child: Text(
                                      ov.name,
                                      style: const TextStyle(color: Colors.white, fontSize: 10),
                                    ),
                                  ),
                          ),
                        ),
                      );
                    }),

                    // 5. Repostium Official / Custom News Banner
                    if (ctrl.banner.mode == 'official')
                      _buildOfficialBanner(stageW, stageH, cardText, fontOpt)
                    else
                      _buildCustomBanner(stageW, stageH, cardText, fontOpt),
                  ],
                ),
              ),
            );
          },
        ),
      ),
    );
  }

  /// Matches pre-Flutter studio.html, assets/render_judul.py, Android RepostiumCardRenderer.kt,
  /// and iOS RepostiumCardRenderer.swift pixel-for-pixel using a true 1080x1920 virtual canvas:
  /// - Dark source tab: x=142..256 (w=114), y=1469..1502 (h=33)
  /// - Safe text box:   x=104..976 (w=872), y=1518..1738 (h=220)
  /// Measuring & laying out in native 1080x1920 space avoids non-linear sub-pixel hinting
  /// at tiny logical sizes and guarantees text NEVER overlaps the black sc/ label (y<=1502).
  Widget _buildOfficialBanner(double stageW, double stageH, String cardText, FontOption fontOpt) {
    const double canvasW = 1080.0;
    const double canvasH = 1920.0;
    const double tabBottom = 1502.0;
    const double boxX1 = 104.0;
    const double boxW = 872.0; // 104..976
    const double boxY1Base = 1518.0;
    const double boxH = 220.0; // 1518..1738
    const double padH = 12.0;
    const double padV = 6.0;
    const double innerW = boxW - padH * 2;
    const double innerH = boxH - padV * 2;

    // Never allow textYOffset to push text up into the black sc/ pill (y=1469..1502)
    final safeTop = (boxY1Base + ctrl.banner.textYOffset.clamp(-8, 60)).clamp(tabBottom + 8.0, 1580.0);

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
                top: safeTop,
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

  Widget _buildCustomBanner(double stageW, double stageH, String cardText, FontOption fontOpt) {
    final bg = _parseHex(ctrl.banner.bgColor, const Color(0xFFFED815))
        .withValues(alpha: ctrl.banner.opacity.clamp(0.2, 1.0));
    final fg = _parseHex(ctrl.banner.textColor, const Color(0xFF0B0D11));
    final tabBg = _parseHex(ctrl.banner.tabBgColor, const Color(0xFF0E1117));
    final tabFg = _parseHex(ctrl.banner.tabTextColor, Colors.white);
    final boxW = stageW * 0.88 * ctrl.boxScale.clamp(0.6, 1.15);
    final cx = stageW * (0.5 + ctrl.boxX.clamp(-0.35, 0.35));
    final cy = stageH * ctrl.boxY.clamp(0.12, 0.88);
    final rad = ctrl.banner.cornerRadius.clamp(0, 48) * (stageW / 1080.0);
    final innerW = (boxW - 24).clamp(40.0, stageW);
    final innerH = stageH * 0.135;
    final fittedSize = _computeAutoFitFontSize(
      text: cardText,
      fontFamily: fontOpt.family,
      fontWeight: fontOpt.weight,
      maxWidth: innerW - 4,
      maxHeight: innerH - 4,
      maxFontSize: (stageW * 0.055).clamp(11.0, 22.0),
      minFontSize: 6.0,
    );

    return Positioned(
      left: cx - boxW / 2,
      top: cy - stageH * 0.10,
      width: boxW,
      child: GestureDetector(
        onPanUpdate: (d) {
          ctrl.boxX = (ctrl.boxX + d.delta.dx / stageW).clamp(-0.35, 0.35);
          ctrl.boxY = (ctrl.boxY + d.delta.dy / stageH).clamp(0.12, 0.88);
          ctrl.refresh();
        },
        onPanEnd: (_) => ctrl.saveDraft(),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          mainAxisSize: MainAxisSize.min,
          children: [
            if (ctrl.banner.showSourceTab)
              Container(
                margin: const EdgeInsets.only(left: 10),
                padding: const EdgeInsets.symmetric(horizontal: 8, vertical: 3),
                decoration: BoxDecoration(
                  color: tabBg,
                  borderRadius: const BorderRadius.vertical(top: Radius.circular(6)),
                ),
                child: Text(
                  ctrl.sourceLabel.trim().isEmpty ? 'sc/' : ctrl.sourceLabel.trim(),
                  textScaler: TextScaler.noScaling,
                  style: TextStyle(
                    inherit: false,
                    color: tabFg,
                    fontSize: 9,
                    fontWeight: FontWeight.w700,
                    letterSpacing: 0.0,
                  ),
                ),
              ),
            Container(
              width: double.infinity,
              padding: const EdgeInsets.symmetric(horizontal: 12, vertical: 10),
              decoration: BoxDecoration(
                color: bg,
                borderRadius: BorderRadius.circular(rad.clamp(4.0, 24.0)),
              ),
              child: Column(
                mainAxisSize: MainAxisSize.min,
                children: [
                  ConstrainedBox(
                    constraints: BoxConstraints(maxHeight: innerH),
                    child: Center(
                      child: FittedBox(
                        fit: BoxFit.scaleDown,
                        alignment: Alignment.center,
                        child: SizedBox(
                          width: innerW,
                          child: Text(
                            cardText,
                            textAlign: TextAlign.center,
                            softWrap: true,
                            textScaler: TextScaler.noScaling,
                            style: TextStyle(
                              inherit: false,
                              color: fg,
                              fontFamily: fontOpt.family,
                              fontWeight: fontOpt.weight,
                              fontSize: fittedSize,
                              height: 1.14,
                              letterSpacing: 0.0,
                              wordSpacing: 0.0,
                              decoration: TextDecoration.none,
                            ),
                          ),
                        ),
                      ),
                    ),
                  ),
                  if (ctrl.banner.showBrand && ctrl.banner.brandText.trim().isNotEmpty) ...[
                    const SizedBox(height: 5),
                    Text(
                      ctrl.banner.brandText.trim(),
                      textScaler: TextScaler.noScaling,
                      style: TextStyle(
                        inherit: false,
                        color: fg.withValues(alpha: 0.72),
                        fontSize: 8.5,
                        fontWeight: FontWeight.w700,
                        letterSpacing: 0.0,
                      ),
                    ),
                  ],
                ],
              ),
            ),
          ],
        ),
      ),
    );
  }
}
