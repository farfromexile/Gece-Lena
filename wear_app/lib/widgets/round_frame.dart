import 'dart:math' as math;

import 'package:material_ui/material_ui.dart';

import '../theme/crimson_theme.dart';

/// Yuvarlak Galaxy Watch8 Classic ekranı için güvenli dairesel kenar boşlukları.
class RoundWatchFrame extends StatelessWidget {
  const RoundWatchFrame({
    super.key,
    required this.child,
    this.bottomReserve = 16,
  });

  final Widget child;
  final double bottomReserve;

  @override
  Widget build(BuildContext context) {
    final size = MediaQuery.sizeOf(context);
    final shortest = math.min(size.width, size.height);
    // Daire içine sığan güvenli kare oranına yakın kompakt iç boşluk.
    final isCompactWatch = shortest <= 320;
    final horizontalPad = isCompactWatch ? shortest * 0.11 : 18.0;
    final topPad = isCompactWatch ? shortest * 0.085 : 14.0;

    return ColoredBox(
      color: CrimsonColors.amoledBlack,
      child: Center(
        child: ConstrainedBox(
          constraints: const BoxConstraints(maxWidth: 420, maxHeight: 420),
          child: Padding(
            padding: EdgeInsets.fromLTRB(
              horizontalPad,
              topPad,
              horizontalPad,
              bottomReserve,
            ),
            child: child,
          ),
        ),
      ),
    );
  }
}

/// 3 ekranlı PageView için minimal alt sayfa noktaları.
class PageIndicatorDots extends StatelessWidget {
  const PageIndicatorDots({
    super.key,
    required this.count,
    required this.currentIndex,
  });

  final int count;
  final int currentIndex;

  @override
  Widget build(BuildContext context) {
    return Row(
      mainAxisSize: MainAxisSize.min,
      children: List.generate(count, (index) {
        final active = index == currentIndex;
        return AnimatedContainer(
          duration: const Duration(milliseconds: 180),
          margin: const EdgeInsets.symmetric(horizontal: 3),
          width: active ? 10 : 5,
          height: 5,
          decoration: BoxDecoration(
            color: active ? CrimsonColors.crimson : CrimsonColors.border,
            borderRadius: BorderRadius.circular(3),
          ),
        );
      }),
    );
  }
}

/// İnce durum noktası (PC çevrimiçi / sensör canlı).
class StatusDot extends StatelessWidget {
  const StatusDot({
    super.key,
    required this.color,
    this.size = 7,
  });

  final Color color;
  final double size;

  @override
  Widget build(BuildContext context) {
    return Container(
      width: size,
      height: size,
      decoration: BoxDecoration(
        color: color,
        shape: BoxShape.circle,
      ),
    );
  }
}
