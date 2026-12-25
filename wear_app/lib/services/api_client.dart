import 'dart:async';
import 'dart:convert';

import 'package:http/http.dart' as http;

import '../models/wear_models.dart';

/// Gece Lena FastAPI çekirdeği için HTTP istemcisi.
class GeceLenaApiClient {
  GeceLenaApiClient({
    http.Client? httpClient,
    this.timeout = const Duration(seconds: 6),
  }) : _http = httpClient ?? http.Client();

  final http.Client _http;
  final Duration timeout;

  Map<String, String> _headers(String token) => {
        'Authorization': 'Bearer ${token.trim()}',
        'Content-Type': 'application/json',
        'Accept': 'application/json',
      };

  Uri? _buildUri(WearSettings settings, String path) {
    final base = settings.normalizedBaseUrl;
    if (base.isEmpty) return null;
    final cleanPath = path.startsWith('/') ? path : '/$path';
    return Uri.tryParse('$base$cleanPath');
  }

  String _extractError(http.Response response, String fallback) {
    try {
      final decoded = jsonDecode(response.body);
      if (decoded is Map) {
        final detail = decoded['detail'] ?? decoded['error'] ?? decoded['message'];
        if (detail != null && detail.toString().trim().isNotEmpty) {
          return detail.toString().trim();
        }
      }
    } catch (_) {}
    if (response.statusCode == 401 || response.statusCode == 403) {
      return 'Yetkisiz (token hatalı).';
    }
    return '$fallback (HTTP ${response.statusCode})';
  }

  Future<ActionResult> checkHealth(WearSettings settings) async {
    final uri = _buildUri(settings, '/healthz');
    if (uri == null) {
      return const ActionResult(ok: false, message: 'Geçersiz PC adresi.');
    }
    try {
      final res = await _http.get(uri).timeout(timeout);
      if (res.statusCode == 200) {
        return const ActionResult(ok: true, message: 'PC çevrimiçi');
      }
      return ActionResult(
        ok: false,
        message: 'PC yanıtı hatalı (${res.statusCode})',
      );
    } on TimeoutException {
      return const ActionResult(ok: false, message: 'PC zaman aşımı');
    } catch (_) {
      return const ActionResult(ok: false, message: 'PC erişilemiyor');
    }
  }

  Future<ActionResult> sendHeartRate(
    WearSettings settings, {
    required int bpm,
    String sourceDevice = 'watch8-classic',
    DateTime? recordedAt,
  }) async {
    if (!settings.isConfigured) {
      return const ActionResult(
        ok: false,
        message: 'Önce PC IP ve token girin.',
      );
    }
    final uri = _buildUri(settings, '/api/health/heart-rate');
    if (uri == null) {
      return const ActionResult(ok: false, message: 'Geçersiz PC adresi.');
    }

    try {
      final res = await _http
          .post(
            uri,
            headers: _headers(settings.token),
            body: jsonEncode({
              'bpm': bpm,
              'source_device': sourceDevice,
              'recorded_at': (recordedAt ?? DateTime.now().toUtc()).toIso8601String(),
            }),
          )
          .timeout(timeout);
      if (res.statusCode >= 200 && res.statusCode < 300) {
        return ActionResult(ok: true, message: '$bpm BPM PC\'ye gönderildi');
      }
      return ActionResult(
        ok: false,
        message: _extractError(res, 'Nabız gönderilemedi'),
      );
    } on TimeoutException {
      return const ActionResult(ok: false, message: 'Bağlantı zaman aşımı');
    } catch (_) {
      return const ActionResult(ok: false, message: 'PC\'ye ulaşılamadı');
    }
  }

  Future<PcTelemetry> fetchTelemetry(WearSettings settings) async {
    if (!settings.isConfigured) {
      return PcTelemetry.offline('Ayarlardan PC IP & token girin.');
    }
    final statsUri = _buildUri(settings, '/api/stats');
    final expenseUri = _buildUri(settings, '/api/expenses/summary?period=month');
    if (statsUri == null || expenseUri == null) {
      return PcTelemetry.offline('Geçersiz PC adresi.');
    }

    try {
      final headers = _headers(settings.token);
      final statsRes = await _http.get(statsUri, headers: headers).timeout(timeout);
      if (statsRes.statusCode != 200) {
        return PcTelemetry.offline(_extractError(statsRes, 'PC verisi alınamadı'));
      }
      final statsJson = jsonDecode(statsRes.body) as Map<String, dynamic>;

      Map<String, dynamic>? expenseJson;
      try {
        final expRes =
            await _http.get(expenseUri, headers: headers).timeout(timeout);
        if (expRes.statusCode == 200) {
          expenseJson = jsonDecode(expRes.body) as Map<String, dynamic>;
        }
      } catch (_) {
        // Harcama özeti başarısız olursa sistem istatistiğini yine de göster.
      }

      return PcTelemetry.fromApi(
        statsJson: statsJson,
        expenseJson: expenseJson,
      );
    } on TimeoutException {
      return PcTelemetry.offline('PC zaman aşımına uğradı.');
    } catch (_) {
      return PcTelemetry.offline('PC çevrimdışı veya ağ kapalı.');
    }
  }

  Future<ActionResult> toggleLight(WearSettings settings, {required bool on}) async {
    if (!settings.isConfigured) {
      return const ActionResult(ok: false, message: 'Ayarlardan token girin.');
    }
    final uri = _buildUri(settings, '/api/commands/light');
    if (uri == null) {
      return const ActionResult(ok: false, message: 'Geçersiz PC adresi.');
    }
    try {
      final res = await _http
          .post(
            uri,
            headers: _headers(settings.token),
            body: jsonEncode({'action': 'power', 'on': on}),
          )
          .timeout(timeout);
      if (res.statusCode >= 200 && res.statusCode < 300) {
        final body = jsonDecode(res.body);
        final ok = body is Map ? body['ok'] != false : true;
        if (!ok) {
          return ActionResult(
            ok: false,
            message: (body['error'] ?? 'Işık komutu başarısız').toString(),
          );
        }
        return ActionResult(ok: true, message: on ? 'Işık açıldı' : 'Işık kapatıldı');
      }
      return ActionResult(
        ok: false,
        message: _extractError(res, 'Işık komutu hatası'),
      );
    } catch (_) {
      return const ActionResult(ok: false, message: 'Işık için PC erişilemiyor');
    }
  }

  Future<ActionResult> spotifyControl(
    WearSettings settings, {
    required String action,
  }) async {
    if (!settings.isConfigured) {
      return const ActionResult(ok: false, message: 'Ayarlardan token girin.');
    }
    final uri = _buildUri(settings, '/api/commands/spotify');
    if (uri == null) {
      return const ActionResult(ok: false, message: 'Geçersiz PC adresi.');
    }
    try {
      final res = await _http
          .post(
            uri,
            headers: _headers(settings.token),
            body: jsonEncode({'action': action}),
          )
          .timeout(timeout);
      if (res.statusCode >= 200 && res.statusCode < 300) {
        final body = jsonDecode(res.body);
        final ok = body is Map ? body['ok'] != false : true;
        if (!ok) {
          return ActionResult(
            ok: false,
            message: (body['error'] ?? 'Spotify komutu başarısız').toString(),
          );
        }
        return ActionResult(
          ok: true,
          message: action == 'play' ? 'Spotify oynatılıyor' : 'Spotify duraklatıldı',
        );
      }
      return ActionResult(
        ok: false,
        message: _extractError(res, 'Spotify hatası'),
      );
    } catch (_) {
      return const ActionResult(ok: false, message: 'Spotify için PC erişilemiyor');
    }
  }

  Future<ActionResult> captureScreenshot(WearSettings settings) async {
    if (!settings.isConfigured) {
      return const ActionResult(ok: false, message: 'Ayarlardan token girin.');
    }
    final uri = _buildUri(
      settings,
      '/api/screen/capture?format=jpeg&quality=70&max_width=1280',
    );
    if (uri == null) {
      return const ActionResult(ok: false, message: 'Geçersiz PC adresi.');
    }
    try {
      final res = await _http
          .get(uri, headers: _headers(settings.token))
          .timeout(const Duration(seconds: 10));
      if (res.statusCode == 200) {
        final decoded = jsonDecode(res.body);
        if (decoded is Map && decoded['size_bytes'] is num) {
          final kb = ((decoded['size_bytes'] as num) / 1024).round();
          return ActionResult(ok: true, message: 'SS alındı ($kb KB)');
        }
        return const ActionResult(ok: true, message: 'Anlık SS alındı');
      }
      return ActionResult(
        ok: false,
        message: _extractError(res, 'SS alınamadı'),
      );
    } catch (_) {
      return const ActionResult(ok: false, message: 'SS için PC erişilemiyor');
    }
  }
}
