import 'dart:async';

import 'package:flutter/services.dart';
import 'package:material_ui/material_ui.dart';

import 'models/wear_models.dart';
import 'screens/pc_status_screen.dart';
import 'screens/quick_commands_screen.dart';
import 'screens/watch_heart_rate_screen.dart';
import 'services/api_client.dart';
import 'services/health_channel.dart';
import 'services/settings_store.dart';
import 'theme/crimson_theme.dart';
import 'widgets/round_frame.dart';

void main() {
  WidgetsFlutterBinding.ensureInitialized();
  runApp(const GeceLenaWearApp());
}

class GeceLenaWearApp extends StatelessWidget {
  const GeceLenaWearApp({
    super.key,
    this.apiClient,
    this.healthChannel,
    this.settingsStore,
    this.enableAutoTimers = true,
  });

  final GeceLenaApiClient? apiClient;
  final HealthChannelService? healthChannel;
  final SettingsStore? settingsStore;
  final bool enableAutoTimers;

  @override
  Widget build(BuildContext context) {
    return MaterialApp(
      title: 'Gece Lena Wear',
      debugShowCheckedModeBanner: false,
      theme: buildCrimsonWearTheme(),
      home: WearHomeShell(
        apiClient: apiClient ?? GeceLenaApiClient(),
        healthChannel: healthChannel ?? HealthChannelService(),
        settingsStore: settingsStore ?? SettingsStore(),
        enableAutoTimers: enableAutoTimers,
      ),
    );
  }
}

class WearHomeShell extends StatefulWidget {
  const WearHomeShell({
    super.key,
    required this.apiClient,
    required this.healthChannel,
    required this.settingsStore,
    this.enableAutoTimers = true,
  });

  final GeceLenaApiClient apiClient;
  final HealthChannelService healthChannel;
  final SettingsStore settingsStore;
  final bool enableAutoTimers;

  static const String rotaryChannelName =
      'com.exilecyberlabs.gece_lena_wear/rotary';
  static const int pageCount = 3;

  @override
  State<WearHomeShell> createState() => _WearHomeShellState();
}

class _WearHomeShellState extends State<WearHomeShell> {
  static const MethodChannel _rotaryChannel =
      MethodChannel(WearHomeShell.rotaryChannelName);
  static const Duration _rotaryDebounce = Duration(milliseconds: 180);
  static const double _rotaryThreshold = 0.05;

  final PageController _pageController = PageController();

  int _currentPage = 0;
  DateTime _now = DateTime.now();
  DateTime? _lastRotaryAt;

  WearSettings _settings = const WearSettings(
    baseUrl: WearSettings.defaultBaseUrl,
    token: WearSettings.defaultToken,
  );
  HeartRateReading? _reading;
  PcTelemetry _telemetry = PcTelemetry.offline('Yükleniyor...');
  String _syncStatus = 'Sensör kontrol ediliyor...';
  String? _lastActionMessage;
  bool _lastActionOk = true;
  bool _isSyncBusy = false;
  bool _isStatsLoading = false;
  bool _isCommandBusy = false;

  Timer? _clockTimer;
  Timer? _autoSyncTimer;

  @override
  void initState() {
    super.initState();
    widget.healthChannel.onSample = _onNativeSample;
    _rotaryChannel.setMethodCallHandler(_handleRotaryCall);
    unawaited(_bootstrap());

    if (widget.enableAutoTimers) {
      _clockTimer = Timer.periodic(const Duration(seconds: 30), (_) {
        if (mounted) {
          setState(() => _now = DateTime.now());
        }
      });
      _configureAutoSyncTimer();
    }
  }

  void _configureAutoSyncTimer() {
    _autoSyncTimer?.cancel();
    _autoSyncTimer = null;
    if (widget.enableAutoTimers && _settings.autoSendHeartRate) {
      _autoSyncTimer = Timer.periodic(
        const Duration(seconds: 60),
        (_) => unawaited(_syncHeartRateAndPc()),
      );
    }
  }

  Future<void> _bootstrap() async {
    final loaded = await widget.settingsStore.load();
    if (!mounted) return;
    setState(() {
      _settings = loaded;
    });

    if (loaded.autoSendHeartRate && widget.enableAutoTimers) {
      await widget.healthChannel.startHeartRateMonitor();
    }

    await Future.wait([
      _refreshHeartRateOnly(),
      _refreshTelemetry(),
    ]);
    if (widget.enableAutoTimers) {
      _configureAutoSyncTimer();
    }
  }

  void _onNativeSample(HeartRateReading sample) {
    if (!mounted) return;
    setState(() {
      _reading = sample;
      if (sample.message.isNotEmpty) {
        _syncStatus = sample.message;
      }
    });
    if (sample.ok && sample.bpm != null && _settings.autoSendHeartRate) {
      unawaited(_pushHeartRate(sample));
    }
  }

  Future<void> _refreshHeartRateOnly() async {
    final reading = await widget.healthChannel.getHeartRate();
    if (!mounted) return;
    setState(() {
      _reading = reading;
      _syncStatus = reading.message.isNotEmpty
          ? reading.message
          : (reading.ok ? 'Nabız hazır' : 'Sensör verisi yok');
    });
  }

  Future<void> _pushHeartRate(HeartRateReading reading) async {
    final bpm = reading.bpm;
    if (bpm == null) return;
    final res = await widget.apiClient.sendHeartRate(
      _settings,
      bpm: bpm,
      sourceDevice: reading.sourceDevice,
      recordedAt: reading.recordedAt,
    );
    if (!mounted) return;
    setState(() {
      _syncStatus = res.message;
      if (res.ok) {
        _telemetry = PcTelemetry(
          online: true,
          cpuPercent: _telemetry.cpuPercent,
          ramPercent: _telemetry.ramPercent,
          gpuName: _telemetry.gpuName,
          gpuTempC: _telemetry.gpuTempC,
          gpuVramPercent: _telemetry.gpuVramPercent,
          monthlyTotal: _telemetry.monthlyTotal,
          monthlyCurrency: _telemetry.monthlyCurrency,
          monthlyCount: _telemetry.monthlyCount,
          uptimeHuman: _telemetry.uptimeHuman,
          hostname: _telemetry.hostname,
          fetchedAt: DateTime.now(),
        );
      }
    });
  }

  Future<void> _syncHeartRateAndPc() async {
    if (_isSyncBusy) return;
    setState(() => _isSyncBusy = true);
    try {
      final reading = await widget.healthChannel.getHeartRate();
      if (!mounted) return;
      setState(() {
        _reading = reading;
        if (reading.message.isNotEmpty) {
          _syncStatus = reading.message;
        }
      });

      if (reading.ok && reading.bpm != null) {
        await _pushHeartRate(reading);
      }
      await _refreshTelemetry();
    } finally {
      if (mounted) {
        setState(() => _isSyncBusy = false);
      }
    }
  }

  Future<void> _requestSensorPermission() async {
    setState(() => _isSyncBusy = true);
    try {
      final res = await widget.healthChannel.requestPermission();
      if (!mounted) return;
      setState(() {
        _reading = res;
        _syncStatus = res.message;
      });
      if (res.permissionGranted && _settings.autoSendHeartRate) {
        await widget.healthChannel.startHeartRateMonitor();
        await _refreshHeartRateOnly();
      }
    } finally {
      if (mounted) {
        setState(() => _isSyncBusy = false);
      }
    }
  }

  Future<void> _refreshTelemetry() async {
    if (_isStatsLoading) return;
    setState(() => _isStatsLoading = true);
    try {
      final data = await widget.apiClient.fetchTelemetry(_settings);
      if (!mounted) return;
      setState(() {
        _telemetry = data;
      });
    } finally {
      if (mounted) {
        setState(() => _isStatsLoading = false);
      }
    }
  }

  Future<void> _toggleLight() async {
    if (_isCommandBusy) return;
    final targetOn = !_settings.lightOn;
    setState(() => _isCommandBusy = true);
    try {
      final res = await widget.apiClient.toggleLight(_settings, on: targetOn);
      if (!mounted) return;
      if (res.ok) {
        final updated = _settings.copyWith(lightOn: targetOn);
        await widget.settingsStore.saveLightState(targetOn);
        setState(() {
          _settings = updated;
          _lastActionOk = true;
          _lastActionMessage = res.message;
        });
      } else {
        setState(() {
          _lastActionOk = false;
          _lastActionMessage = res.message;
        });
      }
    } finally {
      if (mounted) {
        setState(() => _isCommandBusy = false);
      }
    }
  }

  Future<void> _controlSpotify(String action) async {
    if (_isCommandBusy) return;
    setState(() => _isCommandBusy = true);
    try {
      final res = await widget.apiClient.spotifyControl(_settings, action: action);
      if (!mounted) return;
      setState(() {
        _lastActionOk = res.ok;
        _lastActionMessage = res.message;
      });
    } finally {
      if (mounted) {
        setState(() => _isCommandBusy = false);
      }
    }
  }

  Future<void> _captureScreenshot() async {
    if (_isCommandBusy) return;
    setState(() => _isCommandBusy = true);
    try {
      final res = await widget.apiClient.captureScreenshot(_settings);
      if (!mounted) return;
      setState(() {
        _lastActionOk = res.ok;
        _lastActionMessage = res.message;
      });
    } finally {
      if (mounted) {
        setState(() => _isCommandBusy = false);
      }
    }
  }

  Future<ActionResult> _saveSettings(WearSettings updated) async {
    await widget.settingsStore.save(updated);
    if (mounted) {
      setState(() {
        _settings = updated;
      });
    }
    if (widget.enableAutoTimers) {
      _configureAutoSyncTimer();
      if (updated.autoSendHeartRate) {
        unawaited(widget.healthChannel.startHeartRateMonitor());
      } else {
        unawaited(widget.healthChannel.stopHeartRateMonitor());
      }
    }
    final check = await widget.apiClient.checkHealth(updated);
    if (check.ok) {
      await _refreshTelemetry();
    }
    return check;
  }

  Future<dynamic> _handleRotaryCall(MethodCall call) async {
    if (call.method != 'onRotary') return null;
    if (!mounted || !_pageController.hasClients) return null;
    // Ayarlar bottom sheet açıkken arka plandaki sayfayı çevirme.
    if (ModalRoute.of(context)?.isCurrent != true) return null;

    final raw = call.arguments;
    final double? delta = raw is num ? raw.toDouble() : null;
    if (delta == null || delta.abs() < _rotaryThreshold) return null;

    final now = DateTime.now();
    if (_lastRotaryAt != null && now.difference(_lastRotaryAt!) < _rotaryDebounce) {
      return null;
    }

    final direction = delta > 0 ? 1 : -1;
    final target = (_currentPage + direction).clamp(0, WearHomeShell.pageCount - 1);
    if (target == _currentPage) return null;

    _lastRotaryAt = now;
    setState(() => _currentPage = target);
    unawaited(HapticFeedback.selectionClick());
    unawaited(
      _pageController.animateToPage(
        target,
        duration: const Duration(milliseconds: 220),
        curve: Curves.easeOutCubic,
      ),
    );
    return null;
  }

  @override
  void dispose() {
    _clockTimer?.cancel();
    _autoSyncTimer?.cancel();
    _rotaryChannel.setMethodCallHandler(null);
    widget.healthChannel.onSample = null;
    _pageController.dispose();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      backgroundColor: CrimsonColors.amoledBlack,
      body: Stack(
        alignment: Alignment.bottomCenter,
        children: [
          PageView(
            controller: _pageController,
            onPageChanged: (index) => setState(() => _currentPage = index),
            children: [
              WatchHeartRateScreen(
                now: _now,
                userName: _settings.userName,
                pcOnline: _telemetry.online,
                reading: _reading,
                syncStatus: _syncStatus,
                isBusy: _isSyncBusy,
                autoSendEnabled: _settings.autoSendHeartRate,
                onSendNow: _syncHeartRateAndPc,
                onRequestPermission: _requestSensorPermission,
              ),
              PcStatusScreen(
                telemetry: _telemetry,
                isLoading: _isStatsLoading,
                onRefresh: _refreshTelemetry,
              ),
              QuickCommandsScreen(
                settings: _settings,
                lastActionMessage: _lastActionMessage,
                lastActionOk: _lastActionOk,
                isBusy: _isCommandBusy,
                onToggleLight: _toggleLight,
                onSpotifyToggle: _controlSpotify,
                onCaptureScreenshot: _captureScreenshot,
                onSaveSettings: _saveSettings,
              ),
            ],
          ),
          Padding(
            padding: const EdgeInsets.only(bottom: 9),
            child: PageIndicatorDots(
              count: 3,
              currentIndex: _currentPage,
            ),
          ),
        ],
      ),
    );
  }
}
