import 'package:material_ui/material_ui.dart';

import '../services/api_client.dart';
import '../theme/crimson_theme.dart';

class IntegrationsScreen extends StatefulWidget {
  const IntegrationsScreen({super.key, required this.api});
  final GeceLenaApiClient api;

  @override
  State<IntegrationsScreen> createState() => _IntegrationsScreenState();
}

class _IntegrationsScreenState extends State<IntegrationsScreen> {
  final _researchTopicCtrl = TextEditingController();
  final _researchCtxCtrl = TextEditingController();

  final _blogTitleCtrl = TextEditingController();
  final _blogCategoryCtrl = TextEditingController(text: 'teknoloji');
  final _blogBodyCtrl = TextEditingController();
  final _blogRepoCtrl = TextEditingController();
  String? _blogResult;

  final _adbSerialCtrl = TextEditingController();
  final _adbPackageCtrl = TextEditingController();
  final _adbTextCtrl = TextEditingController();
  String? _adbResult;

  late final TextEditingController _urlCtrl;
  late final TextEditingController _tokenCtrl;
  String? _connResult;
  bool _busy = false;

  @override
  void initState() {
    super.initState();
    _urlCtrl = TextEditingController(text: widget.api.baseUrl);
    _tokenCtrl = TextEditingController(text: widget.api.token);
  }

  @override
  void dispose() {
    _researchTopicCtrl.dispose();
    _researchCtxCtrl.dispose();
    _blogTitleCtrl.dispose();
    _blogCategoryCtrl.dispose();
    _blogBodyCtrl.dispose();
    _blogRepoCtrl.dispose();
    _adbSerialCtrl.dispose();
    _adbPackageCtrl.dispose();
    _adbTextCtrl.dispose();
    _urlCtrl.dispose();
    _tokenCtrl.dispose();
    super.dispose();
  }

  void _toast(String msg, {bool error = false}) {
    if (!mounted) return;
    ScaffoldMessenger.of(context).showSnackBar(
      SnackBar(
        content: Text(
          msg,
          style: TextStyle(
            color: error ? CrimsonColors.crimson : CrimsonColors.textPrimary,
          ),
        ),
      ),
    );
  }

  Future<void> _submitResearch() async {
    final topic = _researchTopicCtrl.text.trim();
    if (topic.length < 2) {
      _toast('Araştırma konusu en az 2 karakter olmalı.', error: true);
      return;
    }
    setState(() => _busy = true);
    try {
      await widget.api.createResearch(topic: topic, context: _researchCtxCtrl.text);
      _researchTopicCtrl.clear();
      _researchCtxCtrl.clear();
      _toast('Araştırma görevi arka plan kuyruğuna eklendi.');
    } catch (e) {
      _toast('Araştırma hatası: $e', error: true);
    } finally {
      if (mounted) setState(() => _busy = false);
    }
  }

  Future<void> _runBlog(bool publish) async {
    setState(() => _busy = true);
    try {
      final res = await widget.api.runBlogCommand(
        action: publish ? 'publish' : 'prepare',
        title: _blogTitleCtrl.text,
        body: _blogBodyCtrl.text,
        category: _blogCategoryCtrl.text,
        repoPath: _blogRepoCtrl.text,
        publish: publish,
      );
      setState(() => _blogResult = (res['message'] ?? res['error'] ?? res.toString()).toString());
    } catch (e) {
      setState(() => _blogResult = 'Blog MCP hatası: $e');
    } finally {
      if (mounted) setState(() => _busy = false);
    }
  }

  Future<void> _runAdb(String action) async {
    setState(() => _busy = true);
    try {
      final res = await widget.api.runAdbCommand(
        action: action,
        serial: _adbSerialCtrl.text,
        package: _adbPackageCtrl.text,
        text: _adbTextCtrl.text,
      );
      setState(() => _adbResult = res.toString());
    } catch (e) {
      setState(() => _adbResult = 'ADB hatası: $e');
    } finally {
      if (mounted) setState(() => _busy = false);
    }
  }

  Future<void> _saveConnection() async {
    setState(() => _busy = true);
    try {
      await widget.api.updateConnectionSettings(
        newBaseUrl: _urlCtrl.text,
        newToken: _tokenCtrl.text,
      );
      final h = await widget.api.checkHealthz();
      setState(() {
        _tokenCtrl.text = widget.api.token;
        _connResult = 'Bağlantı OK · ${h['app']} v${h['version']} · WS: ${h['ws_clients']}';
      });
      _toast('Sunucu bağlantısı kaydedildi.');
    } catch (e) {
      setState(() => _connResult = 'Bağlantı hatası: $e');
      _toast('Bağlantı test edilemedi: $e', error: true);
    } finally {
      if (mounted) setState(() => _busy = false);
    }
  }

  Future<void> _autoBootstrap() async {
    setState(() => _busy = true);
    final ok = await widget.api.tryUiBootstrap(silent: false);
    setState(() {
      _busy = false;
      _tokenCtrl.text = widget.api.token;
      _connResult = ok
          ? 'Yerel loopback tokenı otomatik alındı.'
          : (widget.api.lastError ?? 'Token alınamadı.');
    });
  }

  @override
  Widget build(BuildContext context) {
    return ListenableBuilder(
      listenable: widget.api,
      builder: (context, _) {
        final reports = widget.api.researchReports;
        return SingleChildScrollView(
          padding: const EdgeInsets.all(20),
          child: Column(
            crossAxisAlignment: CrossAxisAlignment.stretch,
            children: [
              // 1. Gemini Araştırma & Raporlar
              LabPanel(
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    SectionHeader(
                      eyebrow: 'GEMINI ARAŞTIRMA',
                      title: 'Arka Plan Araştırma & Raporlar',
                      accentColor: CrimsonColors.cyan,
                      trailing: OutlinedButton.icon(
                        onPressed: () => widget.api.loadResearchReports(),
                        icon: const Icon(Icons.refresh_rounded, size: 15),
                        label: const Text('Yenile'),
                      ),
                    ),
                    const SizedBox(height: 12),
                    TextField(
                      controller: _researchTopicCtrl,
                      decoration: const InputDecoration(
                        labelText: 'Araştırılacak Konu',
                        hintText: 'Örn. Wear OS Health Services pil optimizasyonu',
                      ),
                    ),
                    const SizedBox(height: 10),
                    TextField(
                      controller: _researchCtxCtrl,
                      decoration: const InputDecoration(
                        labelText: 'Ek Bağlam (opsiyonel)',
                      ),
                    ),
                    const SizedBox(height: 10),
                    ElevatedButton.icon(
                      onPressed: _busy ? null : _submitResearch,
                      icon: const Icon(Icons.auto_awesome_outlined, size: 16),
                      label: const Text('Araştırma Başlat'),
                    ),
                    const SizedBox(height: 14),
                    if (reports.isEmpty)
                      const Text('Henüz araştırma raporu yok.', style: CrimsonTextStyles.muted)
                    else
                      ListView.separated(
                        shrinkWrap: true,
                        physics: const NeverScrollableScrollPhysics(),
                        itemCount: reports.length.clamp(0, 8),
                        separatorBuilder: (_, _) => const Divider(height: 1),
                        itemBuilder: (context, i) {
                          final r = reports[i];
                          final st = (r['status'] ?? 'queued').toString();
                          final color = st == 'completed'
                              ? CrimsonColors.acid
                              : (st == 'failed' ? CrimsonColors.crimson : CrimsonColors.flame);
                          return Padding(
                            padding: const EdgeInsets.symmetric(vertical: 9),
                            child: Column(
                              crossAxisAlignment: CrossAxisAlignment.start,
                              children: [
                                Row(
                                  children: [
                                    Expanded(
                                      child: Text(
                                        (r['topic'] ?? '').toString(),
                                        style: CrimsonTextStyles.sectionTitle.copyWith(fontSize: 13.5),
                                      ),
                                    ),
                                    StatusPill(label: st, color: color, showDot: false),
                                  ],
                                ),
                                if ((r['summary'] ?? '').toString().isNotEmpty) ...[
                                  const SizedBox(height: 4),
                                  Text(
                                    r['summary'].toString(),
                                    style: CrimsonTextStyles.muted,
                                  ),
                                ],
                              ],
                            ),
                          );
                        },
                      ),
                  ],
                ),
              ),
              const SizedBox(height: 16),
              // 2. Exile Blog MCP & 3. ADB
              LayoutBuilder(
                builder: (context, c) {
                  final wide = c.maxWidth >= 900;
                  final blogCard = LabPanel(
                    child: Column(
                      crossAxisAlignment: CrossAxisAlignment.start,
                      children: [
                        const SectionHeader(
                          eyebrow: 'EXILE CYBER LABS',
                          title: 'Blog MCP Paneli',
                          accentColor: CrimsonColors.crimson,
                        ),
                        const SizedBox(height: 12),
                        TextField(
                          controller: _blogTitleCtrl,
                          decoration: const InputDecoration(labelText: 'Başlık'),
                        ),
                        const SizedBox(height: 10),
                        Row(
                          children: [
                            Expanded(
                              child: TextField(
                                controller: _blogCategoryCtrl,
                                decoration: const InputDecoration(labelText: 'Kategori'),
                              ),
                            ),
                            const SizedBox(width: 10),
                            Expanded(
                              child: TextField(
                                controller: _blogRepoCtrl,
                                decoration: const InputDecoration(labelText: 'Repo yolu (ops.)'),
                              ),
                            ),
                          ],
                        ),
                        const SizedBox(height: 10),
                        TextField(
                          controller: _blogBodyCtrl,
                          maxLines: 3,
                          decoration: const InputDecoration(labelText: 'İçerik / Özet'),
                        ),
                        const SizedBox(height: 12),
                        Wrap(
                          spacing: 8,
                          children: [
                            OutlinedButton(
                              onPressed: _busy ? null : () => _runBlog(false),
                              child: const Text('Taslak Hazırla'),
                            ),
                            ElevatedButton(
                              onPressed: _busy ? null : () => _runBlog(true),
                              child: const Text('Yayınla'),
                            ),
                          ],
                        ),
                        if (_blogResult != null) ...[
                          const SizedBox(height: 10),
                          SelectableText(_blogResult!, style: CrimsonTextStyles.monoMuted),
                        ],
                      ],
                    ),
                  );

                  final adbCard = LabPanel(
                    child: Column(
                      crossAxisAlignment: CrossAxisAlignment.start,
                      children: [
                        const SectionHeader(
                          eyebrow: '1. TELEFON',
                          title: 'ADB Cihaz & Komutlar',
                          accentColor: CrimsonColors.cyan,
                        ),
                        const SizedBox(height: 12),
                        Row(
                          children: [
                            Expanded(
                              child: TextField(
                                controller: _adbSerialCtrl,
                                decoration: const InputDecoration(labelText: 'Serial (ops.)'),
                              ),
                            ),
                            const SizedBox(width: 10),
                            Expanded(
                              child: TextField(
                                controller: _adbPackageCtrl,
                                decoration: const InputDecoration(labelText: 'Paket Adı'),
                              ),
                            ),
                          ],
                        ),
                        const SizedBox(height: 10),
                        TextField(
                          controller: _adbTextCtrl,
                          decoration: const InputDecoration(labelText: 'Gönderilecek Metin'),
                        ),
                        const SizedBox(height: 12),
                        Wrap(
                          spacing: 8,
                          runSpacing: 8,
                          children: [
                            OutlinedButton(
                              onPressed: _busy ? null : () => _runAdb('list_devices'),
                              child: const Text('Cihazları Listele'),
                            ),
                            OutlinedButton(
                              onPressed: _busy ? null : () => _runAdb('launch_app'),
                              child: const Text('Uygulama Aç'),
                            ),
                            OutlinedButton(
                              onPressed: _busy ? null : () => _runAdb('send_text'),
                              child: const Text('Metin Gönder'),
                            ),
                            OutlinedButton(
                              onPressed: _busy ? null : () => _runAdb('screencap'),
                              child: const Text('Ekran Yakala'),
                            ),
                          ],
                        ),
                        if (_adbResult != null) ...[
                          const SizedBox(height: 10),
                          Container(
                            width: double.infinity,
                            padding: const EdgeInsets.all(10),
                            decoration: BoxDecoration(
                              color: CrimsonColors.surface2,
                              borderRadius: BorderRadius.circular(4),
                              border: Border.all(color: CrimsonColors.border, width: 1),
                            ),
                            child: SelectableText(_adbResult!, style: CrimsonTextStyles.monoMuted),
                          ),
                        ],
                      ],
                    ),
                  );

                  if (wide) {
                    return Row(
                      crossAxisAlignment: CrossAxisAlignment.start,
                      children: [
                        Expanded(child: blogCard),
                        const SizedBox(width: 16),
                        Expanded(child: adbCard),
                      ],
                    );
                  }
                  return Column(
                    crossAxisAlignment: CrossAxisAlignment.stretch,
                    children: [blogCard, const SizedBox(height: 16), adbCard],
                  );
                },
              ),
              const SizedBox(height: 16),
              // 4. Sunucu / Tailscale Bağlantı Ayarları
              LabPanel(
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    const SectionHeader(
                      eyebrow: 'AĞ & GÜVENLİK',
                      title: 'Sunucu / Tailscale Bağlantı Ayarları',
                      accentColor: CrimsonColors.acid,
                    ),
                    const SizedBox(height: 8),
                    const Text(
                      'Windows’ta yerel loopback (http://127.0.0.1:8787) kullanılır ve token otomatik çekilir. Android’de PC/Tailscale adresini ve Bearer token’ı gir.',
                      style: CrimsonTextStyles.muted,
                    ),
                    const SizedBox(height: 10),
                    Wrap(
                      spacing: 8,
                      runSpacing: 8,
                      children: [
                        ActionChip(
                          avatar: const Icon(
                            Icons.vpn_lock_outlined,
                            size: 15,
                            color: CrimsonColors.cyan,
                          ),
                          label: const Text('Tailscale (Dış Ağ)'),
                          onPressed: () {
                            setState(() {
                              _urlCtrl.text = 'http://100.100.127.17:8787';
                            });
                            _toast('Tailscale adresi seçildi: http://100.100.127.17:8787');
                          },
                        ),
                        ActionChip(
                          avatar: const Icon(
                            Icons.wifi_rounded,
                            size: 15,
                            color: CrimsonColors.acid,
                          ),
                          label: const Text('Ev Wi-Fi (LAN)'),
                          onPressed: () {
                            setState(() {
                              _urlCtrl.text = 'http://192.168.1.238:8787';
                            });
                            _toast('Ev Wi-Fi adresi seçildi: http://192.168.1.238:8787');
                          },
                        ),
                      ],
                    ),
                    const SizedBox(height: 12),
                    Row(
                      children: [
                        Expanded(
                          child: TextField(
                            controller: _urlCtrl,
                            decoration: const InputDecoration(
                              labelText: 'Sunucu URL',
                              hintText: 'http://127.0.0.1:8787',
                            ),
                          ),
                        ),
                        const SizedBox(width: 10),
                        Expanded(
                          child: TextField(
                            controller: _tokenCtrl,
                            obscureText: true,
                            decoration: const InputDecoration(
                              labelText: 'Bearer Token',
                            ),
                          ),
                        ),
                      ],
                    ),
                    const SizedBox(height: 12),
                    Wrap(
                      spacing: 8,
                      runSpacing: 8,
                      children: [
                        ElevatedButton.icon(
                          onPressed: _busy ? null : _saveConnection,
                          icon: const Icon(Icons.save_outlined, size: 16),
                          label: const Text('Kaydet ve Test Et'),
                        ),
                        OutlinedButton.icon(
                          onPressed: _busy ? null : _autoBootstrap,
                          icon: const Icon(Icons.key_outlined, size: 16),
                          label: const Text('Yerel Token Çek (Bootstrap)'),
                        ),
                      ],
                    ),
                    if (_connResult != null) ...[
                      const SizedBox(height: 10),
                      Text(_connResult!, style: CrimsonTextStyles.mono),
                    ],
                  ],
                ),
              ),
            ],
          ),
        );
      },
    );
  }
}
