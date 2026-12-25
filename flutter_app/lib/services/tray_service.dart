import 'dart:io' show Platform;

import 'package:flutter/foundation.dart';
import 'package:material_ui/material_ui.dart' show Size;
import 'package:tray_manager/tray_manager.dart';
import 'package:window_manager/window_manager.dart';

/// Yalnızca Windows masaüstünde pencereyi sistem tepsisine gizler ve tepsi menüsünü yönetir.
class TrayService with WindowListener, TrayListener {
  TrayService._();
  static final TrayService instance = TrayService._();

  bool _initialized = false;

  Future<void> initialize() async {
    if (_initialized || kIsWeb || !Platform.isWindows) return;
    _initialized = true;

    try {
      await windowManager.ensureInitialized();
      const windowOptions = WindowOptions(
        size: Size(1360, 840),
        minimumSize: Size(980, 660),
        center: true,
        title: 'Gece Lena — Exile Cyber Labs',
      );
      await windowManager.waitUntilReadyToShow(windowOptions, () async {
        await windowManager.show();
        await windowManager.focus();
      });

      // X tuşuna basıldığında kapanmak yerine sistem tepsisine gizle.
      await windowManager.setPreventClose(true);
      windowManager.addListener(this);

      await trayManager.setIcon('assets/icons/gece_lena_icon.ico');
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
    } catch (e) {
      debugPrint('TrayService başlatma uyarısı: $e');
    }
  }

  Future<void> showMainWindow() async {
    if (kIsWeb || !Platform.isWindows) return;
    await windowManager.show();
    await windowManager.focus();
  }

  Future<void> quitApp() async {
    if (kIsWeb || !Platform.isWindows) return;
    await windowManager.setPreventClose(false);
    await trayManager.destroy();
    await windowManager.close();
  }

  @override
  void onWindowClose() async {
    if (kIsWeb || !Platform.isWindows) return;
    final prevent = await windowManager.isPreventClose();
    if (prevent) {
      await windowManager.hide();
    }
  }

  @override
  void onTrayIconMouseDown() {
    showMainWindow();
  }

  @override
  void onTrayIconRightMouseDown() {
    trayManager.popUpContextMenu();
  }

  @override
  void onTrayMenuItemClick(MenuItem menuItem) {
    switch (menuItem.key) {
      case 'show':
        showMainWindow();
      case 'exit':
        quitApp();
    }
  }
}
