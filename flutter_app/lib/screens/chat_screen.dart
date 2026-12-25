import 'dart:io' show Platform;

import 'package:flutter/foundation.dart';
import 'package:flutter/services.dart';
import 'package:material_ui/material_ui.dart';

import '../services/api_client.dart';
import '../theme/crimson_theme.dart';

class ChatScreen extends StatefulWidget {
  const ChatScreen({super.key, required this.api});
  final GeceLenaApiClient api;

  @override
  State<ChatScreen> createState() => _ChatScreenState();
}

class _ChatScreenState extends State<ChatScreen> {
  static const _speechChannel = MethodChannel('com.exilecyberlabs.gece_lena/speech');

  final _inputCtrl = TextEditingController();
  final _scrollCtrl = ScrollController();

  final List<Map<String, dynamic>> _messages = [];
  bool _loadingHistory = false;
  bool _sending = false;
  bool _listening = false;
  bool _speakReply = false;
  bool _includeScreen = false;
  String? _statusHint;

  static const _quickPrompts = <({String label, IconData icon})>[
    (label: 'Ekranda ne var?', icon: Icons.screenshot_monitor_outlined),
    (label: 'Bu ay ne kadar harcadım?', icon: Icons.receipt_long_outlined),
    (label: 'Nabzım kaç?', icon: Icons.favorite_outline),
    (label: 'OBS aç', icon: Icons.videocam_outlined),
  ];

  @override
  void initState() {
    super.initState();
    Future.microtask(_loadHistory);
  }

  @override
  void dispose() {
    _inputCtrl.dispose();
    _scrollCtrl.dispose();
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

  void _scrollToBottom() {
    WidgetsBinding.instance.addPostFrameCallback((_) {
      if (!_scrollCtrl.hasClients) return;
      _scrollCtrl.animateTo(
        _scrollCtrl.position.maxScrollExtent,
        duration: const Duration(milliseconds: 220),
        curve: Curves.easeOutCubic,
      );
    });
  }

  Future<void> _loadHistory() async {
    if (!widget.api.hasToken) return;
    if (mounted) setState(() => _loadingHistory = true);
    try {
      final rows = await widget.api.getChatHistory(limit: 60);
      if (!mounted) return;
      setState(() {
        _messages
          ..clear()
          ..addAll(rows);
      });
      _scrollToBottom();
    } catch (_) {
      // İlk bağlantıda veya offline durumda sessizce boş liste kalsın.
    } finally {
      if (mounted) setState(() => _loadingHistory = false);
    }
  }

  Future<void> _sendMessage([String? overrideText]) async {
    final text = (overrideText ?? _inputCtrl.text).trim();
    if (text.isEmpty || _sending) return;

    final autoScreen = _includeScreen || text.toLowerCase().contains('ekranda ne var');
    if (overrideText == null) _inputCtrl.clear();

    setState(() {
      _sending = true;
      _statusHint = autoScreen ? 'Ekran + araçlar kontrol ediliyor...' : 'Düşünüyor...';
      _messages.add({
        'role': 'user',
        'content': text,
        'created_at': DateTime.now().toIso8601String(),
        'actions': const <Map<String, dynamic>>[],
      });
    });
    _scrollToBottom();

    try {
      final res = await widget.api.sendChat(
        message: text,
        speakReply: _speakReply,
        includeScreen: autoScreen,
      );
      final reply = (res['reply'] ?? res['error'] ?? 'Yanıt alınamadı.').toString();
      final rawActions = res['actions'];
      final actions = rawActions is List
          ? rawActions
              .whereType<Map>()
              .map((e) => Map<String, dynamic>.from(e))
              .toList()
          : const <Map<String, dynamic>>[];
      final obsidianHits = (res['obsidian_hits'] as num?)?.toInt() ?? 0;

      if (!mounted) return;
      setState(() {
        _messages.add({
          'role': 'assistant',
          'content': reply,
          'created_at': (res['created_at'] ?? DateTime.now().toIso8601String()).toString(),
          'actions': actions,
          'obsidian_hits': obsidianHits,
          'spoken': res['spoken'] == true,
        });
        _includeScreen = false;
      });
      _scrollToBottom();
    } catch (e) {
      if (!mounted) return;
      setState(() {
        _messages.add({
          'role': 'assistant',
          'content': 'Şu an sunucuya ulaşamadım: $e',
          'created_at': DateTime.now().toIso8601String(),
          'actions': const <Map<String, dynamic>>[],
          'is_error': true,
        });
      });
      _toast('Sohbet hatası: $e', error: true);
      _scrollToBottom();
    } finally {
      if (mounted) {
        setState(() {
          _sending = false;
          _statusHint = null;
        });
      }
    }
  }

  Future<void> _startVoiceInput() async {
    if (_listening || _sending) return;
    setState(() {
      _listening = true;
      _statusHint = (!kIsWeb && Platform.isAndroid)
          ? 'Android Türkçe dinleme açık...'
          : 'PC mikrofonu dinleniyor (5 sn)...';
    });

    try {
      if (!kIsWeb && Platform.isAndroid) {
        final raw = await _speechChannel.invokeMethod<dynamic>('startListening');
        if (raw is Map && raw['ok'] == true) {
          final text = (raw['text'] ?? '').toString().trim();
          if (text.isNotEmpty) {
            if (mounted) {
              setState(() {
                _listening = false;
                _statusHint = null;
              });
            }
            await _sendMessage(text);
            return;
          }
        }
        final err = raw is Map ? (raw['error'] ?? 'Ses alınamadı.') : 'Ses alınamadı.';
        final cancelled = raw is Map && raw['cancelled'] == true;
        if (!cancelled) _toast(err.toString(), error: true);
      } else {
        // Windows RTX 3060 Faster-Whisper
        final res = await widget.api.recordDictation(durationSeconds: 5, language: 'tr');
        final text = (res['text'] ?? '').toString().trim();
        if (res['ok'] != false && text.isNotEmpty) {
          if (mounted) {
            setState(() {
              _listening = false;
              _statusHint = null;
            });
          }
          await _sendMessage(text);
          return;
        }
        final err = (res['error'] ?? res['message'] ?? 'Konuşma algılanamadı.').toString();
        _toast(err, error: true);
      }
    } catch (e) {
      _toast('Ses girişi hatası: $e', error: true);
    } finally {
      if (mounted) {
        setState(() {
          _listening = false;
          _statusHint = null;
        });
      }
    }
  }

  String _formatTime(dynamic raw) {
    final dt = DateTime.tryParse(raw?.toString() ?? '');
    if (dt == null) return '';
    final local = dt.toLocal();
    return '${local.hour.toString().padLeft(2, '0')}:${local.minute.toString().padLeft(2, '0')}';
  }

  String _actionLabel(Map<String, dynamic> action) {
    final tool = (action['tool'] ?? action['type'] ?? action['action'] ?? '').toString().toLowerCase();
    final rawLabel = (action['label'] ?? '').toString().trim();
    if (rawLabel.isNotEmpty) return rawLabel;
    if (tool.contains('spotify')) return 'Spotify';
    if (tool.contains('obsidian')) return 'Obsidian';
    if (tool.contains('fact') || tool.contains('opinion') || tool.contains('memory')) return 'Hafıza';
    if (tool.contains('expense') || tool.contains('harcama')) return 'Harcama';
    if (tool.contains('screen') || tool.contains('ekran')) return 'Ekran';
    if (tool.contains('launch') || tool.contains('app')) return 'Uygulama';
    if (tool.contains('light') || tool.contains('tuya')) return 'Işık';
    if (tool.contains('research')) return 'Araştırma';
    if (tool.contains('blog')) return 'Blog';
    if (tool.contains('health') || tool.contains('heart')) return 'Nabız';
    return tool.isEmpty ? 'Araç' : tool;
  }

  @override
  Widget build(BuildContext context) {
    return Column(
      children: [
        // Üst sıcak karşılama şeridi (şeffaf arka planlı Gece Lena portresi)
        Padding(
          padding: const EdgeInsets.fromLTRB(16, 14, 16, 8),
          child: LabPanel(
            padding: const EdgeInsets.symmetric(horizontal: 14, vertical: 10),
            child: Row(
              children: [
                Container(
                  width: 52,
                  height: 52,
                  decoration: BoxDecoration(
                    color: CrimsonColors.surface1,
                    borderRadius: BorderRadius.circular(6),
                    border: Border.all(
                      color: CrimsonColors.crimson.withValues(alpha: 0.65),
                      width: 1,
                    ),
                  ),
                  clipBehavior: Clip.antiAlias,
                  child: Image.asset(
                    'assets/images/gece_lena_avatar.png',
                    fit: BoxFit.cover,
                    alignment: Alignment.topCenter,
                    errorBuilder: (_, _, _) => const Icon(
                      Icons.auto_awesome_outlined,
                      color: CrimsonColors.crimson,
                      size: 20,
                    ),
                  ),
                ),
                const SizedBox(width: 12),
                Expanded(
                  child: Column(
                    crossAxisAlignment: CrossAxisAlignment.start,
                    children: [
                      const Text(
                        'Merhaba Nihat, dinliyorum',
                        style: CrimsonTextStyles.sectionTitle,
                      ),
                      const SizedBox(height: 2),
                      Text(
                        _statusHint ?? 'Sohbet, Obsidian, harcama, ekran ve cihaz kontrolü tek yerde.',
                        maxLines: 1,
                        overflow: TextOverflow.ellipsis,
                        style: CrimsonTextStyles.monoMuted,
                      ),
                    ],
                  ),
                ),
                if (_loadingHistory)
                  const SizedBox(
                    width: 16,
                    height: 16,
                    child: CircularProgressIndicator(
                      strokeWidth: 2,
                      color: CrimsonColors.crimson,
                    ),
                  )
                else
                  IconButton(
                    tooltip: 'Geçmişi yenile',
                    onPressed: _loadHistory,
                    icon: const Icon(Icons.refresh_rounded, size: 18),
                  ),
              ],
            ),
          ),
        ),
        // Mesaj akışı
        Expanded(
          child: _messages.isEmpty
              ? _buildEmptyState()
              : ListView.builder(
                  controller: _scrollCtrl,
                  padding: const EdgeInsets.fromLTRB(16, 6, 16, 10),
                  itemCount: _messages.length,
                  itemBuilder: (context, i) => _buildBubble(_messages[i]),
                ),
        ),
        // 4 hızlı öneri çipi
        SizedBox(
          height: 40,
          child: ListView.separated(
            scrollDirection: Axis.horizontal,
            padding: const EdgeInsets.symmetric(horizontal: 16),
            itemCount: _quickPrompts.length,
            separatorBuilder: (_, _) => const SizedBox(width: 8),
            itemBuilder: (context, i) {
              final q = _quickPrompts[i];
              return ActionChip(
                avatar: Icon(q.icon, size: 14, color: CrimsonColors.crimson),
                label: Text(q.label),
                onPressed: _sending ? null : () => _sendMessage(q.label),
              );
            },
          ),
        ),
        const SizedBox(height: 8),
        // Alt giriş çubuğu
        Container(
          padding: const EdgeInsets.fromLTRB(14, 10, 14, 12),
          decoration: const BoxDecoration(
            color: CrimsonColors.surface1,
            border: Border(
              top: BorderSide(color: CrimsonColors.border, width: 1),
            ),
          ),
          child: Column(
            mainAxisSize: MainAxisSize.min,
            children: [
              Row(
                children: [
                  FilterChip(
                    selected: _speakReply,
                    onSelected: (v) => setState(() => _speakReply = v),
                    avatar: Icon(
                      _speakReply ? Icons.volume_up_rounded : Icons.volume_off_outlined,
                      size: 14,
                      color: _speakReply ? CrimsonColors.acid : CrimsonColors.textMuted,
                    ),
                    label: const Text('Sesli Yanıt (TTS)'),
                  ),
                  const SizedBox(width: 8),
                  FilterChip(
                    selected: _includeScreen,
                    onSelected: (v) => setState(() => _includeScreen = v),
                    avatar: Icon(
                      Icons.monitor_outlined,
                      size: 14,
                      color: _includeScreen ? CrimsonColors.cyan : CrimsonColors.textMuted,
                    ),
                    label: const Text('Ekranı Ekle'),
                  ),
                ],
              ),
              const SizedBox(height: 8),
              Row(
                children: [
                  IconButton.filled(
                    tooltip: (!kIsWeb && Platform.isAndroid)
                        ? 'Türkçe dikte (tr-TR)'
                        : 'PC mikrofonundan dikte (5 sn)',
                    onPressed: (_listening || _sending) ? null : _startVoiceInput,
                    style: IconButton.styleFrom(
                      backgroundColor: _listening
                          ? CrimsonColors.crimson
                          : CrimsonColors.surface2,
                      foregroundColor: _listening
                          ? CrimsonColors.canvas
                          : CrimsonColors.acid,
                      side: BorderSide(
                        color: _listening ? CrimsonColors.crimson : CrimsonColors.border,
                        width: 1,
                      ),
                      shape: RoundedRectangleBorder(
                        borderRadius: BorderRadius.circular(4),
                      ),
                      minimumSize: const Size(44, 44),
                    ),
                    icon: _listening
                        ? const SizedBox(
                            width: 16,
                            height: 16,
                            child: CircularProgressIndicator(
                              strokeWidth: 2,
                              color: CrimsonColors.canvas,
                            ),
                          )
                        : const Icon(Icons.mic_rounded, size: 20),
                  ),
                  const SizedBox(width: 8),
                  Expanded(
                    child: TextField(
                      controller: _inputCtrl,
                      onSubmitted: (_) => _sendMessage(),
                      decoration: const InputDecoration(
                        hintText: 'Gece Lena’ya yaz veya konuş...',
                      ),
                    ),
                  ),
                  const SizedBox(width: 8),
                  ElevatedButton.icon(
                    onPressed: _sending ? null : () => _sendMessage(),
                    style: ElevatedButton.styleFrom(
                      minimumSize: const Size(0, 44),
                    ),
                    icon: _sending
                        ? const SizedBox(
                            width: 14,
                            height: 14,
                            child: CircularProgressIndicator(
                              strokeWidth: 2,
                              color: CrimsonColors.canvas,
                            ),
                          )
                        : const Icon(Icons.send_rounded, size: 16),
                    label: const Text('Gönder'),
                  ),
                ],
              ),
            ],
          ),
        ),
      ],
    );
  }

  Widget _buildEmptyState() {
    return Center(
      child: SingleChildScrollView(
        padding: const EdgeInsets.all(24),
        child: ConstrainedBox(
          constraints: const BoxConstraints(maxWidth: 460),
          child: Column(
            mainAxisSize: MainAxisSize.min,
            children: [
              Container(
                width: 144,
                height: 144,
                decoration: BoxDecoration(
                  color: CrimsonColors.surface1,
                  borderRadius: BorderRadius.circular(10),
                  border: Border.all(
                    color: CrimsonColors.crimson.withValues(alpha: 0.65),
                    width: 1,
                  ),
                ),
                clipBehavior: Clip.antiAlias,
                child: Image.asset(
                  'assets/images/gece_lena_avatar.png',
                  fit: BoxFit.contain,
                  alignment: Alignment.bottomCenter,
                  errorBuilder: (_, _, _) => const Icon(
                    Icons.chat_bubble_outline_rounded,
                    size: 40,
                    color: CrimsonColors.crimson,
                  ),
                ),
              ),
              const SizedBox(height: 14),
              const Text(
                'Merhaba Nihat, buradayım — ne yapalım?',
                textAlign: TextAlign.center,
                style: CrimsonTextStyles.sectionTitle,
              ),
              const SizedBox(height: 6),
              const Text(
                'Aşağıdaki önerilere dokunabilir, yazabilir ya da mikrofonla doğrudan Türkçe komut verebilirsin.',
                textAlign: TextAlign.center,
                style: CrimsonTextStyles.muted,
              ),
            ],
          ),
        ),
      ),
    );
  }

  Widget _buildBubble(Map<String, dynamic> msg) {
    final isUser = (msg['role'] ?? 'user').toString() == 'user';
    final isError = msg['is_error'] == true;
    final content = (msg['content'] ?? '').toString();
    final timeStr = _formatTime(msg['created_at']);
    final rawActions = msg['actions'];
    final actions = rawActions is List
        ? rawActions.whereType<Map>().map((e) => Map<String, dynamic>.from(e)).toList()
        : const <Map<String, dynamic>>[];
    final obsidianHits = (msg['obsidian_hits'] as num?)?.toInt() ?? 0;

    final bubble = Container(
      margin: const EdgeInsets.only(bottom: 10),
      padding: const EdgeInsets.fromLTRB(13, 10, 13, 10),
      decoration: BoxDecoration(
        color: isUser ? CrimsonColors.surface2 : CrimsonColors.surface1,
        borderRadius: BorderRadius.circular(6),
        border: Border.all(
          color: isError
              ? CrimsonColors.crimson
              : (isUser
                  ? CrimsonColors.border
                  : CrimsonColors.crimson.withValues(alpha: 0.4)),
          width: 1,
        ),
      ),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Row(
            mainAxisSize: MainAxisSize.min,
            children: [
              Text(
                isUser ? 'NİHAT' : 'GECE LENA',
                style: CrimsonTextStyles.eyebrow.copyWith(
                  color: isUser ? CrimsonColors.textMuted : CrimsonColors.crimson,
                ),
              ),
              if (timeStr.isNotEmpty) ...[
                const SizedBox(width: 8),
                Text(timeStr, style: CrimsonTextStyles.monoMuted),
              ],
            ],
          ),
          const SizedBox(height: 5),
          SelectableText(
            content,
            style: CrimsonTextStyles.body,
          ),
          if (!isUser && (actions.isNotEmpty || obsidianHits > 0)) ...[
            const SizedBox(height: 8),
            Wrap(
              spacing: 6,
              runSpacing: 6,
              children: [
                for (final a in actions)
                  StatusPill(
                    label: _actionLabel(a),
                    color: CrimsonColors.acid,
                    showDot: false,
                  ),
                if (obsidianHits > 0)
                  StatusPill(
                    label: 'Obsidian ($obsidianHits)',
                    color: CrimsonColors.cyan,
                    showDot: false,
                  ),
              ],
            ),
          ],
        ],
      ),
    );

    if (isUser) {
      return Align(
        alignment: Alignment.centerRight,
        child: ConstrainedBox(
          constraints: const BoxConstraints(maxWidth: 680),
          child: bubble,
        ),
      );
    }

    return Align(
      alignment: Alignment.centerLeft,
      child: ConstrainedBox(
        constraints: const BoxConstraints(maxWidth: 718),
        child: Row(
          crossAxisAlignment: CrossAxisAlignment.start,
          mainAxisSize: MainAxisSize.min,
          children: [
            Container(
              width: 30,
              height: 30,
              margin: const EdgeInsets.only(right: 8, top: 2),
              decoration: BoxDecoration(
                color: CrimsonColors.surface1,
                shape: BoxShape.circle,
                border: Border.all(
                  color: CrimsonColors.crimson.withValues(alpha: 0.55),
                  width: 1,
                ),
              ),
              clipBehavior: Clip.antiAlias,
              child: Image.asset(
                'assets/images/gece_lena_avatar.png',
                fit: BoxFit.cover,
                alignment: Alignment.topCenter,
                errorBuilder: (_, _, _) => const Icon(
                  Icons.auto_awesome_outlined,
                  size: 14,
                  color: CrimsonColors.crimson,
                ),
              ),
            ),
            Flexible(child: bubble),
          ],
        ),
      ),
    );
  }
}
