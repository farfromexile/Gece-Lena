import 'dart:convert';

import 'package:flutter/services.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:gece_lena_wear/main.dart';
import 'package:gece_lena_wear/models/wear_models.dart';
import 'package:gece_lena_wear/services/api_client.dart';
import 'package:gece_lena_wear/services/health_channel.dart';
import 'package:gece_lena_wear/services/settings_store.dart';
import 'package:http/http.dart' as http;
import 'package:http/testing.dart';
import 'package:material_ui/material_ui.dart';

class _FakeHealthChannel extends HealthChannelService {
  _FakeHealthChannel(this.reading);

  HeartRateReading reading;
  bool monitorStarted = false;

  @override
  Future<HeartRateReading> getHeartRate() async => reading;

  @override
  Future<HeartRateReading> startHeartRateMonitor({
    Duration interval = const Duration(seconds: 60),
  }) async {
    monitorStarted = true;
    return reading;
  }

  @override
  Future<HeartRateReading> stopHeartRateMonitor() async => reading;

  @override
  Future<HeartRateReading> requestPermission() async => reading;
}

class _FakeSettingsStore extends SettingsStore {
  _FakeSettingsStore(this.current);

  WearSettings current;

  @override
  Future<WearSettings> load() async => current;

  @override
  Future<void> save(WearSettings settings) async {
    current = settings;
  }

  @override
  Future<void> saveLightState(bool isOn) async {
    current = current.copyWith(lightOn: isOn);
  }
}

void main() {
  testWidgets(
    'Galaxy Watch8 Classic 3 ekran: nabız, PC durumu ve hızlı komutlar çalışır',
    (WidgetTester tester) async {
      tester.view.physicalSize = const Size(480, 480);
      tester.view.devicePixelRatio = 2.0;
      addTearDown(tester.view.resetPhysicalSize);
      addTearDown(tester.view.resetDevicePixelRatio);

      final recordedRequests = <String>[];
      String? lastAuthHeader;
      Map<String, dynamic>? sentHeartRateBody;

      final mockClient = MockClient((http.Request req) async {
        recordedRequests.add('${req.method} ${req.url.path}');
        lastAuthHeader = req.headers['authorization'];

        if (req.url.path == '/healthz') {
          return http.Response(jsonEncode({'status': 'ok'}), 200);
        }
        if (req.url.path == '/api/health/heart-rate') {
          sentHeartRateBody = jsonDecode(req.body) as Map<String, dynamic>;
          return http.Response(jsonEncode({'ok': true}), 200);
        }
        if (req.url.path == '/api/stats') {
          return http.Response(
            jsonEncode({
              'ok': true,
              'system': {
                'cpu': {'percent': 34.2},
                'memory': {'percent': 58.6},
                'gpu': {
                  'available': true,
                  'name': 'NVIDIA GeForce RTX 3060',
                  'temperature_c': 61.0,
                },
                'uptime_human': '4s 12dk',
              },
            }),
            200,
          );
        }
        if (req.url.path == '/api/expenses/summary') {
          return http.Response(
            jsonEncode({
              'ok': true,
              'summary': {
                'total_amount': 2450.0,
                'primary_currency': 'TRY',
                'count': 9,
              },
            }),
            200,
          );
        }
        if (req.url.path == '/api/screen/capture') {
          return http.Response(
            jsonEncode({'ok': true, 'size_bytes': 102400}),
            200,
          );
        }
        if (req.url.path == '/api/commands/light') {
          return http.Response(jsonEncode({'ok': true}), 200);
        }
        if (req.url.path == '/api/commands/spotify') {
          return http.Response(jsonEncode({'ok': true}), 200);
        }
        return http.Response('{}', 404);
      });

      final fakeHealth = _FakeHealthChannel(
        const HeartRateReading(
          ok: true,
          bpm: 78,
          status: 'ok',
          message: 'Canlı nabız hazır',
          sensorAvailable: true,
          permissionGranted: true,
        ),
      );
      final fakeStore = _FakeSettingsStore(
        const WearSettings(
          baseUrl: 'http://192.168.1.238:8787',
          token: 'test-token-123',
          autoSendHeartRate: true,
          userName: 'Nihat',
        ),
      );

      await tester.pumpWidget(
        GeceLenaWearApp(
          apiClient: GeceLenaApiClient(httpClient: mockClient),
          healthChannel: fakeHealth,
          settingsStore: fakeStore,
          enableAutoTimers: false,
        ),
      );
      await tester.pumpAndSettle();

      // Ekran 1 — Ana Saat & Nabız
      expect(find.text('78'), findsOneWidget);
      expect(find.text('BPM'), findsOneWidget);
      expect(find.text('Nihat'), findsOneWidget);
      expect(find.text('PC Çevrimiçi'), findsOneWidget);
      expect(find.text('Şimdi Gönder / Yenile'), findsOneWidget);
      expect(find.textContaining('baba'), findsNothing);

      // Tek dokunuş nabız gönderimi
      await tester.tap(find.text('Şimdi Gönder / Yenile'));
      await tester.pumpAndSettle();
      expect(recordedRequests, contains('POST /api/health/heart-rate'));
      expect(lastAuthHeader, equals('Bearer test-token-123'));
      expect(sentHeartRateBody?['bpm'], equals(78));
      expect(find.text("78 BPM PC'ye gönderildi"), findsOneWidget);

      // Ekran 2 — PC Durumu
      await tester.drag(find.byType(PageView), const Offset(-220, 0));
      await tester.pumpAndSettle();
      expect(find.text('PC DURUMU'), findsOneWidget);
      expect(find.text('%34'), findsOneWidget);
      expect(find.text('%59'), findsOneWidget);
      expect(find.text('61°C'), findsOneWidget);
      expect(find.text('2.450 ₺'), findsOneWidget);

      // Ekran 3 — Hızlı Komutlar
      await tester.drag(find.byType(PageView), const Offset(-220, 0));
      await tester.pumpAndSettle();
      expect(find.text('HIZLI KOMUTLAR'), findsOneWidget);
      expect(find.text('Işık Aç'), findsOneWidget);
      expect(find.text('Spotify Oynat'), findsOneWidget);
      expect(find.text('Anlık SS Al'), findsOneWidget);

      await tester.tap(find.text('Anlık SS Al'));
      await tester.pumpAndSettle();
      expect(recordedRequests, contains('GET /api/screen/capture'));
      expect(find.text('SS alındı (100 KB)'), findsOneWidget);

      // Bağlantı & Token ayar paneli
      await tester.tap(find.text('IP / Token Ayar'));
      await tester.pumpAndSettle();
      expect(find.text('BAĞLANTI & TOKEN'), findsOneWidget);
      expect(find.text('Nihat'), findsWidgets);
      expect(find.text('Burak'), findsOneWidget);
      expect(find.text('Kaydet & Test Et'), findsOneWidget);
      expect(find.textContaining('baba'), findsNothing);
    },
  );

  testWidgets(
    'Watch8 Classic döner çerçeve (rotary) 0 -> 1 -> 2 -> 1 sayfalarını gezer',
    (WidgetTester tester) async {
      tester.view.physicalSize = const Size(480, 480);
      tester.view.devicePixelRatio = 2.0;
      addTearDown(tester.view.resetPhysicalSize);
      addTearDown(tester.view.resetDevicePixelRatio);

      final mockClient = MockClient((http.Request req) async {
        if (req.url.path == '/api/stats') {
          return http.Response(
            jsonEncode({
              'ok': true,
              'system': {
                'cpu': {'percent': 25.0},
                'memory': {'percent': 48.0},
                'gpu': {'available': true, 'temperature_c': 55.0},
              },
            }),
            200,
          );
        }
        if (req.url.path == '/api/expenses/summary') {
          return http.Response(
            jsonEncode({
              'ok': true,
              'summary': {'total_amount': 500.0, 'primary_currency': 'TRY'},
            }),
            200,
          );
        }
        return http.Response('{}', 200);
      });

      await tester.pumpWidget(
        GeceLenaWearApp(
          apiClient: GeceLenaApiClient(httpClient: mockClient),
          healthChannel: _FakeHealthChannel(
            const HeartRateReading(
              ok: true,
              bpm: 72,
              status: 'ok',
              message: 'Hazır',
              sensorAvailable: true,
              permissionGranted: true,
            ),
          ),
          settingsStore: _FakeSettingsStore(
            const WearSettings(
              baseUrl: 'http://192.168.1.238:8787',
              token: 'gece-lena-dev-token',
            ),
          ),
          enableAutoTimers: false,
        ),
      );
      await tester.pumpAndSettle();

      const codec = StandardMethodCodec();
      Future<void> sendRotary(double delta) async {
        final data = codec.encodeMethodCall(MethodCall('onRotary', delta));
        await tester.binding.defaultBinaryMessenger.handlePlatformMessage(
          WearHomeShell.rotaryChannelName,
          data,
          (_) {},
        );
        await tester.pumpAndSettle();
      }

      // Başlangıç: sayfa 0 (Nabız)
      expect(find.text('72'), findsOneWidget);

      // 0 -> 1 (PC Durumu)
      await sendRotary(1.0);
      expect(find.text('PC DURUMU'), findsOneWidget);

      // Debounce penceresi sonrası 1 -> 2 (Hızlı Komutlar)
      await tester.runAsync(
        () => Future<void>.delayed(const Duration(milliseconds: 220)),
      );
      await sendRotary(1.0);
      expect(find.text('HIZLI KOMUTLAR'), findsOneWidget);

      // Debounce penceresi sonrası 2 -> 1 (PC Durumu)
      await tester.runAsync(
        () => Future<void>.delayed(const Duration(milliseconds: 220)),
      );
      await sendRotary(-1.0);
      expect(find.text('PC DURUMU'), findsOneWidget);
    },
  );
}
