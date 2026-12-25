import 'package:flutter/widgets.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:gece_lena/main.dart';
import 'package:gece_lena/services/api_client.dart';

void main() {
  testWidgets('Gece Lena Crimson Lab kabuğu ve 6 sekme yüklenir', (tester) async {
    tester.view.physicalSize = const Size(1400, 900);
    tester.view.devicePixelRatio = 1.0;
    addTearDown(tester.view.resetPhysicalSize);
    addTearDown(tester.view.resetDevicePixelRatio);

    final api = GeceLenaApiClient(autoInit: false);
    await tester.pumpWidget(GeceLenaApp(api: api));
    await tester.pump();

    expect(find.text('GECE LENA'), findsWidgets);
    expect(find.text('EXILE CYBER LABS'), findsOneWidget);
    expect(find.textContaining('Merhaba Nihat'), findsWidgets);
    expect(find.text('Gece Lena'), findsOneWidget);
    expect(find.text('Merhaba Nihat, buradayım — ne yapalım?'), findsOneWidget);
    expect(find.text('Ekranda ne var?'), findsOneWidget);
    expect(find.text('Bu ay ne kadar harcadım?'), findsOneWidget);
    expect(find.text('Nabzım kaç?'), findsOneWidget);
    expect(find.text('OBS aç'), findsOneWidget);
    expect(find.text('Komuta Merkezi'), findsOneWidget);
    expect(find.text('Ekran & Dikte'), findsOneWidget);
    expect(find.text('Hafıza & Obsidian'), findsOneWidget);
    expect(find.text('Harcama & Dekont'), findsOneWidget);
    expect(find.text('Araştırma, Blog & ADB'), findsOneWidget);

    // Ekran & Dikte sekmesinde ses/dikte/TTS butonları görünmeli
    await tester.tap(find.text('Ekran & Dikte'));
    await tester.pumpAndSettle();
    expect(find.text('PC Mikrofondan Dikte (5 sn)'), findsOneWidget);
    expect(find.text('Sesli Oku (TTS)'), findsOneWidget);

    // Hafıza & Obsidian sekmesinde canlı senkron butonu görünmeli
    await tester.tap(find.text('Hafıza & Obsidian'));
    await tester.pumpAndSettle();
    expect(find.text('Obsidian Kasasını Şimdi Eşitle'), findsOneWidget);
  });
}
