import 'package:material_ui/material_ui.dart';

import '../models/wear_models.dart';
import '../theme/crimson_theme.dart';
import '../widgets/round_frame.dart';

/// Ekran 1 — Ana Saat & Canlı Nabız Ekranı.
class WatchHeartRateScreen extends StatelessWidget {
  const WatchHeartRateScreen({
    super.key,
    required this.now,
    required this.userName,
    required this.pcOnline,
    required this.reading,
    required this.syncStatus,
    required this.isBusy,
    required this.autoSendEnabled,
    required this.onSendNow,
    required this.onRequestPermission,
  });

  final DateTime now;
  final String userName;
  final bool pcOnline;
  final HeartRateReading? reading;
  final String syncStatus;
  final bool isBusy;
  final bool autoSendEnabled;
  final VoidCallback onSendNow;
  final VoidCallback onRequestPermission;

  String _formatClock(DateTime dt) {
    final hh = dt.hour.toString().padLeft(2, '0');
    final mm = dt.minute.toString().padLeft(2, '0');
    return '$hh:$mm';
  }

  @override
  Widget build(BuildContext context) {
    final bpmText = reading?.bpm != null ? '${reading!.bpm}' : '--';
    final permissionMissing = reading?.status == 'permission_denied';

    return RoundWatchFrame(
      bottomReserve: 20,
      child: LayoutBuilder(
        builder: (context, constraints) {
          final compact = constraints.maxHeight < 210;
          final bpmFontSize = compact ? 36.0 : 44.0;
          final avatarSize = compact ? 38.0 : 42.0;

          return SingleChildScrollView(
            physics: const BouncingScrollPhysics(),
            child: ConstrainedBox(
              constraints: BoxConstraints(minHeight: constraints.maxHeight),
              child: Column(
                mainAxisAlignment: MainAxisAlignment.center,
                mainAxisSize: MainAxisSize.min,
                children: [
                  // Üst başlık: Gece Lena yuvarlak avatar (#F25C7A ince halka) + saat/hitap + PC rozeti
                  FittedBox(
                    fit: BoxFit.scaleDown,
                    child: Row(
                      mainAxisSize: MainAxisSize.min,
                      children: [
                        Container(
                          width: avatarSize,
                          height: avatarSize,
                          decoration: BoxDecoration(
                            color: CrimsonColors.surface1,
                            shape: BoxShape.circle,
                            border: Border.all(
                              color: CrimsonColors.crimson,
                              width: 1.5,
                            ),
                          ),
                          child: ClipOval(
                            child: Image.asset(
                              'assets/images/gece_lena_avatar.png',
                              fit: BoxFit.cover,
                              alignment: Alignment.topCenter,
                              errorBuilder: (_, _, _) => const Icon(
                                Icons.auto_awesome,
                                color: CrimsonColors.crimson,
                                size: 18,
                              ),
                            ),
                          ),
                        ),
                        const SizedBox(width: 6),
                        Column(
                          mainAxisSize: MainAxisSize.min,
                          crossAxisAlignment: CrossAxisAlignment.start,
                          children: [
                            Row(
                              mainAxisSize: MainAxisSize.min,
                              children: [
                                Text(
                                  _formatClock(now),
                                  style: const TextStyle(
                                    color: CrimsonColors.textPrimary,
                                    fontSize: 12.5,
                                    fontWeight: FontWeight.w600,
                                    fontFeatures: [FontFeature.tabularFigures()],
                                  ),
                                ),
                                const SizedBox(width: 5),
                                Container(
                                  width: 3,
                                  height: 3,
                                  decoration: const BoxDecoration(
                                    color: CrimsonColors.textMuted,
                                    shape: BoxShape.circle,
                                  ),
                                ),
                                const SizedBox(width: 5),
                                Text(
                                  userName,
                                  style: const TextStyle(
                                    color: CrimsonColors.textMuted,
                                    fontSize: 10.5,
                                    fontWeight: FontWeight.w500,
                                  ),
                                ),
                              ],
                            ),
                            const SizedBox(height: 3),
                            Container(
                              padding: const EdgeInsets.symmetric(
                                horizontal: 6,
                                vertical: 2,
                              ),
                              decoration: BoxDecoration(
                                color: CrimsonColors.surface1,
                                borderRadius: BorderRadius.circular(20),
                                border: Border.all(
                                  color: pcOnline
                                      ? CrimsonColors.acidGreen
                                          .withValues(alpha: 0.45)
                                      : CrimsonColors.border,
                                ),
                              ),
                              child: Row(
                                mainAxisSize: MainAxisSize.min,
                                children: [
                                  StatusDot(
                                    color: pcOnline
                                        ? CrimsonColors.acidGreen
                                        : CrimsonColors.crimson,
                                    size: 5.5,
                                  ),
                                  const SizedBox(width: 4),
                                  Text(
                                    pcOnline ? 'PC Çevrimiçi' : 'PC Çevrimdışı',
                                    style: TextStyle(
                                      color: pcOnline
                                          ? CrimsonColors.acidGreen
                                          : CrimsonColors.textMuted,
                                      fontSize: 9,
                                      fontWeight: FontWeight.w600,
                                    ),
                                  ),
                                ],
                              ),
                            ),
                          ],
                        ),
                      ],
                    ),
                  ),
                  SizedBox(height: compact ? 5 : 8),

                  // Büyük #F25C7A canlı BPM göstergesi
                  Row(
                    mainAxisSize: MainAxisSize.min,
                    crossAxisAlignment: CrossAxisAlignment.end,
                    children: [
                      Padding(
                        padding: const EdgeInsets.only(bottom: 7, right: 4),
                        child: Icon(
                          Icons.favorite,
                          size: compact ? 16 : 20,
                          color: CrimsonColors.crimson,
                        ),
                      ),
                      Text(
                        bpmText,
                        style: TextStyle(
                          color: CrimsonColors.crimson,
                          fontSize: bpmFontSize,
                          fontWeight: FontWeight.w700,
                          height: 1.0,
                          letterSpacing: -1.5,
                          fontFeatures: const [FontFeature.tabularFigures()],
                        ),
                      ),
                      const Padding(
                        padding: EdgeInsets.only(bottom: 6, left: 4),
                        child: Text(
                          'BPM',
                          style: TextStyle(
                            color: CrimsonColors.textMuted,
                            fontSize: 10,
                            fontWeight: FontWeight.w600,
                            letterSpacing: 0.8,
                          ),
                        ),
                      ),
                    ],
                  ),
                  const SizedBox(height: 3),

                  // Sensör ve senkron durum özeti
                  Text(
                    syncStatus,
                    maxLines: 2,
                    overflow: TextOverflow.ellipsis,
                    textAlign: TextAlign.center,
                    style: TextStyle(
                      color: reading?.ok == true
                          ? CrimsonColors.textMuted
                          : CrimsonColors.flameYellow,
                      fontSize: 9.5,
                      height: 1.25,
                    ),
                  ),
                  if (autoSendEnabled) ...[
                    const SizedBox(height: 2),
                    const Text(
                      '60 sn otomatik gönderim açık',
                      style: TextStyle(
                        color: CrimsonColors.cyberCyan,
                        fontSize: 8.5,
                        fontWeight: FontWeight.w500,
                      ),
                    ),
                  ],
                  SizedBox(height: compact ? 6 : 10),

                  // İzin eksikse tek dokunuş izin butonu
                  if (permissionMissing) ...[
                    SizedBox(
                      height: 30,
                      child: OutlinedButton(
                        onPressed: isBusy ? null : onRequestPermission,
                        style: OutlinedButton.styleFrom(
                          foregroundColor: CrimsonColors.flameYellow,
                          side: const BorderSide(color: CrimsonColors.flameYellow),
                          padding: const EdgeInsets.symmetric(horizontal: 10),
                          shape: RoundedRectangleBorder(
                            borderRadius: BorderRadius.circular(16),
                          ),
                        ),
                        child: const Text(
                          'Sensör İzni Ver',
                          style: TextStyle(
                            fontSize: 10,
                            fontWeight: FontWeight.w600,
                          ),
                        ),
                      ),
                    ),
                    const SizedBox(height: 5),
                  ],

                  // Tek dokunuş birincil CTA: Şimdi Gönder / Yenile
                  SizedBox(
                    height: 34,
                    child: ElevatedButton.icon(
                      onPressed: isBusy ? null : onSendNow,
                      style: ElevatedButton.styleFrom(
                        backgroundColor: CrimsonColors.crimson,
                        foregroundColor: CrimsonColors.amoledBlack,
                        disabledBackgroundColor:
                            CrimsonColors.crimson.withValues(alpha: 0.4),
                        padding: const EdgeInsets.symmetric(horizontal: 12),
                        shape: RoundedRectangleBorder(
                          borderRadius: BorderRadius.circular(18),
                        ),
                        elevation: 0,
                      ),
                      icon: isBusy
                          ? const SizedBox(
                              width: 12,
                              height: 12,
                              child: CircularProgressIndicator(
                                strokeWidth: 2,
                                color: CrimsonColors.amoledBlack,
                              ),
                            )
                          : const Icon(Icons.sync, size: 14),
                      label: const Text(
                        'Şimdi Gönder / Yenile',
                        style: TextStyle(
                          fontSize: 10.5,
                          fontWeight: FontWeight.w700,
                        ),
                      ),
                    ),
                  ),
                ],
              ),
            ),
          );
        },
      ),
    );
  }
}
