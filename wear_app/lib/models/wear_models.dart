/// Gece Lena Wear OS veri modelleri.
class WearSettings {
  const WearSettings({
    required this.baseUrl,
    required this.token,
    this.autoSendHeartRate = true,
    this.userName = 'Nihat',
    this.lightOn = false,
  });

  final String baseUrl;
  final String token;
  final bool autoSendHeartRate;
  final String userName;
  final bool lightOn;

  static const String defaultBaseUrl = 'http://192.168.1.238:8787';
  static const String defaultToken = 'gece-lena-dev-token';
  static const List<String> allowedUserNames = ['Nihat', 'Burak'];

  String get normalizedBaseUrl {
    final trimmed = baseUrl.trim();
    if (trimmed.isEmpty) return '';
    final withScheme =
        trimmed.startsWith('http://') || trimmed.startsWith('https://')
            ? trimmed
            : 'http://$trimmed';
    return withScheme.endsWith('/')
        ? withScheme.substring(0, withScheme.length - 1)
        : withScheme;
  }

  bool get isConfigured =>
      normalizedBaseUrl.isNotEmpty && token.trim().isNotEmpty;

  WearSettings copyWith({
    String? baseUrl,
    String? token,
    bool? autoSendHeartRate,
    String? userName,
    bool? lightOn,
  }) {
    return WearSettings(
      baseUrl: baseUrl ?? this.baseUrl,
      token: token ?? this.token,
      autoSendHeartRate: autoSendHeartRate ?? this.autoSendHeartRate,
      userName: userName ?? this.userName,
      lightOn: lightOn ?? this.lightOn,
    );
  }
}

class HeartRateReading {
  const HeartRateReading({
    required this.ok,
    required this.status,
    required this.message,
    this.bpm,
    this.accuracy,
    this.recordedAt,
    this.sourceDevice = 'watch8-classic',
    this.sensorAvailable = false,
    this.permissionGranted = false,
    this.monitoring = false,
  });

  final bool ok;
  final String status;
  final String message;
  final int? bpm;
  final int? accuracy;
  final DateTime? recordedAt;
  final String sourceDevice;
  final bool sensorAvailable;
  final bool permissionGranted;
  final bool monitoring;

  factory HeartRateReading.fromMap(Map<dynamic, dynamic> map) {
    final rawBpm = map['bpm'];
    int? parsedBpm;
    if (rawBpm is int) {
      parsedBpm = rawBpm;
    } else if (rawBpm is num) {
      parsedBpm = rawBpm.round();
    }

    DateTime? parsedDate;
    final rawDate = map['recordedAt'];
    if (rawDate is String && rawDate.isNotEmpty) {
      parsedDate = DateTime.tryParse(rawDate);
    }

    return HeartRateReading(
      ok: map['ok'] == true,
      status: (map['status'] ?? 'unknown').toString(),
      message: (map['message'] ?? '').toString(),
      bpm: parsedBpm,
      accuracy: map['accuracy'] is num ? (map['accuracy'] as num).toInt() : null,
      recordedAt: parsedDate,
      sourceDevice: (map['sourceDevice'] ?? 'watch8-classic').toString(),
      sensorAvailable: map['sensorAvailable'] == true,
      permissionGranted: map['permissionGranted'] == true,
      monitoring: map['monitoring'] == true,
    );
  }

  factory HeartRateReading.error(String status, String message) {
    return HeartRateReading(
      ok: false,
      status: status,
      message: message,
    );
  }
}

class PcTelemetry {
  const PcTelemetry({
    required this.online,
    this.cpuPercent,
    this.ramPercent,
    this.gpuName,
    this.gpuTempC,
    this.gpuVramPercent,
    this.monthlyTotal,
    this.monthlyCurrency = 'TRY',
    this.monthlyCount,
    this.uptimeHuman,
    this.hostname,
    this.error,
    this.fetchedAt,
  });

  final bool online;
  final double? cpuPercent;
  final double? ramPercent;
  final String? gpuName;
  final double? gpuTempC;
  final double? gpuVramPercent;
  final double? monthlyTotal;
  final String monthlyCurrency;
  final int? monthlyCount;
  final String? uptimeHuman;
  final String? hostname;
  final String? error;
  final DateTime? fetchedAt;

  factory PcTelemetry.offline([String? error]) {
    return PcTelemetry(
      online: false,
      error: error,
    );
  }

  factory PcTelemetry.fromApi({
    required Map<String, dynamic> statsJson,
    Map<String, dynamic>? expenseJson,
  }) {
    final system = statsJson['system'];
    double? cpuPct;
    double? ramPct;
    String? gpuName;
    double? gpuTemp;
    double? gpuVram;
    String? uptime;
    String? host;

    if (system is Map) {
      final cpu = system['cpu'];
      if (cpu is Map && cpu['percent'] is num) {
        cpuPct = (cpu['percent'] as num).toDouble();
      } else if (system['cpu_percent'] is num) {
        cpuPct = (system['cpu_percent'] as num).toDouble();
      }

      final memory = system['memory'];
      if (memory is Map && memory['percent'] is num) {
        ramPct = (memory['percent'] as num).toDouble();
      } else if (system['ram_percent'] is num) {
        ramPct = (system['ram_percent'] as num).toDouble();
      }

      final gpu = system['gpu'];
      if (gpu is Map && gpu['available'] != false) {
        gpuName = gpu['name']?.toString();
        if (gpu['temperature_c'] is num) {
          gpuTemp = (gpu['temperature_c'] as num).toDouble();
        }
        if (gpu['vram_percent'] is num) {
          gpuVram = (gpu['vram_percent'] as num).toDouble();
        }
      }

      uptime = system['uptime_human']?.toString();
      host = system['hostname']?.toString();
    }

    double? monthTotal;
    String currency = 'TRY';
    int? monthCount;
    if (expenseJson != null) {
      final summary = expenseJson['summary'];
      if (summary is Map) {
        if (summary['total_amount'] is num) {
          monthTotal = (summary['total_amount'] as num).toDouble();
        }
        final primaryCur = summary['primary_currency']?.toString();
        if (primaryCur != null && primaryCur.isNotEmpty) {
          currency = primaryCur;
        }
        if (summary['count'] is num) {
          monthCount = (summary['count'] as num).toInt();
        }
      }
    }

    return PcTelemetry(
      online: true,
      cpuPercent: cpuPct,
      ramPercent: ramPct,
      gpuName: gpuName,
      gpuTempC: gpuTemp,
      gpuVramPercent: gpuVram,
      monthlyTotal: monthTotal,
      monthlyCurrency: currency,
      monthlyCount: monthCount,
      uptimeHuman: uptime,
      hostname: host,
      fetchedAt: DateTime.now(),
    );
  }
}

class ActionResult {
  const ActionResult({
    required this.ok,
    required this.message,
  });

  final bool ok;
  final String message;
}
