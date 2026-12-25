import 'dart:io' show Platform;

import 'package:flutter/foundation.dart';
import 'package:material_ui/material_ui.dart';

import '../screens/chat_screen.dart';
import '../screens/command_center_screen.dart';
import '../screens/expenses_screen.dart';
import '../screens/integrations_screen.dart';
import '../screens/memory_screen.dart';
import '../screens/screen_voice_screen.dart';
import '../services/api_client.dart';
import '../services/tray_service.dart';
import '../theme/crimson_theme.dart';

class _NavItem {
  const _NavItem({
    required this.label,
    required this.shortLabel,
    required this.icon,
    required this.title,
  });

  final String label;
  final String shortLabel;
  final IconData icon;
  final String title;
}

const _navItems = <_NavItem>[
  _NavItem(
    label: 'Gece Lena',
    shortLabel: 'Lena',
    icon: Icons.auto_awesome_outlined,
    title: 'Gece Lena — Sohbet & Komut',
  ),
  _NavItem(
    label: 'Komuta Merkezi',
    shortLabel: 'Komuta',
    icon: Icons.grid_view_rounded,
    title: 'Komuta Merkezi',
  ),
  _NavItem(
    label: 'Ekran & Dikte',
    shortLabel: 'Ekran',
    icon: Icons.monitor_rounded,
    title: 'Ekran Görüntüsü & Hızlı Komut',
  ),
  _NavItem(
    label: 'Hafıza & Obsidian',
    shortLabel: 'Hafıza',
    icon: Icons.psychology_outlined,
    title: 'Hafıza, Fikir Değişikliği & Obsidian',
  ),
  _NavItem(
    label: 'Harcama & Dekont',
    shortLabel: 'Harcama',
    icon: Icons.receipt_long_outlined,
    title: 'Harcamalar & Dekont Yükleme',
  ),
  _NavItem(
    label: 'Araştırma, Blog & ADB',
    shortLabel: 'Entegr.',
    icon: Icons.hub_outlined,
    title: 'Araştırma, Blog MCP, ADB & Bağlantı',
  ),
];

class MainShell extends StatefulWidget {
  const MainShell({super.key, required this.api});
  final GeceLenaApiClient api;

  @override
  State<MainShell> createState() => _MainShellState();
}

class _MainShellState extends State<MainShell> {
  int _selectedIndex = 0;

  @override
  Widget build(BuildContext context) {
    return ListenableBuilder(
      listenable: widget.api,
      builder: (context, _) {
        return LayoutBuilder(
          builder: (context, constraints) {
            final isDesktop = constraints.maxWidth >= 900;
            final activeItem = _navItems[_selectedIndex];
            final body = IndexedStack(
              index: _selectedIndex,
              children: [
                ChatScreen(api: widget.api),
                CommandCenterScreen(api: widget.api),
                ScreenVoiceScreen(api: widget.api),
                MemoryScreen(api: widget.api),
                ExpensesScreen(api: widget.api),
                IntegrationsScreen(api: widget.api),
              ],
            );

            if (isDesktop) {
              return Scaffold(
                backgroundColor: CrimsonColors.canvas,
                body: Row(
                  children: [
                    _DesktopSidebar(
                      api: widget.api,
                      selectedIndex: _selectedIndex,
                      onSelect: (i) => setState(() => _selectedIndex = i),
                    ),
                    Expanded(
                      child: Column(
                        children: [
                          _TopBar(
                            api: widget.api,
                            title: activeItem.title,
                            compact: false,
                          ),
                          Expanded(child: body),
                        ],
                      ),
                    ),
                  ],
                ),
              );
            }

            return Scaffold(
              backgroundColor: CrimsonColors.canvas,
              body: SafeArea(
                child: Column(
                  children: [
                    _TopBar(
                      api: widget.api,
                      title: activeItem.title,
                      compact: true,
                    ),
                    Expanded(child: body),
                  ],
                ),
              ),
              bottomNavigationBar: Container(
                height: 62,
                decoration: const BoxDecoration(
                  color: CrimsonColors.surface1,
                  border: Border(
                    top: BorderSide(color: CrimsonColors.border, width: 1),
                  ),
                ),
                child: SingleChildScrollView(
                  scrollDirection: Axis.horizontal,
                  padding: const EdgeInsets.symmetric(horizontal: 6),
                  child: Row(
                    children: [
                      for (var i = 0; i < _navItems.length; i++)
                        _MobileNavTile(
                          item: _navItems[i],
                          active: i == _selectedIndex,
                          onTap: () => setState(() => _selectedIndex = i),
                        ),
                    ],
                  ),
                ),
              ),
            );
          },
        );
      },
    );
  }
}

class _MobileNavTile extends StatelessWidget {
  const _MobileNavTile({
    required this.item,
    required this.active,
    required this.onTap,
  });

  final _NavItem item;
  final bool active;
  final VoidCallback onTap;

  @override
  Widget build(BuildContext context) {
    final color = active ? CrimsonColors.crimson : CrimsonColors.textMuted;
    return InkWell(
      borderRadius: BorderRadius.circular(4),
      onTap: onTap,
      child: Container(
        constraints: const BoxConstraints(minWidth: 66),
        padding: const EdgeInsets.symmetric(horizontal: 10, vertical: 7),
        decoration: BoxDecoration(
          color: active ? CrimsonColors.crimsonDim : Colors.transparent,
          borderRadius: BorderRadius.circular(4),
          border: Border.all(
            color: active
                ? CrimsonColors.crimson.withValues(alpha: 0.45)
                : Colors.transparent,
            width: 1,
          ),
        ),
        child: Column(
          mainAxisSize: MainAxisSize.min,
          children: [
            Icon(item.icon, size: 19, color: color),
            const SizedBox(height: 3),
            Text(
              item.shortLabel,
              style: TextStyle(
                fontSize: 10.5,
                fontWeight: active ? FontWeight.w600 : FontWeight.w500,
                color: color,
              ),
            ),
          ],
        ),
      ),
    );
  }
}

class _DesktopSidebar extends StatelessWidget {
  const _DesktopSidebar({
    required this.api,
    required this.selectedIndex,
    required this.onSelect,
  });

  final GeceLenaApiClient api;
  final int selectedIndex;
  final ValueChanged<int> onSelect;

  @override
  Widget build(BuildContext context) {
    final wsColor = api.wsConnected
        ? CrimsonColors.acid
        : (api.apiReachable ? CrimsonColors.flame : CrimsonColors.crimson);
    final wsLabel = api.wsConnected
        ? 'Canlı Akış'
        : (api.apiReachable ? 'HTTP Çevrimiçi' : 'Bekleniyor');

    return Container(
      width: 236,
      decoration: const BoxDecoration(
        color: CrimsonColors.surface1,
        border: Border(
          right: BorderSide(color: CrimsonColors.border, width: 1),
        ),
      ),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.stretch,
        children: [
          // Üst marka alanı: Gece Lena Amblem
          Padding(
            padding: const EdgeInsets.fromLTRB(16, 18, 16, 14),
            child: Row(
              children: [
                Container(
                  width: 42,
                  height: 42,
                  decoration: BoxDecoration(
                    color: Colors.black,
                    shape: BoxShape.circle,
                    border: Border.all(
                      color: CrimsonColors.crimson.withValues(alpha: 0.55),
                      width: 1,
                    ),
                  ),
                  child: ClipOval(
                    child: Image.asset(
                      'assets/images/gece_lena_emblem.png',
                      fit: BoxFit.cover,
                      errorBuilder: (_, _, _) => const Icon(
                        Icons.local_florist_outlined,
                        color: CrimsonColors.crimson,
                        size: 20,
                      ),
                    ),
                  ),
                ),
                const SizedBox(width: 11),
                const Expanded(
                  child: Column(
                    crossAxisAlignment: CrossAxisAlignment.start,
                    children: [
                      Text(
                        'GECE LENA',
                        style: TextStyle(
                          fontSize: 15,
                          fontWeight: FontWeight.w700,
                          color: CrimsonColors.textPrimary,
                          letterSpacing: 1.4,
                        ),
                      ),
                      SizedBox(height: 2),
                      Text(
                        'CRIMSON LAB · v0.4',
                        style: TextStyle(
                          fontSize: 9.5,
                          fontWeight: FontWeight.w600,
                          color: CrimsonColors.textMuted,
                          letterSpacing: 1.1,
                        ),
                      ),
                    ],
                  ),
                ),
              ],
            ),
          ),
          const Divider(height: 1),
          const Padding(
            padding: EdgeInsets.fromLTRB(16, 14, 16, 8),
            child: Text('ÇALIŞMA ALANI', style: CrimsonTextStyles.eyebrow),
          ),
          Expanded(
            child: ListView.builder(
              padding: const EdgeInsets.symmetric(horizontal: 10),
              itemCount: _navItems.length,
              itemBuilder: (context, index) {
                final item = _navItems[index];
                final active = index == selectedIndex;
                return Padding(
                  padding: const EdgeInsets.only(bottom: 4),
                  child: InkWell(
                    borderRadius: BorderRadius.circular(4),
                    onTap: () => onSelect(index),
                    child: Container(
                      padding: const EdgeInsets.symmetric(
                        horizontal: 11,
                        vertical: 10,
                      ),
                      decoration: BoxDecoration(
                        color: active
                            ? CrimsonColors.crimsonDim
                            : Colors.transparent,
                        borderRadius: BorderRadius.circular(4),
                        border: Border.all(
                          color: active
                              ? CrimsonColors.crimson.withValues(alpha: 0.45)
                              : Colors.transparent,
                          width: 1,
                        ),
                      ),
                      child: Row(
                        children: [
                          Icon(
                            item.icon,
                            size: 18,
                            color: active
                                ? CrimsonColors.crimson
                                : CrimsonColors.textMuted,
                          ),
                          const SizedBox(width: 10),
                          Expanded(
                            child: Text(
                              item.label,
                              overflow: TextOverflow.ellipsis,
                              style: TextStyle(
                                fontSize: 13,
                                fontWeight: active
                                    ? FontWeight.w600
                                    : FontWeight.w500,
                                color: active
                                    ? CrimsonColors.textPrimary
                                    : CrimsonColors.textMuted,
                              ),
                            ),
                          ),
                        ],
                      ),
                    ),
                  ),
                );
              },
            ),
          ),
          const Divider(height: 1),
          // Canlı durum & şeffaf beyaz ECL logosu
          Padding(
            padding: const EdgeInsets.fromLTRB(16, 12, 16, 14),
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                StatusPill(label: wsLabel, color: wsColor),
                const SizedBox(height: 14),
                Row(
                  children: [
                    Image.asset(
                      'assets/images/ecl_logo_white.png',
                      width: 34,
                      height: 22,
                      fit: BoxFit.contain,
                      errorBuilder: (_, _, _) => const SizedBox(width: 34, height: 22),
                    ),
                    const SizedBox(width: 9),
                    const Expanded(
                      child: Column(
                        crossAxisAlignment: CrossAxisAlignment.start,
                        children: [
                          Text(
                            'EXILE CYBER LABS',
                            style: TextStyle(
                              fontSize: 10,
                              fontWeight: FontWeight.w700,
                              color: CrimsonColors.textPrimary,
                              letterSpacing: 1.0,
                            ),
                          ),
                          Text(
                            'Native Desktop & Mobile',
                            style: TextStyle(
                              fontSize: 9.5,
                              color: CrimsonColors.textMuted,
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
        ],
      ),
    );
  }
}

class _TopBar extends StatelessWidget {
  const _TopBar({
    required this.api,
    required this.title,
    required this.compact,
  });

  final GeceLenaApiClient api;
  final String title;
  final bool compact;

  @override
  Widget build(BuildContext context) {
    final wakeText = api.wakeWords.join(', ');
    final greetingBadge = '$wakeText · ${api.greetingText}';
    final statusColor = api.apiReachable
        ? (api.wsConnected ? CrimsonColors.acid : CrimsonColors.flame)
        : CrimsonColors.crimson;

    return Container(
      constraints: const BoxConstraints(minHeight: 62),
      padding: EdgeInsets.symmetric(
        horizontal: compact ? 14 : 22,
        vertical: 10,
      ),
      decoration: const BoxDecoration(
        color: CrimsonColors.surface1,
        border: Border(
          bottom: BorderSide(color: CrimsonColors.border, width: 1),
        ),
      ),
      child: Row(
        children: [
          if (compact) ...[
            ClipOval(
              child: Image.asset(
                'assets/images/gece_lena_emblem.png',
                width: 28,
                height: 28,
                fit: BoxFit.cover,
                errorBuilder: (_, _, _) => const Icon(
                  Icons.local_florist_outlined,
                  size: 18,
                  color: CrimsonColors.crimson,
                ),
              ),
            ),
            const SizedBox(width: 10),
          ],
          Expanded(
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              mainAxisSize: MainAxisSize.min,
              children: [
                Text(
                  title,
                  overflow: TextOverflow.ellipsis,
                  style: CrimsonTextStyles.pageTitle.copyWith(
                    fontSize: compact ? 17 : 20,
                  ),
                ),
                if (compact)
                  Text(
                    greetingBadge,
                    overflow: TextOverflow.ellipsis,
                    style: const TextStyle(
                      fontSize: 11,
                      color: CrimsonColors.textMuted,
                    ),
                  ),
              ],
            ),
          ),
          if (!compact) ...[
            Container(
              padding: const EdgeInsets.symmetric(horizontal: 10, vertical: 5),
              decoration: BoxDecoration(
                color: CrimsonColors.surface2,
                borderRadius: BorderRadius.circular(4),
                border: Border.all(color: CrimsonColors.border, width: 1),
              ),
              child: Row(
                mainAxisSize: MainAxisSize.min,
                children: [
                  Container(
                    width: 22,
                    height: 22,
                    decoration: BoxDecoration(
                      color: CrimsonColors.surface1,
                      shape: BoxShape.circle,
                      border: Border.all(
                        color: statusColor.withValues(alpha: 0.7),
                        width: 1,
                      ),
                    ),
                    clipBehavior: Clip.antiAlias,
                    child: Image.asset(
                      'assets/images/gece_lena_avatar.png',
                      fit: BoxFit.cover,
                      alignment: Alignment.topCenter,
                      errorBuilder: (_, _, _) => Container(
                        width: 6,
                        height: 6,
                        decoration: BoxDecoration(
                          color: statusColor,
                          shape: BoxShape.circle,
                        ),
                      ),
                    ),
                  ),
                  const SizedBox(width: 8),
                  Text(
                    greetingBadge,
                    style: const TextStyle(
                      fontSize: 12,
                      color: CrimsonColors.textPrimary,
                      fontWeight: FontWeight.w500,
                    ),
                  ),
                ],
              ),
            ),
            const SizedBox(width: 10),
          ],
          OutlinedButton.icon(
            onPressed: () => api.refreshDashboard(),
            icon: const Icon(Icons.refresh_rounded, size: 16),
            label: compact ? const SizedBox.shrink() : const Text('Yenile'),
            style: OutlinedButton.styleFrom(
              minimumSize: compact ? const Size(38, 36) : null,
              padding: EdgeInsets.symmetric(
                horizontal: compact ? 8 : 12,
                vertical: 9,
              ),
            ),
          ),
          if (!compact && !kIsWeb && Platform.isWindows) ...[
            const SizedBox(width: 8),
            Tooltip(
              message: 'Sistem tepsisine gizle',
              child: OutlinedButton(
                onPressed: () => TrayService.instance.hideToTray(),
                style: OutlinedButton.styleFrom(
                  minimumSize: const Size(38, 36),
                  padding: const EdgeInsets.symmetric(horizontal: 10, vertical: 9),
                ),
                child: const Icon(
                  Icons.minimize_rounded,
                  size: 16,
                  color: CrimsonColors.textMuted,
                ),
              ),
            ),
          ],
        ],
      ),
    );
  }
}
