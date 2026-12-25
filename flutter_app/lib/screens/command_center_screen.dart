import 'package:material_ui/material_ui.dart';

import '../services/api_client.dart';
import '../theme/crimson_theme.dart';

class CommandCenterScreen extends StatefulWidget {
  const CommandCenterScreen({super.key, required this.api});
  final GeceLenaApiClient api;

  @override
  State<CommandCenterScreen> createState() => _CommandCenterScreenState();
}

class _CommandCenterScreenState extends State<CommandCenterScreen> {
  final _launchQueryCtrl = TextEditingController();
  final _spotifyQueryCtrl = TextEditingController();
  bool _dryRun = false;
  bool _lightOn = true;
  double _lightBrightness = 75;
  double _spotifyVolume = 60;
  String? _busyAction;

  static const _apps = <({String key, String label, IconData icon})>[
    (key: 'antigravity', label: 'Antigravity', icon: Icons.rocket_launch_outlined),
    (key: 'chatgpt', label: 'ChatGPT', icon: Icons.chat_bubble_outline),
    (key: 'obs', label: 'OBS Studio', icon: Icons.videocam_outlined),
    (key: 'gemini', label: 'Gemini', icon: Icons.auto_awesome_outlined),
    (key: 'steam', label: 'Steam', icon: Icons.sports_esports_outlined),
    (key: 'spotify', label: 'Spotify', icon: Icons.music_note_outlined),
    (key: 'youtube', label: 'YouTube', icon: Icons.play_circle_outline),
  ];

  static const _swatches = <({String label, int r, int g, int b})>[
    (label: 'Mercan', r: 242, g: 92, b: 122),
    (label: 'Sıcak Beyaz', r: 255, g: 224, b: 178),
    (label: 'Asit Yeşil', r: 200, g: 235, b: 120),
    (label: 'Siber Cyan', r: 78, g: 197, b: 212),
    (label: 'Alev Sarı', r: 239, g: 234, b: 110),
  ];

  @override
  void dispose() {
    _launchQueryCtrl.dispose();
    _spotifyQueryCtrl.dispose();
    super.dispose();
  }

  void _toast(String message, {bool error = false}) {
    if (!mounted) return;
    ScaffoldMessenger.of(context).showSnackBar(
      SnackBar(
        content: Text(
          message,
          style: TextStyle(
            color: error ? CrimsonColors.crimson : CrimsonColors.textPrimary,
          ),
        ),
      ),
    );
  }

  Future<void> _runAction(String id, Future<Map<String, dynamic>> Function() fn, String okPrefix) async {
    setState(() => _busyAction = id);
    try {
      final res = await fn();
      final ok = res['ok'] != false;
      final msg = res['message'] ?? res['error'] ?? (ok ? '$okPrefix tamamlandı' : 'İşlem başarısız');
      _toast(msg.toString(), error: !ok);
    } catch (e) {
      _toast('$okPrefix hatası: $e', error: true);
    } finally {
      if (mounted) setState(() => _busyAction = null);
    }
  }

  @override
  Widget build(BuildContext context) {
    final api = widget.api;
    return ListenableBuilder(
      listenable: api,
      builder: (context, _) {
        final system = api.latestStats?['system'] as Map?;
        final cpuMap = system?['cpu'] as Map?;
        final memMap = system?['memory'] as Map?;
        final gpuMap = system?['gpu'] as Map?;
        final hrMap = api.latestHeartRate?['latest'] as Map?;
        final sum = api.expenseSummary;

        final cpuPct = cpuMap?['percent'];
        final cpuCores = cpuMap?['cores_logical'];
        final ramPct = memMap?['percent'];
        final ramUsedGb = _mbToGb(memMap?['used_mb']);
        final ramTotalGb = _mbToGb(memMap?['total_mb']);

        final gpuAvail = gpuMap?['available'] == true;
        final gpuTemp = gpuMap?['temperature_c'];
        final gpuUsedGb = _mbToGb(gpuMap?['vram_used_mb']);
        final gpuTotalGb = _mbToGb(gpuMap?['vram_total_mb']);
        final gpuName = (gpuMap?['name'] ?? 'RTX 3060').toString();

        final bpm = hrMap?['bpm'];
        final hrSource = (hrMap?['source_device'] ?? 'Watch8 Classic').toString();

        final monthTotal = sum?['total_amount'];
        final monthCur = (sum?['primary_currency'] ?? 'TRY').toString();
        final monthCount = sum?['count'] ?? 0;

        return SingleChildScrollView(
          padding: const EdgeInsets.all(20),
          child: Column(
            crossAxisAlignment: CrossAxisAlignment.stretch,
            children: [
              if (api.lastError != null && !api.apiReachable) ...[
                _ConnectionBanner(error: api.lastError!, baseUrl: api.baseUrl),
                const SizedBox(height: 16),
              ],
              // 1. Canlı 5 Telemetri Kartı
              LayoutBuilder(
                builder: (context, c) {
                  final cols = c.maxWidth >= 1120
                      ? 5
                      : (c.maxWidth >= 700 ? 3 : 2);
                  final gap = 12.0;
                  final itemW = (c.maxWidth - gap * (cols - 1)) / cols;
                  return Wrap(
                    spacing: gap,
                    runSpacing: gap,
                    children: [
                      _KpiCard(
                        width: itemW,
                        eyebrow: 'CPU KULLANIMI',
                        value: cpuPct != null ? '${_fmtNum(cpuPct)}%' : '—',
                        subtitle: cpuCores != null ? '$cpuCores mantıksal çekirdek' : 'Bekleniyor',
                        accent: CrimsonColors.crimson,
                        progress: _pctToUnit(cpuPct),
                      ),
                      _KpiCard(
                        width: itemW,
                        eyebrow: 'BELLEK (RAM)',
                        value: ramPct != null ? '${_fmtNum(ramPct)}%' : '—',
                        subtitle: (ramUsedGb != null && ramTotalGb != null)
                            ? '$ramUsedGb / $ramTotalGb GB'
                            : 'Bekleniyor',
                        accent: CrimsonColors.cyan,
                        progress: _pctToUnit(ramPct),
                      ),
                      _KpiCard(
                        width: itemW,
                        eyebrow: 'GPU SICAKLIK',
                        value: gpuAvail && gpuTemp != null
                            ? '${_fmtNum(gpuTemp)}°C'
                            : '—',
                        subtitle: gpuAvail && gpuUsedGb != null && gpuTotalGb != null
                            ? '$gpuUsedGb / $gpuTotalGb GB VRAM'
                            : gpuName,
                        accent: CrimsonColors.flame,
                        progress: _pctToUnit(gpuMap?['vram_percent']),
                      ),
                      _KpiCard(
                        width: itemW,
                        eyebrow: 'WATCH8 NABIZ',
                        value: bpm != null ? '$bpm BPM' : '—',
                        subtitle: bpm != null ? hrSource : 'Ölçüm bekleniyor',
                        accent: CrimsonColors.crimson,
                      ),
                      _KpiCard(
                        width: itemW,
                        eyebrow: 'AYLIK HARCAMA',
                        value: monthTotal != null
                            ? '${_fmtMoney(monthTotal)} $monthCur'
                            : '—',
                        subtitle: '$monthCount SQL kaydı',
                        accent: CrimsonColors.acid,
                      ),
                    ],
                  );
                },
              ),
              const SizedBox(height: 18),
              // 2. Asimetrik Ana Çalışma Alanı
              LayoutBuilder(
                builder: (context, c) {
                  final wide = c.maxWidth >= 980;
                  final leftCol = Column(
                    crossAxisAlignment: CrossAxisAlignment.stretch,
                    children: [
                      _buildLaunchersPanel(),
                      const SizedBox(height: 16),
                      _buildEventsPanel(api),
                    ],
                  );
                  final rightCol = Column(
                    crossAxisAlignment: CrossAxisAlignment.stretch,
                    children: [
                      _buildLightPanel(),
                      const SizedBox(height: 16),
                      _buildSpotifyPanel(),
                    ],
                  );

                  if (wide) {
                    return Row(
                      crossAxisAlignment: CrossAxisAlignment.start,
                      children: [
                        Expanded(flex: 14, child: leftCol),
                        const SizedBox(width: 16),
                        Expanded(flex: 10, child: rightCol),
                      ],
                    );
                  }
                  return Column(
                    crossAxisAlignment: CrossAxisAlignment.stretch,
                    children: [leftCol, const SizedBox(height: 16), rightCol],
                  );
                },
              ),
            ],
          ),
        );
      },
    );
  }

  Widget _buildLaunchersPanel() {
    return LabPanel(
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          SectionHeader(
            eyebrow: 'WINDOWS KONTROL',
            title: 'Uygulama Başlatıcı',
            trailing: Row(
              mainAxisSize: MainAxisSize.min,
              children: [
                const Text('Dry-run', style: CrimsonTextStyles.monoMuted),
                const SizedBox(width: 6),
                Switch(
                  value: _dryRun,
                  onChanged: (v) => setState(() => _dryRun = v),
                ),
              ],
            ),
          ),
          const SizedBox(height: 14),
          TextField(
            controller: _launchQueryCtrl,
            decoration: const InputDecoration(
              hintText: 'Opsiyonel arama / URL (örn. YouTube veya Gemini için sorgu)',
              prefixIcon: Icon(Icons.search_rounded, size: 18, color: CrimsonColors.textMuted),
            ),
          ),
          const SizedBox(height: 12),
          Wrap(
            spacing: 8,
            runSpacing: 8,
            children: [
              for (final app in _apps)
                OutlinedButton.icon(
                  onPressed: _busyAction == 'launch_${app.key}'
                      ? null
                      : () => _runAction(
                            'launch_${app.key}',
                            () => widget.api.launchApp(
                              appName: app.key,
                              query: _launchQueryCtrl.text,
                              dryRun: _dryRun,
                            ),
                            app.label,
                          ),
                  icon: Icon(app.icon, size: 16, color: CrimsonColors.crimson),
                  label: Text(app.label),
                ),
            ],
          ),
        ],
      ),
    );
  }

  Widget _buildLightPanel() {
    return LabPanel(
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          SectionHeader(
            eyebrow: 'TTEC / TUYA',
            title: 'Akıllı Işık Kontrolü',
            accentColor: CrimsonColors.flame,
            trailing: Switch(
              value: _lightOn,
              onChanged: (val) {
                setState(() => _lightOn = val);
                _runAction(
                  'light_power',
                  () => widget.api.controlLight(action: 'power', on: val),
                  val ? 'Işık açma' : 'Işık kapatma',
                );
              },
            ),
          ),
          const SizedBox(height: 14),
          Row(
            children: [
              const Text('Parlaklık', style: CrimsonTextStyles.muted),
              const Spacer(),
              Text(
                '%${_lightBrightness.round()}',
                style: CrimsonTextStyles.mono,
              ),
            ],
          ),
          Slider(
            value: _lightBrightness,
            min: 0,
            max: 100,
            divisions: 20,
            onChanged: (v) => setState(() => _lightBrightness = v),
            onChangeEnd: (v) => _runAction(
              'light_level',
              () => widget.api.controlLight(
                action: 'brightness',
                level: v.round(),
              ),
              'Parlaklık',
            ),
          ),
          const SizedBox(height: 6),
          const Text('RENK ÖN AYARLARI', style: CrimsonTextStyles.eyebrow),
          const SizedBox(height: 8),
          Wrap(
            spacing: 8,
            runSpacing: 8,
            children: [
              for (final s in _swatches)
                InkWell(
                  borderRadius: BorderRadius.circular(4),
                  onTap: () => _runAction(
                    'light_${s.label}',
                    () => widget.api.controlLight(
                      action: 'color',
                      r: s.r,
                      g: s.g,
                      b: s.b,
                    ),
                    'Renk (${s.label})',
                  ),
                  child: Container(
                    padding: const EdgeInsets.symmetric(horizontal: 9, vertical: 6),
                    decoration: BoxDecoration(
                      color: CrimsonColors.surface2,
                      borderRadius: BorderRadius.circular(4),
                      border: Border.all(color: CrimsonColors.border, width: 1),
                    ),
                    child: Row(
                      mainAxisSize: MainAxisSize.min,
                      children: [
                        Container(
                          width: 12,
                          height: 12,
                          decoration: BoxDecoration(
                            color: Color.fromRGBO(s.r, s.g, s.b, 1),
                            borderRadius: BorderRadius.circular(2),
                          ),
                        ),
                        const SizedBox(width: 6),
                        Text(s.label, style: const TextStyle(fontSize: 12)),
                      ],
                    ),
                  ),
                ),
            ],
          ),
        ],
      ),
    );
  }

  Widget _buildSpotifyPanel() {
    return LabPanel(
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          const SectionHeader(
            eyebrow: 'MEDYA',
            title: 'Spotify Kontrolü',
            accentColor: CrimsonColors.acid,
          ),
          const SizedBox(height: 12),
          Row(
            children: [
              Expanded(
                child: TextField(
                  controller: _spotifyQueryCtrl,
                  decoration: const InputDecoration(
                    hintText: 'Parça veya sanatçı ara...',
                  ),
                ),
              ),
              const SizedBox(width: 8),
              ElevatedButton(
                onPressed: () => _runAction(
                  'spotify_play',
                  () => widget.api.controlSpotify(
                    action: 'play',
                    query: _spotifyQueryCtrl.text,
                  ),
                  'Spotify çal',
                ),
                child: const Text('Çal'),
              ),
            ],
          ),
          const SizedBox(height: 12),
          Wrap(
            spacing: 8,
            runSpacing: 8,
            children: [
              OutlinedButton.icon(
                onPressed: () => _runAction(
                  'sp_prev',
                  () => widget.api.controlSpotify(action: 'prev'),
                  'Önceki parça',
                ),
                icon: const Icon(Icons.skip_previous_rounded, size: 17),
                label: const Text('Önceki'),
              ),
              OutlinedButton.icon(
                onPressed: () => _runAction(
                  'sp_pause',
                  () => widget.api.controlSpotify(action: 'pause'),
                  'Duraklat',
                ),
                icon: const Icon(Icons.pause_rounded, size: 17),
                label: const Text('Duraklat'),
              ),
              OutlinedButton.icon(
                onPressed: () => _runAction(
                  'sp_next',
                  () => widget.api.controlSpotify(action: 'next'),
                  'Sonraki parça',
                ),
                icon: const Icon(Icons.skip_next_rounded, size: 17),
                label: const Text('Sonraki'),
              ),
            ],
          ),
          const SizedBox(height: 10),
          Row(
            children: [
              const Text('Ses Düzeyi', style: CrimsonTextStyles.muted),
              const Spacer(),
              Text('%${_spotifyVolume.round()}', style: CrimsonTextStyles.mono),
            ],
          ),
          Slider(
            value: _spotifyVolume,
            min: 0,
            max: 100,
            divisions: 20,
            activeColor: CrimsonColors.acid,
            onChanged: (v) => setState(() => _spotifyVolume = v),
            onChangeEnd: (v) => _runAction(
              'sp_vol',
              () => widget.api.controlSpotify(action: 'volume', volume: v.round()),
              'Ses düzeyi',
            ),
          ),
        ],
      ),
    );
  }

  Widget _buildEventsPanel(GeceLenaApiClient api) {
    return LabPanel(
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          SectionHeader(
            eyebrow: 'WEBSOCKET AKIŞI',
            title: 'Canlı Olay Günlüğü',
            accentColor: CrimsonColors.cyan,
            trailing: StatusPill(
              label: api.wsConnected ? 'BAĞLI' : 'BEKLEMEDE',
              color: api.wsConnected ? CrimsonColors.acid : CrimsonColors.flame,
            ),
          ),
          const SizedBox(height: 12),
          if (api.events.isEmpty)
            Container(
              width: double.infinity,
              padding: const EdgeInsets.all(14),
              decoration: BoxDecoration(
                color: CrimsonColors.surface2,
                borderRadius: BorderRadius.circular(4),
                border: Border.all(color: CrimsonColors.border, width: 1),
              ),
              child: const Text(
                'Henüz canlı olay yok. Sunucu bağlı olduğunda WebSocket ve komut olayları burada akar.',
                style: CrimsonTextStyles.muted,
              ),
            )
          else
            ListView.separated(
              shrinkWrap: true,
              physics: const NeverScrollableScrollPhysics(),
              itemCount: api.events.length.clamp(0, 12),
              separatorBuilder: (_, _) => const Divider(height: 1),
              itemBuilder: (context, i) {
                final ev = api.events[i];
                return Padding(
                  padding: const EdgeInsets.symmetric(vertical: 8),
                  child: Row(
                    crossAxisAlignment: CrossAxisAlignment.start,
                    children: [
                      Text(ev.formattedTime, style: CrimsonTextStyles.monoMuted),
                      const SizedBox(width: 10),
                      Expanded(
                        child: Text(ev.summary, style: CrimsonTextStyles.body),
                      ),
                      const SizedBox(width: 8),
                      Text(ev.source, style: CrimsonTextStyles.monoMuted),
                    ],
                  ),
                );
              },
            ),
        ],
      ),
    );
  }

  static String? _mbToGb(dynamic value) {
    final n = _toDouble(value);
    if (n == null) return null;
    return (n / 1024.0).toStringAsFixed(1);
  }

  static double? _toDouble(dynamic value) {
    if (value is num) return value.toDouble();
    return double.tryParse(value?.toString() ?? '');
  }

  static double? _pctToUnit(dynamic value) {
    final n = _toDouble(value);
    if (n == null) return null;
    return (n / 100.0).clamp(0.0, 1.0);
  }

  static String _fmtNum(dynamic value) {
    final n = _toDouble(value);
    if (n == null) return '—';
    return n == n.roundToDouble() ? n.toInt().toString() : n.toStringAsFixed(1);
  }

  static String _fmtMoney(dynamic value) {
    final n = _toDouble(value);
    if (n == null) return '0';
    return n.toStringAsFixed(2);
  }
}

class _KpiCard extends StatelessWidget {
  const _KpiCard({
    required this.width,
    required this.eyebrow,
    required this.value,
    required this.subtitle,
    required this.accent,
    this.progress,
  });

  final double width;
  final String eyebrow;
  final String value;
  final String subtitle;
  final Color accent;
  final double? progress;

  @override
  Widget build(BuildContext context) {
    return SizedBox(
      width: width,
      child: LabPanel(
        padding: const EdgeInsets.all(14),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Row(
              children: [
                Container(
                  width: 6,
                  height: 6,
                  decoration: BoxDecoration(color: accent, shape: BoxShape.circle),
                ),
                const SizedBox(width: 6),
                Expanded(
                  child: Text(
                    eyebrow,
                    maxLines: 1,
                    overflow: TextOverflow.ellipsis,
                    style: CrimsonTextStyles.eyebrow,
                  ),
                ),
              ],
            ),
            const SizedBox(height: 10),
            FittedBox(
              fit: BoxFit.scaleDown,
              alignment: Alignment.centerLeft,
              child: Text(value, style: CrimsonTextStyles.kpiValue),
            ),
            const SizedBox(height: 6),
            Text(
              subtitle,
              maxLines: 1,
              overflow: TextOverflow.ellipsis,
              style: CrimsonTextStyles.monoMuted,
            ),
            if (progress != null) ...[
              const SizedBox(height: 10),
              ClipRRect(
                borderRadius: BorderRadius.circular(2),
                child: LinearProgressIndicator(
                  value: progress,
                  minHeight: 3,
                  backgroundColor: CrimsonColors.border,
                  valueColor: AlwaysStoppedAnimation<Color>(accent),
                ),
              ),
            ],
          ],
        ),
      ),
    );
  }
}

class _ConnectionBanner extends StatelessWidget {
  const _ConnectionBanner({required this.error, required this.baseUrl});
  final String error;
  final String baseUrl;

  @override
  Widget build(BuildContext context) {
    return LabPanel(
      accentBorder: CrimsonColors.crimson.withValues(alpha: 0.65),
      backgroundColor: CrimsonColors.crimsonDim,
      padding: const EdgeInsets.symmetric(horizontal: 14, vertical: 11),
      child: Row(
        children: [
          const Icon(Icons.wifi_off_rounded, size: 18, color: CrimsonColors.crimson),
          const SizedBox(width: 10),
          Expanded(
            child: Text(
              'Sunucu ($baseUrl) erişilemiyor — $error',
              style: const TextStyle(fontSize: 12.5, color: CrimsonColors.textPrimary),
            ),
          ),
        ],
      ),
    );
  }
}
