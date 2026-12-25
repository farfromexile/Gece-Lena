import 'dart:typed_data';

import 'package:file_picker/file_picker.dart';
import 'package:material_ui/material_ui.dart';

import '../services/api_client.dart';
import '../theme/crimson_theme.dart';

class ExpensesScreen extends StatefulWidget {
  const ExpensesScreen({super.key, required this.api});
  final GeceLenaApiClient api;

  @override
  State<ExpensesScreen> createState() => _ExpensesScreenState();
}

class _ExpensesScreenState extends State<ExpensesScreen> {
  final _quickCtrl = TextEditingController();
  String _period = 'month';
  bool _saving = false;
  bool _uploading = false;

  @override
  void dispose() {
    _quickCtrl.dispose();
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

  Future<void> _addQuickExpense() async {
    final text = _quickCtrl.text.trim();
    if (text.isEmpty) return;
    setState(() => _saving = true);
    try {
      await widget.api.addExpenseText(text);
      _quickCtrl.clear();
      _toast('Harcama kaydedildi.');
    } catch (e) {
      _toast('Harcama kaydedilemedi: $e', error: true);
    } finally {
      if (mounted) setState(() => _saving = false);
    }
  }

  Future<void> _pickAndUploadReceipt() async {
    try {
      final result = await FilePicker.platform.pickFiles(
        type: FileType.custom,
        allowedExtensions: const ['jpg', 'jpeg', 'png', 'webp', 'pdf'],
        withData: true,
      );
      if (result == null || result.files.isEmpty) return;
      final file = result.files.first;
      Uint8List? bytes = file.bytes;
      if (bytes == null) {
        _toast('Dosya verisi okunamadı.', error: true);
        return;
      }

      setState(() => _uploading = true);
      await widget.api.uploadReceiptBytes(
        bytes: bytes,
        fileName: file.name,
        note: _quickCtrl.text.trim().isNotEmpty ? _quickCtrl.text.trim() : null,
      );
      _toast('Dekont yüklendi ve işlendi: ${file.name}');
    } catch (e) {
      _toast('Dekont yükleme hatası: $e', error: true);
    } finally {
      if (mounted) setState(() => _uploading = false);
    }
  }

  @override
  Widget build(BuildContext context) {
    return ListenableBuilder(
      listenable: widget.api,
      builder: (context, _) {
        final summary = widget.api.expenseSummary;
        final total = (summary?['total_amount'] as num?)?.toDouble() ?? 0.0;
        final count = (summary?['count'] as num?)?.toInt() ?? 0;
        final currency = (summary?['primary_currency'] ?? 'TRY').toString();
        final byCategoryRaw = summary?['by_category'];
        final categories = byCategoryRaw is Map
            ? byCategoryRaw.entries
                .map((e) => (
                      name: e.key.toString(),
                      amount: (e.value as num?)?.toDouble() ?? 0.0,
                    ))
                .toList()
            : <({String name, double amount})>[];
        categories.sort((a, b) => b.amount.compareTo(a.amount));
        final maxCat = categories.isEmpty ? 1.0 : (categories.first.amount <= 0 ? 1.0 : categories.first.amount);

        final expenses = widget.api.expenses;

        return SingleChildScrollView(
          padding: const EdgeInsets.all(20),
          child: Column(
            crossAxisAlignment: CrossAxisAlignment.stretch,
            children: [
              // Dönem + SQL Özet KPI
              LabPanel(
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    SectionHeader(
                      eyebrow: 'GERÇEK SQL ÖZETİ',
                      title: 'Harcama Özeti',
                      accentColor: CrimsonColors.acid,
                      trailing: Wrap(
                        spacing: 6,
                        children: [
                          for (final p in const [
                            ('day', 'Bugün'),
                            ('month', 'Bu Ay'),
                            ('year', 'Bu Yıl'),
                            ('all', 'Tümü'),
                          ])
                            ChoiceChip(
                              label: Text(p.$2),
                              selected: _period == p.$1,
                              onSelected: (_) {
                                setState(() => _period = p.$1);
                                widget.api.loadExpensesAndSummary(period: p.$1);
                              },
                            ),
                        ],
                      ),
                    ),
                    const SizedBox(height: 16),
                    Wrap(
                      spacing: 28,
                      runSpacing: 12,
                      children: [
                        Column(
                          crossAxisAlignment: CrossAxisAlignment.start,
                          children: [
                            const Text('TOPLAM HARCAMA', style: CrimsonTextStyles.eyebrow),
                            const SizedBox(height: 4),
                            Text(
                              '${total.toStringAsFixed(2)} $currency',
                              style: CrimsonTextStyles.kpiValue.copyWith(color: CrimsonColors.acid),
                            ),
                          ],
                        ),
                        Column(
                          crossAxisAlignment: CrossAxisAlignment.start,
                          children: [
                            const Text('İŞLEM ADEDİ', style: CrimsonTextStyles.eyebrow),
                            const SizedBox(height: 4),
                            Text('$count', style: CrimsonTextStyles.kpiValue),
                          ],
                        ),
                      ],
                    ),
                    if (categories.isNotEmpty) ...[
                      const SizedBox(height: 18),
                      const Text('KATEGORİ DAĞILIMI', style: CrimsonTextStyles.eyebrow),
                      const SizedBox(height: 10),
                      for (final cat in categories) ...[
                        Row(
                          children: [
                            SizedBox(
                              width: 110,
                              child: Text(cat.name, style: CrimsonTextStyles.body),
                            ),
                            Expanded(
                              child: ClipRRect(
                                borderRadius: BorderRadius.circular(2),
                                child: LinearProgressIndicator(
                                  value: (cat.amount / maxCat).clamp(0.0, 1.0),
                                  minHeight: 7,
                                  backgroundColor: CrimsonColors.surface2,
                                  valueColor: const AlwaysStoppedAnimation<Color>(
                                    CrimsonColors.crimson,
                                  ),
                                ),
                              ),
                            ),
                            const SizedBox(width: 12),
                            SizedBox(
                              width: 100,
                              child: Text(
                                '${cat.amount.toStringAsFixed(2)} $currency',
                                textAlign: TextAlign.right,
                                style: CrimsonTextStyles.mono,
                              ),
                            ),
                          ],
                        ),
                        const SizedBox(height: 8),
                      ],
                    ],
                  ],
                ),
              ),
              const SizedBox(height: 16),
              // Hızlı Türkçe Harcama + Dekont Yükleme
              LabPanel(
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    const SectionHeader(
                      eyebrow: 'GİRİŞ & DEKONT',
                      title: 'Hızlı Harcama Ekle veya Dekont Yükle',
                      accentColor: CrimsonColors.crimson,
                    ),
                    const SizedBox(height: 12),
                    Row(
                      children: [
                        Expanded(
                          child: TextField(
                            controller: _quickCtrl,
                            onSubmitted: (_) => _addQuickExpense(),
                            decoration: const InputDecoration(
                              hintText: 'Örn. Kahve 165 TL veya Migros market 640 TL',
                            ),
                          ),
                        ),
                        const SizedBox(width: 8),
                        ElevatedButton.icon(
                          onPressed: _saving ? null : _addQuickExpense,
                          icon: const Icon(Icons.add_rounded, size: 17),
                          label: Text(_saving ? '...' : 'Kaydet'),
                        ),
                      ],
                    ),
                    const SizedBox(height: 10),
                    OutlinedButton.icon(
                      onPressed: _uploading ? null : _pickAndUploadReceipt,
                      icon: const Icon(Icons.upload_file_outlined, size: 17, color: CrimsonColors.cyan),
                      label: Text(
                        _uploading
                            ? 'Dekont yükleniyor...'
                            : 'Dekont Fotoğrafı / PDF Yükle (file_picker)',
                      ),
                    ),
                  ],
                ),
              ),
              const SizedBox(height: 16),
              // Son Harcamalar Listesi
              LabPanel(
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    SectionHeader(
                      eyebrow: 'KAYIT GEÇMİŞİ',
                      title: 'Son Harcamalar (${expenses.length})',
                      accentColor: CrimsonColors.cyan,
                    ),
                    const SizedBox(height: 12),
                    if (expenses.isEmpty)
                      const Text(
                        'Bu dönem için henüz harcama kaydı yok.',
                        style: CrimsonTextStyles.muted,
                      )
                    else
                      ListView.separated(
                        shrinkWrap: true,
                        physics: const NeverScrollableScrollPhysics(),
                        itemCount: expenses.length,
                        separatorBuilder: (_, _) => const Divider(height: 1),
                        itemBuilder: (context, i) {
                          final e = expenses[i];
                          final amt = (e['amount'] as num?)?.toDouble() ?? 0.0;
                          final cur = (e['currency'] ?? 'TRY').toString();
                          return Padding(
                            padding: const EdgeInsets.symmetric(vertical: 9),
                            child: Row(
                              children: [
                                SizedBox(
                                  width: 88,
                                  child: Text(
                                    (e['date'] ?? '').toString(),
                                    style: CrimsonTextStyles.monoMuted,
                                  ),
                                ),
                                Expanded(
                                  child: Column(
                                    crossAxisAlignment: CrossAxisAlignment.start,
                                    children: [
                                      Text(
                                        (e['merchant'] ?? 'Harcama').toString(),
                                        style: CrimsonTextStyles.body,
                                      ),
                                      Text(
                                        '${e['category'] ?? 'genel'} · ${e['source'] ?? 'text'}',
                                        style: CrimsonTextStyles.monoMuted,
                                      ),
                                    ],
                                  ),
                                ),
                                Text(
                                  '${amt.toStringAsFixed(2)} $cur',
                                  style: CrimsonTextStyles.mono.copyWith(
                                    color: CrimsonColors.acid,
                                    fontWeight: FontWeight.w600,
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
            ],
          ),
        );
      },
    );
  }
}
