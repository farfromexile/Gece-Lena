import 'dart:async';
import 'dart:convert';
import 'dart:io' show Platform;
import 'package:flutter/foundation.dart';
import 'package:http/http.dart' as http;
import 'package:shared_preferences/shared_preferences.dart';
import 'package:web_socket_channel/web_socket_channel.dart';

class ApiException implements Exception {
  ApiException(this.message, {this.statusCode});
  final String message;
  final int? statusCode;

  @override
  String toString() =>
      statusCode != null ? 'HTTP $statusCode: $message' : message;
}

class LiveEventItem {
  LiveEventItem({
    required this.timestamp,
    required this.type,
    required this.source,
    required this.summary,
  });

  final DateTime timestamp;
  final String type;
  final String source;
  final String summary;

  String get formattedTime {
    final h = timestamp.hour.toString().padLeft(2, '0');
    final m = timestamp.minute.toString().padLeft(2, '0');
    final s = timestamp.second.toString().padLeft(2, '0');
    return '$h:$m:$s';
  }
}

class GeceLenaApiClient extends ChangeNotifier {
  GeceLenaApiClient({http.Client? httpClient, bool autoInit = true})
      : _http = httpClient ?? http.Client() {
    if (autoInit) {
      unawaited(initialize());
    }
  }

  static const _prefBaseUrl = 'gece_lena_base_url';
  static const _prefToken = 'gece_lena_bearer_token';
  static const defaultWindowsUrl = 'http://127.0.0.1:8787';
  static const defaultAndroidUrl = 'http://192.168.1.238:8787';
  static const defaultAndroidToken = 'gece-lena-dev-token';

  final http.Client _http;

  String _baseUrl = _defaultBaseUrl();
  String _token = _defaultToken();
  bool _initialized = false;
  bool _apiReachable = false;
  bool _wsConnected = false;
  String? _lastError;
  String _greetingText = 'Merhaba Nihat, hazırım';
  List<String> _wakeWords = const ['Gece', 'Lena', 'Gece Lena'];

  WebSocketChannel? _wsChannel;
  StreamSubscription<dynamic>? _wsSub;
  Timer? _reconnectTimer;
  Timer? _pollTimer;
  bool _disposed = false;

  // Canlı önbellek (sıfır mock veri — sunucu yanıt vermezse null/boş kalır)
  Map<String, dynamic>? latestStats;
  Map<String, dynamic>? latestHeartRate;
  Map<String, dynamic>? expenseSummary;
  List<Map<String, dynamic>> expenses = const [];
  List<Map<String, dynamic>> facts = const [];
  List<Map<String, dynamic>> researchReports = const [];
  final List<LiveEventItem> events = [];

  String get baseUrl => _baseUrl;
  String get token => _token;
  bool get hasToken => _token.trim().isNotEmpty;
  bool get initialized => _initialized;
  bool get apiReachable => _apiReachable;
  bool get wsConnected => _wsConnected;
  String? get lastError => _lastError;
  String get greetingText => _greetingText;
  List<String> get wakeWords => _wakeWords;

  static String _defaultBaseUrl() {
    if (!kIsWeb && Platform.isWindows) {
      return defaultWindowsUrl;
    }
    return defaultAndroidUrl;
  }

  static String _defaultToken() {
    if (!kIsWeb && Platform.isWindows) {
      return '';
    }
    return defaultAndroidToken;
  }

  String _normalizeUrl(String raw) {
    var trimmed = raw.trim();
    if (trimmed.isEmpty) return _defaultBaseUrl();
    if (!trimmed.startsWith('http://') && !trimmed.startsWith('https://')) {
      trimmed = 'http://$trimmed';
    }
    while (trimmed.endsWith('/')) {
      trimmed = trimmed.substring(0, trimmed.length - 1);
    }
    return trimmed;
  }

  Uri _uri(String path, [Map<String, String>? query]) {
    final normalizedPath = path.startsWith('/') ? path : '/$path';
    final parsed = Uri.parse('$_baseUrl$normalizedPath');
    if (query == null || query.isEmpty) return parsed;
    return parsed.replace(queryParameters: query);
  }

  Map<String, String> _headers({bool jsonBody = false}) {
    final h = <String, String>{};
    if (jsonBody) {
      h['Content-Type'] = 'application/json; charset=utf-8';
    }
    if (_token.trim().isNotEmpty) {
      h['Authorization'] = 'Bearer ${_token.trim()}';
    }
    return h;
  }

  Future<void> initialize() async {
    try {
      final prefs = await SharedPreferences.getInstance();
      final savedUrl = prefs.getString(_prefBaseUrl);
      final savedToken = prefs.getString(_prefToken);
      if (savedUrl != null && savedUrl.trim().isNotEmpty) {
        _baseUrl = _normalizeUrl(savedUrl);
      }
      if (savedToken != null && savedToken.trim().isNotEmpty) {
        _token = savedToken.trim();
      }
    } catch (_) {
      // SharedPreferences test/izole ortamda erişilemezse varsayılanlarla devam et.
    }

    // Windows yerel loopback'te token yoksa veya yerel bağlantıysa otomatik bootstrap dene
    if (!kIsWeb && Platform.isWindows && _isLoopback(_baseUrl)) {
      await tryUiBootstrap(silent: true);
    }

    _initialized = true;
    notifyListeners();

    await refreshDashboard();
    connectWebSocket();
    _startPolling();
  }

  bool _isLoopback(String url) {
    final lower = url.toLowerCase();
    return lower.contains('127.0.0.1') || lower.contains('localhost');
  }

  void _startPolling() {
    _pollTimer?.cancel();
    _pollTimer = Timer.periodic(const Duration(seconds: 6), (_) {
      if (!_disposed) {
        unawaited(refreshTelemetryOnly());
      }
    });
  }

  Future<void> updateConnectionSettings({
    required String newBaseUrl,
    required String newToken,
  }) async {
    _baseUrl = _normalizeUrl(newBaseUrl);
    _token = newToken.trim();
    try {
      final prefs = await SharedPreferences.getInstance();
      await prefs.setString(_prefBaseUrl, _baseUrl);
      await prefs.setString(_prefToken, _token);
    } catch (_) {}

    if (_token.isEmpty && !kIsWeb && Platform.isWindows && _isLoopback(_baseUrl)) {
      await tryUiBootstrap(silent: true);
    }

    _disconnectWebSocket();
    notifyListeners();
    await refreshDashboard();
    connectWebSocket();
  }

  /// Windows yerel loopback üzerinde `/api/config/ui-bootstrap` ucundan token çeker.
  Future<bool> tryUiBootstrap({bool silent = false}) async {
    try {
      final res = await _http
          .get(_uri('/api/config/ui-bootstrap'))
          .timeout(const Duration(seconds: 4));
      if (res.statusCode == 200) {
        final data = _decodeJsonMap(res.body);
        final tok = (data['token'] ?? '').toString().trim();
        if (tok.isNotEmpty) {
          _token = tok;
          try {
            final prefs = await SharedPreferences.getInstance();
            await prefs.setString(_prefToken, _token);
          } catch (_) {}
        }
        final persona = data['persona'];
        if (persona is Map) {
          final greeting = persona['greeting']?.toString().trim();
          if (greeting != null && greeting.isNotEmpty) {
            _greetingText = greeting;
          }
        }
        final words = data['wake_words'];
        if (words is List && words.isNotEmpty) {
          _wakeWords = words
              .map((w) => _capitalize(w.toString()))
              .where((w) => w.isNotEmpty)
              .toList();
        }
        _apiReachable = true;
        _lastError = null;
        _pushEvent('auth.bootstrap', 'windows', 'Yerel oturum tokenı alındı');
        notifyListeners();
        return true;
      }
      if (!silent) {
        _lastError = 'ui-bootstrap reddedildi (HTTP ${res.statusCode})';
        notifyListeners();
      }
      return false;
    } catch (e) {
      if (!silent) {
        _lastError = 'Yerel sunucuya ulaşılamadı: $e';
        notifyListeners();
      }
      return false;
    }
  }

  Future<Map<String, dynamic>> checkHealthz() async {
    final res = await _http
        .get(_uri('/healthz'))
        .timeout(const Duration(seconds: 5));
    if (res.statusCode != 200) {
      throw ApiException('Sağlık kontrolü başarısız', statusCode: res.statusCode);
    }
    return _decodeJsonMap(res.body);
  }

  void connectWebSocket() {
    if (_disposed || _token.trim().isEmpty) return;
    _disconnectWebSocket();

    try {
      final parsed = Uri.parse(_baseUrl);
      final wsScheme = parsed.scheme == 'https' ? 'wss' : 'ws';
      final wsUri = parsed.replace(
        scheme: wsScheme,
        path: '/ws',
        queryParameters: {'token': _token.trim()},
      );

      final channel = WebSocketChannel.connect(wsUri);
      _wsChannel = channel;
      _wsSub = channel.stream.listen(
        (raw) {
          if (!_wsConnected) {
            _wsConnected = true;
            notifyListeners();
          }
          _handleWsMessage(raw);
        },
        onError: (_) {
          _wsConnected = false;
          notifyListeners();
          _scheduleReconnect();
        },
        onDone: () {
          _wsConnected = false;
          notifyListeners();
          _scheduleReconnect();
        },
        cancelOnError: true,
      );
    } catch (_) {
      _wsConnected = false;
      notifyListeners();
      _scheduleReconnect();
    }
  }

  void _scheduleReconnect() {
    if (_disposed) return;
    _reconnectTimer?.cancel();
    _reconnectTimer = Timer(const Duration(seconds: 4), () {
      if (!_disposed && _token.trim().isNotEmpty) {
        connectWebSocket();
      }
    });
  }

  void _disconnectWebSocket() {
    _reconnectTimer?.cancel();
    _wsSub?.cancel();
    _wsSub = null;
    _wsChannel?.sink.close();
    _wsChannel = null;
    _wsConnected = false;
  }

  void _handleWsMessage(dynamic raw) {
    try {
      final decoded = jsonDecode(raw.toString());
      if (decoded is! Map) return;
      final map = Map<String, dynamic>.from(decoded);
      final type = (map['type'] ?? 'event').toString();
      final source = (map['source'] ?? 'ws').toString();
      final payload = map['payload'];

      String summary = type;
      if (type == 'ws.connected') {
        _wsConnected = true;
        summary = 'Canlı WebSocket akışı bağlandı';
      } else if (type == 'health.heart_rate' && payload is Map) {
        final bpm = payload['bpm'];
        summary = 'Watch8 nabız güncellendi: $bpm BPM';
        latestHeartRate = {'ok': true, 'latest': Map<String, dynamic>.from(payload)};
      } else if (type == 'expense.added' && payload is Map) {
        summary =
            'Harcama eklendi: ${payload['merchant'] ?? ''} ${payload['amount'] ?? ''} ${payload['currency'] ?? ''}';
        unawaited(loadExpensesAndSummary());
      } else if (type == 'memory.fact_set' || type == 'memory.opinion_changed') {
        summary = type == 'memory.opinion_changed'
            ? 'Fikir değişikliği kaydedildi'
            : 'Aktif gerçek güncellendi';
        unawaited(loadFacts());
      } else if (type == 'research.updated' || type == 'research.queued') {
        summary = 'Araştırma durumu güncellendi';
        unawaited(loadResearchReports());
      } else if (payload is Map && payload.isNotEmpty) {
        final msg = payload['message'] ?? payload['topic'] ?? payload['app_name'];
        summary = msg != null ? '$type · $msg' : type;
      }

      _pushEvent(type, source, summary);
      notifyListeners();
    } catch (_) {
      // Hatalı tek bir olay akışı bozmaz.
    }
  }

  void _pushEvent(String type, String source, String summary) {
    events.insert(
      0,
      LiveEventItem(
        timestamp: DateTime.now(),
        type: type,
        source: source,
        summary: summary,
      ),
    );
    if (events.length > 60) {
      events.removeRange(60, events.length);
    }
  }

  Future<Map<String, dynamic>> _getJson(
    String path, {
    Map<String, String>? query,
    Duration timeout = const Duration(seconds: 8),
  }) async {
    final res = await _http
        .get(_uri(path, query), headers: _headers())
        .timeout(timeout);
    return _processResponse(res);
  }

  Future<Map<String, dynamic>> _postJson(
    String path,
    Map<String, dynamic> body, {
    Duration timeout = const Duration(seconds: 20),
  }) async {
    final res = await _http
        .post(
          _uri(path),
          headers: _headers(jsonBody: true),
          body: jsonEncode(body),
        )
        .timeout(timeout);
    return _processResponse(res);
  }

  Map<String, dynamic> _processResponse(http.Response res) {
    final map = _decodeJsonMap(res.body);
    if (res.statusCode >= 200 && res.statusCode < 300) {
      _apiReachable = true;
      _lastError = null;
      return map;
    }
    final detail = map['detail'] ?? map['error'] ?? res.reasonPhrase ?? 'Hata';
    throw ApiException(detail.toString(), statusCode: res.statusCode);
  }

  Map<String, dynamic> _decodeJsonMap(String body) {
    if (body.trim().isEmpty) return <String, dynamic>{};
    try {
      final decoded = jsonDecode(body);
      if (decoded is Map) {
        return Map<String, dynamic>.from(decoded);
      }
      return <String, dynamic>{'data': decoded};
    } catch (_) {
      return <String, dynamic>{'raw': body};
    }
  }

  // === Toplu Yükleyiciler ===
  Future<void> refreshTelemetryOnly() async {
    if (_token.trim().isEmpty) return;
    try {
      final results = await Future.wait([
        _getJson('/api/stats'),
        _getJson('/api/health/heart-rate/latest'),
      ]);
      latestStats = results[0];
      latestHeartRate = results[1];
      _apiReachable = true;
      _lastError = null;
      notifyListeners();
    } catch (e) {
      _apiReachable = false;
      _lastError = e.toString();
      notifyListeners();
    }
  }

  Future<void> refreshDashboard() async {
    if (_token.trim().isEmpty) {
      try {
        await checkHealthz();
        _apiReachable = true;
        _lastError = 'Sunucu açık ancak Bearer token girilmedi.';
      } catch (e) {
        _apiReachable = false;
        _lastError = 'Sunucuya bağlanılamadı: $e';
      }
      notifyListeners();
      return;
    }

    await Future.wait([
      refreshTelemetryOnly(),
      loadExpensesAndSummary(),
      loadFacts(),
      loadResearchReports(),
    ]);
  }

  Future<void> loadExpensesAndSummary({String period = 'month'}) async {
    if (_token.trim().isEmpty) return;
    try {
      final results = await Future.wait([
        _getJson('/api/expenses/summary', query: {'period': period}),
        _getJson('/api/expenses', query: {'limit': '50'}),
      ]);
      expenseSummary = results[0]['summary'] is Map
          ? Map<String, dynamic>.from(results[0]['summary'] as Map)
          : null;
      final list = results[1]['expenses'];
      expenses = list is List
          ? list.whereType<Map>().map((e) => Map<String, dynamic>.from(e)).toList()
          : const [];
      notifyListeners();
    } catch (e) {
      _lastError = e.toString();
      notifyListeners();
    }
  }

  Future<void> loadFacts({String? subject}) async {
    if (_token.trim().isEmpty) return;
    try {
      final res = await _getJson(
        '/api/memory/facts',
        query: (subject != null && subject.trim().isNotEmpty)
            ? {'subject': subject.trim()}
            : null,
      );
      final list = res['facts'];
      facts = list is List
          ? list.whereType<Map>().map((e) => Map<String, dynamic>.from(e)).toList()
          : const [];
      notifyListeners();
    } catch (e) {
      _lastError = e.toString();
      notifyListeners();
    }
  }

  Future<void> loadResearchReports() async {
    if (_token.trim().isEmpty) return;
    try {
      final res = await _getJson('/api/research', query: {'limit': '30'});
      final list = res['reports'];
      researchReports = list is List
          ? list.whereType<Map>().map((e) => Map<String, dynamic>.from(e)).toList()
          : const [];
      notifyListeners();
    } catch (e) {
      _lastError = e.toString();
      notifyListeners();
    }
  }

  // === Komut Uçları ===
  Future<Map<String, dynamic>> launchApp({
    required String appName,
    String? query,
    bool dryRun = false,
  }) async {
    final res = await _postJson('/api/commands/launch', {
      'app_name': appName,
      if (query != null && query.trim().isNotEmpty) 'query': query.trim(),
      'dry_run': dryRun,
    });
    _pushEvent('command.launch', 'ui', '$appName başlatma komutu (${dryRun ? "dry-run" : "canlı"})');
    notifyListeners();
    return res;
  }

  Future<Map<String, dynamic>> controlLight({
    required String action,
    bool? on,
    int? level,
    int? r,
    int? g,
    int? b,
  }) async {
    final res = await _postJson('/api/commands/light', {
      'action': action,
      'on': ?on,
      'level': ?level,
      'r': ?r,
      'g': ?g,
      'b': ?b,
    });
    _pushEvent('command.light', 'ui', 'Akıllı ışık: $action');
    notifyListeners();
    return res;
  }

  Future<Map<String, dynamic>> controlSpotify({
    required String action,
    String? query,
    int? volume,
  }) async {
    final res = await _postJson('/api/commands/spotify', {
      'action': action,
      if (query != null && query.trim().isNotEmpty) 'query': query.trim(),
      'volume': ?volume,
    });
    _pushEvent('command.spotify', 'ui', 'Spotify: $action');
    notifyListeners();
    return res;
  }

  Future<Map<String, dynamic>> runBlogCommand({
    required String action,
    String? title,
    String? body,
    String? category,
    String? repoPath,
    bool publish = false,
  }) async {
    final res = await _postJson('/api/commands/blog', {
      'action': action,
      if (title != null && title.trim().isNotEmpty) 'title': title.trim(),
      if (body != null && body.trim().isNotEmpty) 'body': body.trim(),
      if (category != null && category.trim().isNotEmpty) 'category': category.trim(),
      if (repoPath != null && repoPath.trim().isNotEmpty) 'repo_path': repoPath.trim(),
      'publish': publish,
    });
    _pushEvent('command.blog', 'ui', 'Exile Blog MCP: $action');
    notifyListeners();
    return res;
  }

  Future<Map<String, dynamic>> runAdbCommand({
    required String action,
    String? package,
    String? text,
    String? serial,
  }) async {
    final res = await _postJson('/api/commands/adb', {
      'action': action,
      if (package != null && package.trim().isNotEmpty) 'package': package.trim(),
      if (text != null && text.trim().isNotEmpty) 'text': text.trim(),
      if (serial != null && serial.trim().isNotEmpty) 'serial': serial.trim(),
    });
    _pushEvent('command.adb', 'ui', 'ADB: $action');
    notifyListeners();
    return res;
  }

  // === Ekran & Analiz ===
  Future<({Uint8List bytes, String mimeType, int sizeBytes})> captureScreen({
    String format = 'jpeg',
    int quality = 80,
    int maxWidth = 1600,
  }) async {
    final res = await _getJson(
      '/api/screen/capture',
      query: {
        'format': format,
        'quality': quality.toString(),
        'max_width': maxWidth.toString(),
      },
      timeout: const Duration(seconds: 20),
    );
    final b64 = (res['image_base64'] ?? '').toString();
    if (b64.isEmpty) {
      throw ApiException('Ekran görüntüsü verisi boş döndü.');
    }
    final bytes = base64Decode(b64);
    _pushEvent('screen.captured', 'ui', 'Anlık ekran görüntüsü alındı (${(bytes.length / 1024).toStringAsFixed(0)} KB)');
    notifyListeners();
    return (
      bytes: bytes,
      mimeType: (res['mime_type'] ?? 'image/jpeg').toString(),
      sizeBytes: bytes.length,
    );
  }

  Future<Map<String, dynamic>> analyzeScreen({
    required String question,
    Uint8List? existingBytes,
    String mimeType = 'image/jpeg',
  }) async {
    final payload = <String, dynamic>{
      'question': question.trim().isEmpty
          ? 'Ekranda ne var? Kısa ve net özetle.'
          : question.trim(),
      if (existingBytes != null) 'image_base64': base64Encode(existingBytes),
      if (existingBytes != null) 'mime_type': mimeType,
    };
    final res = await _postJson(
      '/api/screen/analyze',
      payload,
      timeout: const Duration(seconds: 40),
    );
    _pushEvent('screen.analyzed', 'ui', 'Ekran analizi tamamlandı');
    notifyListeners();
    return res;
  }

  // === Hafıza & Obsidian ===
  Future<Map<String, dynamic>> addFact({
    required String subject,
    required String key,
    required String value,
    String? reason,
  }) async {
    final res = await _postJson('/api/memory/facts', {
      'subject': subject.trim(),
      'key': key.trim(),
      'value': value.trim(),
      'source': 'flutter-ui',
      if (reason != null && reason.trim().isNotEmpty) 'reason': reason.trim(),
    });
    await loadFacts();
    return res;
  }

  Future<Map<String, dynamic>> applyOpinionChange({
    required String subject,
    required String key,
    required String newValue,
    String? reason,
  }) async {
    final res = await _postJson('/api/memory/opinion-change', {
      'subject': subject.trim(),
      'key': key.trim(),
      'new_value': newValue.trim(),
      'source': 'flutter-ui',
      if (reason != null && reason.trim().isNotEmpty) 'reason': reason.trim(),
    });
    await loadFacts();
    return res;
  }

  Future<Map<String, dynamic>> searchMemory(String query) async {
    return _getJson('/api/memory/search', query: {'q': query.trim(), 'limit': '20'});
  }

  /// Obsidian kasasını salt-okunur olarak yeniden indeksler.
  Future<Map<String, dynamic>> syncObsidian() async {
    final res = await _postJson(
      '/api/memory/obsidian/sync',
      const {},
      timeout: const Duration(seconds: 60),
    );
    _pushEvent(
      'memory.obsidian_sync',
      'ui',
      'Obsidian senkronu: ${res['total'] ?? res['indexed'] ?? 0} not',
    );
    notifyListeners();
    return res;
  }

  // === Ses / Dikte (RTX 3060 Faster-Whisper + Windows TTS) ===
  Future<Map<String, dynamic>> getVoiceStatus() async {
    return _getJson('/api/voice/status', timeout: const Duration(seconds: 8));
  }

  Future<Map<String, dynamic>> recordDictation({
    int durationSeconds = 5,
    String language = 'tr',
  }) async {
    final res = await _postJson(
      '/api/voice/record',
      {
        'duration_seconds': durationSeconds,
        'language': language,
      },
      timeout: Duration(seconds: durationSeconds + 60),
    );
    _pushEvent('voice.dictation', 'ui', 'Türkçe dikte tamamlandı');
    notifyListeners();
    return res;
  }

  Future<Map<String, dynamic>> speakText(String text) async {
    final res = await _postJson(
      '/api/voice/speak',
      {'text': text.trim()},
      timeout: const Duration(seconds: 20),
    );
    _pushEvent('voice.tts', 'ui', 'Sesli okuma (TTS) gönderildi');
    notifyListeners();
    return res;
  }

  // === Gece Lena Akıllı Sohbet Beyni ===
  Future<Map<String, dynamic>> sendChat({
    required String message,
    bool speakReply = false,
    bool includeScreen = false,
    String? source,
  }) async {
    final resolvedSource = source ??
        ((!kIsWeb && Platform.isWindows) ? 'desktop' : 'android');
    final res = await _postJson(
      '/api/chat',
      {
        'message': message.trim(),
        'speak_reply': speakReply,
        'include_screen': includeScreen,
        'source': resolvedSource,
      },
      timeout: const Duration(seconds: 60),
    );
    _pushEvent('chat.reply', resolvedSource, 'Gece Lena yanıtladı');
    notifyListeners();
    return res;
  }

  Future<List<Map<String, dynamic>>> getChatHistory({int limit = 50}) async {
    final res = await _getJson(
      '/api/chat/history',
      query: {'limit': limit.toString()},
      timeout: const Duration(seconds: 12),
    );
    final list = res['messages'];
    if (list is List) {
      return list
          .whereType<Map>()
          .map((e) => Map<String, dynamic>.from(e))
          .toList();
    }
    return const [];
  }

  // === Harcama & Dekont ===
  Future<Map<String, dynamic>> addExpenseText(String text) async {
    final res = await _postJson('/api/expenses', {'text': text.trim()});
    await loadExpensesAndSummary();
    return res;
  }

  Future<Map<String, dynamic>> uploadReceiptBytes({
    required Uint8List bytes,
    required String fileName,
    String? note,
  }) async {
    final req = http.MultipartRequest('POST', _uri('/api/expenses'));
    if (_token.trim().isNotEmpty) {
      req.headers['Authorization'] = 'Bearer ${_token.trim()}';
    }
    if (note != null && note.trim().isNotEmpty) {
      req.fields['note'] = note.trim();
      req.fields['text'] = note.trim();
    }
    req.files.add(
      http.MultipartFile.fromBytes('file', bytes, filename: fileName),
    );
    final streamed = await req.send().timeout(const Duration(seconds: 40));
    final res = await http.Response.fromStream(streamed);
    final data = _processResponse(res);
    _pushEvent('expense.receipt', 'ui', 'Dekont yüklendi: $fileName');
    await loadExpensesAndSummary();
    return data;
  }

  // === Araştırma ===
  Future<Map<String, dynamic>> createResearch({
    required String topic,
    String? context,
  }) async {
    final res = await _postJson('/api/research', {
      'topic': topic.trim(),
      if (context != null && context.trim().isNotEmpty) 'context': context.trim(),
    });
    await loadResearchReports();
    return res;
  }

  static String _capitalize(String s) {
    final trimmed = s.trim();
    if (trimmed.isEmpty) return '';
    return trimmed
        .split(' ')
        .map((w) => w.isEmpty ? '' : '${w[0].toUpperCase()}${w.substring(1)}')
        .join(' ');
  }

  @override
  void dispose() {
    _disposed = true;
    _pollTimer?.cancel();
    _disconnectWebSocket();
    _http.close();
    super.dispose();
  }
}
