import 'package:material_ui/material_ui.dart';

/// Palet 2 — Crimson Lab renk tokenları.
/// Yasak: mor/indigo gradyanlar, neon gölge çorbası, sahte veri.
abstract final class CrimsonColors {
  static const Color canvas = Color(0xFF09080A);
  static const Color surface1 = Color(0xFF131115);
  static const Color surface2 = Color(0xFF1E1B21);
  static const Color border = Color(0xFF312B36);
  static const Color textPrimary = Color(0xFFFAF8F5);
  static const Color textMuted = Color(0xFF9A929E);

  static const Color crimson = Color(0xFFF25C7A);
  static const Color acid = Color(0xFFC8EB78);
  static const Color flame = Color(0xFFEFEA6E);
  static const Color cyan = Color(0xFF4EC5D4);

  static const Color crimsonDim = Color(0x22F25C7A);
  static const Color acidDim = Color(0x22C8EB78);
  static const Color flameDim = Color(0x22EFEA6E);
  static const Color cyanDim = Color(0x224EC5D4);
}

abstract final class CrimsonTextStyles {
  static const List<FontFeature> tabular = [FontFeature.tabularFigures()];

  static const TextStyle pageTitle = TextStyle(
    fontSize: 21,
    fontWeight: FontWeight.w600,
    color: CrimsonColors.textPrimary,
    letterSpacing: -0.4,
    height: 1.2,
  );

  static const TextStyle sectionTitle = TextStyle(
    fontSize: 14.5,
    fontWeight: FontWeight.w600,
    color: CrimsonColors.textPrimary,
    letterSpacing: -0.15,
    height: 1.3,
  );

  static const TextStyle eyebrow = TextStyle(
    fontSize: 10.5,
    fontWeight: FontWeight.w600,
    color: CrimsonColors.textMuted,
    letterSpacing: 1.05,
    height: 1.2,
  );

  static const TextStyle kpiValue = TextStyle(
    fontSize: 26,
    fontWeight: FontWeight.w600,
    color: CrimsonColors.textPrimary,
    letterSpacing: -0.6,
    height: 1.1,
    fontFeatures: tabular,
  );

  static const TextStyle body = TextStyle(
    fontSize: 13.5,
    fontWeight: FontWeight.w400,
    color: CrimsonColors.textPrimary,
    height: 1.45,
  );

  static const TextStyle muted = TextStyle(
    fontSize: 12.5,
    fontWeight: FontWeight.w400,
    color: CrimsonColors.textMuted,
    height: 1.4,
  );

  static const TextStyle mono = TextStyle(
    fontSize: 12,
    fontWeight: FontWeight.w400,
    color: CrimsonColors.textPrimary,
    fontFeatures: tabular,
    height: 1.35,
  );

  static const TextStyle monoMuted = TextStyle(
    fontSize: 11.5,
    fontWeight: FontWeight.w400,
    color: CrimsonColors.textMuted,
    fontFeatures: tabular,
    height: 1.35,
  );
}

abstract final class CrimsonTheme {
  static ThemeData dark() {
    const colorScheme = ColorScheme.dark(
      primary: CrimsonColors.crimson,
      onPrimary: CrimsonColors.canvas,
      secondary: CrimsonColors.acid,
      onSecondary: CrimsonColors.canvas,
      tertiary: CrimsonColors.cyan,
      onTertiary: CrimsonColors.canvas,
      surface: CrimsonColors.surface1,
      onSurface: CrimsonColors.textPrimary,
      onSurfaceVariant: CrimsonColors.textMuted,
      error: CrimsonColors.crimson,
      onError: CrimsonColors.canvas,
      outline: CrimsonColors.border,
      outlineVariant: CrimsonColors.border,
    );

    final baseBorder = OutlineInputBorder(
      borderRadius: BorderRadius.circular(4),
      borderSide: const BorderSide(color: CrimsonColors.border, width: 1),
    );

    return ThemeData(
      useMaterial3: true,
      brightness: Brightness.dark,
      colorScheme: colorScheme,
      scaffoldBackgroundColor: CrimsonColors.canvas,
      canvasColor: CrimsonColors.canvas,
      cardColor: CrimsonColors.surface1,
      dividerColor: CrimsonColors.border,
      splashFactory: InkRipple.splashFactory,
      dividerTheme: const DividerThemeData(
        color: CrimsonColors.border,
        thickness: 1,
        space: 1,
      ),
      cardTheme: CardThemeData(
        color: CrimsonColors.surface1,
        elevation: 0,
        margin: EdgeInsets.zero,
        shape: RoundedRectangleBorder(
          borderRadius: BorderRadius.circular(6),
          side: const BorderSide(color: CrimsonColors.border, width: 1),
        ),
      ),
      appBarTheme: const AppBarTheme(
        backgroundColor: CrimsonColors.surface1,
        foregroundColor: CrimsonColors.textPrimary,
        elevation: 0,
        scrolledUnderElevation: 0,
        surfaceTintColor: Colors.transparent,
      ),
      inputDecorationTheme: InputDecorationTheme(
        filled: true,
        fillColor: CrimsonColors.surface2,
        isDense: true,
        contentPadding: const EdgeInsets.symmetric(horizontal: 12, vertical: 11),
        hintStyle: const TextStyle(color: CrimsonColors.textMuted, fontSize: 13),
        labelStyle: const TextStyle(color: CrimsonColors.textMuted, fontSize: 12.5),
        border: baseBorder,
        enabledBorder: baseBorder,
        focusedBorder: baseBorder.copyWith(
          borderSide: const BorderSide(color: CrimsonColors.crimson, width: 1),
        ),
        errorBorder: baseBorder.copyWith(
          borderSide: const BorderSide(color: CrimsonColors.crimson, width: 1),
        ),
      ),
      elevatedButtonTheme: ElevatedButtonThemeData(
        style: ElevatedButton.styleFrom(
          backgroundColor: CrimsonColors.crimson,
          foregroundColor: CrimsonColors.canvas,
          disabledBackgroundColor: CrimsonColors.surface2,
          disabledForegroundColor: CrimsonColors.textMuted,
          elevation: 0,
          padding: const EdgeInsets.symmetric(horizontal: 14, vertical: 11),
          textStyle: const TextStyle(fontSize: 13, fontWeight: FontWeight.w600),
          shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(4)),
        ),
      ),
      outlinedButtonTheme: OutlinedButtonThemeData(
        style: OutlinedButton.styleFrom(
          foregroundColor: CrimsonColors.textPrimary,
          backgroundColor: CrimsonColors.surface2,
          elevation: 0,
          padding: const EdgeInsets.symmetric(horizontal: 13, vertical: 10),
          side: const BorderSide(color: CrimsonColors.border, width: 1),
          textStyle: const TextStyle(fontSize: 12.5, fontWeight: FontWeight.w500),
          shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(4)),
        ),
      ),
      textButtonTheme: TextButtonThemeData(
        style: TextButton.styleFrom(
          foregroundColor: CrimsonColors.crimson,
          textStyle: const TextStyle(fontSize: 12.5, fontWeight: FontWeight.w600),
          shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(4)),
        ),
      ),
      navigationBarTheme: NavigationBarThemeData(
        backgroundColor: CrimsonColors.surface1,
        indicatorColor: CrimsonColors.crimsonDim,
        elevation: 0,
        height: 64,
        labelTextStyle: WidgetStateProperty.resolveWith((states) {
          final selected = states.contains(WidgetState.selected);
          return TextStyle(
            fontSize: 11,
            fontWeight: selected ? FontWeight.w600 : FontWeight.w500,
            color: selected ? CrimsonColors.crimson : CrimsonColors.textMuted,
          );
        }),
        iconTheme: WidgetStateProperty.resolveWith((states) {
          final selected = states.contains(WidgetState.selected);
          return IconThemeData(
            size: 20,
            color: selected ? CrimsonColors.crimson : CrimsonColors.textMuted,
          );
        }),
      ),
      sliderTheme: SliderThemeData(
        activeTrackColor: CrimsonColors.crimson,
        inactiveTrackColor: CrimsonColors.border,
        thumbColor: CrimsonColors.textPrimary,
        overlayColor: CrimsonColors.crimsonDim,
        trackHeight: 3,
        thumbShape: const RoundSliderThumbShape(enabledThumbRadius: 6),
      ),
      snackBarTheme: SnackBarThemeData(
        backgroundColor: CrimsonColors.surface2,
        contentTextStyle: const TextStyle(color: CrimsonColors.textPrimary, fontSize: 13),
        shape: RoundedRectangleBorder(
          borderRadius: BorderRadius.circular(4),
          side: const BorderSide(color: CrimsonColors.border, width: 1),
        ),
        behavior: SnackBarBehavior.floating,
      ),
      switchTheme: SwitchThemeData(
        thumbColor: WidgetStateProperty.resolveWith((states) {
          return states.contains(WidgetState.selected)
              ? CrimsonColors.canvas
              : CrimsonColors.textMuted;
        }),
        trackColor: WidgetStateProperty.resolveWith((states) {
          return states.contains(WidgetState.selected)
              ? CrimsonColors.acid
              : CrimsonColors.surface2;
        }),
        trackOutlineColor: WidgetStateProperty.all(CrimsonColors.border),
      ),
      chipTheme: ChipThemeData(
        backgroundColor: CrimsonColors.surface2,
        selectedColor: CrimsonColors.crimsonDim,
        side: const BorderSide(color: CrimsonColors.border, width: 1),
        shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(4)),
        labelStyle: const TextStyle(color: CrimsonColors.textPrimary, fontSize: 12),
      ),
    );
  }
}

/// 1px keskin kenarlıklı Crimson Lab panel bileşeni.
class LabPanel extends StatelessWidget {
  const LabPanel({
    super.key,
    required this.child,
    this.padding = const EdgeInsets.all(16),
    this.accentBorder,
    this.backgroundColor = CrimsonColors.surface1,
  });

  final Widget child;
  final EdgeInsetsGeometry padding;
  final Color? accentBorder;
  final Color backgroundColor;

  @override
  Widget build(BuildContext context) {
    return Container(
      decoration: BoxDecoration(
        color: backgroundColor,
        borderRadius: BorderRadius.circular(6),
        border: Border.all(
          color: accentBorder ?? CrimsonColors.border,
          width: 1,
        ),
      ),
      padding: padding,
      child: child,
    );
  }
}

class SectionHeader extends StatelessWidget {
  const SectionHeader({
    super.key,
    required this.eyebrow,
    required this.title,
    this.trailing,
    this.accentColor = CrimsonColors.crimson,
  });

  final String eyebrow;
  final String title;
  final Widget? trailing;
  final Color accentColor;

  @override
  Widget build(BuildContext context) {
    return Row(
      crossAxisAlignment: CrossAxisAlignment.center,
      children: [
        Container(
          width: 3,
          height: 24,
          decoration: BoxDecoration(
            color: accentColor,
            borderRadius: BorderRadius.circular(1),
          ),
        ),
        const SizedBox(width: 10),
        Expanded(
          child: Column(
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              Text(eyebrow.toUpperCase(), style: CrimsonTextStyles.eyebrow),
              const SizedBox(height: 1),
              Text(title, style: CrimsonTextStyles.sectionTitle),
            ],
          ),
        ),
        ?trailing,
      ],
    );
  }
}

class StatusPill extends StatelessWidget {
  const StatusPill({
    super.key,
    required this.label,
    required this.color,
    this.showDot = true,
  });

  final String label;
  final Color color;
  final bool showDot;

  @override
  Widget build(BuildContext context) {
    return Container(
      padding: const EdgeInsets.symmetric(horizontal: 8, vertical: 4),
      decoration: BoxDecoration(
        color: color.withValues(alpha: 0.14),
        borderRadius: BorderRadius.circular(4),
        border: Border.all(color: color.withValues(alpha: 0.45), width: 1),
      ),
      child: Row(
        mainAxisSize: MainAxisSize.min,
        children: [
          if (showDot) ...[
            Container(
              width: 6,
              height: 6,
              decoration: BoxDecoration(color: color, shape: BoxShape.circle),
            ),
            const SizedBox(width: 6),
          ],
          Flexible(
            child: Text(
              label,
              maxLines: 1,
              overflow: TextOverflow.ellipsis,
              style: TextStyle(
                color: color,
                fontSize: 11,
                fontWeight: FontWeight.w600,
                fontFeatures: CrimsonTextStyles.tabular,
              ),
            ),
          ),
        ],
      ),
    );
  }
}
