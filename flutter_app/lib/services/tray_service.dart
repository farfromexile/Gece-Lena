import 'dart:io' show Directory, File, FileMode, Platform, exit;

import 'package:flutter/foundation.dart';
import 'package:material_ui/material_ui.dart' show Size;
import 'package:tray_manager/tray_manager.dart';
import 'package:window_manager/window_manager.dart'
    show
        SizeToNative,
        Window,
        WindowCloseRequestedEvent,
        WindowManager;

/// Yalnızca Windows masaüstünde modern nativeapi (`window_manager 0.7.2` + `tray_manager 0.9.2`)
/// ile pencereyi sistem tepsisine gizler ve tepsi menüsünü yönetir.
class TrayService {
  TrayService._();
  static final TrayService instance = TrayService._();

  bool _initialized = false;
  bool _preventClose = true;
  Window? _window;
  TrayIcon? _trayIcon;
  Menu? _menu;
  MenuItem? _showItem;
  MenuItem? _exitItem;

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

  /// `runApp()` öncesinde mevcut native pencere referansını doğrulamak için çağrılır.
  Future<void> ensureWindowInitialized() async {
    if (kIsWeb || !Platform.isWindows) return;
    try {
      _window = WindowManager.instance.getCurrent();
      _log('WINDOW_INIT_OK (found=${_window != null})');
    } catch (e) {
      _log('WINDOW_INIT_ERROR: $e');
    }
  }

  /// `runApp()` sonrasında bloklamadan pencere + tepsi kurulumunu tamamlar.
  Future<void> initialize() async {
    if (_initialized || kIsWeb || !Platform.isWindows) return;
    _initialized = true;

    // 1. Pencere kapatma -> tepsiye gizleme (nativeapi WindowCloseRequestedEvent)
    try {
      final win = _window ?? WindowManager.instance.getCurrent();
      _window = win;
      if (win != null) {
        win.title = 'Gece Lena — Exile Cyber Labs';
        win.minimumSize = const Size(980, 660).toNative();
        win.addListener((event) {
          if (event is WindowCloseRequestedEvent) {
            _log('ON_WINDOW_CLOSE (prevent=$_preventClose)');
            if (_preventClose) {
              event.request.cancel();
              hideToTray();
            }
          }
        });
        _log('PREVENT_CLOSE_OK (nativeapi)');
      } else {
        _log('PREVENT_CLOSE_ERROR: current window null');
      }
    } catch (e) {
      _log('PREVENT_CLOSE_ERROR: $e');
    }

    // 2. Sistem tepsisi ikonu
    try {
      final tray = TrayIcon.create();
      if (tray == null) {
        _log('TRAY_ICON_ERROR: TrayIcon.create() returned null');
        return;
      }
      _trayIcon = tray;

      final exeDir = File(Platform.resolvedExecutable).parent.path;
      final fullIconPath =
          '$exeDir\\data\\flutter_assets\\assets\\icons\\gece_lena_icon.ico';
      final exists = File(fullIconPath).existsSync();
      _log('TRAY_ICON_PATH=$fullIconPath (exists=$exists)');

      if (exists) {
        tray.icon = Image.fromFile(fullIconPath);
      } else {
        tray.icon = ImageAsset.fromAsset('assets/icons/gece_lena_icon.ico');
      }
      tray.setTooltip('Gece Lena — Exile Cyber Labs');
      _log('TRAY_ICON_OK');
    } catch (e) {
      _log('TRAY_ICON_ERROR: $e');
    }

    // 3. Sağ tık menüsü + sol tık pencere açma
    try {
      final tray = _trayIcon;
      if (tray == null) return;

      final menu = Menu.create();
      if (menu != null) {
        _menu = menu;
        final showItem = MenuItem.createWithLabelAndType(
          "Gece Lena'yı Aç",
          MenuItemType.normal,
        );
        if (showItem != null) {
          _showItem = showItem;
          showItem.addListener((event) {
            if (event is MenuItemClickedEvent) {
              _log('TRAY_MENU_CLICK=show');
              showMainWindow();
            }
          });
          menu.addItem(showItem);
        }
        menu.addSeparator();
        final exitItem = MenuItem.createWithLabelAndType(
          'Çıkış',
          MenuItemType.normal,
        );
        if (exitItem != null) {
          _exitItem = exitItem;
          exitItem.addListener((event) {
            if (event is MenuItemClickedEvent) {
              _log('TRAY_MENU_CLICK=exit');
              quitApp();
            }
          });
          menu.addItem(exitItem);
        }
        tray.setContextMenu(menu);
        tray.setContextMenuTrigger(ContextMenuTrigger.rightClicked);
      }

      tray.addListener((event) {
        if (event is TrayIconClickedEvent ||
            event is TrayIconDoubleClickedEvent) {
          _log('TRAY_CLICK_SHOW');
          showMainWindow();
        }
      });

      tray.setVisible(true);
      _log('TRAY_MENU_OK');
    } catch (e) {
      _log('TRAY_MENU_ERROR: $e');
    }
  }

  Future<void> hideToTray() async {
    if (kIsWeb || !Platform.isWindows) return;
    try {
      (_window ?? WindowManager.instance.getCurrent())?.hide();
      _log('WINDOW_HIDDEN_TO_TRAY');
    } catch (e) {
      _log('WINDOW_HIDE_ERROR: $e');
    }
  }

  Future<void> showMainWindow() async {
    if (kIsWeb || !Platform.isWindows) return;
    try {
      final win = _window ?? WindowManager.instance.getCurrent();
      win?.show();
      win?.focus();
      _log('WINDOW_SHOWN');
    } catch (e) {
      _log('WINDOW_SHOW_ERROR: $e');
    }
  }

  Future<void> quitApp() async {
    if (kIsWeb || !Platform.isWindows) return;
    _log('QUIT_REQUESTED');
    _preventClose = false;
    try {
      _trayIcon?.setVisible(false);
    } catch (_) {}
    try {
      _showItem = null;
      _exitItem = null;
      _menu = null;
      _trayIcon = null;
    } catch (_) {}
    exit(0);
  }

  // Referansların GC tarafından erken toplanmasını önler.
  Object? get debugKeepAlive => (_menu, _showItem, _exitItem);
}
