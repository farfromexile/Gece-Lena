import 'package:material_ui/material_ui.dart';

import '../models/wear_models.dart';
import '../theme/crimson_theme.dart';
import '../widgets/round_frame.dart';

/// Ekran 3 — Hızlı Komutlar & Bağlantı Ayarları.
class QuickCommandsScreen extends StatefulWidget {
  const QuickCommandsScreen({
    super.key,
    required this.settings,
    required this.lastActionMessage,
    required this.lastActionOk,
    required this.isBusy,
    required this.onToggleLight,
    required this.onSpotifyToggle,
    required this.onCaptureScreenshot,
    required this.onSaveSettings,
  });

  final WearSettings settings;
  final String? lastActionMessage;
  final bool lastActionOk;
  final bool isBusy;
  final VoidCallback onToggleLight;
  final void Function(String action) onSpotifyToggle;
  final VoidCallback onCaptureScreenshot;
  final Future<ActionResult> Function(WearSettings newSettings) onSaveSettings;

  @override
  State<QuickCommandsScreen> createState() => _QuickCommandsScreenState();
}

class _QuickCommandsScreenState extends State<QuickCommandsScreen> {
  bool _spotifyPlaying = false;

  void _openSettingsSheet() {
    showModalBottomSheet<void>(
      context: context,
      isScrollControlled: true,
      backgroundColor: CrimsonColors.canvas,
      shape: const RoundedRectangleBorder(
        borderRadius: BorderRadius.vertical(top: Radius.circular(18)),
        side: BorderSide(color: CrimsonColors.border),
      ),
      builder: (ctx) => _SettingsSheet(
        initial: widget.settings,
        onSave: widget.onSaveSettings,
      ),
    );
  }

  @override
  Widget build(BuildContext context) {
    final lightOn = widget.settings.lightOn;

    return RoundWatchFrame(
      bottomReserve: 20,
      child: LayoutBuilder(
        builder: (context, constraints) {
          return SingleChildScrollView(
            physics: const BouncingScrollPhysics(),
            child: ConstrainedBox(
              constraints: BoxConstraints(minHeight: constraints.maxHeight),
              child: Column(
                mainAxisAlignment: MainAxisAlignment.center,
                mainAxisSize: MainAxisSize.min,
                children: [
                  const Text(
                    'HIZLI KOMUTLAR',
                    style: TextStyle(
                      color: CrimsonColors.textPrimary,
                      fontSize: 10.5,
                      fontWeight: FontWeight.w700,
                      letterSpacing: 0.9,
                    ),
                  ),
                  const SizedBox(height: 8),

                  // Ttec / Tuya Işık Aç-Kapa
                  _CommandButton(
                    icon: lightOn ? Icons.lightbulb : Icons.lightbulb_outline,
                    label: lightOn ? 'Işık Kapat' : 'Işık Aç',
                    accent: CrimsonColors.flameYellow,
                    enabled: !widget.isBusy,
                    onTap: widget.onToggleLight,
                  ),
                  const SizedBox(height: 6),

                  // Spotify Oynat / Duraklat
                  _CommandButton(
                    icon: _spotifyPlaying
                        ? Icons.pause_circle_outline
                        : Icons.play_circle_outline,
                    label: _spotifyPlaying ? 'Spotify Duraklat' : 'Spotify Oynat',
                    accent: CrimsonColors.acidGreen,
                    enabled: !widget.isBusy,
                    onTap: () {
                      final nextAction = _spotifyPlaying ? 'pause' : 'play';
                      setState(() => _spotifyPlaying = !_spotifyPlaying);
                      widget.onSpotifyToggle(nextAction);
                    },
                  ),
                  const SizedBox(height: 6),

                  // Anlık SS Al
                  _CommandButton(
                    icon: Icons.screenshot_monitor,
                    label: 'Anlık SS Al',
                    accent: CrimsonColors.cyberCyan,
                    enabled: !widget.isBusy,
                    onTap: widget.onCaptureScreenshot,
                  ),
                  const SizedBox(height: 7),

                  // Bağlantı & Token Ayarları
                  SizedBox(
                    height: 30,
                    child: OutlinedButton.icon(
                      onPressed: _openSettingsSheet,
                      style: OutlinedButton.styleFrom(
                        foregroundColor: CrimsonColors.textPrimary,
                        side: const BorderSide(color: CrimsonColors.border),
                        backgroundColor: CrimsonColors.surface2,
                        padding: const EdgeInsets.symmetric(horizontal: 10),
                        shape: RoundedRectangleBorder(
                          borderRadius: BorderRadius.circular(15),
                        ),
                      ),
                      icon: const Icon(
                        Icons.settings,
                        size: 13,
                        color: CrimsonColors.cyberCyan,
                      ),
                      label: const Text(
                        'IP / Token Ayar',
                        style: TextStyle(
                          fontSize: 10,
                          fontWeight: FontWeight.w600,
                        ),
                      ),
                    ),
                  ),

                  if (widget.lastActionMessage != null) ...[
                    const SizedBox(height: 5),
                    Text(
                      widget.lastActionMessage!,
                      maxLines: 2,
                      overflow: TextOverflow.ellipsis,
                      textAlign: TextAlign.center,
                      style: TextStyle(
                        color: widget.lastActionOk
                            ? CrimsonColors.acidGreen
                            : CrimsonColors.flameYellow,
                        fontSize: 9,
                      ),
                    ),
                  ],
                ],
              ),
            ),
          );
        },
      ),
    );
  }
}

class _CommandButton extends StatelessWidget {
  const _CommandButton({
    required this.icon,
    required this.label,
    required this.accent,
    required this.enabled,
    required this.onTap,
  });

  final IconData icon;
  final String label;
  final Color accent;
  final bool enabled;
  final VoidCallback onTap;

  @override
  Widget build(BuildContext context) {
    return SizedBox(
      width: double.infinity,
      height: 34,
      child: Material(
        color: CrimsonColors.surface1,
        shape: RoundedRectangleBorder(
          borderRadius: BorderRadius.circular(10),
          side: BorderSide(color: accent.withValues(alpha: 0.45)),
        ),
        child: InkWell(
          onTap: enabled ? onTap : null,
          borderRadius: BorderRadius.circular(10),
          child: Padding(
            padding: const EdgeInsets.symmetric(horizontal: 10),
            child: Row(
              mainAxisAlignment: MainAxisAlignment.center,
              children: [
                Icon(icon, size: 15, color: accent),
                const SizedBox(width: 6),
                Flexible(
                  child: Text(
                    label,
                    maxLines: 1,
                    overflow: TextOverflow.ellipsis,
                    style: const TextStyle(
                      color: CrimsonColors.textPrimary,
                      fontSize: 11,
                      fontWeight: FontWeight.w600,
                    ),
                  ),
                ),
              ],
            ),
          ),
        ),
      ),
    );
  }
}

class _SettingsSheet extends StatefulWidget {
  const _SettingsSheet({
    required this.initial,
    required this.onSave,
  });

  final WearSettings initial;
  final Future<ActionResult> Function(WearSettings newSettings) onSave;

  @override
  State<_SettingsSheet> createState() => _SettingsSheetState();
}

class _SettingsSheetState extends State<_SettingsSheet> {
  late final TextEditingController _urlCtrl;
  late final TextEditingController _tokenCtrl;
  late bool _autoSend;
  late String _userName;
  bool _saving = false;
  String? _statusMessage;
  bool _statusOk = false;

  @override
  void initState() {
    super.initState();
    _urlCtrl = TextEditingController(text: widget.initial.baseUrl);
    _tokenCtrl = TextEditingController(text: widget.initial.token);
    _autoSend = widget.initial.autoSendHeartRate;
    _userName = widget.initial.userName;
  }

  @override
  void dispose() {
    _urlCtrl.dispose();
    _tokenCtrl.dispose();
    super.dispose();
  }

  Future<void> _submit() async {
    setState(() {
      _saving = true;
      _statusMessage = null;
    });
    final updated = widget.initial.copyWith(
      baseUrl: _urlCtrl.text.trim(),
      token: _tokenCtrl.text.trim(),
      autoSendHeartRate: _autoSend,
      userName: _userName,
    );
    final result = await widget.onSave(updated);
    if (!mounted) return;
    setState(() {
      _saving = false;
      _statusOk = result.ok;
      _statusMessage = result.message;
    });
  }

  @override
  Widget build(BuildContext context) {
    final bottomInset = MediaQuery.viewInsetsOf(context).bottom;
    return Padding(
      padding: EdgeInsets.fromLTRB(16, 12, 16, 14 + bottomInset),
      child: SingleChildScrollView(
        child: Column(
          mainAxisSize: MainAxisSize.min,
          crossAxisAlignment: CrossAxisAlignment.stretch,
          children: [
            const Text(
              'BAĞLANTI & TOKEN',
              textAlign: TextAlign.center,
              style: TextStyle(
                color: CrimsonColors.textPrimary,
                fontSize: 11,
                fontWeight: FontWeight.w700,
                letterSpacing: 0.9,
              ),
            ),
            const SizedBox(height: 10),
            TextField(
              controller: _urlCtrl,
              keyboardType: TextInputType.url,
              style: const TextStyle(fontSize: 11),
              decoration: const InputDecoration(
                labelText: 'PC IP / Tailscale',
                hintText: 'http://192.168.1.238:8787',
              ),
            ),
            const SizedBox(height: 8),
            TextField(
              controller: _tokenCtrl,
              obscureText: true,
              style: const TextStyle(fontSize: 11),
              decoration: const InputDecoration(
                labelText: 'API Bearer Token',
                hintText: 'Gece Lena token',
              ),
            ),
            const SizedBox(height: 8),
            Row(
              mainAxisAlignment: MainAxisAlignment.center,
              children: WearSettings.allowedUserNames.map((name) {
                final selected = _userName == name;
                return Padding(
                  padding: const EdgeInsets.symmetric(horizontal: 4),
                  child: ChoiceChip(
                    label: Text(
                      name,
                      style: TextStyle(
                        fontSize: 10,
                        color: selected
                            ? CrimsonColors.amoledBlack
                            : CrimsonColors.textPrimary,
                        fontWeight: FontWeight.w600,
                      ),
                    ),
                    selected: selected,
                    selectedColor: CrimsonColors.acidGreen,
                    backgroundColor: CrimsonColors.surface2,
                    side: const BorderSide(color: CrimsonColors.border),
                    onSelected: (_) => setState(() => _userName = name),
                  ),
                );
              }).toList(),
            ),
            SwitchListTile(
              dense: true,
              contentPadding: EdgeInsets.zero,
              activeThumbColor: CrimsonColors.crimson,
              title: const Text(
                '60 sn otomatik nabız',
                style: TextStyle(fontSize: 10.5),
              ),
              value: _autoSend,
              onChanged: (v) => setState(() => _autoSend = v),
            ),
            const SizedBox(height: 6),
            SizedBox(
              height: 36,
              child: ElevatedButton(
                onPressed: _saving ? null : _submit,
                style: ElevatedButton.styleFrom(
                  backgroundColor: CrimsonColors.crimson,
                  foregroundColor: CrimsonColors.amoledBlack,
                  shape: RoundedRectangleBorder(
                    borderRadius: BorderRadius.circular(18),
                  ),
                  elevation: 0,
                ),
                child: _saving
                    ? const SizedBox(
                        width: 14,
                        height: 14,
                        child: CircularProgressIndicator(
                          strokeWidth: 2,
                          color: CrimsonColors.amoledBlack,
                        ),
                      )
                    : const Text(
                        'Kaydet & Test Et',
                        style: TextStyle(
                          fontSize: 11,
                          fontWeight: FontWeight.w700,
                        ),
                      ),
              ),
            ),
            if (_statusMessage != null) ...[
              const SizedBox(height: 6),
              Text(
                _statusMessage!,
                textAlign: TextAlign.center,
                style: TextStyle(
                  fontSize: 10,
                  color: _statusOk
                      ? CrimsonColors.acidGreen
                      : CrimsonColors.flameYellow,
                ),
              ),
            ],
          ],
        ),
      ),
    );
  }
}
