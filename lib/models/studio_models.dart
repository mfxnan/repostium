import 'dart:async';
import 'dart:convert';
import 'dart:math' as math;
import 'package:flutter/foundation.dart';
import 'package:flutter/material.dart';
import '../services/native_bridge.dart';
import '../services/meta_moderation_service.dart';
import '../services/app_updater.dart';

class FontOption {
  final String id;
  final String label;
  final String family;
  final FontWeight weight;

  const FontOption(this.id, this.label, this.family, this.weight);
}

const List<FontOption> kBundledFonts = [
  FontOption('default', 'Plus Jakarta Sans ExtraBold (Default)', 'PlusJakartaSans', FontWeight.w800),
  FontOption('steady', 'Steady — CapCut Style (Tebal & Tegas)', 'SteadyCapCut', FontWeight.w900),
  FontOption('bebas', 'Bebas Neue (Tinggi & Tegas)', 'BebasNeue', FontWeight.w400),
  FontOption('anton', 'Anton (Headline Utama — Sangat Tebal)', 'Anton', FontWeight.w400),
  FontOption('oswald', 'Oswald Bold (Headline Panjang / Koran)', 'Oswald', FontWeight.w700),
  FontOption('archivo', 'Archivo Black (Judul Berita Editorial)', 'ArchivoBlack', FontWeight.w400),
  FontOption('spartan', 'League Spartan Bold (Breaking News)', 'LeagueSpartan', FontWeight.w700),
  FontOption('montserrat_semi', 'Montserrat SemiBold (Subheadline)', 'Montserrat', FontWeight.w600),
  FontOption('montserrat', 'Montserrat Bold (Modern Profesional)', 'Montserrat', FontWeight.w700),
  FontOption('sora', 'Sora Bold (Digital Futuristik)', 'Sora', FontWeight.w700),
  FontOption('space', 'Space Grotesk Bold (Kontemporer)', 'SpaceGrotesk', FontWeight.w700),
  FontOption('barlow', 'Barlow Condensed Bold (Headline Panjang)', 'BarlowCondensed', FontWeight.w700),
  FontOption('playfair', 'Playfair Display Bold (Majalah Elegan)', 'PlayfairDisplay', FontWeight.w700),
  FontOption('inter_bold', 'Inter Bold (Bersih & Jelas)', 'Inter', FontWeight.w700),
  FontOption('inter', 'Inter Regular (Keterangan Sumber)', 'Inter', FontWeight.w400),
];

FontOption findFontOption(String id) {
  return kBundledFonts.firstWhere(
    (f) => f.id == id,
    orElse: () => kBundledFonts.first,
  );
}

class MediaItem {
  final String name;
  final String uri;
  final String mimeType;
  final bool isImage;
  final double dur;
  final String thumb;
  Uint8List? _thumbBytes;

  MediaItem({
    required this.name,
    required this.uri,
    required this.mimeType,
    required this.isImage,
    required this.dur,
    this.thumb = '',
  });

  Uint8List? get thumbBytes {
    if (_thumbBytes != null) return _thumbBytes;
    if (thumb.isEmpty) return null;
    try {
      final comma = thumb.indexOf(',');
      final b64 = comma >= 0 ? thumb.substring(comma + 1) : thumb;
      _thumbBytes = base64Decode(b64);
      return _thumbBytes;
    } catch (_) {
      return null;
    }
  }

  Map<String, dynamic> toJson() => {
        'name': name,
        'uri': uri,
        'mimeType': mimeType,
        'isImage': isImage,
        'dur': dur,
      };
}

class ClipItem {
  String name;
  String uri;
  String mimeType;
  bool isImage;
  double t0;
  double t1;
  double dur;
  bool muteAudio;
  String fitMode;
  double videoZoom;
  double panX;
  double panY;
  double bgBlur;

  ClipItem({
    required this.name,
    required this.uri,
    this.mimeType = 'video/mp4',
    this.isImage = false,
    this.t0 = 0.0,
    this.t1 = 5.0,
    this.dur = 5.0,
    this.muteAudio = false,
    this.fitMode = 'fill',
    this.videoZoom = 1.0,
    this.panX = 0.0,
    this.panY = 0.0,
    this.bgBlur = 65.0,
  });

  ClipItem copy() => ClipItem(
        name: name,
        uri: uri,
        mimeType: mimeType,
        isImage: isImage,
        t0: t0,
        t1: t1,
        dur: dur,
        muteAudio: muteAudio,
        fitMode: fitMode,
        videoZoom: videoZoom,
        panX: panX,
        panY: panY,
        bgBlur: bgBlur,
      );

  Map<String, dynamic> toJson() => {
        'name': name,
        'uri': uri,
        'mimeType': mimeType,
        'isImage': isImage,
        't0': t0,
        't1': t1,
        'dur': dur,
        'muteAudio': muteAudio,
        'fitMode': fitMode,
        'videoZoom': videoZoom,
        'panX': panX,
        'panY': panY,
        'bgBlur': bgBlur,
      };
}

class OverlayItem {
  String id;
  String name;
  String dataUrl;
  double start;
  double end;
  double x;
  double y;
  double scale;
  double opacity;
  double rotation; // degrees (-180..180)
  double cropLeft; // 0.0..0.85
  double cropTop; // 0.0..0.85
  double cropRight; // 0.15..1.0
  double cropBottom; // 0.15..1.0
  double? aspectOverride; // null = preserve natural cropped aspect ratio
  double naturalAspect; // width / height of decoded source image
  Uint8List? _bytes;

  OverlayItem({
    required this.id,
    required this.name,
    required this.dataUrl,
    required this.start,
    required this.end,
    this.x = 0.5,
    this.y = 0.36,
    this.scale = 0.42,
    this.opacity = 1.0,
    this.rotation = 0.0,
    this.cropLeft = 0.0,
    this.cropTop = 0.0,
    this.cropRight = 1.0,
    this.cropBottom = 1.0,
    this.aspectOverride,
    this.naturalAspect = 1.0,
  });

  double get croppedAspect {
    if (aspectOverride != null && aspectOverride! > 0.1) return aspectOverride!;
    final cw = (cropRight - cropLeft).clamp(0.1, 1.0);
    final ch = (cropBottom - cropTop).clamp(0.1, 1.0);
    return (naturalAspect * (cw / ch)).clamp(0.2, 5.0);
  }

  Uint8List? get bytes {
    if (_bytes != null) return _bytes;
    if (dataUrl.isEmpty) return null;
    try {
      final comma = dataUrl.indexOf(',');
      final b64 = comma >= 0 ? dataUrl.substring(comma + 1) : dataUrl;
      _bytes = base64Decode(b64);
      return _bytes;
    } catch (_) {
      return null;
    }
  }

  OverlayItem copy({bool newId = false}) => OverlayItem(
        id: newId ? 'ov_${DateTime.now().microsecondsSinceEpoch}' : id,
        name: name,
        dataUrl: dataUrl,
        start: start,
        end: end,
        x: x,
        y: y,
        scale: scale,
        opacity: opacity,
        rotation: rotation,
        cropLeft: cropLeft,
        cropTop: cropTop,
        cropRight: cropRight,
        cropBottom: cropBottom,
        aspectOverride: aspectOverride,
        naturalAspect: naturalAspect,
      );

  Map<String, dynamic> toJson() => {
        'dataUrl': dataUrl,
        'start': start,
        'end': end,
        'x': x,
        'y': y,
        'scale': scale,
        'opacity': opacity,
        'rotation': rotation,
        'cropLeft': cropLeft,
        'cropTop': cropTop,
        'cropRight': cropRight,
        'cropBottom': cropBottom,
        if (aspectOverride != null) 'aspectOverride': aspectOverride,
      };
}

class TextCardItem {
  String text;
  double dur;

  TextCardItem({required this.text, this.dur = 5.0});

  TextCardItem copy() => TextCardItem(text: text, dur: dur);

  Map<String, dynamic> toJson() => {'text': text, 'dur': dur};
}

enum ModerationStatusKind {
  geminiActive,
  builtinOffline,
  apiKeyInvalid,
  connectionFailed,
  unavailable,
}

class MetaIssue {
  final String found;
  final String label;
  final String suggestion;
  const MetaIssue(this.found, this.label, this.suggestion);
}

enum SelectionType { none, clip, overlay, card, audio }

class _TimelineSnapshot {
  final List<ClipItem> clips;
  final List<OverlayItem> overlays;
  final List<TextCardItem> cards;
  final List<double> markers;
  final double bgmStart;
  final double bgmEnd;

  _TimelineSnapshot({
    required this.clips,
    required this.overlays,
    required this.cards,
    required this.markers,
    required this.bgmStart,
    required this.bgmEnd,
  });
}

class StudioController extends ChangeNotifier {
  bool isDark = true;
  bool v1Locked = false;
  bool snapEnabled = true;
  bool isPlaying = false;
  bool isAudioPreviewing = false;
  String? activeTab; // null = timeline visible, or media|frame|teks|banner|audio|export
  int textRev = 0; // incremented only on programmatic script/card replacement (prevents cursor jump)

  double zoomPx = 28.0; // pixels per second
  double playheadSec = 0.0;

  // Media & Timeline tracks
  final List<MediaItem> bahan = [];
  final List<ClipItem> clips = [];
  final List<OverlayItem> overlays = [];
  final List<TextCardItem> cards = [
    TextCardItem(text: 'JUDUL UTAMA BERITA REPOSTIUM DI SINI', dur: 5.0),
    TextCardItem(text: 'FAKTA INTI & KONTEKS BARU YANG RELEVAN DENGAN TOPIK', dur: 6.0),
  ];
  final List<double> markers = [];

  SelectionType selType = SelectionType.none;
  int selectedClipIdx = -1;
  int selectedOverlayIdx = -1;
  int selectedCardIdx = 0;

  // Target Duration
  String targetDurMode = '59.5'; // 59.5 | 45 | 30 | cards | orig | custom
  double customDurSec = 90.0;
  bool clipsAuto = true;
  String lastAutoMode = 'highlights';

  // Script & Metadata
  String rawScript = '';
  String sourceLabel = 'sc/';
  String slug = 'berita_repostium';
  String ytTitle = '';
  String hashtags = '#Repostium #RepostiumMedia #BeritaTerkini #Shorts';
  String pinnedComment = '';
  List<MetaIssue> metaIssues = [];
  String geminiApiKey = '';
  bool isCheckingAiMeta = false;
  String aiMetaSummary = '';
  String aiMetaError = '';
  ModerationStatusKind moderationStatus = ModerationStatusKind.builtinOffline;
  List<String> aiSuggestedCards = [];
  final Set<String> ignoredMetaWords = {};
  bool get hasGeminiKey => MetaModerationService.resolveApiKey(geminiApiKey).isNotEmpty;

  // Permanent Official Banner Font
  String fontFamily = 'default';

  // Direct-on-preview Overlay Crop State
  bool isCroppingOverlay = false;
  ({double l, double t, double r, double b})? _cropBackup;

  // Audio BGM
  String bgmMood = 'none'; // none | berita | kriminal | sedih | bahagia | lucu | custom
  double bgmVolume = 0.22;
  String customBgmName = '';
  String customBgmUri = '';
  double bgmStartSec = 0.0;
  double bgmEndSec = 0.0;

  // GPU Render status
  bool isRendering = false;
  int renderProgress = 0;
  String renderLog = '';
  String? renderedSavedPath;
  double? renderedDuration;
  String renderedSocialPost = '';

  // In-app updater (Android direct APK install / iOS release link)
  String currentAppVersion = '3.1.4';
  AppUpdateInfo? availableUpdate;
  bool isCheckingUpdate = false;
  bool isUpdatingApp = false;
  int updateProgress = 0;
  String updateError = '';
  String updateCheckMessage = '';

  // Undo / Redo stacks
  final List<_TimelineSnapshot> _undoStack = [];
  final List<_TimelineSnapshot> _redoStack = [];
  bool get canUndo => _undoStack.isNotEmpty;
  bool get canRedo => _redoStack.isNotEmpty;

  bool _disposed = false;
  Timer? _playTimer;
  DateTime? _lastTick;
  StreamSubscription<Map<String, dynamic>>? _eventSub;
  String _loadedVideoUri = '';

  StudioController() {
    _eventSub = NativeBridge.events.listen(_handleNativeEvent);
    _loadDraft();
    checkForAppUpdate();
  }

  void refresh() => notifyListeners();

  @override
  void notifyListeners() {
    if (_disposed) return;
    super.notifyListeners();
  }

  @override
  void dispose() {
    _disposed = true;
    _playTimer?.cancel();
    _eventSub?.cancel();
    if (isAudioPreviewing) {
      NativeBridge.stopAudio();
    }
    super.dispose();
  }

  void _handleNativeEvent(Map<String, dynamic> ev) {
    final type = ev['type'] as String? ?? '';
    final data = ev['data'];
    switch (type) {
      case 'renderLog':
        renderLog = renderLog.isEmpty ? '$data' : '$renderLog\n$data';
        notifyListeners();
        break;
      case 'renderProgress':
        renderProgress = (data as num?)?.toInt() ?? renderProgress;
        notifyListeners();
        break;
      case 'renderSuccess':
        isRendering = false;
        renderProgress = 100;
        if (data is Map) {
          renderedSavedPath = data['savedPath']?.toString();
          renderedDuration = (data['duration'] as num?)?.toDouble();
          renderedSocialPost = data['socialPost']?.toString() ?? '';
        }
        notifyListeners();
        break;
      case 'renderError':
        isRendering = false;
        renderLog = '$renderLog\nERROR: $data';
        notifyListeners();
        break;
      case 'renderCanceled':
        isRendering = false;
        renderProgress = 0;
        renderLog = '$renderLog\nRender dibatalkan.';
        notifyListeners();
        break;
      case 'updateProgress':
        isUpdatingApp = true;
        updateProgress = (data as num?)?.toInt() ?? updateProgress;
        updateError = '';
        notifyListeners();
        break;
      case 'updateReady':
        isUpdatingApp = false;
        updateProgress = 100;
        updateError = '';
        notifyListeners();
        break;
      case 'updateError':
        isUpdatingApp = false;
        updateError = '$data';
        notifyListeners();
        break;
    }
  }

  Future<void> checkForAppUpdate({bool manual = false}) async {
    if (isCheckingUpdate) return;
    isCheckingUpdate = true;
    if (manual) {
      updateError = '';
      updateCheckMessage = 'Memeriksa pembaruan dari GitHub...';
      notifyListeners();
    }
    try {
      currentAppVersion = await NativeBridge.getAppVersion();
      if (_disposed) return;
      final res = await AppUpdater.checkLatestDetailed(currentAppVersion);
      if (_disposed) return;
      if (res.hasUpdate) {
        availableUpdate = res.update;
        updateError = '';
        updateCheckMessage = 'Versi baru ${res.update!.version} tersedia!';
      } else if (res.hasError) {
        if (manual) {
          updateError = res.error;
          updateCheckMessage = '';
        }
      } else {
        if (manual) availableUpdate = null;
        updateError = '';
        updateCheckMessage = 'Aplikasi sudah versi terbaru (v$currentAppVersion).';
      }
    } finally {
      isCheckingUpdate = false;
      if (manual || availableUpdate != null) {
        notifyListeners();
      }
    }
  }

  Future<void> startAppUpdate() async {
    final upd = availableUpdate;
    if (upd == null) return;
    updateError = '';
    if (defaultTargetPlatform == TargetPlatform.android && upd.apkUrl.isNotEmpty) {
      isUpdatingApp = true;
      updateProgress = 0;
      notifyListeners();
      final ok = await NativeBridge.downloadAndInstallApk(upd.apkUrl);
      if (!ok) {
        isUpdatingApp = false;
        if (updateError.isEmpty) {
          updateError = 'Gagal memulai unduhan APK. Periksa izin pemasangan aplikasi.';
        }
        notifyListeners();
      }
    } else {
      await NativeBridge.openUrl(upd.releaseUrl);
    }
  }

  double get totalClipsDur => clips.fold(0.0, (s, c) => s + math.max(0.2, c.dur));
  double get totalCardsDur => cards.fold(0.0, (s, c) => s + math.max(0.5, c.dur));

  double get totalTimelineDur {
    final v = totalClipsDur;
    if (v > 0.1) return v;
    return math.max(10.0, totalCardsDur);
  }

  bool get allowsOver60 =>
      targetDurMode == 'cards' ||
      targetDurMode == 'orig' ||
      (targetDurMode == 'custom' && customDurSec > 60.0);

  double get targetDurSec {
    if (targetDurMode == 'cards') return math.max(5.0, totalCardsDur);
    if (targetDurMode == 'orig') {
      final sum = bahan.fold(0.0, (s, m) => s + m.dur);
      return math.max(5.0, sum > 0 ? sum : 59.5);
    }
    if (targetDurMode == 'custom') return customDurSec.clamp(5.0, 1800.0);
    return double.tryParse(targetDurMode) ?? 59.5;
  }

  List<({double start, double dur})> getCardLayout() {
    if (cards.isEmpty) return [];
    final tot = totalTimelineDur;
    if (cards.length == 1) return [(start: 0.0, dur: tot)];
    final allSum = math.max(0.5, totalCardsDur);
    final c1Raw = math.max(0.5, cards[0].dur);
    final c1Dur = tot > c1Raw + 1.0
        ? c1Raw
        : math.min(c1Raw, math.max(0.3, tot * (c1Raw / allSum)));
    final out = <({double start, double dur})>[(start: 0.0, dur: c1Dur)];
    final rest = cards.sublist(1);
    final rem = math.max(0.2, tot - c1Dur);
    final restSum = math.max(0.01, rest.fold(0.0, (s, c) => s + math.max(0.5, c.dur)));
    double acc = c1Dur;
    for (final c in rest) {
      final d = (math.max(0.5, c.dur) / restSum) * rem;
      out.add((start: acc, dur: d));
      acc += d;
    }
    return out;
  }

  int activeCardIdxAt(double sec) {
    final lay = getCardLayout();
    if (lay.isEmpty) return 0;
    for (int i = 0; i < lay.length; i++) {
      if (sec < lay[i].start + lay[i].dur || i == lay.length - 1) return i;
    }
    return 0;
  }

  ({ClipItem clip, int idx, double startOnTl})? clipAt(double sec) {
    double acc = 0.0;
    for (int i = 0; i < clips.length; i++) {
      final d = math.max(0.2, clips[i].dur);
      if (sec <= acc + d || i == clips.length - 1) {
        return (clip: clips[i], idx: i, startOnTl: acc);
      }
      acc += d;
    }
    return null;
  }

  MediaItem? mediaForClip(ClipItem c) {
    for (final m in bahan) {
      if (m.uri == c.uri) return m;
    }
    return null;
  }

  void openTab(String? tab) {
    if (tab != null && activeTab == tab) {
      activeTab = null;
    } else {
      activeTab = tab;
    }
    notifyListeners();
  }

  void toggleTheme() {
    isDark = !isDark;
    notifyListeners();
    saveDraft();
  }

  void toggleV1Lock() {
    v1Locked = !v1Locked;
    if (v1Locked && selType == SelectionType.clip) clearSelection();
    notifyListeners();
  }

  void toggleSnap() {
    snapEnabled = !snapEnabled;
    notifyListeners();
  }

  void toggleMarker() {
    final t = double.parse(playheadSec.toStringAsFixed(1));
    final idx = markers.indexWhere((m) => (m - t).abs() <= 0.35);
    pushUndo();
    if (idx >= 0) {
      markers.removeAt(idx);
    } else {
      markers.add(t);
      markers.sort();
    }
    notifyListeners();
  }

  void pushUndo() {
    _undoStack.add(_TimelineSnapshot(
      clips: clips.map((c) => c.copy()).toList(),
      overlays: overlays.map((o) => o.copy()).toList(),
      cards: cards.map((c) => c.copy()).toList(),
      markers: List<double>.from(markers),
      bgmStart: bgmStartSec,
      bgmEnd: bgmEndSec,
    ));
    if (_undoStack.length > 35) _undoStack.removeAt(0);
    _redoStack.clear();
  }

  void undo() {
    if (_undoStack.isEmpty) return;
    _redoStack.add(_TimelineSnapshot(
      clips: clips.map((c) => c.copy()).toList(),
      overlays: overlays.map((o) => o.copy()).toList(),
      cards: cards.map((c) => c.copy()).toList(),
      markers: List<double>.from(markers),
      bgmStart: bgmStartSec,
      bgmEnd: bgmEndSec,
    ));
    final prev = _undoStack.removeLast();
    _applySnap(prev);
  }

  void redo() {
    if (_redoStack.isEmpty) return;
    _undoStack.add(_TimelineSnapshot(
      clips: clips.map((c) => c.copy()).toList(),
      overlays: overlays.map((o) => o.copy()).toList(),
      cards: cards.map((c) => c.copy()).toList(),
      markers: List<double>.from(markers),
      bgmStart: bgmStartSec,
      bgmEnd: bgmEndSec,
    ));
    final next = _redoStack.removeLast();
    _applySnap(next);
  }

  void _applySnap(_TimelineSnapshot s) {
    clips
      ..clear()
      ..addAll(s.clips);
    overlays
      ..clear()
      ..addAll(s.overlays);
    cards
      ..clear()
      ..addAll(s.cards);
    markers
      ..clear()
      ..addAll(s.markers);
    bgmStartSec = s.bgmStart;
    bgmEndSec = s.bgmEnd;
    if (selectedClipIdx >= clips.length) selectedClipIdx = clips.length - 1;
    if (selectedOverlayIdx >= overlays.length) selectedOverlayIdx = overlays.length - 1;
    if (selectedCardIdx >= cards.length) selectedCardIdx = math.max(0, cards.length - 1);
    textRev++;
    notifyListeners();
    saveDraft();
  }

  void setPlayhead(double sec, {bool syncVideo = true}) {
    final tot = totalTimelineDur;
    playheadSec = sec.clamp(0.0, tot);
    final ci = activeCardIdxAt(playheadSec);
    if (selType != SelectionType.card) selectedCardIdx = ci;
    if (syncVideo) _syncNativeVideo(play: isPlaying);
    notifyListeners();
  }

  void stepFrame(int dir) {
    if (isPlaying) stopPlay();
    setPlayhead(playheadSec + dir * (1.0 / 30.0));
  }

  void togglePlay() {
    if (isPlaying) {
      stopPlay();
      return;
    }
    final tot = totalTimelineDur;
    if (tot <= 0.1) return;
    if (playheadSec >= tot - 0.15) playheadSec = 0.0;
    if (isAudioPreviewing) stopAudioPreview();
    isPlaying = true;
    _lastTick = DateTime.now();
    _syncNativeVideo(play: true);
    _playTimer?.cancel();
    _playTimer = Timer.periodic(const Duration(milliseconds: 33), (_) {
      final now = DateTime.now();
      final dt = now.difference(_lastTick ?? now).inMilliseconds / 1000.0;
      _lastTick = now;
      playheadSec += dt.clamp(0.0, 0.1);
      if (playheadSec >= totalTimelineDur) {
        playheadSec = totalTimelineDur;
        stopPlay();
      } else {
        final ci = activeCardIdxAt(playheadSec);
        if (selType != SelectionType.card) selectedCardIdx = ci;
        final hit = clipAt(playheadSec);
        if (hit != null && !hit.clip.isImage && hit.clip.uri != _loadedVideoUri) {
          _syncNativeVideo(play: true);
        }
        notifyListeners();
      }
    });
    notifyListeners();
  }

  void stopPlay() {
    isPlaying = false;
    _playTimer?.cancel();
    _playTimer = null;
    NativeBridge.videoPause();
    notifyListeners();
  }

  void _syncNativeVideo({required bool play}) {
    final hit = clipAt(playheadSec);
    if (hit == null || hit.clip.isImage) {
      NativeBridge.videoPause();
      return;
    }
    final localSec = hit.clip.t0 + (playheadSec - hit.startOnTl).clamp(0.0, hit.clip.dur);
    _loadedVideoUri = hit.clip.uri;
    NativeBridge.videoLoad(
      uri: hit.clip.uri,
      sec: localSec,
      play: play,
      muted: hit.clip.muteAudio,
    );
  }

  void zoomBy(double factor) {
    zoomPx = (zoomPx * factor).clamp(10.0, 120.0);
    notifyListeners();
  }

  void fitZoom(double viewportWidth) {
    final tot = math.max(5.0, totalTimelineDur);
    zoomPx = ((viewportWidth - 28).clamp(180.0, 1200.0) / tot).clamp(10.0, 120.0);
    notifyListeners();
  }

  // Selection helpers
  void clearSelection() {
    if (isCroppingOverlay) {
      cancelOverlayCrop();
    }
    isCroppingOverlay = false;
    _cropBackup = null;
    selType = SelectionType.none;
    selectedClipIdx = -1;
    selectedOverlayIdx = -1;
    notifyListeners();
  }

  void selectClip(int idx) {
    if (v1Locked || idx < 0 || idx >= clips.length) return;
    selType = SelectionType.clip;
    selectedClipIdx = idx;
    notifyListeners();
  }

  void selectOverlay(int idx) {
    if (idx < 0 || idx >= overlays.length) return;
    selType = SelectionType.overlay;
    selectedOverlayIdx = idx;
    setPlayhead(overlays[idx].start);
  }

  void selectCard(int idx) {
    if (idx < 0 || idx >= cards.length) return;
    selType = SelectionType.card;
    selectedCardIdx = idx;
    final lay = getCardLayout();
    if (idx < lay.length) setPlayhead(lay[idx].start);
  }

  void selectAudio() {
    selType = SelectionType.audio;
    selectedClipIdx = -1;
    selectedOverlayIdx = -1;
    notifyListeners();
  }

  // Media Picking & Auto-Fill
  Future<void> pickMedia({bool useFiles = false}) async {
    final picked = await NativeBridge.pickMedia(useFiles: useFiles);
    if (picked.isEmpty) return;
    pushUndo();
    for (final m in picked) {
      bahan.add(m);
    }
    if (clipsAuto) {
      autoFillClips(lastAutoMode, recordUndo: false);
    } else {
      for (final m in picked) {
        clips.add(ClipItem(
          name: m.name,
          uri: m.uri,
          mimeType: m.mimeType,
          isImage: m.isImage,
          t0: 0.0,
          t1: m.dur,
          dur: m.dur,
        ));
      }
      _syncNativeVideo(play: false);
      notifyListeners();
      saveDraft();
    }
  }

  void clearMedia() {
    pushUndo();
    bahan.clear();
    clips.clear();
    clipsAuto = true;
    clearSelection();
    saveDraft();
  }

  void setTargetDurMode(String mode) {
    targetDurMode = mode;
    clipsAuto = true;
    if (bahan.isNotEmpty) {
      autoFillClips(lastAutoMode, recordUndo: true);
    } else {
      notifyListeners();
      saveDraft();
    }
  }

  void setCustomDurSec(double sec, {bool commit = false}) {
    customDurSec = sec.clamp(5.0, 1800.0);
    if (commit) {
      clipsAuto = true;
      if (targetDurMode == 'custom' && bahan.isNotEmpty) {
        autoFillClips(lastAutoMode, recordUndo: false);
        return;
      }
      saveDraft();
    }
    notifyListeners();
  }

  void syncClipsIfAuto() {
    if (!clipsAuto || bahan.isEmpty) return;
    if (targetDurMode == 'orig') return;
    if ((totalClipsDur - targetDurSec).abs() <= 0.15) return;
    autoFillClips(lastAutoMode, recordUndo: false);
  }

  double _round2(double v) => double.parse(v.toStringAsFixed(2));

  void autoFillClips(String mode, {bool recordUndo = true}) {
    if (bahan.isEmpty) return;
    if (recordUndo) pushUndo();
    lastAutoMode = mode == 'sequential' ? 'sequential' : 'highlights';
    clipsAuto = true;
    clips.clear();

    // Mode 'orig': pakai semua media secara utuh tanpa pemotongan/pengulangan
    if (targetDurMode == 'orig') {
      for (final m in bahan) {
        final d = _round2(math.max(0.5, m.dur));
        clips.add(ClipItem(
          name: m.name,
          uri: m.uri,
          mimeType: m.mimeType,
          isImage: m.isImage,
          t0: 0.0,
          t1: d,
          dur: d,
        ));
      }
      _afterAutoFill();
      return;
    }

    final target = math.max(1.0, targetDurSec);

    // Kasus 1: Semua media adalah gambar -> bagi rata persis ke target
    if (bahan.every((m) => m.isImage)) {
      final n = bahan.length;
      final base = _round2(target / n);
      double acc = 0.0;
      for (int i = 0; i < n; i++) {
        final m = bahan[i];
        final d = i == n - 1 ? _round2(math.max(0.5, target - acc)) : math.max(0.5, base);
        acc += d;
        clips.add(ClipItem(
          name: m.name,
          uri: m.uri,
          mimeType: m.mimeType,
          isImage: true,
          t0: 0.0,
          t1: d,
          dur: d,
        ));
      }
      _afterAutoFill();
      return;
    }

    final totalRaw = bahan.fold(0.0, (s, m) => s + math.max(0.5, m.dur));

    // Kasus 2: Mode 'sequential' ATAU total bahan <= target (misal video 30s untuk naskah 60s/90s)
    // -> putar berurutan & ulang (loop) secara halus hingga total durasi tepat = target
    if (lastAutoMode == 'sequential' || totalRaw <= target + 0.1) {
      double rem = target;
      int idx = 0;
      int guard = 0;
      while (rem > 0.05 && guard < 200) {
        final m = bahan[idx % bahan.length];
        final nat = math.max(0.5, m.isImage ? math.min(5.0, rem) : m.dur);
        final take = _round2(math.min(nat, rem));
        if (take < 0.2 && clips.isNotEmpty) {
          // Gabungkan sisa mikro <0.2s ke klip terakhir jika memungkinkan
          final last = clips.last;
          final lastM = mediaForClip(last);
          final maxLast = last.isImage ? 600.0 : (lastM?.dur ?? last.t1);
          if (last.t1 + take <= maxLast + 0.01) {
            last.t1 = _round2(last.t1 + take);
            last.dur = _round2(last.t1 - last.t0);
          }
          break;
        }
        clips.add(ClipItem(
          name: m.name,
          uri: m.uri,
          mimeType: m.mimeType,
          isImage: m.isImage,
          t0: 0.0,
          t1: take,
          dur: take,
        ));
        rem -= take;
        idx++;
        guard++;
      }
      _afterAutoFill();
      return;
    }

    // Kasus 3: Mode 'highlights' dan total bahan > target (misal video 90s untuk target 59.5s)
    // -> ambil proporsi sorotan terbaik dari tiap media hingga total tepat = target
    double acc = 0.0;
    for (int i = 0; i < bahan.length; i++) {
      final m = bahan[i];
      final nat = math.max(0.5, m.dur);
      final remainingTarget = math.max(0.5, target - acc);
      double share = i == bahan.length - 1
          ? remainingTarget
          : (target * (nat / totalRaw));
      share = _round2(math.min(nat, math.max(0.5, share)));

      if (!m.isImage && bahan.length == 1 && nat > share + 4.0 && share >= 12.0) {
        // 1 video panjang: ambil 2 segmen sorotan (awal + tengah) agar dinamis & total tepat = target
        final seg1 = _round2(share * 0.5);
        final seg2 = _round2(math.max(0.5, share - seg1));
        final midStart = _round2(((nat - seg2) * 0.55).clamp(seg1, math.max(seg1, nat - seg2)));
        clips.add(ClipItem(
          name: m.name,
          uri: m.uri,
          mimeType: m.mimeType,
          isImage: false,
          t0: 0.0,
          t1: seg1,
          dur: seg1,
        ));
        clips.add(ClipItem(
          name: m.name,
          uri: m.uri,
          mimeType: m.mimeType,
          isImage: false,
          t0: midStart,
          t1: _round2(midStart + seg2),
          dur: seg2,
        ));
        acc += seg1 + seg2;
      } else {
        clips.add(ClipItem(
          name: m.name,
          uri: m.uri,
          mimeType: m.mimeType,
          isImage: m.isImage,
          t0: 0.0,
          t1: share,
          dur: share,
        ));
        acc += share;
      }
      if (acc >= target - 0.05) break;
    }
    _afterAutoFill();
  }

  void _afterAutoFill() {
    if (selectedClipIdx >= clips.length) selectedClipIdx = clips.length - 1;
    playheadSec = playheadSec.clamp(0.0, totalTimelineDur);
    _syncNativeVideo(play: false);
    notifyListeners();
    saveDraft();
  }

  // Clip operations
  void trimClip(int idx, String edge, double deltaSec) {
    if (v1Locked || idx < 0 || idx >= clips.length) return;
    clipsAuto = false;
    final c = clips[idx];
    final m = mediaForClip(c);
    final maxDur = c.isImage ? 600.0 : math.max(c.t1, m?.dur ?? c.t1);
    if (c.isImage) {
      final nd = (c.dur + (edge == 'right' ? deltaSec : -deltaSec)).clamp(0.5, 600.0);
      c.t0 = 0;
      c.t1 = nd;
      c.dur = nd;
    } else if (edge == 'left') {
      final nt0 = (c.t0 + deltaSec).clamp(0.0, math.max(0.0, c.t1 - 0.4));
      c.t0 = double.parse(nt0.toStringAsFixed(2));
      c.dur = double.parse((c.t1 - c.t0).toStringAsFixed(2));
    } else {
      final nt1 = (c.t1 + deltaSec).clamp(c.t0 + 0.4, maxDur);
      c.t1 = double.parse(nt1.toStringAsFixed(2));
      c.dur = double.parse((c.t1 - c.t0).toStringAsFixed(2));
    }
    notifyListeners();
  }

  bool get canSplitAtPlayhead {
    if (v1Locked || clips.isEmpty) return false;
    final hit = clipAt(playheadSec);
    if (hit == null) return false;
    const double minSeg = 0.2;
    if (hit.clip.dur < minSeg * 2) return false;
    final rel = playheadSec - hit.startOnTl;
    return rel >= minSeg && rel <= hit.clip.dur - minSeg;
  }

  void splitSelectedClip() {
    if (v1Locked || clips.isEmpty) return;
    final hit = clipAt(playheadSec);
    if (hit == null) return;
    final idx = hit.idx;
    final c = hit.clip;
    const double minSeg = 0.2;
    if (c.dur < minSeg * 2) return;
    final rel = playheadSec - hit.startOnTl;
    if (rel < minSeg || rel > c.dur - minSeg) return;

    pushUndo();
    clipsAuto = false;
    final cut = double.parse(rel.toStringAsFixed(2)).clamp(minSeg, c.dur - minSeg).toDouble();
    final rem = double.parse((c.dur - cut).toStringAsFixed(2));
    final midSrc = c.isImage ? 0.0 : double.parse((c.t0 + cut).toStringAsFixed(2));
    final first = c.copy()
      ..t1 = c.isImage ? cut : midSrc
      ..dur = cut;
    final second = c.copy()
      ..t0 = c.isImage ? 0.0 : midSrc
      ..t1 = c.isImage ? rem : c.t1
      ..dur = rem;
    clips.replaceRange(idx, idx + 1, [first, second]);
    selectedClipIdx = idx + 1;
    selType = SelectionType.clip;
    playheadSec = double.parse((hit.startOnTl + cut).toStringAsFixed(2));
    _syncNativeVideo(play: isPlaying);
    notifyListeners();
    saveDraft();
  }

  void toggleSelectedClipMute() {
    if (selectedClipIdx < 0 || selectedClipIdx >= clips.length) return;
    pushUndo();
    clips[selectedClipIdx].muteAudio = !clips[selectedClipIdx].muteAudio;
    _syncNativeVideo(play: isPlaying);
    notifyListeners();
    saveDraft();
  }

  void toggleAllClipsMute() {
    if (v1Locked || clips.isEmpty) return;
    pushUndo();
    final allM = clips.every((c) => c.muteAudio);
    for (final c in clips) c.muteAudio = !allM;
    _syncNativeVideo(play: isPlaying);
    notifyListeners();
    saveDraft();
  }

  void moveSelectedClip(int dir) {
    final ni = selectedClipIdx + dir;
    if (selectedClipIdx < 0 || ni < 0 || ni >= clips.length) return;
    pushUndo();
    clipsAuto = false;
    final item = clips.removeAt(selectedClipIdx);
    clips.insert(ni, item);
    selectedClipIdx = ni;
    notifyListeners();
    saveDraft();
  }

  void duplicateSelectedClip() {
    if (selectedClipIdx < 0 || selectedClipIdx >= clips.length) return;
    pushUndo();
    clipsAuto = false;
    clips.insert(selectedClipIdx + 1, clips[selectedClipIdx].copy());
    selectedClipIdx += 1;
    notifyListeners();
    saveDraft();
  }

  void removeClip(int idx) {
    if (idx < 0 || idx >= clips.length) return;
    pushUndo();
    clipsAuto = false;
    clips.removeAt(idx);
    if (selectedClipIdx >= clips.length) selectedClipIdx = clips.length - 1;
    if (clips.isEmpty) selType = SelectionType.none;
    notifyListeners();
    saveDraft();
  }

  // Frame / Crop / Zoom / Blur
  void updateClipFrame({String? fitMode, double? zoom, double? panX, double? panY, double? bgBlur}) {
    final targets = (selectedClipIdx >= 0 && selectedClipIdx < clips.length)
        ? [clips[selectedClipIdx]]
        : clips;
    for (final c in targets) {
      if (fitMode != null) c.fitMode = fitMode;
      if (zoom != null) c.videoZoom = zoom;
      if (panX != null) c.panX = panX;
      if (panY != null) c.panY = panY;
      if (bgBlur != null) c.bgBlur = bgBlur;
    }
    notifyListeners();
  }

  void applyFrameToAll() {
    if (selectedClipIdx < 0 || selectedClipIdx >= clips.length) return;
    final src = clips[selectedClipIdx];
    for (final c in clips) {
      c.fitMode = src.fitMode;
      c.videoZoom = src.videoZoom;
      c.panX = src.panX;
      c.panY = src.panY;
      c.bgBlur = src.bgBlur;
    }
    notifyListeners();
    saveDraft();
  }

  // O1 Overlay / PiP operations
  Future<void> pickOverlayImage() async {
    final res = await NativeBridge.pickOverlayImage();
    if (res == null || (res['dataUrl'] as String? ?? '').isEmpty) return;
    addOverlayItem(res['name']?.toString() ?? 'Overlay', res['dataUrl']!.toString());
  }

  void addOverlayItem(String name, String dataUrl) {
    pushUndo();
    final tot = math.max(5.0, totalTimelineDur);
    final st = playheadSec.clamp(0.0, math.max(0.0, tot - 0.5));
    final en = math.min(tot, st + 4.0);
    final ov = OverlayItem(
      id: 'ov_${DateTime.now().microsecondsSinceEpoch}',
      name: name,
      dataUrl: dataUrl,
      start: double.parse(st.toStringAsFixed(2)),
      end: double.parse(math.max(st + 0.5, en).toStringAsFixed(2)),
    );
    overlays.add(ov);
    selectedOverlayIdx = overlays.length - 1;
    selType = SelectionType.overlay;
    isCroppingOverlay = false;
    _decodeOverlayAspect(ov);
    notifyListeners();
    saveDraft();
  }

  void _decodeOverlayAspect(OverlayItem ov) {
    final b = ov.bytes;
    if (b == null || b.length < 24) return;
    // PNG header: 89 50 4E 47 0D 0A 1A 0A, IHDR width/height at 16..23
    if (b[0] == 0x89 && b[1] == 0x50 && b[2] == 0x4E && b[3] == 0x47) {
      final w = (b[16] << 24) | (b[17] << 16) | (b[18] << 8) | b[19];
      final h = (b[20] << 24) | (b[21] << 16) | (b[22] << 8) | b[23];
      if (w > 0 && h > 0) ov.naturalAspect = (w / h).clamp(0.2, 5.0);
      return;
    }
    // GIF header: GIF87a / GIF89a
    if (b[0] == 0x47 && b[1] == 0x49 && b[2] == 0x46) {
      final w = b[6] | (b[7] << 8);
      final h = b[8] | (b[9] << 8);
      if (w > 0 && h > 0) ov.naturalAspect = (w / h).clamp(0.2, 5.0);
      return;
    }
    // JPEG SOF0..SOF3
    if (b[0] == 0xFF && b[1] == 0xD8) {
      int i = 2;
      while (i + 9 < b.length) {
        if (b[i] != 0xFF) break;
        final marker = b[i + 1];
        final len = (b[i + 2] << 8) | b[i + 3];
        if (marker >= 0xC0 && marker <= 0xC3) {
          final h = (b[i + 5] << 8) | b[i + 6];
          final w = (b[i + 7] << 8) | b[i + 8];
          if (w > 0 && h > 0) ov.naturalAspect = (w / h).clamp(0.2, 5.0);
          return;
        }
        if (len < 2) break;
        i += 2 + len;
      }
    }
  }

  void setOverlayTransform(
    int idx, {
    double? x,
    double? y,
    double? scale,
    double? rotation,
    double? opacity,
    double? aspectOverride,
    bool clearAspectOverride = false,
  }) {
    if (idx < 0 || idx >= overlays.length) return;
    final ov = overlays[idx];
    if (x != null) ov.x = x.clamp(0.05, 0.95);
    if (y != null) ov.y = y.clamp(0.05, 0.95);
    if (scale != null) ov.scale = scale.clamp(0.10, 0.95);
    if (rotation != null) {
      var r = rotation % 360.0;
      if (r > 180.0) r -= 360.0;
      if (r < -180.0) r += 360.0;
      // Snap gently to 0 / +-90 / 180 within 2.5 deg
      for (final snap in const [-180.0, -90.0, 0.0, 90.0, 180.0]) {
        if ((r - snap).abs() <= 2.5) {
          r = snap == -180.0 ? 180.0 : snap;
          break;
        }
      }
      ov.rotation = r;
    }
    if (opacity != null) ov.opacity = opacity.clamp(0.10, 1.0);
    if (clearAspectOverride) {
      ov.aspectOverride = null;
    } else if (aspectOverride != null) {
      ov.aspectOverride = aspectOverride.clamp(0.25, 4.0);
    }
    notifyListeners();
  }

  void enterOverlayCrop() {
    if (selectedOverlayIdx < 0 || selectedOverlayIdx >= overlays.length) return;
    final ov = overlays[selectedOverlayIdx];
    _cropBackup = (l: ov.cropLeft, t: ov.cropTop, r: ov.cropRight, b: ov.cropBottom);
    isCroppingOverlay = true;
    notifyListeners();
  }

  void updateOverlayCrop({double? left, double? top, double? right, double? bottom}) {
    if (selectedOverlayIdx < 0 || selectedOverlayIdx >= overlays.length) return;
    final ov = overlays[selectedOverlayIdx];
    if (left != null) ov.cropLeft = left.clamp(0.0, ov.cropRight - 0.15);
    if (top != null) ov.cropTop = top.clamp(0.0, ov.cropBottom - 0.15);
    if (right != null) ov.cropRight = right.clamp(ov.cropLeft + 0.15, 1.0);
    if (bottom != null) ov.cropBottom = bottom.clamp(ov.cropTop + 0.15, 1.0);
    notifyListeners();
  }

  void confirmOverlayCrop() {
    if (!isCroppingOverlay) return;
    if (selectedOverlayIdx >= 0 && selectedOverlayIdx < overlays.length && _cropBackup != null) {
      final ov = overlays[selectedOverlayIdx];
      final newL = ov.cropLeft;
      final newT = ov.cropTop;
      final newR = ov.cropRight;
      final newB = ov.cropBottom;
      // Temporarily restore pre-crop bounds to capture accurate Undo snapshot
      ov.cropLeft = _cropBackup!.l;
      ov.cropTop = _cropBackup!.t;
      ov.cropRight = _cropBackup!.r;
      ov.cropBottom = _cropBackup!.b;
      pushUndo();
      ov.cropLeft = newL;
      ov.cropTop = newT;
      ov.cropRight = newR;
      ov.cropBottom = newB;
    }
    isCroppingOverlay = false;
    _cropBackup = null;
    notifyListeners();
    saveDraft();
  }

  void cancelOverlayCrop() {
    if (selectedOverlayIdx >= 0 && selectedOverlayIdx < overlays.length && _cropBackup != null) {
      final ov = overlays[selectedOverlayIdx];
      ov.cropLeft = _cropBackup!.l;
      ov.cropTop = _cropBackup!.t;
      ov.cropRight = _cropBackup!.r;
      ov.cropBottom = _cropBackup!.b;
    }
    isCroppingOverlay = false;
    _cropBackup = null;
    notifyListeners();
  }

  void resetOverlayTransform() {
    if (selectedOverlayIdx < 0 || selectedOverlayIdx >= overlays.length) return;
    pushUndo();
    final ov = overlays[selectedOverlayIdx];
    ov.x = 0.5;
    ov.y = 0.36;
    ov.scale = 0.42;
    ov.rotation = 0.0;
    ov.cropLeft = 0.0;
    ov.cropTop = 0.0;
    ov.cropRight = 1.0;
    ov.cropBottom = 1.0;
    ov.aspectOverride = null;
    isCroppingOverlay = false;
    _cropBackup = null;
    notifyListeners();
    saveDraft();
  }

  void moveOverlayLayer(int dir) {
    final ni = selectedOverlayIdx + dir;
    if (selectedOverlayIdx < 0 || ni < 0 || ni >= overlays.length) return;
    pushUndo();
    final item = overlays.removeAt(selectedOverlayIdx);
    overlays.insert(ni, item);
    selectedOverlayIdx = ni;
    notifyListeners();
    saveDraft();
  }

  void trimOverlay(int idx, String edge, double deltaSec) {
    if (idx < 0 || idx >= overlays.length) return;
    final ov = overlays[idx];
    final tot = math.max(ov.end, totalTimelineDur);
    if (edge == 'left') {
      ov.start = double.parse((ov.start + deltaSec).clamp(0.0, ov.end - 0.3).toStringAsFixed(2));
    } else if (edge == 'right') {
      ov.end = double.parse((ov.end + deltaSec).clamp(ov.start + 0.3, tot).toStringAsFixed(2));
    } else {
      final dur = ov.end - ov.start;
      final ns = (ov.start + deltaSec).clamp(0.0, math.max(0.0, tot - dur));
      ov.start = double.parse(ns.toStringAsFixed(2));
      ov.end = double.parse((ns + dur).toStringAsFixed(2));
    }
    notifyListeners();
  }

  void nudgeOverlay(String prop, double delta) {
    if (selectedOverlayIdx < 0 || selectedOverlayIdx >= overlays.length) return;
    pushUndo();
    final ov = overlays[selectedOverlayIdx];
    if (prop == 'scale') ov.scale = (ov.scale + delta).clamp(0.10, 0.95);
    if (prop == 'x') ov.x = (ov.x + delta).clamp(0.05, 0.95);
    if (prop == 'y') ov.y = (ov.y + delta).clamp(0.05, 0.95);
    if (prop == 'rotation') ov.rotation = (ov.rotation + delta).clamp(-180.0, 180.0);
    if (prop == 'opacity') ov.opacity = (ov.opacity + delta).clamp(0.10, 1.0);
    notifyListeners();
    saveDraft();
  }

  void duplicateSelectedOverlay() {
    if (selectedOverlayIdx < 0 || selectedOverlayIdx >= overlays.length) return;
    pushUndo();
    overlays.insert(selectedOverlayIdx + 1, overlays[selectedOverlayIdx].copy(newId: true));
    selectedOverlayIdx += 1;
    notifyListeners();
    saveDraft();
  }

  void deleteSelectedOverlay() {
    if (selectedOverlayIdx < 0 || selectedOverlayIdx >= overlays.length) return;
    pushUndo();
    overlays.removeAt(selectedOverlayIdx);
    selectedOverlayIdx = -1;
    isCroppingOverlay = false;
    _cropBackup = null;
    selType = SelectionType.none;
    notifyListeners();
    saveDraft();
  }

  // T1 Text Card operations
  void resizeCard(int idx, double deltaSec) {
    if (idx < 0 || idx >= cards.length) return;
    cards[idx].dur = double.parse((cards[idx].dur + deltaSec).clamp(0.5, 180.0).toStringAsFixed(1));
    notifyListeners();
  }

  void duplicateSelectedCard() {
    if (selectedCardIdx < 0 || selectedCardIdx >= cards.length) return;
    pushUndo();
    cards.insert(selectedCardIdx + 1, cards[selectedCardIdx].copy());
    selectedCardIdx += 1;
    textRev++;
    if (targetDurMode == 'cards') syncClipsIfAuto();
    notifyListeners();
    saveDraft();
  }

  void deleteSelectedCard() {
    if (cards.length <= 1 || selectedCardIdx < 0 || selectedCardIdx >= cards.length) return;
    pushUndo();
    cards.removeAt(selectedCardIdx);
    selectedCardIdx = selectedCardIdx.clamp(0, cards.length - 1);
    textRev++;
    if (targetDurMode == 'cards') syncClipsIfAuto();
    notifyListeners();
    saveDraft();
  }

  Future<void> parseRawScript() async {
    if (rawScript.trim().isEmpty) return;
    final res = await NativeBridge.parseScript(rawScript);
    final rawCards = (res['cards'] as List?) ?? [];
    if (rawCards.isEmpty) return;
    pushUndo();
    cards
      ..clear()
      ..addAll(rawCards.map((c) => TextCardItem(
            text: (c['text'] ?? '').toString().toUpperCase(),
            dur: (c['dur'] as num?)?.toDouble() ?? 5.0,
          )));
    if ((res['slug'] as String? ?? '').isNotEmpty) slug = res['slug'].toString();
    if ((res['title'] as String? ?? '').isNotEmpty) ytTitle = res['title'].toString();
    if ((res['source'] as String? ?? '').isNotEmpty) sourceLabel = res['source'].toString();
    selectedCardIdx = 0;
    textRev++;
    if (targetDurMode == 'cards') syncClipsIfAuto();
    await checkMetaLive();
    notifyListeners();
    saveDraft();
  }

  Future<void> detectSourceOnly() async {
    final txt = '$rawScript\n${cards.map((c) => c.text).join('\n')}';
    sourceLabel = await NativeBridge.detectSource(txt);
    textRev++;
    notifyListeners();
    saveDraft();
  }

  Future<void> checkMetaLive() async {
    final allText = cards.map((c) => c.text).join(' ');
    metaIssues = MetaModerationService.checkContextAwareOffline(
      sourceLabel,
      allText,
      ignoredWords: ignoredMetaWords,
    );
    notifyListeners();
  }

  void setGeminiApiKey(String key) {
    geminiApiKey = key.trim();
    aiMetaError = '';
    if (moderationStatus == ModerationStatusKind.apiKeyInvalid ||
        moderationStatus == ModerationStatusKind.connectionFailed) {
      moderationStatus = ModerationStatusKind.builtinOffline;
    }
    notifyListeners();
    saveDraft();
  }

  void ignoreMetaIssue(String found) {
    final k = found.trim().toLowerCase();
    if (k.isEmpty) return;
    ignoredMetaWords.add(k);
    metaIssues = metaIssues.where((e) => e.found.trim().toLowerCase() != k).toList();
    notifyListeners();
  }

  void replaceSingleMetaIssue(MetaIssue issue) {
    final pat = RegExp(RegExp.escape(issue.found), caseSensitive: false);
    final rep = issue.suggestion.trim().toUpperCase();
    if (rep.isEmpty || rep.startsWith('(')) return;
    pushUndo();
    for (final c in cards) {
      c.text = c.text.replaceAll(pat, rep);
    }
    textRev++;
    checkMetaLive();
    saveDraft();
  }

  Future<void> checkMetaWithGemini() async {
    if (isCheckingAiMeta || cards.isEmpty) return;
    final key = MetaModerationService.resolveApiKey(geminiApiKey);
    if (key.isEmpty) {
      // Built-in offline moderation still works without API key — never show a false red error!
      aiMetaError = '';
      aiMetaSummary = 'API Key Gemini belum diatur. Moderasi tetap berjalan menggunakan mekanisme kontekstual bawaan.';
      moderationStatus = ModerationStatusKind.builtinOffline;
      await checkMetaLive();
      return;
    }
    isCheckingAiMeta = true;
    aiMetaError = '';
    aiMetaSummary = '';
    aiSuggestedCards = [];
    notifyListeners();

    final res = await MetaModerationService.analyzeWithGemini(
      apiKey: key,
      source: sourceLabel,
      cards: cards.map((c) => c.text).toList(),
    );

    isCheckingAiMeta = false;
    if (!res.ok) {
      aiMetaError = res.error;
      moderationStatus = res.errorKind == AiModerationErrorKind.invalidKey
          ? ModerationStatusKind.apiKeyInvalid
          : ModerationStatusKind.connectionFailed;
      await checkMetaLive();
      return;
    }
    moderationStatus = ModerationStatusKind.geminiActive;
    aiMetaError = '';
    aiMetaSummary = res.summary;
    metaIssues = res.issues
        .where((e) => !ignoredMetaWords.contains(e.found.trim().toLowerCase()))
        .toList();
    if (res.rewrittenCards.length == cards.length) {
      aiSuggestedCards = res.rewrittenCards;
    }
    notifyListeners();
  }

  void applyAiRewrite() {
    if (aiSuggestedCards.length != cards.length) return;
    pushUndo();
    for (int i = 0; i < cards.length; i++) {
      cards[i].text = aiSuggestedCards[i].toUpperCase();
    }
    aiSuggestedCards = [];
    aiMetaSummary = '✓ Saran perbaikan konteks Gemini AI telah diterapkan.';
    textRev++;
    checkMetaLive();
    saveDraft();
  }

  Future<void> softenAllCards() async {
    if (aiSuggestedCards.length == cards.length) {
      applyAiRewrite();
      return;
    }
    pushUndo();
    for (final c in cards) {
      c.text = MetaModerationService.softenContextAware(
        c.text,
        ignoredWords: ignoredMetaWords,
      ).toUpperCase();
    }
    textRev++;
    await checkMetaLive();
    saveDraft();
  }

  // A1 Audio BGM operations
  void trimAudio(String edge, double deltaSec) {
    final tot = math.max(1.0, totalTimelineDur);
    final curEnd = bgmEndSec > bgmStartSec + 0.4 ? math.min(tot, bgmEndSec) : tot;
    if (edge == 'left') {
      bgmStartSec = double.parse((bgmStartSec + deltaSec).clamp(0.0, curEnd - 0.5).toStringAsFixed(2));
    } else {
      bgmEndSec = double.parse((curEnd + deltaSec).clamp(bgmStartSec + 0.5, tot).toStringAsFixed(2));
    }
    notifyListeners();
  }

  void nudgeBgmVolume(double delta) {
    bgmVolume = (bgmVolume + delta).clamp(0.0, 1.0);
    notifyListeners();
    saveDraft();
  }

  Future<void> pickCustomAudio() async {
    final res = await NativeBridge.pickAudio();
    if (res == null) return;
    customBgmName = res['name']?.toString() ?? 'Audio Custom';
    customBgmUri = res['uri']?.toString() ?? '';
    bgmMood = 'custom';
    notifyListeners();
    saveDraft();
  }

  Future<void> stopAudioPreview() async {
    if (!isAudioPreviewing) return;
    await NativeBridge.stopAudio();
    isAudioPreviewing = false;
    notifyListeners();
  }

  Future<void> setBgmMood(String mood) async {
    if (bgmMood == mood) return;
    if (isAudioPreviewing) {
      await NativeBridge.stopAudio();
      isAudioPreviewing = false;
    }
    bgmMood = mood;
    notifyListeners();
    saveDraft();
  }

  Future<void> toggleAudioPreview() async {
    if (isAudioPreviewing) {
      await NativeBridge.stopAudio();
      isAudioPreviewing = false;
    } else {
      isAudioPreviewing = await NativeBridge.previewAudio(bgmMood, customBgmUri, bgmVolume);
    }
    notifyListeners();
  }

  // GPU Render
  Future<void> startGpuRender() async {
    if (isAudioPreviewing) {
      await NativeBridge.stopAudio();
      isAudioPreviewing = false;
    }
    if (isPlaying) stopPlay();
    syncClipsIfAuto();
    if (clips.isEmpty || cards.isEmpty) return;
    isRendering = true;
    renderProgress = 0;
    renderLog = 'Memulai Native GPU Render 1080×1920...';
    renderedSavedPath = null;
    notifyListeners();

    final payload = {
      'slug': slug.trim().isEmpty ? 'berita_repostium' : slug.trim(),
      'source': sourceLabel.trim().isEmpty ? 'sc/' : sourceLabel.trim(),
      'bgmMood': bgmMood,
      'bgmVolume': bgmVolume,
      'bgmUri': bgmMood == 'custom' ? customBgmUri : '',
      'bgmStart': bgmStartSec,
      'bgmEnd': bgmEndSec,
      'boxX': 0.0,
      'boxY': 0.864583,
      'boxScale': 1.0,
      'cards': cards.map((c) => {'text': c.text.trim().toUpperCase(), 'dur': c.dur}).toList(),
      'clips': clips.map((c) => c.toJson()).toList(),
      'overlays': overlays.map((o) => o.toJson()).toList(),
      'youtubeTitle': (ytTitle.trim().isEmpty ? cards.first.text : ytTitle.trim()),
      'hashtags': hashtags.trim(),
      'pinnedComment': pinnedComment.trim(),
      'allowOver60': allowsOver60,
      'banner': {
        'mode': 'official',
        'fontFamily': fontFamily,
        'textYOffset': 0,
      },
    };

    await NativeBridge.startGpuRender(jsonEncode(payload));
  }

  Future<void> cancelGpuRender() async {
    await NativeBridge.cancelGpuRender();
  }

  Future<void> saveDraft() async {
    final data = {
      'isDark': isDark,
      'rawScript': rawScript,
      'source': sourceLabel,
      'slug': slug,
      'ytTitle': ytTitle,
      'hashtags': hashtags,
      'pinnedComment': pinnedComment,
      'targetDurMode': targetDurMode,
      'customDurSec': customDurSec,
      'fontFamily': fontFamily,
      'bgmMood': bgmMood == 'custom' ? 'none' : bgmMood,
      'bgmVolume': bgmVolume,
      'bgmStartSec': bgmStartSec,
      'bgmEndSec': bgmEndSec,
      'geminiApiKey': geminiApiKey,
      'cards': cards.map((c) => c.toJson()).toList(),
    };
    await NativeBridge.saveDraft(jsonEncode(data));
  }

  Future<void> _loadDraft() async {
    final raw = await NativeBridge.loadDraft();
    if (raw.isEmpty) return;
    try {
      final d = jsonDecode(raw) as Map<String, dynamic>;
      if (d['isDark'] is bool) isDark = d['isDark'] as bool;
      if (d['rawScript'] is String) rawScript = d['rawScript'] as String;
      if (d['source'] is String) sourceLabel = d['source'] as String;
      if (d['slug'] is String) slug = d['slug'] as String;
      if (d['ytTitle'] is String) ytTitle = d['ytTitle'] as String;
      if (d['hashtags'] is String) hashtags = d['hashtags'] as String;
      if (d['pinnedComment'] is String) pinnedComment = d['pinnedComment'] as String;
      if (d['targetDurMode'] is String) targetDurMode = d['targetDurMode'] as String;
      if (d['customDurSec'] is num) customDurSec = (d['customDurSec'] as num).toDouble();
      if (d['fontFamily'] is String) {
        fontFamily = d['fontFamily'] as String;
      } else if (d['banner'] is Map && d['banner']['fontFamily'] is String) {
        fontFamily = d['banner']['fontFamily'] as String;
      }
      if (d['bgmMood'] is String) bgmMood = d['bgmMood'] as String;
      if (d['bgmVolume'] is num) bgmVolume = (d['bgmVolume'] as num).toDouble();
      if (d['bgmStartSec'] is num) bgmStartSec = (d['bgmStartSec'] as num).toDouble();
      if (d['bgmEndSec'] is num) bgmEndSec = (d['bgmEndSec'] as num).toDouble();
      if (d['geminiApiKey'] is String) geminiApiKey = d['geminiApiKey'] as String;
      if (d['cards'] is List && (d['cards'] as List).isNotEmpty) {
        cards
          ..clear()
          ..addAll((d['cards'] as List).map((e) => TextCardItem(
                text: (e['text'] ?? '').toString(),
                dur: (e['dur'] as num?)?.toDouble() ?? 5.0,
              )));
      }
      notifyListeners();
    } catch (_) {}
  }
}
