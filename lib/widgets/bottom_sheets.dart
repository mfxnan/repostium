import 'package:flutter/material.dart';
import 'package:flutter/services.dart';
import '../models/studio_models.dart';
import '../services/native_bridge.dart';

/// Inline CapCut-style tool panel that occupies ONLY the timeline workspace area
/// directly below the 9:16 preview stage — never covers or dims the preview!
class StudioToolPanel extends StatelessWidget {
  final StudioController ctrl;
  final String tab;
  final VoidCallback onClose;

  const StudioToolPanel({
    super.key,
    required this.ctrl,
    required this.tab,
    required this.onClose,
  });

  String get _title => switch (tab) {
        'media' => 'Media & Klip',
        'frame' => 'Crop, Zoom, Geser & Blur',
        'teks' => 'Naskah, Font & Kartu Teks',
        'banner' => 'Gaya & Posisi Banner',
        'audio' => 'Audio & Backsound',
        'export' => 'Ekspor GPU 1080×1920',
        _ => 'Pengaturan',
      };

  @override
  Widget build(BuildContext context) {
    final isDark = ctrl.isDark;
    final bg = isDark ? const Color(0xFF141418) : Colors.white;
    final fg = isDark ? Colors.white : const Color(0xFF0B0D11);
    final sub = isDark ? Colors.white60 : Colors.black54;
    final border = isDark ? Colors.white12 : Colors.black12;
    final doneColor = isDark ? const Color(0xFFFED815) : const Color(0xFF0B0D11);

    return Container(
      decoration: BoxDecoration(
        color: bg,
        border: Border(top: BorderSide(color: border)),
      ),
      child: Column(
        children: [
          // Compact 42dp header aligned with timeline top edge
          Container(
            height: 42,
            padding: const EdgeInsets.symmetric(horizontal: 14),
            decoration: BoxDecoration(
              border: Border(bottom: BorderSide(color: border)),
            ),
            child: Row(
              children: [
                Expanded(
                  child: Text(
                    _title,
                    maxLines: 1,
                    overflow: TextOverflow.ellipsis,
                    style: TextStyle(color: fg, fontSize: 13.5, fontWeight: FontWeight.w800),
                  ),
                ),
                const SizedBox(width: 8),
                InkWell(
                  onTap: onClose,
                  borderRadius: BorderRadius.circular(14),
                  child: Container(
                    padding: const EdgeInsets.symmetric(horizontal: 10, vertical: 5),
                    decoration: BoxDecoration(
                      color: isDark
                          ? const Color(0xFFFED815).withValues(alpha: 0.14)
                          : const Color(0xFFFED815),
                      borderRadius: BorderRadius.circular(14),
                    ),
                    child: Row(
                      mainAxisSize: MainAxisSize.min,
                      children: [
                        Icon(Icons.check, size: 14, color: doneColor),
                        const SizedBox(width: 4),
                        Text(
                          'Selesai',
                          style: TextStyle(
                            color: doneColor,
                            fontSize: 12,
                            fontWeight: FontWeight.w800,
                          ),
                        ),
                      ],
                    ),
                  ),
                ),
              ],
            ),
          ),
          // Scrollable tool body
          Expanded(
            child: ListView(
              padding: const EdgeInsets.fromLTRB(12, 10, 12, 14),
              children: [
                if (tab == 'media') _buildMediaTab(fg, sub),
                if (tab == 'frame') _buildFrameTab(fg, sub),
                if (tab == 'teks') _buildTeksTab(fg, sub),
                if (tab == 'banner') _buildBannerTab(fg, sub),
                if (tab == 'audio') _buildAudioTab(fg, sub),
                if (tab == 'export') _buildExportTab(context, fg, sub),
              ],
            ),
          ),
        ],
      ),
    );
  }

  Widget _sectionCard(Widget child) {
    final isDark = ctrl.isDark;
    return Container(
      margin: const EdgeInsets.only(bottom: 10),
      padding: const EdgeInsets.all(12),
      decoration: BoxDecoration(
        color: isDark ? const Color(0xFF1B1B21) : const Color(0xFFF3F4F6),
        borderRadius: BorderRadius.circular(12),
        border: Border.all(color: isDark ? Colors.white10 : Colors.black12),
      ),
      child: child,
    );
  }

  ButtonStyle _outlinedStyle(Color fg) => OutlinedButton.styleFrom(
        foregroundColor: fg,
        side: BorderSide(color: ctrl.isDark ? Colors.white24 : Colors.black26),
        padding: const EdgeInsets.symmetric(horizontal: 12, vertical: 10),
      );

  // 1. MEDIA TAB
  Widget _buildMediaTab(Color fg, Color sub) {
    return Column(
      crossAxisAlignment: CrossAxisAlignment.stretch,
      children: [
        _sectionCard(
          Column(
            crossAxisAlignment: CrossAxisAlignment.stretch,
            children: [
              Row(
                children: [
                  Expanded(
                    child: Text(
                      'Bahan Video & Foto',
                      maxLines: 1,
                      overflow: TextOverflow.ellipsis,
                      style: TextStyle(color: fg, fontWeight: FontWeight.w700, fontSize: 13),
                    ),
                  ),
                  if (ctrl.bahan.isNotEmpty)
                    TextButton(
                      onPressed: ctrl.clearMedia,
                      child: const Text('Hapus Semua', style: TextStyle(color: Colors.redAccent, fontSize: 12)),
                    ),
                ],
              ),
              const SizedBox(height: 6),
              Row(
                children: [
                  Expanded(
                    flex: 3,
                    child: ElevatedButton.icon(
                      style: ElevatedButton.styleFrom(
                        backgroundColor: const Color(0xFFFED815),
                        foregroundColor: const Color(0xFF0B0D11),
                        padding: const EdgeInsets.symmetric(vertical: 11),
                      ),
                      onPressed: () => ctrl.pickMedia(useFiles: false),
                      icon: const Icon(Icons.photo_library_outlined, size: 17),
                      label: const Text('Galeri Video & Foto', style: TextStyle(fontWeight: FontWeight.w800, fontSize: 12.5)),
                    ),
                  ),
                  const SizedBox(width: 8),
                  Expanded(
                    flex: 2,
                    child: OutlinedButton.icon(
                      style: _outlinedStyle(fg),
                      onPressed: () => ctrl.pickMedia(useFiles: true),
                      icon: const Icon(Icons.folder_open_outlined, size: 16),
                      label: const Text('File', style: TextStyle(fontSize: 12.5)),
                    ),
                  ),
                ],
              ),
              if (ctrl.bahan.isNotEmpty) ...[
                const SizedBox(height: 8),
                Text(
                  '${ctrl.bahan.length} file media • Timeline Klip: ${ctrl.totalClipsDur.toStringAsFixed(1)}s • Target: ${ctrl.targetDurSec.toStringAsFixed(1)}s',
                  style: TextStyle(color: sub, fontSize: 11.5),
                ),
              ],
            ],
          ),
        ),
        _sectionCard(
          Column(
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              Text(
                'Target Durasi Output (Default 1 Menit, Bebas Custom)',
                style: TextStyle(color: fg, fontWeight: FontWeight.w700, fontSize: 12),
              ),
              const SizedBox(height: 8),
              DropdownButtonFormField<String>(
                initialValue: ctrl.targetDurMode,
                isExpanded: true,
                decoration: const InputDecoration(border: OutlineInputBorder(), isDense: true),
                items: const [
                  DropdownMenuItem(value: '59.5', child: Text('~1 Menit (59.5s — Default)')),
                  DropdownMenuItem(value: '45', child: Text('45 detik')),
                  DropdownMenuItem(value: '30', child: Text('30 detik')),
                  DropdownMenuItem(value: 'cards', child: Text('Ikuti Durasi Teks Naskah (Bebas >1 Menit)')),
                  DropdownMenuItem(value: 'orig', child: Text('Ikuti Durasi Klip Video Asli')),
                  DropdownMenuItem(value: 'custom', child: Text('Custom Durasi (Atur Sendiri)')),
                ],
                onChanged: (v) {
                  if (v == null) return;
                  ctrl.setTargetDurMode(v);
                },
              ),
              if (ctrl.targetDurMode == 'custom') ...[
                const SizedBox(height: 8),
                Row(
                  children: [
                    Text('Durasi: ${ctrl.customDurSec.round()}s', style: TextStyle(color: fg, fontSize: 12)),
                    Expanded(
                      child: Slider(
                        value: ctrl.customDurSec.clamp(5, 300),
                        min: 5,
                        max: 300,
                        onChanged: (v) => ctrl.setCustomDurSec(v),
                        onChangeEnd: (v) => ctrl.setCustomDurSec(v, commit: true),
                      ),
                    ),
                  ],
                ),
              ],
              if (ctrl.bahan.isNotEmpty) ...[
                const SizedBox(height: 8),
                Builder(builder: (_) {
                  final diff = (ctrl.totalClipsDur - ctrl.targetDurSec).abs();
                  final matched = ctrl.targetDurMode == 'orig' || diff <= 0.3;
                  return Row(
                    children: [
                      Icon(
                        matched ? Icons.check_circle_outline : Icons.info_outline,
                        size: 15,
                        color: matched ? const Color(0xFF2ECC71) : const Color(0xFFFED815),
                      ),
                      const SizedBox(width: 6),
                      Expanded(
                        child: Text(
                          matched
                              ? 'Sinkron: Video ${ctrl.totalClipsDur.toStringAsFixed(1)}s sesuai target ${ctrl.targetDurSec.toStringAsFixed(1)}s'
                              : 'Video ${ctrl.totalClipsDur.toStringAsFixed(1)}s ≠ Target ${ctrl.targetDurSec.toStringAsFixed(1)}s (klik Samakan)',
                          style: TextStyle(
                            color: matched ? const Color(0xFF2ECC71) : fg,
                            fontSize: 11,
                            fontWeight: FontWeight.w600,
                          ),
                        ),
                      ),
                      if (!matched)
                        TextButton(
                          onPressed: () => ctrl.autoFillClips(ctrl.lastAutoMode),
                          style: TextButton.styleFrom(
                            padding: const EdgeInsets.symmetric(horizontal: 8, vertical: 2),
                            minimumSize: Size.zero,
                            tapTargetSize: MaterialTapTargetSize.shrinkWrap,
                          ),
                          child: const Text('Samakan', style: TextStyle(fontSize: 11, fontWeight: FontWeight.w700)),
                        ),
                    ],
                  );
                }),
              ],
              const SizedBox(height: 8),
              Row(
                children: [
                  Expanded(
                    child: OutlinedButton(
                      style: _outlinedStyle(fg),
                      onPressed: () => ctrl.autoFillClips('highlights'),
                      child: const Text('Auto Sorotan'),
                    ),
                  ),
                  const SizedBox(width: 8),
                  Expanded(
                    child: OutlinedButton(
                      style: _outlinedStyle(fg),
                      onPressed: () => ctrl.autoFillClips('sequential'),
                      child: const Text('Pakai Utuh'),
                    ),
                  ),
                ],
              ),
            ],
          ),
        ),
      ],
    );
  }

  // 2. FRAME TAB (CROP, ZOOM, PAN, BLUR)
  Widget _buildFrameTab(Color fg, Color sub) {
    final c = (ctrl.selectedClipIdx >= 0 && ctrl.selectedClipIdx < ctrl.clips.length)
        ? ctrl.clips[ctrl.selectedClipIdx]
        : (ctrl.clips.isNotEmpty ? ctrl.clips.first : null);
    final fitMode = c?.fitMode ?? 'fill';
    final zoom = c?.videoZoom ?? 1.0;
    final panX = c?.panX ?? 0.0;
    final panY = c?.panY ?? 0.0;
    final bgBlur = c?.bgBlur ?? 65.0;
    final inactiveBg = ctrl.isDark ? Colors.white12 : Colors.black.withValues(alpha: 0.08);

    return _sectionCard(
      Column(
        crossAxisAlignment: CrossAxisAlignment.stretch,
        children: [
          Row(
            children: [
              Expanded(
                child: ElevatedButton(
                  style: ElevatedButton.styleFrom(
                    backgroundColor: fitMode == 'fill' ? const Color(0xFFFED815) : inactiveBg,
                    foregroundColor: fitMode == 'fill' ? const Color(0xFF0B0D11) : fg,
                    elevation: 0,
                  ),
                  onPressed: () => ctrl.updateClipFrame(fitMode: 'fill'),
                  child: const Text('Fill 9:16', style: TextStyle(fontWeight: FontWeight.w700, fontSize: 12.5)),
                ),
              ),
              const SizedBox(width: 8),
              Expanded(
                child: ElevatedButton(
                  style: ElevatedButton.styleFrom(
                    backgroundColor: fitMode == 'fit' ? const Color(0xFFFED815) : inactiveBg,
                    foregroundColor: fitMode == 'fit' ? const Color(0xFF0B0D11) : fg,
                    elevation: 0,
                  ),
                  onPressed: () => ctrl.updateClipFrame(fitMode: 'fit'),
                  child: const Text('Fit + Blur', style: TextStyle(fontWeight: FontWeight.w700, fontSize: 12.5)),
                ),
              ),
            ],
          ),
          const SizedBox(height: 10),
          _sliderRow('Zoom Video', '${(zoom * 100).round()}%', zoom.clamp(0.5, 2.5), 0.5, 2.5, fg,
              (v) => ctrl.updateClipFrame(zoom: v)),
          _sliderRow('Geser X', '${(panX * 100).round()}%', panX.clamp(-0.5, 0.5), -0.5, 0.5, fg,
              (v) => ctrl.updateClipFrame(panX: v)),
          _sliderRow('Geser Y', '${(panY * 100).round()}%', panY.clamp(-0.5, 0.5), -0.5, 0.5, fg,
              (v) => ctrl.updateClipFrame(panY: v)),
          _sliderRow('Background Blur', '${bgBlur.round()}%', bgBlur.clamp(0.0, 100.0), 0.0, 100.0, fg,
              (v) => ctrl.updateClipFrame(bgBlur: v)),
          const SizedBox(height: 6),
          Row(
            children: [
              OutlinedButton(
                style: _outlinedStyle(fg),
                onPressed: () => ctrl.updateClipFrame(fitMode: 'fill', zoom: 1.0, panX: 0.0, panY: 0.0, bgBlur: 65.0),
                child: const Text('Reset'),
              ),
              const SizedBox(width: 8),
              Expanded(
                child: OutlinedButton(
                  style: _outlinedStyle(fg),
                  onPressed: ctrl.applyFrameToAll,
                  child: const Text('Terapkan ke Semua Klip'),
                ),
              ),
            ],
          ),
        ],
      ),
    );
  }

  Widget _sliderRow(
    String label,
    String valueText,
    double value,
    double min,
    double max,
    Color fg,
    ValueChanged<double> onChanged,
  ) {
    return Column(
      crossAxisAlignment: CrossAxisAlignment.start,
      children: [
        Row(
          children: [
            Text(label, style: TextStyle(color: fg, fontSize: 12, fontWeight: FontWeight.w600)),
            const Spacer(),
            Text(valueText, style: TextStyle(color: fg.withValues(alpha: 0.7), fontSize: 11.5, fontWeight: FontWeight.w700)),
          ],
        ),
        SliderTheme(
          data: SliderThemeData(
            trackHeight: 3,
            thumbShape: const RoundSliderThumbShape(enabledThumbRadius: 7),
            overlayShape: const RoundSliderOverlayShape(overlayRadius: 14),
            activeTrackColor: const Color(0xFFFED815),
            thumbColor: const Color(0xFFFED815),
            inactiveTrackColor: ctrl.isDark ? Colors.white12 : Colors.black12,
          ),
          child: Slider(
            value: value,
            min: min,
            max: max,
            onChanged: onChanged,
            onChangeEnd: (_) => ctrl.saveDraft(),
          ),
        ),
      ],
    );
  }

  // 3. TEKS TAB (15 BUNDLED FONTS + PARSER + META CHECKER — STABLE KEYS, NO CURSOR JUMP)
  Widget _buildTeksTab(Color fg, Color sub) {
    return Column(
      crossAxisAlignment: CrossAxisAlignment.stretch,
      children: [
        _sectionCard(
          Column(
            crossAxisAlignment: CrossAxisAlignment.stretch,
            children: [
              Row(
                children: [
                  Expanded(
                    child: Text(
                      'Naskah Timestamp',
                      maxLines: 1,
                      overflow: TextOverflow.ellipsis,
                      style: TextStyle(color: fg, fontWeight: FontWeight.w700, fontSize: 12),
                    ),
                  ),
                  TextButton.icon(
                    style: TextButton.styleFrom(
                      foregroundColor: fg,
                      padding: const EdgeInsets.symmetric(horizontal: 8, vertical: 4),
                      minimumSize: Size.zero,
                      tapTargetSize: MaterialTapTargetSize.shrinkWrap,
                    ),
                    onPressed: () async {
                      final clip = await Clipboard.getData(Clipboard.kTextPlain);
                      if (clip?.text != null && clip!.text!.isNotEmpty) {
                        ctrl.rawScript = clip.text!;
                        ctrl.textRev++;
                        ctrl.refresh();
                        ctrl.saveDraft();
                      }
                    },
                    icon: const Icon(Icons.content_paste, size: 14),
                    label: const Text('Tempel', style: TextStyle(fontSize: 11.5, fontWeight: FontWeight.w700)),
                  ),
                  const SizedBox(width: 4),
                  TextButton.icon(
                    style: TextButton.styleFrom(
                      foregroundColor: Colors.redAccent,
                      padding: const EdgeInsets.symmetric(horizontal: 8, vertical: 4),
                      minimumSize: Size.zero,
                      tapTargetSize: MaterialTapTargetSize.shrinkWrap,
                    ),
                    onPressed: () {
                      ctrl.rawScript = '';
                      ctrl.textRev++;
                      ctrl.refresh();
                      ctrl.saveDraft();
                    },
                    icon: const Icon(Icons.delete_outline, size: 14),
                    label: const Text('Bersihkan', style: TextStyle(fontSize: 11.5, fontWeight: FontWeight.w700)),
                  ),
                ],
              ),
              const SizedBox(height: 6),
              TextFormField(
                key: ValueKey('raw_rev_${ctrl.textRev}'),
                initialValue: ctrl.rawScript,
                maxLines: 3,
                style: TextStyle(color: fg, fontSize: 12.5),
                decoration: const InputDecoration(
                  hintText: 'Tempel naskah 00–05 DETIK ... 55–60 DETIK di sini',
                  border: OutlineInputBorder(),
                  isDense: true,
                ),
                onChanged: (v) => ctrl.rawScript = v,
              ),
              const SizedBox(height: 8),
              Row(
                children: [
                  Expanded(
                    flex: 3,
                    child: ElevatedButton(
                      style: ElevatedButton.styleFrom(
                        backgroundColor: const Color(0xFFFED815),
                        foregroundColor: const Color(0xFF0B0D11),
                      ),
                      onPressed: ctrl.parseRawScript,
                      child: const Text('Parse Naskah', style: TextStyle(fontWeight: FontWeight.w800)),
                    ),
                  ),
                  const SizedBox(width: 6),
                  OutlinedButton(style: _outlinedStyle(fg), onPressed: ctrl.detectSourceOnly, child: const Text('sc/')),
                ],
              ),
              const SizedBox(height: 6),
              Row(
                children: [
                  Expanded(
                    child: OutlinedButton.icon(
                      style: _outlinedStyle(fg),
                      onPressed: ctrl.isCheckingAiMeta ? null : ctrl.checkMetaWithGemini,
                      icon: ctrl.isCheckingAiMeta
                          ? const SizedBox(width: 13, height: 13, child: CircularProgressIndicator(strokeWidth: 2))
                          : const Icon(Icons.auto_awesome, size: 15),
                      label: const Text('Cek AI Meta', style: TextStyle(fontWeight: FontWeight.w700)),
                    ),
                  ),
                  const SizedBox(width: 6),
                  Expanded(
                    child: OutlinedButton(
                      style: _outlinedStyle(fg),
                      onPressed: ctrl.softenAllCards,
                      child: const Text('Haluskan'),
                    ),
                  ),
                ],
              ),
              const SizedBox(height: 10),
              TextFormField(
                key: ValueKey('src_rev_${ctrl.textRev}'),
                initialValue: ctrl.sourceLabel,
                style: TextStyle(color: fg, fontSize: 13),
                decoration: const InputDecoration(
                  labelText: 'Label Sumber (tab kiri textbox)',
                  border: OutlineInputBorder(),
                  isDense: true,
                ),
                onChanged: (v) {
                  ctrl.sourceLabel = v;
                  ctrl.refresh();
                  ctrl.checkMetaLive();
                  ctrl.saveDraft();
                },
              ),
              const SizedBox(height: 10),
              DropdownButtonFormField<String>(
                initialValue: kBundledFonts.any((f) => f.id == ctrl.banner.fontFamily)
                    ? ctrl.banner.fontFamily
                    : 'default',
                isExpanded: true,
                decoration: const InputDecoration(
                  labelText: 'Pilihan Font Teks (15 Font Bawaan Offline)',
                  border: OutlineInputBorder(),
                  isDense: true,
                ),
                items: kBundledFonts
                    .map((f) => DropdownMenuItem(
                          value: f.id,
                          child: Text(
                            f.label,
                            overflow: TextOverflow.ellipsis,
                            style: TextStyle(fontFamily: f.family, fontWeight: f.weight, fontSize: 13),
                          ),
                        ))
                    .toList(),
                onChanged: (v) {
                  if (v == null) return;
                  ctrl.banner.fontFamily = v;
                  ctrl.refresh();
                  ctrl.saveDraft();
                },
              ),
              const SizedBox(height: 8),
              Container(
                padding: const EdgeInsets.all(8),
                decoration: BoxDecoration(
                  color: ctrl.aiMetaError.isNotEmpty
                      ? Colors.redAccent.withValues(alpha: 0.14)
                      : (ctrl.metaIssues.isEmpty
                          ? Colors.green.withValues(alpha: 0.14)
                          : Colors.orange.withValues(alpha: 0.16)),
                  borderRadius: BorderRadius.circular(8),
                ),
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    Text(
                      ctrl.aiMetaError.isNotEmpty
                          ? 'Gemini AI: ${ctrl.aiMetaError}'
                          : (ctrl.aiMetaSummary.isNotEmpty
                              ? ctrl.aiMetaSummary
                              : (ctrl.metaIssues.isEmpty
                                  ? '✓ Konteks teks aman dari kata pemicu moderasi Meta.'
                                  : 'Terdeteksi ${ctrl.metaIssues.length} frasa berisiko Meta (pilih Ganti atau Abaikan):')),
                      style: TextStyle(
                        color: ctrl.aiMetaError.isNotEmpty
                            ? Colors.redAccent
                            : (ctrl.metaIssues.isEmpty
                                ? (ctrl.isDark ? Colors.greenAccent : Colors.green.shade800)
                                : (ctrl.isDark ? Colors.orangeAccent : Colors.orange.shade900)),
                        fontSize: 11.5,
                        fontWeight: FontWeight.w600,
                      ),
                    ),
                    if (ctrl.metaIssues.isNotEmpty) ...[
                      const SizedBox(height: 6),
                      ...ctrl.metaIssues.map((issue) => Padding(
                            padding: const EdgeInsets.only(bottom: 4),
                            child: Row(
                              children: [
                                Expanded(
                                  child: Text(
                                    '"${issue.found}" (${issue.label}) → ${issue.suggestion}',
                                    style: TextStyle(color: fg, fontSize: 11),
                                  ),
                                ),
                                if (issue.suggestion.isNotEmpty && !issue.suggestion.startsWith('('))
                                  TextButton(
                                    onPressed: () => ctrl.replaceSingleMetaIssue(issue),
                                    style: TextButton.styleFrom(
                                      padding: const EdgeInsets.symmetric(horizontal: 6, vertical: 2),
                                      minimumSize: Size.zero,
                                      tapTargetSize: MaterialTapTargetSize.shrinkWrap,
                                    ),
                                    child: const Text('Ganti', style: TextStyle(fontSize: 11, fontWeight: FontWeight.w700)),
                                  ),
                                TextButton(
                                  onPressed: () => ctrl.ignoreMetaIssue(issue.found),
                                  style: TextButton.styleFrom(
                                    padding: const EdgeInsets.symmetric(horizontal: 6, vertical: 2),
                                    minimumSize: Size.zero,
                                    tapTargetSize: MaterialTapTargetSize.shrinkWrap,
                                  ),
                                  child: Text('Abaikan', style: TextStyle(fontSize: 11, color: sub)),
                                ),
                              ],
                            ),
                          )),
                    ],
                    if (ctrl.aiSuggestedCards.length == ctrl.cards.length) ...[
                      const SizedBox(height: 6),
                      ElevatedButton.icon(
                        style: ElevatedButton.styleFrom(
                          backgroundColor: const Color(0xFFFED815),
                          foregroundColor: const Color(0xFF0B0D11),
                          padding: const EdgeInsets.symmetric(horizontal: 10, vertical: 6),
                          minimumSize: Size.zero,
                          tapTargetSize: MaterialTapTargetSize.shrinkWrap,
                        ),
                        onPressed: ctrl.applyAiRewrite,
                        icon: const Icon(Icons.auto_awesome, size: 14),
                        label: Text(
                          'Terapkan Hasil AI (${ctrl.aiSuggestedCards.length} Kartu)',
                          style: const TextStyle(fontSize: 11.5, fontWeight: FontWeight.w800),
                        ),
                      ),
                    ],
                  ],
                ),
              ),
              const SizedBox(height: 8),
              StatefulBuilder(
                builder: (context, setLocalState) {
                  bool showKey = false;
                  return StatefulBuilder(
                    builder: (context, setOpen) => Column(
                      crossAxisAlignment: CrossAxisAlignment.stretch,
                      children: [
                        InkWell(
                          onTap: () => setOpen(() => showKey = !showKey),
                          borderRadius: BorderRadius.circular(6),
                          child: Padding(
                            padding: const EdgeInsets.symmetric(vertical: 4),
                            child: Row(
                              children: [
                                Icon(Icons.key_outlined, size: 14, color: sub),
                                const SizedBox(width: 6),
                                Expanded(
                                  child: Text(
                                    ctrl.hasGeminiKey
                                        ? 'Gemini AI Moderasi: Aktif (Key Tertanam/Tersimpan)'
                                        : 'Pengaturan Gemini AI Key (Opsional / Gratis)',
                                    style: TextStyle(color: sub, fontSize: 11.5, fontWeight: FontWeight.w600),
                                  ),
                                ),
                                Icon(showKey ? Icons.expand_less : Icons.expand_more, size: 16, color: sub),
                              ],
                            ),
                          ),
                        ),
                        if (showKey)
                          Padding(
                            padding: const EdgeInsets.only(top: 6),
                            child: TextFormField(
                              key: ValueKey('gemini_key_${ctrl.textRev}'),
                              initialValue: ctrl.geminiApiKey,
                              obscureText: true,
                              style: TextStyle(color: fg, fontSize: 12),
                              decoration: InputDecoration(
                                labelText: 'Override Gemini API Key (kosongkan jika pakai key bawaan)',
                                border: const OutlineInputBorder(),
                                isDense: true,
                                hintText: ctrl.hasGeminiKey ? 'Key bawaan aktif' : 'Tempel AIza... / key Gemini',
                              ),
                              onChanged: ctrl.setGeminiApiKey,
                            ),
                          ),
                      ],
                    ),
                  );
                },
              ),
            ],
          ),
        ),
        _sectionCard(
          Column(
            crossAxisAlignment: CrossAxisAlignment.stretch,
            children: [
              Row(
                children: [
                  Expanded(
                    child: Text(
                      'Daftar Kartu Teks (${ctrl.cards.length})',
                      maxLines: 1,
                      overflow: TextOverflow.ellipsis,
                      style: TextStyle(color: fg, fontWeight: FontWeight.w700, fontSize: 12.5),
                    ),
                  ),
                  TextButton.icon(
                    style: TextButton.styleFrom(foregroundColor: fg),
                    onPressed: () {
                      ctrl.pushUndo();
                      ctrl.cards.add(TextCardItem(text: 'TEKS KARTU BARU', dur: 5.0));
                      ctrl.selectedCardIdx = ctrl.cards.length - 1;
                      ctrl.textRev++;
                      ctrl.refresh();
                      ctrl.saveDraft();
                    },
                    icon: const Icon(Icons.add, size: 16),
                    label: const Text('Tambah Kartu', style: TextStyle(fontWeight: FontWeight.w700)),
                  ),
                ],
              ),
              ...ctrl.cards.asMap().entries.map((entry) {
                final i = entry.key;
                final card = entry.value;
                return Padding(
                  padding: const EdgeInsets.only(top: 8),
                  child: Row(
                    children: [
                      Expanded(
                        child: TextFormField(
                          key: ValueKey('card_${i}_rev_${ctrl.textRev}'),
                          initialValue: card.text,
                          style: TextStyle(color: fg, fontSize: 12.5),
                          decoration: InputDecoration(
                            labelText: 'Kartu #${i + 1} (${card.dur.toStringAsFixed(1)}s)',
                            border: const OutlineInputBorder(),
                            isDense: true,
                          ),
                          onChanged: (v) {
                            card.text = v.toUpperCase();
                            ctrl.selectedCardIdx = i;
                            ctrl.refresh();
                            ctrl.checkMetaLive();
                            ctrl.saveDraft();
                          },
                        ),
                      ),
                      if (ctrl.cards.length > 1)
                        IconButton(
                          icon: const Icon(Icons.delete_outline, color: Colors.redAccent, size: 20),
                          onPressed: () {
                            ctrl.selectedCardIdx = i;
                            ctrl.deleteSelectedCard();
                          },
                        ),
                    ],
                  ),
                );
              }),
            ],
          ),
        ),
      ],
    );
  }

  // 4. BANNER TAB
  Widget _buildBannerTab(Color fg, Color sub) {
    final inactiveBg = ctrl.isDark ? Colors.white12 : Colors.black.withValues(alpha: 0.08);
    return _sectionCard(
      Column(
        crossAxisAlignment: CrossAxisAlignment.stretch,
        children: [
          Row(
            children: [
              Expanded(
                child: ElevatedButton(
                  style: ElevatedButton.styleFrom(
                    backgroundColor: ctrl.banner.mode == 'official' ? const Color(0xFFFED815) : inactiveBg,
                    foregroundColor: ctrl.banner.mode == 'official' ? const Color(0xFF0B0D11) : fg,
                    elevation: 0,
                  ),
                  onPressed: () {
                    ctrl.banner.mode = 'official';
                    ctrl.refresh();
                    ctrl.saveDraft();
                  },
                  child: const Text('Banner Resmi', style: TextStyle(fontWeight: FontWeight.w700)),
                ),
              ),
              const SizedBox(width: 8),
              Expanded(
                child: ElevatedButton(
                  style: ElevatedButton.styleFrom(
                    backgroundColor: ctrl.banner.mode == 'custom' ? const Color(0xFFFED815) : inactiveBg,
                    foregroundColor: ctrl.banner.mode == 'custom' ? const Color(0xFF0B0D11) : fg,
                    elevation: 0,
                  ),
                  onPressed: () {
                    ctrl.banner.mode = 'custom';
                    ctrl.refresh();
                    ctrl.saveDraft();
                  },
                  child: const Text('Custom Builder', style: TextStyle(fontWeight: FontWeight.w700)),
                ),
              ),
            ],
          ),
          const SizedBox(height: 10),
          _sliderRow(
            'Offset Vertikal Teks',
            '${ctrl.banner.textYOffset}px',
            ctrl.banner.mode == 'official'
                ? ctrl.banner.textYOffset.toDouble().clamp(-8, 60)
                : ctrl.banner.textYOffset.toDouble().clamp(-60, 60),
            ctrl.banner.mode == 'official' ? -8 : -60,
            60,
            fg,
            (v) {
              ctrl.banner.textYOffset = v.round();
              ctrl.refresh();
            },
          ),
          if (ctrl.banner.mode == 'custom') ...[
            _sliderRow(
              'Skala Kotak',
              '${(ctrl.boxScale * 100).round()}%',
              ctrl.boxScale.clamp(0.6, 1.15),
              0.6,
              1.15,
              fg,
              (v) {
                ctrl.boxScale = v;
                ctrl.refresh();
              },
            ),
            _sliderRow(
              'Radius Sudut',
              '${ctrl.banner.cornerRadius}px',
              ctrl.banner.cornerRadius.toDouble().clamp(0, 48),
              0,
              48,
              fg,
              (v) {
                ctrl.banner.cornerRadius = v.round();
                ctrl.refresh();
              },
            ),
            const SizedBox(height: 6),
            TextFormField(
              key: ValueKey('brand_rev_${ctrl.textRev}'),
              initialValue: ctrl.banner.brandText,
              style: TextStyle(color: fg, fontSize: 13),
              decoration: const InputDecoration(
                labelText: 'Footer Brand Handle',
                border: OutlineInputBorder(),
                isDense: true,
              ),
              onChanged: (v) {
                ctrl.banner.brandText = v;
                ctrl.refresh();
                ctrl.saveDraft();
              },
            ),
          ],
        ],
      ),
    );
  }

  // 5. AUDIO TAB
  Widget _buildAudioTab(Color fg, Color sub) {
    return _sectionCard(
      Column(
        crossAxisAlignment: CrossAxisAlignment.stretch,
        children: [
          DropdownButtonFormField<String>(
            initialValue: ctrl.bgmMood,
            isExpanded: true,
            decoration: const InputDecoration(
              labelText: 'Backsound Identitas Repostium (Bebas Hak Cipta)',
              border: OutlineInputBorder(),
              isDense: true,
            ),
            items: const [
              DropdownMenuItem(value: 'none', child: Text('Tanpa Backsound (Audio Asli Utuh)')),
              DropdownMenuItem(value: 'berita', child: Text('Berita / Breaking News')),
              DropdownMenuItem(value: 'kriminal', child: Text('Kriminal / Investigasi')),
              DropdownMenuItem(value: 'sedih', child: Text('Sedih / Empati')),
              DropdownMenuItem(value: 'bahagia', child: Text('Bahagia / Positif')),
              DropdownMenuItem(value: 'lucu', child: Text('Lucu / Viral Ringan')),
              DropdownMenuItem(value: 'custom', child: Text('Pilih File Audio Custom (MP3/M4A/WAV)')),
            ],
            onChanged: (v) {
              if (v == null) return;
              ctrl.bgmMood = v;
              ctrl.refresh();
              ctrl.saveDraft();
            },
          ),
          if (ctrl.bgmMood == 'custom') ...[
            const SizedBox(height: 8),
            ElevatedButton.icon(
              onPressed: ctrl.pickCustomAudio,
              icon: const Icon(Icons.audio_file_outlined, size: 18),
              label: Text(ctrl.customBgmName.isEmpty ? 'Pilih File Audio dari HP' : ctrl.customBgmName),
            ),
          ],
          const SizedBox(height: 10),
          _sliderRow(
            'Volume Backsound',
            '${(ctrl.bgmVolume * 100).round()}%',
            ctrl.bgmVolume.clamp(0.0, 1.0),
            0.0,
            1.0,
            fg,
            (v) {
              ctrl.bgmVolume = v;
              ctrl.refresh();
            },
          ),
          if (ctrl.bgmMood != 'none')
            OutlinedButton.icon(
              style: _outlinedStyle(fg),
              onPressed: ctrl.toggleAudioPreview,
              icon: Icon(ctrl.isAudioPreviewing ? Icons.stop : Icons.play_arrow),
              label: Text(ctrl.isAudioPreviewing ? 'Hentikan Preview BGM' : 'Tes Putar Backsound'),
            ),
        ],
      ),
    );
  }

  // 6. EXPORT TAB
  Widget _buildExportTab(BuildContext context, Color fg, Color sub) {
    return Column(
      crossAxisAlignment: CrossAxisAlignment.stretch,
      children: [
        _sectionCard(
          Column(
            crossAxisAlignment: CrossAxisAlignment.stretch,
            children: [
              TextFormField(
                key: ValueKey('slug_rev_${ctrl.textRev}'),
                initialValue: ctrl.slug,
                style: TextStyle(color: fg, fontSize: 13),
                decoration: const InputDecoration(
                  labelText: 'Nama File / Slug',
                  border: OutlineInputBorder(),
                  isDense: true,
                ),
                onChanged: (v) {
                  ctrl.slug = v;
                  ctrl.saveDraft();
                },
              ),
              const SizedBox(height: 8),
              TextFormField(
                key: ValueKey('yt_rev_${ctrl.textRev}'),
                initialValue: ctrl.ytTitle,
                style: TextStyle(color: fg, fontSize: 13),
                decoration: const InputDecoration(
                  labelText: 'Judul YouTube Shorts (maks 70 karakter)',
                  border: OutlineInputBorder(),
                  isDense: true,
                ),
                onChanged: (v) {
                  ctrl.ytTitle = v;
                  ctrl.saveDraft();
                },
              ),
              const SizedBox(height: 8),
              TextFormField(
                key: ValueKey('tags_rev_${ctrl.textRev}'),
                initialValue: ctrl.hashtags,
                style: TextStyle(color: fg, fontSize: 13),
                decoration: const InputDecoration(
                  labelText: 'Hashtags',
                  border: OutlineInputBorder(),
                  isDense: true,
                ),
                onChanged: (v) {
                  ctrl.hashtags = v;
                  ctrl.saveDraft();
                },
              ),
              const SizedBox(height: 10),
              ElevatedButton.icon(
                style: ElevatedButton.styleFrom(
                  backgroundColor: const Color(0xFFFED815),
                  foregroundColor: const Color(0xFF0B0D11),
                  padding: const EdgeInsets.symmetric(vertical: 13),
                ),
                onPressed: ctrl.isRendering ? null : ctrl.startGpuRender,
                icon: const Icon(Icons.movie_creation_outlined, size: 19),
                label: Text(
                  ctrl.isRendering
                      ? 'Merender GPU ${ctrl.renderProgress}%...'
                      : 'Render Video Full HD 1080×1920',
                  style: const TextStyle(fontWeight: FontWeight.w800),
                ),
              ),
              if (ctrl.isRendering) ...[
                const SizedBox(height: 8),
                LinearProgressIndicator(value: ctrl.renderProgress / 100.0, color: const Color(0xFFFED815)),
                TextButton(
                  onPressed: ctrl.cancelGpuRender,
                  child: const Text('Batalkan Render', style: TextStyle(color: Colors.redAccent)),
                ),
              ],
              if (ctrl.renderLog.isNotEmpty) ...[
                const SizedBox(height: 8),
                Container(
                  padding: const EdgeInsets.all(8),
                  decoration: BoxDecoration(color: Colors.black87, borderRadius: BorderRadius.circular(8)),
                  child: Text(ctrl.renderLog, style: const TextStyle(color: Colors.white70, fontSize: 10.5, fontFamily: 'monospace')),
                ),
              ],
            ],
          ),
        ),
        if (ctrl.renderedSavedPath != null)
          _sectionCard(
            Column(
              crossAxisAlignment: CrossAxisAlignment.stretch,
              children: [
                Text(
                  '✓ Berhasil: ${ctrl.renderedSavedPath} (${ctrl.renderedDuration?.toStringAsFixed(1) ?? '-'}s)',
                  style: TextStyle(
                    color: ctrl.isDark ? Colors.greenAccent : Colors.green.shade800,
                    fontWeight: FontWeight.w700,
                    fontSize: 12.5,
                  ),
                ),
                const SizedBox(height: 8),
                Row(
                  children: [
                    Expanded(
                      child: ElevatedButton.icon(
                        style: ElevatedButton.styleFrom(
                          backgroundColor: const Color(0xFFFED815),
                          foregroundColor: const Color(0xFF0B0D11),
                        ),
                        onPressed: NativeBridge.shareLastRender,
                        icon: const Icon(Icons.share, size: 16),
                        label: const Text('Bagikan MP4', style: TextStyle(fontWeight: FontWeight.w800)),
                      ),
                    ),
                    const SizedBox(width: 8),
                    Expanded(
                      child: OutlinedButton.icon(
                        style: _outlinedStyle(fg),
                        onPressed: () {
                          Clipboard.setData(ClipboardData(text: ctrl.renderedSocialPost));
                          ScaffoldMessenger.of(context).showSnackBar(
                            const SnackBar(content: Text('Caption ≤ 500 karakter disalin!')),
                          );
                        },
                        icon: const Icon(Icons.copy, size: 16),
                        label: const Text('Salin Caption'),
                      ),
                    ),
                  ],
                ),
              ],
            ),
          ),
      ],
    );
  }
}
