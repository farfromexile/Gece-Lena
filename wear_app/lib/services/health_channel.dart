import 'package:flutter/services.dart';

import '../models/wear_models.dart';

/// Native Kotlin Health / SensorManager MethodChannel köprüsü.
class HealthChannelService {
  HealthChannelService({
    this.onSample,
  }) {
    _channel.setMethodCallHandler(_handleNativeCall);
  }

  static const String channelName = 'com.exilecyberlabs.gece_lena_wear/health';
  static const MethodChannel _channel = MethodChannel(channelName);

  void Function(HeartRateReading reading)? onSample;

  Future<dynamic> _handleNativeCall(MethodCall call) async {
    if (call.method == 'onHeartRateSample' && call.arguments is Map) {
      final reading =
          HeartRateReading.fromMap(call.arguments as Map<dynamic, dynamic>);
      onSample?.call(reading);
    }
    return null;
  }

  Future<HeartRateReading> getHeartRate() async {
    try {
      final raw = await _channel.invokeMapMethod<dynamic, dynamic>('getHeartRate');
      if (raw == null) {
        return HeartRateReading.error(
          'empty',
          'Nabız sensöründen boş yanıt alındı.',
        );
      }
      return HeartRateReading.fromMap(raw);
    } on MissingPluginException {
      return HeartRateReading.error(
        'unsupported',
        'Bu platformda native nabız köprüsü aktif değil.',
      );
    } on PlatformException catch (e) {
      return HeartRateReading.error(
        'platform_error',
        e.message ?? 'Sensör hatası oluştu.',
      );
    }
  }

  Future<HeartRateReading> startHeartRateMonitor({
    Duration interval = const Duration(seconds: 60),
  }) async {
    try {
      final raw = await _channel.invokeMapMethod<dynamic, dynamic>(
        'startHeartRateMonitor',
        {'intervalMs': interval.inMilliseconds},
      );
      if (raw == null) {
        return HeartRateReading.error(
          'empty',
          'Nabız izleyici başlatılamadı.',
        );
      }
      return HeartRateReading.fromMap(raw);
    } on MissingPluginException {
      return HeartRateReading.error(
        'unsupported',
        'Bu platformda nabız izleyicisi desteklenmiyor.',
      );
    } on PlatformException catch (e) {
      return HeartRateReading.error(
        'platform_error',
        e.message ?? 'Nabız izleyici hatası.',
      );
    }
  }

  Future<HeartRateReading> stopHeartRateMonitor() async {
    try {
      final raw = await _channel
          .invokeMapMethod<dynamic, dynamic>('stopHeartRateMonitor');
      if (raw == null) {
        return HeartRateReading.error(
          'stopped',
          'Nabız izleyici durduruldu.',
        );
      }
      return HeartRateReading.fromMap(raw);
    } on MissingPluginException {
      return HeartRateReading.error(
        'unsupported',
        'Native nabız köprüsü yok.',
      );
    } on PlatformException catch (e) {
      return HeartRateReading.error(
        'platform_error',
        e.message ?? 'Nabız izleyici durdurulamadı.',
      );
    }
  }

  Future<HeartRateReading> requestPermission() async {
    try {
      final raw = await _channel.invokeMapMethod<dynamic, dynamic>(
        'requestBodySensorsPermission',
      );
      if (raw == null) {
        return HeartRateReading.error(
          'permission_denied',
          'İzin yanıtı alınamadı.',
        );
      }
      return HeartRateReading.fromMap(raw);
    } on MissingPluginException {
      return HeartRateReading.error(
        'unsupported',
        'Bu platformda izin isteği desteklenmiyor.',
      );
    } on PlatformException catch (e) {
      return HeartRateReading.error(
        'platform_error',
        e.message ?? 'İzin isteği başarısız.',
      );
    }
  }
}
