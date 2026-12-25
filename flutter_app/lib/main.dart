import 'dart:async';
import 'dart:io' show Platform;

import 'package:flutter/foundation.dart';
import 'package:material_ui/material_ui.dart';

import 'services/api_client.dart';
import 'services/tray_service.dart';
import 'theme/crimson_theme.dart';
import 'widgets/main_shell.dart';

Future<void> main() async {
  WidgetsFlutterBinding.ensureInitialized();
  if (!kIsWeb && Platform.isWindows) {
    await TrayService.instance.ensureWindowInitialized();
  }
  runApp(GeceLenaApp(api: GeceLenaApiClient()));
  if (!kIsWeb && Platform.isWindows) {
    unawaited(TrayService.instance.initialize());
  }
}

class GeceLenaApp extends StatefulWidget {
  const GeceLenaApp({super.key, required this.api});
  final GeceLenaApiClient api;

  @override
  State<GeceLenaApp> createState() => _GeceLenaAppState();
}

class _GeceLenaAppState extends State<GeceLenaApp> {
  @override
  void dispose() {
    widget.api.dispose();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    return MaterialApp(
      title: 'Gece Lena — Exile Cyber Labs',
      debugShowCheckedModeBanner: false,
      theme: CrimsonTheme.dark(),
      darkTheme: CrimsonTheme.dark(),
      themeMode: ThemeMode.dark,
      builder: (context, child) => ExcludeSemantics(
        excluding: !kIsWeb && Platform.isWindows,
        child: child ?? const SizedBox.shrink(),
      ),
      home: MainShell(api: widget.api),
    );
  }
}
