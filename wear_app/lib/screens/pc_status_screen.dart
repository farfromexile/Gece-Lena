import 'package:material_ui/material_ui.dart';

import '../models/wear_models.dart';
import '../theme/crimson_theme.dart';
import '../widgets/round_frame.dart';

/// Ekran 2 — Tek Dokunuş PC Durumu (/api/stats + aylık harcama özeti).
class PcStatusScreen extends StatelessWidget {
  const PcStatusScreen({
    super.key,
    required this.telemetry,
    required this.isLoading,
    required this.onRefresh,
  });

  final PcTelemetry telemetry;
  final bool isLoading;
  final VoidCallback onRefresh;

  String _fmtPct(double? value) =>
      value != null ? '%${value.round()}' : '—';

  String _fmtTemp(double? value) =>
      value != null ? '${value.round()}°C' : '—';

  String _fmtMoney(double? amount, String currency) {
    if (amount == null) return '—';
    final rounded = amount.round();
    final formatted = rounded.toString().replaceAllMapped(
          RegExp(r'(\d{1,3})(?=(\d{3})+(?!\d))'),
          (m) => '${m[1]}.',
        );
    final symbol = switch (currency.toUpperCase()) {
      'TRY' => '₺',
      'USD' => r'$',
      'EUR' => '€',
      'GBP' => '£',
      _ => currency,
    };
    return '$formatted $symbol';
  }

  Color _tempColor(double? temp) {
    if (temp == null) return CrimsonColors.textMuted;
    if (temp >= 80) return CrimsonColors.crimson;
    if (temp >= 68) return CrimsonColors.flameYellow;
    return CrimsonColors.acidGreen;
  }

  Color _usageColor(double? pct, Color normal) {
    if (pct == null) return CrimsonColors.textMuted;
    if (pct >= 88) return CrimsonColors.crimson;
    if (pct >= 72) return CrimsonColors.flameYellow;
    return normal;
  }

  @override
  Widget build(BuildContext context) {
    return RoundWatchFrame(
      bottomReserve: 20,
      child: LayoutBuilder(
        builder: (context, constraints) {
          return SingleChildScrollView(
            physics: const BouncingScrollPhysics(),
            child: ConstrainedBox(
              constraints: BoxConstraints(minHeight: constraints.maxHeight),
              child: GestureDetector(
                behavior: HitTestBehavior.opaque,
                onTap: isLoading ? null : onRefresh,
                child: Column(
                  mainAxisAlignment: MainAxisAlignment.center,
                  mainAxisSize: MainAxisSize.min,
                  children: [
                    // Başlık satırı
                    Row(
                      mainAxisSize: MainAxisSize.min,
                      children: [
                        StatusDot(
                          color: telemetry.online
                              ? CrimsonColors.acidGreen
                              : CrimsonColors.crimson,
                          size: 6,
                        ),
                        const SizedBox(width: 5),
                        const Text(
                          'PC DURUMU',
                          style: TextStyle(
                            color: CrimsonColors.textPrimary,
                            fontSize: 10.5,
                            fontWeight: FontWeight.w700,
                            letterSpacing: 0.9,
                          ),
                        ),
                        const SizedBox(width: 6),
                        if (isLoading)
                          const SizedBox(
                            width: 11,
                            height: 11,
                            child: CircularProgressIndicator(
                              strokeWidth: 1.8,
                              color: CrimsonColors.cyberCyan,
                            ),
                          )
                        else
                          const Icon(
                            Icons.refresh,
                            size: 13,
                            color: CrimsonColors.textMuted,
                          ),
                      ],
                    ),
                    const SizedBox(height: 8),

                    // 2x2 Telemetri ızgarası
                    Row(
                      children: [
                        Expanded(
                          child: _MetricTile(
                            label: 'CPU',
                            value: _fmtPct(telemetry.cpuPercent),
                            accent: _usageColor(
                              telemetry.cpuPercent,
                              CrimsonColors.acidGreen,
                            ),
                          ),
                        ),
                        const SizedBox(width: 6),
                        Expanded(
                          child: _MetricTile(
                            label: 'RAM',
                            value: _fmtPct(telemetry.ramPercent),
                            accent: _usageColor(
                              telemetry.ramPercent,
                              CrimsonColors.cyberCyan,
                            ),
                          ),
                        ),
                      ],
                    ),
                    const SizedBox(height: 6),
                    Row(
                      children: [
                        Expanded(
                          child: _MetricTile(
                            label: 'RTX 3060',
                            value: _fmtTemp(telemetry.gpuTempC),
                            accent: _tempColor(telemetry.gpuTempC),
                          ),
                        ),
                        const SizedBox(width: 6),
                        Expanded(
                          child: _MetricTile(
                            label: 'AYLIK',
                            value: _fmtMoney(
                              telemetry.monthlyTotal,
                              telemetry.monthlyCurrency,
                            ),
                            accent: CrimsonColors.textPrimary,
                          ),
                        ),
                      ],
                    ),
                    const SizedBox(height: 7),

                    // Alt bilgi veya hata satırı
                    Text(
                      telemetry.online
                          ? (telemetry.uptimeHuman != null
                              ? 'Açık: ${telemetry.uptimeHuman} · Dokun yenile'
                              : 'Yenilemek için dokunun')
                          : (telemetry.error ?? 'PC bağlantısı yok · Dokun'),
                      maxLines: 2,
                      overflow: TextOverflow.ellipsis,
                      textAlign: TextAlign.center,
                      style: TextStyle(
                        color: telemetry.online
                            ? CrimsonColors.textMuted
                            : CrimsonColors.flameYellow,
                        fontSize: 9,
                      ),
                    ),
                  ],
                ),
              ),
            ),
          );
        },
      ),
    );
  }
}

class _MetricTile extends StatelessWidget {
  const _MetricTile({
    required this.label,
    required this.value,
    required this.accent,
  });

  final String label;
  final String value;
  final Color accent;

  @override
  Widget build(BuildContext context) {
    return Container(
      padding: const EdgeInsets.symmetric(horizontal: 6, vertical: 8),
      decoration: BoxDecoration(
        color: CrimsonColors.surface1,
        borderRadius: BorderRadius.circular(10),
        border: Border.all(color: CrimsonColors.border),
      ),
      child: Column(
        mainAxisSize: MainAxisSize.min,
        children: [
          Text(
            label,
            maxLines: 1,
            overflow: TextOverflow.ellipsis,
            style: const TextStyle(
              color: CrimsonColors.textMuted,
              fontSize: 8.5,
              fontWeight: FontWeight.w600,
              letterSpacing: 0.7,
            ),
          ),
          const SizedBox(height: 3),
          FittedBox(
            fit: BoxFit.scaleDown,
            child: Text(
              value,
              style: TextStyle(
                color: accent,
                fontSize: 16,
                fontWeight: FontWeight.w700,
                fontFeatures: const [FontFeature.tabularFigures()],
              ),
            ),
          ),
        ],
      ),
    );
  }
}
