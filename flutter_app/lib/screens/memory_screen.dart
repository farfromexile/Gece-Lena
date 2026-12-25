import 'package:material_ui/material_ui.dart';

import '../services/api_client.dart';
import '../theme/crimson_theme.dart';

class MemoryScreen extends StatefulWidget {
  const MemoryScreen({super.key, required this.api});
  final GeceLenaApiClient api;

  @override
  State<MemoryScreen> createState() => _MemoryScreenState();
}

class _MemoryScreenState extends State<MemoryScreen> {
  final _factSubjectCtrl = TextEditingController(text: 'nihat');
  final _factKeyCtrl = TextEditingController();
  final _factValueCtrl = TextEditingController();

  final _opSubjectCtrl = TextEditingController(text: 'nihat');
  final _opKeyCtrl = TextEditingController();
  final _opNewValCtrl = TextEditingController();
  final _opReasonCtrl = TextEditingController();

  final _searchCtrl = TextEditingController();

  String? _opinionFeedback;
  String? _obsidianSyncSummary;
  bool _savingFact = false;
  bool _savingOpinion = false;
  bool _searching = false;
  bool _syncingObsidian = false;
  List<Map<String, dynamic>> _searchNotes = const [];
  List<Map<String, dynamic>> _searchFacts = const [];
  String? _lastSearchQuery;

  @override
  void dispose() {
    _factSubjectCtrl.dispose();
    _factKeyCtrl.dispose();
    _factValueCtrl.dispose();
    _opSubjectCtrl.dispose();
    _opKeyCtrl.dispose();
    _opNewValCtrl.dispose();
    _opReasonCtrl.dispose();
    _searchCtrl.dispose();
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

  Future<void> _saveFact() async {
    if (_factSubjectCtrl.text.trim().isEmpty ||
        _factKeyCtrl.text.trim().isEmpty ||
        _factValueCtrl.text.trim().isEmpty) {
      _toast('Konu, anahtar ve değer alanlarını doldur.', error: true);
      return;
    }
    setState(() => _savingFact = true);
    try {
      await widget.api.addFact(
        subject: _factSubjectCtrl.text,
        key: _factKeyCtrl.text,
        value: _factValueCtrl.text,
      );
      _factKeyCtrl.clear();
      _factValueCtrl.clear();
      _toast('Aktif gerçek kaydedildi.');
    } catch (e) {
      _toast('Kayıt hatası: $e', error: true);
    } finally {
      if (mounted) setState(() => _savingFact = false);
    }
  }

  Future<void> _saveOpinionChange() async {
    if (_opSubjectCtrl.text.trim().isEmpty ||
        _opKeyCtrl.text.trim().isEmpty ||
        _opNewValCtrl.text.trim().isEmpty) {
      _toast('Konu, anahtar ve yeni değer alanlarını doldur.', error: true);
      return;
    }
    setState(() => _savingOpinion = true);
    try {
      final res = await widget.api.applyOpinionChange(
        subject: _opSubjectCtrl.text,
        key: _opKeyCtrl.text,
        newValue: _opNewValCtrl.text,
        reason: _opReasonCtrl.text,
      );
      final change = res['change'] as Map?;
      final superseded = change?['superseded'] as Map?;
      final active = change?['new_fact'] as Map? ?? change?['active'] as Map?;
      final oldVal = superseded?['value'] ?? '—';
      final newVal = active?['value'] ?? _opNewValCtrl.text.trim();

      setState(() {
        _opinionFeedback =
            'superseded: "$oldVal"  →  active: "$newVal"';
      });
      _opKeyCtrl.clear();
      _opNewValCtrl.clear();
      _opReasonCtrl.clear();
      _toast('Fikir değişikliği işlendi: eski kayıt superseded oldu.');
    } catch (e) {
      _toast('Fikir değişikliği hatası: $e', error: true);
    } finally {
      if (mounted) setState(() => _savingOpinion = false);
    }
  }

  Future<void> _syncObsidian() async {
    setState(() => _syncingObsidian = true);
    try {
      final res = await widget.api.syncObsidian();
      final total = res['total'] ?? 0;
      final indexed = res['indexed'] ?? 0;
      final skipped = res['skipped'] ?? 0;
      final vault = (res['vault_path'] ?? '').toString();
      final summary =
          'Toplam: $total not · Yeni/güncellenen: $indexed · Atlanan: $skipped${vault.isNotEmpty ? '\nKasa: $vault' : ''}';
      setState(() => _obsidianSyncSummary = summary);
      _toast('Obsidian eşitlendi: toplam $total not.');
    } catch (e) {
      setState(() => _obsidianSyncSummary = 'Senkron hatası: $e');
      _toast('Obsidian eşitleme hatası: $e', error: true);
    } finally {
      if (mounted) setState(() => _syncingObsidian = false);
    }
  }

  Future<void> _search() async {
    final q = _searchCtrl.text.trim();
    if (q.isEmpty) return;
    setState(() => _searching = true);
    try {
      final res = await widget.api.searchMemory(q);
      final notes = res['notes'];
      final facts = res['active_facts'];
      setState(() {
        _lastSearchQuery = q;
        _searchNotes = notes is List
            ? notes.whereType<Map>().map((e) => Map<String, dynamic>.from(e)).toList()
            : const [];
        _searchFacts = facts is List
            ? facts.whereType<Map>().map((e) => Map<String, dynamic>.from(e)).toList()
            : const [];
      });
    } catch (e) {
      _toast('Arama hatası: $e', error: true);
    } finally {
      if (mounted) setState(() => _searching = false);
    }
  }

  @override
  Widget build(BuildContext context) {
    return ListenableBuilder(
      listenable: widget.api,
      builder: (context, _) {
        final facts = widget.api.facts;
        return SingleChildScrollView(
          padding: const EdgeInsets.all(20),
          child: Column(
            crossAxisAlignment: CrossAxisAlignment.stretch,
            children: [
              LayoutBuilder(
                builder: (context, c) {
                  final wide = c.maxWidth >= 900;
                  final newFactCard = LabPanel(
                    child: Column(
                      crossAxisAlignment: CrossAxisAlignment.start,
                      children: [
                        const SectionHeader(
                          eyebrow: 'KATMAN 1',
                          title: 'Yeni Aktif Gerçek',
                          accentColor: CrimsonColors.acid,
                        ),
                        const SizedBox(height: 12),
                        Row(
                          children: [
                            Expanded(
                              child: TextField(
                                controller: _factSubjectCtrl,
                                decoration: const InputDecoration(labelText: 'Konu'),
                              ),
                            ),
                            const SizedBox(width: 10),
                            Expanded(
                              child: TextField(
                                controller: _factKeyCtrl,
                                decoration: const InputDecoration(labelText: 'Anahtar (örn. kahve)'),
                              ),
                            ),
                          ],
                        ),
                        const SizedBox(height: 10),
                        TextField(
                          controller: _factValueCtrl,
                          decoration: const InputDecoration(labelText: 'Değer (örn. filtre kahve)'),
                        ),
                        const SizedBox(height: 12),
                        ElevatedButton.icon(
                          onPressed: _savingFact ? null : _saveFact,
                          icon: const Icon(Icons.add_circle_outline, size: 16),
                          label: Text(_savingFact ? 'Kaydediliyor...' : 'Gerçek Kaydet'),
                        ),
                      ],
                    ),
                  );

                  final opinionCard = LabPanel(
                    child: Column(
                      crossAxisAlignment: CrossAxisAlignment.start,
                      children: [
                        const SectionHeader(
                          eyebrow: 'ÇELİŞKİ ÇÖZÜCÜ',
                          title: 'Fikir Değişikliği',
                          accentColor: CrimsonColors.flame,
                        ),
                        const SizedBox(height: 12),
                        Row(
                          children: [
                            Expanded(
                              child: TextField(
                                controller: _opSubjectCtrl,
                                decoration: const InputDecoration(labelText: 'Konu'),
                              ),
                            ),
                            const SizedBox(width: 10),
                            Expanded(
                              child: TextField(
                                controller: _opKeyCtrl,
                                decoration: const InputDecoration(labelText: 'Anahtar'),
                              ),
                            ),
                          ],
                        ),
                        const SizedBox(height: 10),
                        Row(
                          children: [
                            Expanded(
                              child: TextField(
                                controller: _opNewValCtrl,
                                decoration: const InputDecoration(labelText: 'Yeni Değer'),
                              ),
                            ),
                            const SizedBox(width: 10),
                            Expanded(
                              child: TextField(
                                controller: _opReasonCtrl,
                                decoration: const InputDecoration(labelText: 'Sebep (opsiyonel)'),
                              ),
                            ),
                          ],
                        ),
                        const SizedBox(height: 12),
                        ElevatedButton.icon(
                          style: ElevatedButton.styleFrom(
                            backgroundColor: CrimsonColors.flame,
                            foregroundColor: CrimsonColors.canvas,
                          ),
                          onPressed: _savingOpinion ? null : _saveOpinionChange,
                          icon: const Icon(Icons.swap_horiz_rounded, size: 16),
                          label: Text(_savingOpinion ? 'Güncelleniyor...' : 'Fikri Güncelle'),
                        ),
                        if (_opinionFeedback != null) ...[
                          const SizedBox(height: 10),
                          Container(
                            width: double.infinity,
                            padding: const EdgeInsets.all(10),
                            decoration: BoxDecoration(
                              color: CrimsonColors.flameDim,
                              borderRadius: BorderRadius.circular(4),
                              border: Border.all(
                                color: CrimsonColors.flame.withValues(alpha: 0.45),
                                width: 1,
                              ),
                            ),
                            child: Text(
                              _opinionFeedback!,
                              style: CrimsonTextStyles.mono.copyWith(color: CrimsonColors.flame),
                            ),
                          ),
                        ],
                      ],
                    ),
                  );

                  if (wide) {
                    return Row(
                      crossAxisAlignment: CrossAxisAlignment.start,
                      children: [
                        Expanded(child: newFactCard),
                        const SizedBox(width: 16),
                        Expanded(child: opinionCard),
                      ],
                    );
                  }
                  return Column(
                    crossAxisAlignment: CrossAxisAlignment.stretch,
                    children: [newFactCard, const SizedBox(height: 16), opinionCard],
                  );
                },
              ),
              const SizedBox(height: 16),
              // Aktif Gerçekler Listesi
              LabPanel(
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    SectionHeader(
                      eyebrow: 'SQLITE ACTIVE FACTS',
                      title: 'Aktif Gerçekler (${facts.length})',
                      accentColor: CrimsonColors.acid,
                      trailing: OutlinedButton.icon(
                        onPressed: () => widget.api.loadFacts(),
                        icon: const Icon(Icons.refresh_rounded, size: 15),
                        label: const Text('Yenile'),
                      ),
                    ),
                    const SizedBox(height: 12),
                    if (facts.isEmpty)
                      const Text(
                        'Henüz kayıtlı aktif gerçek yok.',
                        style: CrimsonTextStyles.muted,
                      )
                    else
                      ListView.separated(
                        shrinkWrap: true,
                        physics: const NeverScrollableScrollPhysics(),
                        itemCount: facts.length,
                        separatorBuilder: (_, _) => const Divider(height: 1),
                        itemBuilder: (context, i) {
                          final f = facts[i];
                          return Padding(
                            padding: const EdgeInsets.symmetric(vertical: 9),
                            child: Row(
                              children: [
                                StatusPill(
                                  label: (f['status'] ?? 'active').toString(),
                                  color: CrimsonColors.acid,
                                  showDot: false,
                                ),
                                const SizedBox(width: 10),
                                Expanded(
                                  child: Text(
                                    '${f['subject'] ?? ''} · ${f['key'] ?? ''}',
                                    style: CrimsonTextStyles.monoMuted,
                                  ),
                                ),
                                const SizedBox(width: 10),
                                Flexible(
                                  child: Text(
                                    (f['value'] ?? '').toString(),
                                    textAlign: TextAlign.right,
                                    style: CrimsonTextStyles.body,
                                  ),
                                ),
                              ],
                            ),
                          );
                        },
                      ),
                  ],
                ),
              ),
              const SizedBox(height: 16),
              // Obsidian FTS5 Arama
              LabPanel(
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    const SectionHeader(
                      eyebrow: 'OBSIDIAN FTS5',
                      title: 'Hafıza & Not Araması',
                      accentColor: CrimsonColors.cyan,
                    ),
                    const SizedBox(height: 10),
                    OutlinedButton.icon(
                      onPressed: _syncingObsidian ? null : _syncObsidian,
                      icon: _syncingObsidian
                          ? const SizedBox(
                              width: 13,
                              height: 13,
                              child: CircularProgressIndicator(
                                strokeWidth: 2,
                                color: CrimsonColors.cyan,
                              ),
                            )
                          : const Icon(
                              Icons.sync_rounded,
                              size: 15,
                              color: CrimsonColors.cyan,
                            ),
                      label: Text(
                        _syncingObsidian
                            ? 'Eşitleniyor...'
                            : 'Obsidian Kasasını Şimdi Eşitle',
                      ),
                    ),
                    if (_obsidianSyncSummary != null) ...[
                      const SizedBox(height: 10),
                      Container(
                        width: double.infinity,
                        padding: const EdgeInsets.all(10),
                        decoration: BoxDecoration(
                          color: CrimsonColors.cyanDim,
                          borderRadius: BorderRadius.circular(4),
                          border: Border.all(
                            color: CrimsonColors.cyan.withValues(alpha: 0.45),
                            width: 1,
                          ),
                        ),
                        child: Text(
                          _obsidianSyncSummary!,
                          style: CrimsonTextStyles.mono.copyWith(color: CrimsonColors.cyan),
                        ),
                      ),
                    ],
                    const SizedBox(height: 12),
                    Row(
                      children: [
                        Expanded(
                          child: TextField(
                            controller: _searchCtrl,
                            onSubmitted: (_) => _search(),
                            decoration: const InputDecoration(
                              hintText: 'Aktif gerçekler ve Obsidian notlarında ara...',
                              prefixIcon: Icon(Icons.search_rounded, size: 18),
                            ),
                          ),
                        ),
                        const SizedBox(width: 8),
                        ElevatedButton(
                          onPressed: _searching ? null : _search,
                          child: Text(_searching ? '...' : 'Ara'),
                        ),
                      ],
                    ),
                    if (_lastSearchQuery != null) ...[
                      const SizedBox(height: 12),
                      if (_searchFacts.isEmpty && _searchNotes.isEmpty)
                        Text(
                          '"$_lastSearchQuery" için eşleşme bulunamadı.',
                          style: CrimsonTextStyles.muted,
                        )
                      else ...[
                        if (_searchFacts.isNotEmpty) ...[
                          const Text('AKTİF GERÇEKLER', style: CrimsonTextStyles.eyebrow),
                          const SizedBox(height: 6),
                          for (final f in _searchFacts)
                            Padding(
                              padding: const EdgeInsets.only(bottom: 6),
                              child: Text(
                                '• ${f['subject']}.${f['key']} = ${f['value']}',
                                style: CrimsonTextStyles.body,
                              ),
                            ),
                          const SizedBox(height: 8),
                        ],
                        if (_searchNotes.isNotEmpty) ...[
                          const Text('OBSIDIAN NOTLARI', style: CrimsonTextStyles.eyebrow),
                          const SizedBox(height: 6),
                          for (final n in _searchNotes)
                            Container(
                              width: double.infinity,
                              margin: const EdgeInsets.only(bottom: 8),
                              padding: const EdgeInsets.all(10),
                              decoration: BoxDecoration(
                                color: CrimsonColors.surface2,
                                borderRadius: BorderRadius.circular(4),
                                border: Border.all(color: CrimsonColors.border, width: 1),
                              ),
                              child: Column(
                                crossAxisAlignment: CrossAxisAlignment.start,
                                children: [
                                  Text(
                                    (n['title'] ?? n['path'] ?? 'Not').toString(),
                                    style: CrimsonTextStyles.sectionTitle.copyWith(fontSize: 13),
                                  ),
                                  if (n['snippet'] != null) ...[
                                    const SizedBox(height: 4),
                                    Text(
                                      n['snippet'].toString(),
                                      style: CrimsonTextStyles.muted,
                                    ),
                                  ],
                                ],
                              ),
                            ),
                        ],
                      ],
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
