import 'dart:typed_data';

import 'package:material_ui/material_ui.dart';

import '../services/api_client.dart';
import '../theme/crimson_theme.dart';

class ScreenVoiceScreen extends StatefulWidget {
  const ScreenVoiceScreen({super.key, required this.api});
  final GeceLenaApiClient api;

  @override
  State<ScreenVoiceScreen> createState() => _ScreenVoiceScreenState();
}

class _ScreenVoiceScreenState extends State<ScreenVoiceScreen> {
  final _questionCtrl = TextEditingController(
    text: 'Ekranda ne var? Kısa ve net Türkçe özetle.',
  );
  final _commandCtrl = TextEditingController();

  Uint8List? _imageBytes;
  String _mimeType = 'image/jpeg';
  int _sizeBytes = 0;
  DateTime? _capturedAt;
  String? _analysisText;
  String? _commandResult;
  Map<String, dynamic>? _voiceStatus;
  bool _capturing = false;
  bool _analyzing = false;
  bool _runningCmd = false;
  bool _recording = false;
  bool _speaking = false;
  bool _loadingVoiceStatus = false;

  @override
  void initState() {
    super.initState();
    Future.microtask(_refreshVoiceStatus);
  }

  Future<void> _refreshVoiceStatus() async {
    if (!widget.api.hasToken) return;
    if (mounted) setState(() => _loadingVoiceStatus = true);
    try {
      final status = await widget.api.getVoiceStatus();
      if (mounted) setState(() => _voiceStatus = status);
    } catch (_) {
      if (mounted) setState(() => _voiceStatus = null);
    } finally {
      if (mounted) setState(() => _loadingVoiceStatus = false);
    }
  }

  Future<void> _recordDictation() async {
    setState(() => _recording = true);
    try {
      final res = await widget.api.recordDictation(durationSeconds: 5);
      final text = (res['text'] ?? '').toString().trim();
      final ok = res['ok'] != false;
      if (ok && text.isNotEmpty) {
        _commandCtrl.text = text;
        _commandCtrl.selection = TextSelection.fromPosition(
          TextPosition(offset: text.length),
        );
        setState(() => _commandResult = 'Dikte alındı: "$text"');
        _toast('Dikte yazıya döküldü.');
      } else {
        final msg = (res['error'] ?? res['message'] ?? 'Ses algılanamadı.').toString();
        setState(() => _commandResult = msg);
        _toast(msg, error: !ok);
      }
    } catch (e) {
      setState(() => _commandResult = 'Dikte hatası: $e');
      _toast('Dikte hatası: $e', error: true);
    } finally {
      if (mounted) setState(() => _recording = false);
    }
  }

  Future<void> _speakCurrentText() async {
    final text = _commandCtrl.text.trim().isNotEmpty
        ? _commandCtrl.text.trim()
        : (_commandResult?.trim().isNotEmpty == true
            ? _commandResult!.trim()
            : (_analysisText?.trim() ?? ''));
    if (text.isEmpty) {
      _toast('Sesli okumak için bir metin yaz veya analiz al.', error: true);
      return;
    }
    setState(() => _speaking = true);
    try {
      final res = await widget.api.speakText(text);
      final ok = res['ok'] != false;
      _toast(
        ok ? 'PC hoparlöründen sesli okunuyor.' : (res['error'] ?? 'TTS başarısız.').toString(),
        error: !ok,
      );
    } catch (e) {
      _toast('TTS hatası: $e', error: true);
    } finally {
      if (mounted) setState(() => _speaking = false);
    }
  }

  @override
  void dispose() {
    _questionCtrl.dispose();
    _commandCtrl.dispose();
    super.dispose();
  }

  void _toast(String msg, {bool error = false}) {
    if (!mounted) return;
    ScaffoldMessenger.of(context).showSnackBar(
      SnackBar(
        content: Text(
          msg,
          style: TextStyle(
            color: error ? CrimsonColors.crimson : CrimsonColors.textPrimary,
          ),
        ),
      ),
    );
  }

  Future<void> _capture() async {
    setState(() => _capturing = true);
    try {
      final shot = await widget.api.captureScreen();
      setState(() {
        _imageBytes = shot.bytes;
        _mimeType = shot.mimeType;
        _sizeBytes = shot.sizeBytes;
        _capturedAt = DateTime.now();
      });
      _toast('Ekran görüntüsü alındı (${(shot.sizeBytes / 1024).toStringAsFixed(0)} KB)');
    } catch (e) {
      _toast('Ekran görüntüsü hatası: $e', error: true);
    } finally {
      if (mounted) setState(() => _capturing = false);
    }
  }

  Future<void> _analyze() async {
    setState(() => _analyzing = true);
    try {
      final res = await widget.api.analyzeScreen(
        question: _questionCtrl.text,
        existingBytes: _imageBytes,
        mimeType: _mimeType,
      );
      final analysis = res['analysis'];
      String text;
      if (analysis is Map) {
        text = (analysis['text'] ??
                analysis['summary'] ??
                analysis['description'] ??
                analysis['error'] ??
                analysis.toString())
            .toString();
      } else {
        text = (analysis ?? res['error'] ?? res['message'] ?? 'Yanıt alınamadı.')
            .toString();
      }
      setState(() => _analysisText = text);
    } catch (e) {
      setState(() => _analysisText = 'Analiz hatası: $e');
      _toast('Ekran analizi hatası: $e', error: true);
    } finally {
      if (mounted) setState(() => _analyzing = false);
    }
  }

  Future<void> _runQuickCommand() async {
    final raw = _commandCtrl.text.trim();
    if (raw.isEmpty) return;
    final lower = raw.toLowerCase();

    setState(() => _runningCmd = true);
    try {
      Map<String, dynamic> res;
      if (lower.contains('ışık') || lower.contains('isik') || lower.contains('lamba')) {
        final turnOff = lower.contains('kapa') || lower.contains('söndür');
        res = await widget.api.controlLight(action: 'power', on: !turnOff);
      } else if (lower.contains('ekran') && (lower.contains('ne var') || lower.contains('analiz'))) {
        await _analyze();
        setState(() => _commandResult = 'Ekran analizi tetiklendi.');
        return;
      } else if (lower.contains('ekran') || lower.contains('ss')) {
        await _capture();
        setState(() => _commandResult = 'Anlık ekran görüntüsü alındı.');
        return;
      } else if (lower.contains('durdur') || lower.contains('duraklat')) {
        res = await widget.api.controlSpotify(action: 'pause');
      } else if (lower.contains('sonraki')) {
        res = await widget.api.controlSpotify(action: 'next');
      } else if (lower.contains('önceki')) {
        res = await widget.api.controlSpotify(action: 'prev');
      } else if (lower.contains('tl') || lower.contains('₺') || lower.contains('harcama')) {
        res = await widget.api.addExpenseText(raw);
      } else if (lower.startsWith('araştır') || lower.startsWith('arastir')) {
        final topic = raw.replaceFirst(RegExp(r'^ara[şs]t[ıi]r[:\s]*', caseSensitive: false), '');
        res = await widget.api.createResearch(topic: topic.isEmpty ? raw : topic);
      } else if (lower.contains('aç') || lower.contains('ac') || lower.contains('başlat')) {
        const known = ['antigravity', 'chatgpt', 'obs', 'gemini', 'steam', 'spotify', 'youtube'];
        final match = known.firstWhere(
          (k) => lower.contains(k),
          orElse: () => 'gemini',
        );
        res = await widget.api.launchApp(appName: match, query: raw);
      } else {
        res = await widget.api.createResearch(topic: raw);
      }

      setState(() {
        _commandResult = (res['message'] ?? res['error'] ?? (res['ok'] == true ? 'Komut başarıyla iletildi.' : res.toString())).toString();
      });
      _commandCtrl.clear();
    } catch (e) {
      setState(() => _commandResult = 'Komut hatası: $e');
      _toast('Komut çalıştırılamadı: $e', error: true);
    } finally {
      if (mounted) setState(() => _runningCmd = false);
    }
  }

  @override
  Widget build(BuildContext context) {
    final timeStr = _capturedAt == null
        ? null
        : '${_capturedAt!.hour.toString().padLeft(2, '0')}:${_capturedAt!.minute.toString().padLeft(2, '0')}:${_capturedAt!.second.toString().padLeft(2, '0')}';

    return SingleChildScrollView(
      padding: const EdgeInsets.all(20),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.stretch,
        children: [
          LabPanel(
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                SectionHeader(
                  eyebrow: 'CANLI EKRAN',
                  title: 'Anlık Ekran Görüntüsü',
                  accentColor: CrimsonColors.cyan,
                  trailing: ElevatedButton.icon(
                    onPressed: _capturing ? null : _capture,
                    icon: _capturing
                        ? const SizedBox(
                            width: 14,
                            height: 14,
                            child: CircularProgressIndicator(
                              strokeWidth: 2,
                              color: CrimsonColors.canvas,
                            ),
                          )
                        : const Icon(Icons.camera_alt_outlined, size: 16),
                    label: Text(_capturing ? 'Alınıyor...' : 'Anlık Ekran Görüntüsü Al'),
                  ),
                ),
                const SizedBox(height: 14),
                Container(
                  width: double.infinity,
                  constraints: const BoxConstraints(minHeight: 260, maxHeight: 460),
                  decoration: BoxDecoration(
                    color: CrimsonColors.canvas,
                    borderRadius: BorderRadius.circular(4),
                    border: Border.all(color: CrimsonColors.border, width: 1),
                  ),
                  clipBehavior: Clip.antiAlias,
                  child: _imageBytes == null
                      ? const Center(
                          child: Padding(
                            padding: EdgeInsets.all(24),
                            child: Column(
                              mainAxisSize: MainAxisSize.min,
                              children: [
                                Icon(
                                  Icons.screenshot_monitor_outlined,
                                  size: 38,
                                  color: CrimsonColors.textMuted,
                                ),
                                SizedBox(height: 10),
                                Text(
                                  'Henüz ekran görüntüsü alınmadı.\n"Anlık Ekran Görüntüsü Al" ile gerçek PC ekranını görebilirsin.',
                                  textAlign: TextAlign.center,
                                  style: CrimsonTextStyles.muted,
                                ),
                              ],
                            ),
                          ),
                        )
                      : InteractiveViewer(
                          minScale: 1,
                          maxScale: 3.5,
                          child: Image.memory(
                            _imageBytes!,
                            fit: BoxFit.contain,
                            width: double.infinity,
                          ),
                        ),
                ),
                if (timeStr != null) ...[
                  const SizedBox(height: 8),
                  Text(
                    'Son yakalama: $timeStr · $_mimeType · ${(_sizeBytes / 1024).toStringAsFixed(0)} KB',
                    style: CrimsonTextStyles.monoMuted,
                  ),
                ],
              ],
            ),
          ),
          const SizedBox(height: 16),
          LayoutBuilder(
            builder: (context, c) {
              final wide = c.maxWidth >= 900;
              final analyzeCard = LabPanel(
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    const SectionHeader(
                      eyebrow: 'GEMINI GÖRÜŞ',
                      title: 'Ekranda Ne Var?',
                      accentColor: CrimsonColors.crimson,
                    ),
                    const SizedBox(height: 12),
                    TextField(
                      controller: _questionCtrl,
                      maxLines: 2,
                      decoration: const InputDecoration(
                        hintText: 'Ekrandaki içerik hakkında soru sor...',
                      ),
                    ),
                    const SizedBox(height: 10),
                    ElevatedButton.icon(
                      onPressed: _analyzing ? null : _analyze,
                      icon: const Icon(Icons.auto_awesome_outlined, size: 16),
                      label: Text(_analyzing ? 'Analiz Ediliyor...' : 'Ekranı Analiz Et'),
                    ),
                    if (_analysisText != null) ...[
                      const SizedBox(height: 12),
                      Container(
                        width: double.infinity,
                        padding: const EdgeInsets.all(12),
                        decoration: BoxDecoration(
                          color: CrimsonColors.surface2,
                          borderRadius: BorderRadius.circular(4),
                          border: Border.all(color: CrimsonColors.border, width: 1),
                        ),
                        child: SelectableText(
                          _analysisText!,
                          style: CrimsonTextStyles.body,
                        ),
                      ),
                    ],
                  ],
                ),
              );

              final sttReady = _voiceStatus?['stt_ready'] == true;
              final ttsReady = _voiceStatus?['tts_ready'] == true;
              final micAvail = _voiceStatus?['mic_available'] == true;
              final device = (_voiceStatus?['device'] ?? '—').toString().toUpperCase();
              final model = (_voiceStatus?['model'] ?? 'small').toString();
              final micName = _voiceStatus?['mic_name']?.toString();

              final cmdCard = LabPanel(
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    SectionHeader(
                      eyebrow: 'GECE · LENA · GECE LENA',
                      title: 'Hızlı Komut / Canlı Dikte',
                      accentColor: CrimsonColors.acid,
                      trailing: IconButton(
                        tooltip: 'Ses durumunu yenile',
                        onPressed: _loadingVoiceStatus ? null : _refreshVoiceStatus,
                        icon: const Icon(Icons.refresh_rounded, size: 17),
                      ),
                    ),
                    const SizedBox(height: 10),
                    Wrap(
                      spacing: 6,
                      runSpacing: 6,
                      children: [
                        StatusPill(
                          label: sttReady ? 'STT $device · $model' : 'STT Bekliyor',
                          color: sttReady ? CrimsonColors.acid : CrimsonColors.flame,
                        ),
                        StatusPill(
                          label: ttsReady ? 'TTS Hazır' : 'TTS Kapalı',
                          color: ttsReady ? CrimsonColors.cyan : CrimsonColors.textMuted,
                        ),
                        StatusPill(
                          label: micAvail ? 'Mikrofon Aktif' : 'Mikrofon Yok',
                          color: micAvail ? CrimsonColors.acid : CrimsonColors.crimson,
                        ),
                      ],
                    ),
                    if (micName != null && micName.isNotEmpty) ...[
                      const SizedBox(height: 6),
                      Text('Giriş cihazı: $micName', style: CrimsonTextStyles.monoMuted),
                    ],
                    const SizedBox(height: 10),
                    const Text(
                      'Doğal Türkçe komut yazabilir veya PC mikrofonundan 5 sn dikte alabilirsin: "Işığı kapat", "Kahve 145 TL", "Steam aç".',
                      style: CrimsonTextStyles.muted,
                    ),
                    const SizedBox(height: 12),
                    Row(
                      children: [
                        Expanded(
                          child: TextField(
                            controller: _commandCtrl,
                            onSubmitted: (_) => _runQuickCommand(),
                            decoration: const InputDecoration(
                              hintText: 'Gece Lena’ya bir komut yaz...',
                              prefixIcon: Icon(
                                Icons.mic_none_rounded,
                                size: 18,
                                color: CrimsonColors.acid,
                              ),
                            ),
                          ),
                        ),
                        const SizedBox(width: 8),
                        ElevatedButton(
                          onPressed: _runningCmd ? null : _runQuickCommand,
                          child: Text(_runningCmd ? '...' : 'Gönder'),
                        ),
                      ],
                    ),
                    const SizedBox(height: 10),
                    Wrap(
                      spacing: 8,
                      runSpacing: 8,
                      children: [
                        ElevatedButton.icon(
                          style: ElevatedButton.styleFrom(
                            backgroundColor: CrimsonColors.acid,
                            foregroundColor: CrimsonColors.canvas,
                          ),
                          onPressed: _recording ? null : _recordDictation,
                          icon: _recording
                              ? const SizedBox(
                                  width: 14,
                                  height: 14,
                                  child: CircularProgressIndicator(
                                    strokeWidth: 2,
                                    color: CrimsonColors.canvas,
                                  ),
                                )
                              : const Icon(Icons.mic_rounded, size: 16),
                          label: Text(
                            _recording
                                ? 'Dinleniyor / Çevriliyor...'
                                : 'PC Mikrofondan Dikte (5 sn)',
                          ),
                        ),
                        OutlinedButton.icon(
                          onPressed: _speaking ? null : _speakCurrentText,
                          icon: const Icon(
                            Icons.volume_up_outlined,
                            size: 16,
                            color: CrimsonColors.cyan,
                          ),
                          label: Text(_speaking ? 'Okunuyor...' : 'Sesli Oku (TTS)'),
                        ),
                      ],
                    ),
                    if (_commandResult != null) ...[
                      const SizedBox(height: 12),
                      Container(
                        width: double.infinity,
                        padding: const EdgeInsets.all(12),
                        decoration: BoxDecoration(
                          color: CrimsonColors.surface2,
                          borderRadius: BorderRadius.circular(4),
                          border: Border.all(color: CrimsonColors.border, width: 1),
                        ),
                        child: Text(_commandResult!, style: CrimsonTextStyles.body),
                      ),
                    ],
                  ],
                ),
              );

              if (wide) {
                return Row(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    Expanded(child: analyzeCard),
                    const SizedBox(width: 16),
                    Expanded(child: cmdCard),
                  ],
                );
              }
              return Column(
                crossAxisAlignment: CrossAxisAlignment.stretch,
                children: [analyzeCard, const SizedBox(height: 16), cmdCard],
              );
            },
          ),
        ],
      ),
    );
  }
}
