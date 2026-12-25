import 'dart:io' show Directory, File, FileMode, Platform;

import 'package:flutter/foundation.dart';
import 'package:material_ui/material_ui.dart' show Size;
import 'package:tray_manager/tray_manager.dart';
import 'package:window_manager/window_manager.dart';

/// Yalnızca Windows masaüstünde pencereyi sistem tepsisine gizler ve tepsi menüsünü yönetir.
class TrayService with WindowListener, TrayListener {
  TrayService._();
  static final TrayService instance = TrayService._();

  bool _initialized = false;
  bool _windowReady = false;

  void _log(String msg) {
    debugPrint('[TrayService] $msg');
    if (kIsWeb || !Platform.isWindows) return;
    try {
      final base = Platform.environment['LOCALAPPDATA'] ?? Directory.systemTemp.path;
      final dir = Directory('$base\\GeceLena');
      if (!dir.existsSync()) {
        dir.createSync(recursive: true);
      }
      final file = File('${dir.path}\\tray.log');
      final ts = DateTime.now().toIso8601String();
      file.writeAsStringSync('[$ts] $msg\n', mode: FileMode.append, flush: true);
    } catch (_) {}
  }

  /// `runApp()` öncesinde yalnızca `windowManager.ensureInitialized()` çağrılmalıdır.
  Future<void> ensureWindowInitialized() async {
    if (_windowReady || kIsWeb || !Platform.isWindows) return;
    try {
      await windowManager.ensureInitialized();
      _windowReady = true;
      _log('WINDOW_INIT_OK');
    } catch (e) {
      _log('WINDOW_INIT_ERROR: $e');
    }
  }

  /// `runApp()` sonrasında bloklamadan pencere + tepsi kurulumunu tamamlar.
  Future<void> initialize() async {
    if (_initialized || kIsWeb || !Platform.isWindows) return;
    _initialized = true;

    await ensureWindowInitialized();

    // 1. Pencere kapatma -> tepsiye gizleme (waitUntilReadyToShow arkasına gizlenmez!)
    try {
      await windowManager.setPreventClose(true);
      windowManager.addListener(this);
      await windowManager.setMinimumSize(const Size(980, 660));
      await windowManager.setTitle('Gece Lena — Exile Cyber Labs');
      final prevent = await windowManager.isPreventClose();
      _log('PREVENT_CLOSE_OK (isPreventClose=$prevent)');
    } catch (e) {
      _log('PREVENT_CLOSE_ERROR: $e');
    }

    // 2. Sistem tepsisi ikonu
    const iconAsset = 'assets/icons/gece_lena_icon.ico';
    try {
      final exeDir = File(Platform.resolvedExecutable).parent.path;
      final fullIconPath = '$exeDir\\data\\flutter_assets\\assets\\icons\\gece_lena_icon.ico';
      final exists = File(fullIconPath).existsSync();
      _log('TRAY_ICON_PATH=$fullIconPath (exists=$exists)');
      await trayManager.setIcon(iconAsset);
      _log('TRAY_ICON_OK');
    } catch (e) {
      _log('TRAY_ICON_ERROR: $e');
    }

    // 3. Tooltip + sağ tık menüsü + dinleyici
    try {
      await trayManager.setToolTip('Gece Lena — Exile Cyber Labs');
      await trayManager.setContextMenu(
        Menu(
          items: [
            MenuItem(key: 'show', label: "Gece Lena'yı Aç"),
            MenuItem.separator(),
            MenuItem(key: 'exit', label: 'Çıkış'),
          ],
        ),
      );
      trayManager.addListener(this);
      _log('TRAY_MENU_OK');
    } catch (e) {
      _log('TRAY_MENU_ERROR: $e');
    }
  }

  Future<void> hideToTray() async {
    if (kIsWeb || !Platform.isWindows) return;
    try {
      await windowManager.hide();
      _log('WINDOW_HIDDEN_TO_TRAY');
    } catch (e) {
      _log('WINDOW_HIDE_ERROR: $e');
    }
  }

  Future<void> showMainWindow() async {
    if (kIsWeb || !Platform.isWindows) return;
    try {
      await windowManager.show();
      await windowManager.focus();
      _log('WINDOW_SHOWN');
    } catch (e) {
      _log('WINDOW_SHOW_ERROR: $e');
    }
  }

  Future<void> quitApp() async {
    if (kIsWeb || !Platform.isWindows) return;
    _log('QUIT_REQUESTED');
    try {
      await windowManager.setPreventClose(false);
    } catch (_) {}
    try {
      await trayManager.destroy();
    } catch (_) {}
    try {
      await windowManager.close();
    } catch (_) {}
  }

  @override
  void onWindowClose() async {
    if (kIsWeb || !Platform.isWindows) return;
    final prevent = await windowManager.isPreventClose();
    _log('ON_WINDOW_CLOSE (prevent=$prevent)');
    if (prevent) {
      await hideToTray();
    }
  }

  @override
  void onTrayIconMouseDown() {
    showMainWindow();
  }

  @override
  void onTrayIconMouseUp() {
    showMainWindow();
  }

  @override
  void onTrayIconRightMouseDown() {
    trayManager.popUpContextMenu();
  }

  @override
  void onTrayIconRightMouseUp() {
    trayManager.popUpContextMenu();
  }

  @override
  void onTrayMenuItemClick(MenuItem menuItem) {
    _log('TRAY_MENU_CLICK=${menuItem.key}');
    switch (menuItem.key) {
      case 'show':
        showMainWindow();
      case 'exit':
        quitApp();
    }
  }
}
