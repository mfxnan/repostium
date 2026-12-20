import 'package:flutter/material.dart';
import 'package:flutter/services.dart';
import '../models/studio_models.dart';
import '../services/native_bridge.dart';

void openStudioSheet(BuildContext context, StudioController ctrl, String tab) {
  showModalBottomSheet(
    context: context,
    isScrollControlled: true,
    backgroundColor: Colors.transparent,
    builder: (ctx) => _StudioBottomSheet(ctrl: ctrl, tab: tab),
  );
}

class _StudioBottomSheet extends StatefulWidget {
  final StudioController ctrl;
  final String tab;

  const _StudioBottomSheet({required this.ctrl, required this.tab});

  @override
  State<_StudioBottomSheet> createState() => _StudioBottomSheetState();
}

class _StudioBottomSheetState extends State<_StudioBottomSheet> {
  StudioController get ctrl => widget.ctrl;

  String get _title => switch (widget.tab) {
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
    return AnimatedBuilder(
      animation: ctrl,
      builder: (context, _) {
        final isDark = ctrl.isDark;
        final bg = isDark ? const Color(0xFF141418) : Colors.white;
        final fg = isDark ? Colors.white : const Color(0xFF11141B);
        final sub = isDark ? Colors.white60 : Colors.black54;

        return DraggableScrollableSheet(
          initialChildSize: 0.62,
          minChildSize: 0.38,
          maxChildSize: 0.90,
          expand: false,
          builder: (_, sc) {
            return Container(
              decoration: BoxDecoration(
                color: bg,
                borderRadius: const BorderRadius.vertical(top: Radius.circular(18)),
                border: Border(top: BorderSide(color: isDark ? Colors.white12 : Colors.black12)),
              ),
              child: Column(
                children: [
                  // Sheet header
                  Padding(
                    padding: const EdgeInsets.fromLTRB(16, 12, 12, 8),
                    child: Row(
                      children: [
                        Text(
                          _title,
                          style: TextStyle(color: fg, fontSize: 15, fontWeight: FontWeight.w800),
                        ),
                        const Spacer(),
                        TextButton.icon(
                          onPressed: () => Navigator.pop(context),
                          icon: const Icon(Icons.check, size: 16, color: Color(0xFFFED815)),
                          label: const Text('Selesai', style: TextStyle(color: Color(0xFFFED815), fontWeight: FontWeight.w700)),
                        ),
                      ],
                    ),
                  ),
                  const Divider(height: 1),
                  Expanded(
                    child: ListView(
                      controller: sc,
                      padding: const EdgeInsets.all(14),
                      children: [
                        if (widget.tab == 'media') _buildMediaTab(fg, sub),
                        if (widget.tab == 'frame') _buildFrameTab(fg, sub),
                        if (widget.tab == 'teks') _buildTeksTab(fg, sub),
                        if (widget.tab == 'banner') _buildBannerTab(fg, sub),
                        if (widget.tab == 'audio') _buildAudioTab(fg, sub),
                        if (widget.tab == 'export') _buildExportTab(fg, sub),
                      ],
                    ),
                  ),
                ],
              ),
            );
          },
        );
      },
    );
  }

  Widget _sectionCard(Widget child) {
    final isDark = ctrl.isDark;
    return Container(
      margin: const EdgeInsets.only(bottom: 12),
      padding: const EdgeInsets.all(12),
      decoration: BoxDecoration(
        color: isDark ? const Color(0xFF1B1B21) : const Color(0xFFF3F4F6),
        borderRadius: BorderRadius.circular(12),
        border: Border.all(color: isDark ? Colors.white10 : Colors.black12),
      ),
      child: child,
    );
  }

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
                  Text('Bahan Video & Foto', style: TextStyle(color: fg, fontWeight: FontWeight.w700)),
                  const Spacer(),
                  if (ctrl.bahan.isNotEmpty)
                    TextButton(
                      onPressed: ctrl.clearMedia,
                      child: const Text('Hapus Semua', style: TextStyle(color: Colors.redAccent, fontSize: 12)),
                    ),
                ],
              ),
              const SizedBox(height: 8),
              ElevatedButton.icon(
                style: ElevatedButton.styleFrom(
                  backgroundColor: const Color(0xFFFED815),
                  foregroundColor: const Color(0xFF0B0D11),
                  padding: const EdgeInsets.symmetric(vertical: 12),
                ),
                onPressed: ctrl.pickMedia,
                icon: const Icon(Icons.add_photo_alternate_outlined, size: 18),
                label: const Text('Pilih Video / Foto dari Galeri', style: TextStyle(fontWeight: FontWeight.w800)),
              ),
              if (ctrl.bahan.isNotEmpty) ...[
                const SizedBox(height: 10),
                Text('${ctrl.bahan.length} file media dimuat • Total ${ctrl.totalClipsDur.toStringAsFixed(1)}s',
                    style: TextStyle(color: sub, fontSize: 12)),
              ],
            ],
          ),
        ),
        _sectionCard(
          Column(
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              Text('Target Durasi Output (Default 1 Menit, Bebas Custom)',
                  style: TextStyle(color: fg, fontWeight: FontWeight.w700, fontSize: 12.5)),
              const SizedBox(height: 8),
              DropdownButtonFormField<String>(
                initialValue: ctrl.targetDurMode,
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
                  ctrl.targetDurMode = v;
                  ctrl.refresh();
                  ctrl.saveDraft();
                },
              ),
              if (ctrl.targetDurMode == 'custom') ...[
                const SizedBox(height: 10),
                Row(
                  children: [
                    Text('Durasi Custom: ${ctrl.customDurSec.round()}s', style: TextStyle(color: fg, fontSize: 12)),
                    Expanded(
                      child: Slider(
                        value: ctrl.customDurSec.clamp(5, 300),
                        min: 5,
                        max: 300,
                        onChanged: (v) {
                          ctrl.customDurSec = v;
                          ctrl.refresh();
                        },
                        onChangeEnd: (_) => ctrl.saveDraft(),
                      ),
                    ),
                  ],
                ),
              ],
              const SizedBox(height: 10),
              Row(
                children: [
                  Expanded(
                    child: OutlinedButton(
                      onPressed: () => ctrl.autoFillClips('highlights'),
                      child: const Text('Auto Sorotan'),
                    ),
                  ),
                  const SizedBox(width: 8),
                  Expanded(
                    child: OutlinedButton(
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

    return _sectionCard(
      Column(
        crossAxisAlignment: CrossAxisAlignment.stretch,
        children: [
          Row(
            children: [
              Expanded(
                child: ElevatedButton(
                  style: ElevatedButton.styleFrom(
                    backgroundColor: fitMode == 'fill' ? const Color(0xFFFED815) : Colors.white12,
                    foregroundColor: fitMode == 'fill' ? Colors.black : fg,
                  ),
                  onPressed: () => ctrl.updateClipFrame(fitMode: 'fill'),
                  child: const Text('Fill 9:16', style: TextStyle(fontWeight: FontWeight.w700)),
                ),
              ),
              const SizedBox(width: 8),
              Expanded(
                child: ElevatedButton(
                  style: ElevatedButton.styleFrom(
                    backgroundColor: fitMode == 'fit' ? const Color(0xFFFED815) : Colors.white12,
                    foregroundColor: fitMode == 'fit' ? Colors.black : fg,
                  ),
                  onPressed: () => ctrl.updateClipFrame(fitMode: 'fit'),
                  child: const Text('Fit + Blur (CapCut)', style: TextStyle(fontWeight: FontWeight.w700)),
                ),
              ),
            ],
          ),
          const SizedBox(height: 12),
          Text('Zoom Video: ${(zoom * 100).round()}%', style: TextStyle(color: fg, fontSize: 12)),
          Slider(
            value: zoom.clamp(0.5, 2.5),
            min: 0.5,
            max: 2.5,
            onChanged: (v) => ctrl.updateClipFrame(zoom: v),
            onChangeEnd: (_) => ctrl.saveDraft(),
          ),
          Text('Geser X: ${(panX * 100).round()}%', style: TextStyle(color: fg, fontSize: 12)),
          Slider(
            value: panX.clamp(-0.5, 0.5),
            min: -0.5,
            max: 0.5,
            onChanged: (v) => ctrl.updateClipFrame(panX: v),
            onChangeEnd: (_) => ctrl.saveDraft(),
          ),
          Text('Geser Y: ${(panY * 100).round()}%', style: TextStyle(color: fg, fontSize: 12)),
          Slider(
            value: panY.clamp(-0.5, 0.5),
            min: -0.5,
            max: 0.5,
            onChanged: (v) => ctrl.updateClipFrame(panY: v),
            onChangeEnd: (_) => ctrl.saveDraft(),
          ),
          Text('Background Blur: ${bgBlur.round()}%', style: TextStyle(color: fg, fontSize: 12)),
          Slider(
            value: bgBlur.clamp(0.0, 100.0),
            min: 0.0,
            max: 100.0,
            onChanged: (v) => ctrl.updateClipFrame(bgBlur: v),
            onChangeEnd: (_) => ctrl.saveDraft(),
          ),
          const SizedBox(height: 8),
          Row(
            children: [
              OutlinedButton(
                onPressed: () => ctrl.updateClipFrame(fitMode: 'fill', zoom: 1.0, panX: 0.0, panY: 0.0, bgBlur: 65.0),
                child: const Text('Reset'),
              ),
              const SizedBox(width: 8),
              Expanded(
                child: OutlinedButton(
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

  // 3. TEKS TAB (15 BUNDLED FONTS + PARSER + META CHECKER)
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
                  Text('Naskah Timestamp (00–05 DETIK)', style: TextStyle(color: fg, fontWeight: FontWeight.w700, fontSize: 12.5)),
                  const Spacer(),
                  TextButton(
                    onPressed: () async {
                      final clip = await Clipboard.getData(Clipboard.kTextPlain);
                      if (clip?.text != null && clip!.text!.isNotEmpty) {
                        ctrl.rawScript = clip.text!;
                        ctrl.refresh();
                        ctrl.saveDraft();
                      }
                    },
                    child: const Text('Tempel Clipboard', style: TextStyle(fontSize: 12)),
                  ),
                ],
              ),
              TextFormField(
                key: ValueKey('raw_${ctrl.rawScript.hashCode}'),
                initialValue: ctrl.rawScript,
                maxLines: 4,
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
                    child: ElevatedButton(
                      style: ElevatedButton.styleFrom(
                        backgroundColor: const Color(0xFFFED815),
                        foregroundColor: Colors.black,
                      ),
                      onPressed: ctrl.parseRawScript,
                      child: const Text('Parse Naskah', style: TextStyle(fontWeight: FontWeight.w800)),
                    ),
                  ),
                  const SizedBox(width: 6),
                  OutlinedButton(onPressed: ctrl.detectSourceOnly, child: const Text('sc/')),
                  const SizedBox(width: 6),
                  OutlinedButton(onPressed: ctrl.softenAllCards, child: const Text('Haluskan')),
                ],
              ),
              const SizedBox(height: 10),
              TextFormField(
                key: ValueKey('src_${ctrl.sourceLabel}'),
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
                  color: ctrl.metaIssues.isEmpty
                      ? Colors.green.withValues(alpha: 0.14)
                      : Colors.orange.withValues(alpha: 0.16),
                  borderRadius: BorderRadius.circular(8),
                ),
                child: Text(
                  ctrl.metaIssues.isEmpty
                      ? '✓ Semua teks aman dari kata pemicu moderasi Meta.'
                      : 'Kata Sensitif Meta: ${ctrl.metaIssues.map((e) => '"${e.found}" → ${e.suggestion}').join(' | ')}',
                  style: TextStyle(
                    color: ctrl.metaIssues.isEmpty ? Colors.greenAccent : Colors.orangeAccent,
                    fontSize: 11.5,
                    fontWeight: FontWeight.w600,
                  ),
                ),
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
                  Text('Daftar Kartu Teks (${ctrl.cards.length})', style: TextStyle(color: fg, fontWeight: FontWeight.w700)),
                  const Spacer(),
                  TextButton.icon(
                    onPressed: () {
                      ctrl.pushUndo();
                      ctrl.cards.add(TextCardItem(text: 'TEKS KARTU BARU', dur: 5.0));
                      ctrl.selectedCardIdx = ctrl.cards.length - 1;
                      ctrl.refresh();
                      ctrl.saveDraft();
                    },
                    icon: const Icon(Icons.add, size: 16),
                    label: const Text('Tambah Kartu'),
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
                          key: ValueKey('card_${i}_${card.text.hashCode}'),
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
    return _sectionCard(
      Column(
        crossAxisAlignment: CrossAxisAlignment.stretch,
        children: [
          Row(
            children: [
              Expanded(
                child: ElevatedButton(
                  style: ElevatedButton.styleFrom(
                    backgroundColor: ctrl.banner.mode == 'official' ? const Color(0xFFFED815) : Colors.white12,
                    foregroundColor: ctrl.banner.mode == 'official' ? Colors.black : fg,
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
                    backgroundColor: ctrl.banner.mode == 'custom' ? const Color(0xFFFED815) : Colors.white12,
                    foregroundColor: ctrl.banner.mode == 'custom' ? Colors.black : fg,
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
          const SizedBox(height: 12),
          Text('Offset Vertikal Teks: ${ctrl.banner.textYOffset}px', style: TextStyle(color: fg, fontSize: 12)),
          Slider(
            value: ctrl.banner.textYOffset.toDouble().clamp(-80, 80),
            min: -80,
            max: 80,
            onChanged: (v) {
              ctrl.banner.textYOffset = v.round();
              ctrl.refresh();
            },
            onChangeEnd: (_) => ctrl.saveDraft(),
          ),
          if (ctrl.banner.mode == 'custom') ...[
            Text('Skala Kotak: ${(ctrl.boxScale * 100).round()}%', style: TextStyle(color: fg, fontSize: 12)),
            Slider(
              value: ctrl.boxScale.clamp(0.6, 1.15),
              min: 0.6,
              max: 1.15,
              onChanged: (v) {
                ctrl.boxScale = v;
                ctrl.refresh();
              },
              onChangeEnd: (_) => ctrl.saveDraft(),
            ),
            Text('Radius Sudut: ${ctrl.banner.cornerRadius}px', style: TextStyle(color: fg, fontSize: 12)),
            Slider(
              value: ctrl.banner.cornerRadius.toDouble().clamp(0, 48),
              min: 0,
              max: 48,
              onChanged: (v) {
                ctrl.banner.cornerRadius = v.round();
                ctrl.refresh();
              },
              onChangeEnd: (_) => ctrl.saveDraft(),
            ),
            const SizedBox(height: 8),
            TextFormField(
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
            const SizedBox(height: 10),
            ElevatedButton.icon(
              onPressed: ctrl.pickCustomAudio,
              icon: const Icon(Icons.audio_file_outlined, size: 18),
              label: Text(ctrl.customBgmName.isEmpty ? 'Pilih File Audio dari HP' : ctrl.customBgmName),
            ),
          ],
          const SizedBox(height: 12),
          Text('Volume Backsound: ${(ctrl.bgmVolume * 100).round()}%', style: TextStyle(color: fg, fontSize: 12)),
          Slider(
            value: ctrl.bgmVolume.clamp(0.0, 1.0),
            min: 0.0,
            max: 1.0,
            onChanged: (v) {
              ctrl.bgmVolume = v;
              ctrl.refresh();
            },
            onChangeEnd: (_) => ctrl.saveDraft(),
          ),
          if (ctrl.bgmMood != 'none')
            OutlinedButton.icon(
              onPressed: ctrl.toggleAudioPreview,
              icon: Icon(ctrl.isAudioPreviewing ? Icons.stop : Icons.play_arrow),
              label: Text(ctrl.isAudioPreviewing ? 'Hentikan Preview BGM' : 'Tes Putar Backsound'),
            ),
        ],
      ),
    );
  }

  // 6. EXPORT TAB
  Widget _buildExportTab(Color fg, Color sub) {
    return Column(
      crossAxisAlignment: CrossAxisAlignment.stretch,
      children: [
        _sectionCard(
          Column(
            crossAxisAlignment: CrossAxisAlignment.stretch,
            children: [
              TextFormField(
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
              const SizedBox(height: 10),
              TextFormField(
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
              const SizedBox(height: 10),
              TextFormField(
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
              const SizedBox(height: 12),
              ElevatedButton.icon(
                style: ElevatedButton.styleFrom(
                  backgroundColor: const Color(0xFFFED815),
                  foregroundColor: const Color(0xFF0B0D11),
                  padding: const EdgeInsets.symmetric(vertical: 14),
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
                const SizedBox(height: 10),
                LinearProgressIndicator(value: ctrl.renderProgress / 100.0, color: const Color(0xFFFED815)),
                const SizedBox(height: 6),
                TextButton(
                  onPressed: ctrl.cancelGpuRender,
                  child: const Text('Batalkan Render', style: TextStyle(color: Colors.redAccent)),
                ),
              ],
              if (ctrl.renderLog.isNotEmpty) ...[
                const SizedBox(height: 8),
                Container(
                  padding: const EdgeInsets.all(8),
                  decoration: BoxDecoration(color: Colors.black54, borderRadius: BorderRadius.circular(8)),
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
                  style: const TextStyle(color: Colors.greenAccent, fontWeight: FontWeight.w700, fontSize: 12.5),
                ),
                const SizedBox(height: 8),
                Row(
                  children: [
                    Expanded(
                      child: ElevatedButton.icon(
                        onPressed: NativeBridge.shareLastRender,
                        icon: const Icon(Icons.share, size: 16),
                        label: const Text('Bagikan MP4'),
                      ),
                    ),
                    const SizedBox(width: 8),
                    Expanded(
                      child: OutlinedButton.icon(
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
