import 'package:material_ui/material_ui.dart';

/// Palet 2 — Crimson Lab (Galaxy Watch8 Classic AMOLED)
class CrimsonColors {
  CrimsonColors._();

  static const Color amoledBlack = Color(0xFF000000);
  static const Color canvas = Color(0xFF09080A);
  static const Color surface1 = Color(0xFF131115);
  static const Color surface2 = Color(0xFF1E1B21);
  static const Color border = Color(0xFF312B36);
  static const Color textPrimary = Color(0xFFFAF8F5);
  static const Color textMuted = Color(0xFF9A929E);

  /// Mercan — nabız ve birincil aksiyonlar
  static const Color crimson = Color(0xFFF25C7A);

  /// Asit yeşil — PC çevrimiçi ve başarı durumu
  static const Color acidGreen = Color(0xFFC8EB78);

  /// Alev sarısı — uyarı, ışık ve sensör bekleme
  static const Color flameYellow = Color(0xFFEFEA6E);

  /// Siber cyan — ağ, Tailscale ve ekran görüntüsü
  static const Color cyberCyan = Color(0xFF4EC5D4);
}

ThemeData buildCrimsonWearTheme() {
  const colorScheme = ColorScheme.dark(
    primary: CrimsonColors.crimson,
    onPrimary: CrimsonColors.amoledBlack,
    secondary: CrimsonColors.acidGreen,
    onSecondary: CrimsonColors.amoledBlack,
    tertiary: CrimsonColors.cyberCyan,
    onTertiary: CrimsonColors.amoledBlack,
    surface: CrimsonColors.surface1,
    onSurface: CrimsonColors.textPrimary,
    error: CrimsonColors.crimson,
    onError: CrimsonColors.amoledBlack,
  );

  return ThemeData(
    useMaterial3: true,
    brightness: Brightness.dark,
    colorScheme: colorScheme,
    scaffoldBackgroundColor: CrimsonColors.amoledBlack,
    canvasColor: CrimsonColors.amoledBlack,
    dividerColor: CrimsonColors.border,
    textTheme: const TextTheme(
      displayLarge: TextStyle(
        color: CrimsonColors.textPrimary,
        fontWeight: FontWeight.w700,
        letterSpacing: -1.0,
        fontFeatures: [FontFeature.tabularFigures()],
      ),
      titleMedium: TextStyle(
        color: CrimsonColors.textPrimary,
        fontWeight: FontWeight.w600,
        fontSize: 13,
      ),
      bodyMedium: TextStyle(
        color: CrimsonColors.textPrimary,
        fontSize: 12,
      ),
      bodySmall: TextStyle(
        color: CrimsonColors.textMuted,
        fontSize: 10,
      ),
      labelSmall: TextStyle(
        color: CrimsonColors.textMuted,
        fontSize: 9,
        fontWeight: FontWeight.w600,
        letterSpacing: 0.9,
      ),
    ),
    inputDecorationTheme: InputDecorationTheme(
      filled: true,
      fillColor: CrimsonColors.surface2,
      isDense: true,
      contentPadding: const EdgeInsets.symmetric(horizontal: 10, vertical: 8),
      border: OutlineInputBorder(
        borderRadius: BorderRadius.circular(8),
        borderSide: const BorderSide(color: CrimsonColors.border),
      ),
      enabledBorder: OutlineInputBorder(
        borderRadius: BorderRadius.circular(8),
        borderSide: const BorderSide(color: CrimsonColors.border),
      ),
      focusedBorder: OutlineInputBorder(
        borderRadius: BorderRadius.circular(8),
        borderSide: const BorderSide(color: CrimsonColors.cyberCyan),
      ),
      labelStyle: const TextStyle(
        color: CrimsonColors.textMuted,
        fontSize: 10,
      ),
      hintStyle: const TextStyle(
        color: CrimsonColors.textMuted,
        fontSize: 10,
      ),
    ),
  );
}
