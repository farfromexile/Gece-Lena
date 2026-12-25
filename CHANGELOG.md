# Değişiklik Günlüğü (CHANGELOG)

## [0.7.3] - 2026-12-25
### Düzeltildi (Kritik Motor Çökmesi)
- **Flutter 3.50.1 `AccessibilityBridge` `0xc0000005` / `0xc000041d` Çökmesi (`flutter_app/`):**
  - `dbghelp.dll` + PDB incelemesiyle doğrulanan `flutter::AccessibilityBridge::CreateRemoveReparentedNodesUpdate +0xba` (`accessibility_bridge.cc:229`) hatası giderildi.
  - `flutter_app/lib/main.dart`: `MaterialApp.builder` içinde yalnızca Windows'ta `ExcludeSemantics(excluding: !kIsWeb && Platform.isWindows, ...)` eklendi (Android/mobil erişilebilirlik etkilenmez).
  - `flutter_app/windows/runner/flutter_window.cpp`: `FlutterWindow::MessageHandler` en başında `WM_GETOBJECT` doğrudan `DefWindowProc(hwnd, message, wparam, lparam)` ile yönlendirildi.

### Doğrulandı
- `flutter analyze` (0 sorun), `flutter test` (tümü geçti), `Release/gece_lena.exe` (34.3s).
- Canlı `WM_GETOBJECT` (10 sn tekrarlı, top-level + `FLUTTERVIEW`) + `WM_CLOSE` stres testi: `AFTER_STRESS_ALIVE=True`, `AFTER_CLOSE_ALIVE=true` (tepsiye gizlendi), Event Viewer **`NO_CRASH_EVENTS_OK`**.

## [0.7.2] - 2026-12-25
### Düzeltildi (Stabilite)
- **Sessiz Backend Başlatıcı (`scripts/run_backend_silent.py`, `start_gece_lena.bat`):**
  - `pythonw.exe` ortamında `sys.stdout`/`sys.stderr` `None` olduğu için oluşan `AttributeError: 'NoneType' object has no attribute 'isatty'` çökmesi giderildi (`%LOCALAPPDATA%\GeceLena\backend.log` UTF-8 `_LogStream` yönlendirmesi + `127.0.0.1:8787` çift kopya koruması).
  - `scripts/create_desktop_shortcut.ps1` eklendi ve masaüstüne `Gece Lena.lnk` (gizli pencere `WindowStyle=7`, resmi ikon) oluşturuldu.
- **Windows Masaüstü Çökme & Tepsi Düzeltmesi (`flutter_app/`):**
  - Flutter 3.50.1 üzerinde `flutter_windows.dll` `0xc0000005` / `0xc000041d` WndProc çökmesine yol açan eski paketler **`window_manager: ^0.7.2`** ve **`tray_manager: ^0.9.2`** (`nativeapi`) sürümlerine yükseltildi.
  - `tray_service.dart` modern `nativeapi` olaylarına taşındı (`MouseUp` çift tetiklemeleri kaldırıldı) ve `win32_window.cpp` içine güvenli `WM_CLOSE` → tepsiye gizleme eklendi.

### Doğrulandı
- `pythonw.exe scripts\run_backend_silent.py` → `/healthz` **200 OK**, `backend.log` aktif.
- `flutter analyze` (0 sorun), `flutter test` (tümü geçti), gerçek `WM_CLOSE` testi (`AFTER_CLOSE_ALIVE=true`, tepsiye gizlendi, Event Viewer `NO_CRASH_EVENTS_OK`).

## [0.7.1] - 2026-12-25
### Değişti
- **Yeni Resmi Uygulama İkonu (`icon.jpeg`):**
  - `assets/gece_lena_logo.png` (1024×1024 PNG) yenilendi.
  - Windows tepsi ve uygulama ikonları (`windows_app/assets/gece_lena_icon.ico`, `flutter_app/assets/icons/gece_lena_icon.ico`, `flutter_app/windows/runner/resources/app_icon.ico`), `flutter_app/assets/images/gece_lena_emblem.png` ve Android A54 / Wear OS Watch8 Classic `mipmap-*` launcher ikonları güncellendi.
  - `.gitignore` içine `/icon.jpeg` ve `assets/gecem.jpeg` eklendi.
  - Windows `Release/gece_lena.exe`, Galaxy A54 ve Galaxy Watch8 Classic yeni ikonla güncellendi.

## [0.7.0] - 2026-12-25
### Eklendi / Güncellendi
- **Proje Kökü `S:\GeceLena`:** Tüm geliştirme, Python `.venv`, Flutter Windows/Android ve Wear OS derlemeleri **`S:\GeceLena`** dizinine taşındı.
- **Resmi Gece Lena Karakter Avatarı (`gecelena.png` → şeffaf RGBA):**
  - `assets/gece_lena_avatar.png` (1024×1024 RGBA) üretildi ve `README.md` üst bölümüne eklendi.
  - `flutter_app/assets/images/gece_lena_avatar.png` (768×768 RGBA): sohbet üst karşılama kartı, boş durum portresi, 30×30 mesaj avatarı ve üst çubuk küçük avatarı (`chat_screen.dart`, `main_shell.dart`, `DESIGN.md`).
  - `wear_app/assets/images/gece_lena_avatar.png` (256×256 RGBA): Watch8 Classic ana nabız ekranında ince `#F25C7A` halkalı yuvarlak avatar.
- **`.gitignore`:** Kök dizindeki büyük ham `/gecelena.png` ve yerel referans kopyası `windows_android_j_a_r_v_i_s_mimarisi_github_projeleri.md` hariç tutuldu.

## [0.6.1] - 2026-12-25
### Düzeltildi
- **Galaxy Watch8 Classic Canlı Nabız Sensörü (`wear_app/`):**
  - Wear OS 6 / Android 16+ için `android.permission.health.READ_HEART_RATE` izni eklendi (`BODY_SENSORS` korundu).
  - `MainActivity.kt`: API 36+ `READ_HEART_RATE` kontrolü, `SENSOR_DELAY_FASTEST`, `15s` timeout, `GeceLenaHR` loglama ve ilk geçerli BPM'de anlık `onHeartRateSample` gönderimi.
  - Canlı doğrulama (`SM_L500`): **2.3 sn** içinde yüksek doğruluklu (`acc=3`) **83 BPM** okundu ve PC'ye iletildi.
- **Sohbet Spotify Komutları & Ekran Görme (`backend/chat_engine.py`):**
  - Doğal Türkçe müzik/Spotify komutları (`"şarkıyı devam ettir"`, `"şarkıyı da devam ettir"`, `"Spotify içinde şarkıyı başlatabilir misin"`, `"şarkıyı durdur"`, `"müziği duraklat"`, `"sonraki/önceki şarkı"` vb.) `"spotify"` kelimesi geçmese bile doğru Spotify eylemine yönlendiriliyor; yalın `"spotify aç"` uygulama başlatıcıya gidiyor.
  - `screen_analyze`: Gemini'nin gerçek ekran açıklaması olan `desc.get("answer")` ilk sıraya alındı ve özet limiti `800` karaktere çıkarıldı.
- **Katı Hitap & Araç Dürüstlüğü Kuralı (`backend/chat_engine.py`, `integrations/gemini_research.py`):**
  - Promptlara sadece **`Nihat`** / **`Burak`** hitabı ve araç çalıştırılmadan işlem iddia etmeme kuralı eklendi.

### Doğrulandı
- **19/19 `pytest`**, `py_compile`, `wear_app` `flutter analyze` (0 sorun) + `2/2 flutter test`, Watch8 Classic APK (48.6 MB) canlı doğrulandı.

## [0.6.0] - 2026-12-25
### Eklendi
- **Akıllı Sohbet Beyni & Otomatik Araç Çağırma (`backend/chat_engine.py`, `backend/api/chat.py`):**
  - Bearer korumalı `POST /api/chat` ve `GET /api/chat/history` uçları eklendi.
  - Bağlam: aktif gerçekler (`build_prompt_context`), Obsidian FTS5 araması, Watch8 Classic nabız, aylık harcama özeti, PC stats ve son sohbet geçmişi.
  - Otomatik araç çağrıları: harcama kaydı/sorgusu, fikir değişikliği (`ContradictionDetector`), nabız, sistem durumu, uygulama açma, Spotify, ekran görme (`capture_screen` + `describe_screenshot`), arka plan araştırma, akıllı ışık ve blog.
  - **Gece Lena** kişilik yönergesi Gemini 3.5 Flash Lite üzerinde doğrulandı (yalnızca `Nihat` / `Burak` hitabı, çevrimdışı ortamda temiz Türkçe fallback).
- **Sohbet Geçmişi & Obsidian Şablonları (`memory/db.py`):**
  - `chat_messages` tablosu + `add_chat_message` / `list_chat_messages` eklendi.
  - `obsidian_templates/GeceLena/` altındaki 6 şablon `C:\Users\exile\Desktop\Riven\vault\GeceLena\` içine yalnızca eksik dosyalar için kopyalandı.
- **Flutter Sohbet Ekranı & Android Türkçe Dikte (`flutter_app/`):**
  - Ana sekme #0 olarak **`Gece Lena`** sohbet ekranı (`chat_screen.dart`), araç rozetleri, 4 hızlı öneri çipi, TTS/ekran anahtarları.
  - Android `MainActivity.kt` üzerinde `MethodChannel("com.exilecyberlabs.gece_lena/speech")` (`tr-TR`, `RECORD_AUDIO` runtime izinli) + Windows RTX 3060 Faster-Whisper mikrofon dikte entegrasyonu.
  - `Release/gece_lena.exe` (150 KB) ve Galaxy A54 `app-release.apk` (50.16 MB, `RECORD_AUDIO` izinli) derlendi/yüklendi.

### Doğrulandı
- 57/57 `py_compile`, **18/18 `pytest`**, `flutter analyze` (0 sorun), `flutter test` (tümü geçti).
- Canlı Gemini 3.5 Flash Lite testi geçti; `.env` ve `.cache/` dışlandı.

## [0.5.1] - 2026-12-25
### Değişti / Eklendi
- **Gemini Model Güncellemesi:** Varsayılan model `gemini-2.5-flash` → **`gemini-3.5-flash-lite`** (`config.yaml`, `.env.example`, `backend/config_loader.py`, `integrations/gemini_research.py`).
- **Spotify OAuth Callback:** Varsayılan `redirect_uri` `http://127.0.0.1:8787/api/spotify/callback` yapıldı; `backend/main.py` içine public Türkçe HTML/JSON `GET /api/spotify/callback` ucu eklendi.
- **Flutter Bağlantı Presetleri (`flutter_app/lib/screens/integrations_screen.dart`):** **"Tailscale (Dış Ağ)"** (`http://100.100.127.17:8787`) ve **"Ev Wi-Fi (LAN)"** (`http://192.168.1.238:8787`) 1 tık hızlı seçim çipleri eklendi; Windows `.exe` ve Galaxy A54 APK güncellendi.

## [0.5.0] - 2026-12-25
### Eklendi
- **RTX 3060 Lokal Ses & Dikte (`voice/`, `backend/api/voice.py`):**
  - `.venv` içine `faster-whisper 1.2.1`, `sounddevice 0.5.6`, `numpy`, `tinytuya 1.22.0` ve `spotipy 2.26.0` kuruldu.
  - `voice/stt_service.py`: CUDA `float16` (`small` model, CPU `int8` güvenli yedekli) `transcribe_bytes`, `record_and_transcribe` (16kHz mono int16 mikrofon) ve `get_status`.
  - `voice/tts_service.py`: Türkçe öncelikli, bloklamayan Windows SAPI `speak` ve `get_status`.
  - Bearer korumalı uçlar: `GET /api/voice/status`, `POST /api/voice/record`, `POST /api/voice/transcribe`, `POST /api/voice/speak`.
- **Canlı Obsidian Kasası Entegrasyonu (`memory/obsidian_sync.py`, `backend/api/memory.py`):**
  - `POST /api/memory/obsidian/sync` (`ok`, `vault_path`, `indexed`, `skipped`, `total`) eklendi.
  - `backend/main.py`: Büyük kasalarda açılışı bloklamamak için başlangıç `sync_once()` `orchestrator.submit(...)` ile arka planda çalıştırılıyor + `start_watching()` aktif.
  - `C:\Users\exile\Desktop\Riven\vault` üzerinde **9.712 `.md` not** salt-okunur indekslenip FTS5 ile doğrulandı.
- **Native Flutter Panel (`flutter_app/`):**
  - Ekran & Dikte ekranına canlı STT/TTS/Mikrofon rozetleri, **"PC Mikrofondan Dikte (5 sn)"** ve **"Sesli Oku (TTS)"** butonları eklendi.
  - Hafıza & Obsidian ekranına **"Obsidian Kasasını Şimdi Eşitle"** butonu eklendi.
  - Windows `Release/gece_lena.exe` ve Galaxy A54 `app-release.apk` (50.16 MB) yeniden derlenip güncellendi.

### Doğrulandı
- 55/55 `py_compile`, **17/17 `pytest`**, `flutter analyze` (0 sorun), `flutter test` (tümü geçti).
- `.env` dosyasının `.gitignore` ile dışlandığı (`git check-ignore -v .env`) doğrulandı.
- Tuya LAN taramasında (`tinytuya.deviceScan`) 0 cihaz bulundu (ampul kapalı/farklı alt ağda veya keşif modunda değil).

## [0.4.3] - 2026-12-25
### Eklendi / Güncellendi
- **Resmi Gece Lena Logosu — Konsept 1 (Nocturne Crescent Monogram):**
  - `assets/gece_lena_logo.png` (1024×1024 PNG) oluşturuldu ve `README.md` üst bölümüne eklendi.
  - Windows tepsi ve uygulama ikonları (`windows_app/assets/gece_lena_icon.ico`, `flutter_app/assets/icons/gece_lena_icon.ico`, `flutter_app/windows/runner/resources/app_icon.ico`) çoklu çözünürlüklü (16–256) olarak yenilendi.
  - `flutter_app/assets/images/gece_lena_emblem.png` (512×512) ve `flutter_app/` + `wear_app/` Android/Wear OS launcher ikonları (`mipmap-mdpi..xxxhdpi`) güncellendi.
  - `DESIGN.md` içine Konsept 1 marka kararı işlendi.
  - Windows `Release/gece_lena.exe`, Galaxy A54 (`SM_A546E`) ve Galaxy Watch8 Classic (`SM_L500`) yeni logolu Release derlemeleriyle güncellendi.

## [0.4.2] - 2026-12-25
### Eklendi
- **Galaxy Watch8 Classic Döner Çerçeve (Rotary Bezel) Desteği (`wear_app/`):**
  - `MainActivity.kt`: `onGenericMotionEvent` / `dispatchGenericMotionEvent` ile `InputDevice.SOURCE_ROTARY_ENCODER` / `ACTION_SCROLL` yakalanıp `MethodChannel("com.exilecyberlabs.gece_lena_wear/rotary")` üzerinden Flutter'a iletiliyor (`onResume` focus desteği).
  - `wear_app/lib/main.dart`: `0.05` eşik, `180ms` debounce ve `HapticFeedback.selectionClick()` ile 3 sayfa (Ana Nabız ↔ PC Durumu ↔ Hızlı Komutlar) arasında pürüzsüz (`220ms`, `Curves.easeOutCubic`) geçiş.
  - `wear_app/test/widget_test.dart`: rotary `0 → 1 → 2 → 1` sayfa geçiş testi eklendi (`2/2` geçti).
- **Canlı Kurulum:** `app-release.apk` (48.6 MB) Galaxy Watch8 Classic (`SM_L500`) üzerine yüklendi ve doğrulandı.

## [0.4.1] - 2026-12-25
### Değişti
- **Varsayılan Port `8765` → `8787`:** `PhoneBoxAgent.exe` çakışmasını önlemek için tüm bileşenler (`config.yaml`, `.env.example`, `backend/config_loader.py`, `windows_app/tray.py`, `windows_app/desktop_launcher.py`, `start_gece_lena.bat`, `flutter_app/`, `wear_app/`) varsayılan **`8787`** portuna taşındı.
- **Android Derleme Düzeltmesi (`flutter_app/android/build.gradle.kts`):** `file_picker` / `flutter_plugin_android_lifecycle` uyumu için `compileSdkVersion(36)` eklendi.

### Doğrulandı (Canlı Cihaz Kurulumu)
- **Windows PC:** Native Flutter `Release/gece_lena.exe` (port `8787`, loopback `/api/config/ui-bootstrap`) yeniden derlendi ve doğrulandı.
- **Galaxy A54 (`SM_A546E`):** `app-release.apk` (50.11 MB) yüklendi ve başlatıldı (`192.168.1.238:8787` varsayılan).
- **Galaxy Watch8 Classic (`SM_L500`):** `app-release.apk` (48.56 MB) yüklendi, `BODY_SENSORS` izni verildi ve ön planda doğrulandı.

## [0.4.0] - 2026-12-25
### Eklendi
- **%100 Native Flutter Windows & Android Uygulaması (`flutter_app/`):**
  - Web arayüzü kaldırılarak yerine Crimson Lab temalı, adaptif 5 ekranlı native Flutter uygulaması (Komuta Merkezi, Ekran & Dikte, Hafıza & Obsidian, Harcama & Dekont, Araştırma/Blog/ADB) eklendi.
  - Şeffaf beyaz **Exile Cyber Labs (ECL)** logosu (`ecl_logo_white.png`), neon amblem (`gece_lena_emblem.png`) ve `gece_lena_icon.ico`.
  - Windows'ta `window_manager` + `tray_manager` ile kapatıldığında sistem tepsisine gizlenen native çalışma desteği; Android'de Tailscale URL + Bearer token ayarları.
- **Samsung Galaxy Watch8 Classic Wear OS Uygulaması (`wear_app/`):**
  - AMOLED Crimson Lab yuvarlak saat arayüzü (Canlı BPM nabız, PC durumu, hızlı komutlar & bağlantı ayarları).
  - Native Kotlin `Sensor.TYPE_HEART_RATE` nabız köprüsü (`MethodChannel("com.exilecyberlabs.gece_lena_wear/health")`).
- **`.gitignore`:** Flutter/Dart derleme ve önbellek dizinleri (`flutter_app/build/`, `wear_app/build/`, `.dart_tool/`, `*.g.dart`, `.flutter-plugins*`, `GeneratedPluginRegistrant.*`) eklendi.

### Değişti
- **Hitap Güncellemesi:** Gece Lena'nın hitap tercihi **`Nihat`** / **`Burak`** olarak tüm yapılandırma (`config.yaml`), backend, hafıza, Obsidian şablonları, entegrasyonlar, dokümanlar ve native Flutter uygulamalarında güncellendi (`persona.user_call: "Nihat"`, `persona.user_names: ["Nihat", "Burak"]`).
- **Backend Kök Ucu (`backend/main.py`):** `GET /` artık temiz JSON API durumu (`{"ui": "native-flutter", ...}`) döndürüyor; loopback-only `GET /api/config/ui-bootstrap` native Flutter Windows istemcisi için korundu.
- **Başlatıcı (`start_gece_lena.bat`, `windows_app/desktop_launcher.py`, `windows_app/tray.py`):** Tarayıcı bağımlılığı kaldırılarak doğrudan derlenmiş native `gece_lena.exe` başlatacak şekilde güncellendi.

### Kaldırıldı
- Eski web tabanlı arayüz klasörü ve `/ui` statik yayını tamamen kaldırıldı.

### Sıradaki Adımlar
- Canlı `.env` yapılandırması ve **Tailscale** kurulumu / cihaz eşleştirme.
- Gerçek Android telefon ve Galaxy Watch8 Classic üzerinde uçtan uca canlı testler.

## [0.3.0] - 2026-12-25
### Değişti (Marka & Kişilik Güncellemesi)
- Proje ve asistanın adı **Gece Lena** olarak güncellendi.
- Wake-word listesi: **`gece`**, **`lena`**, **`gece lena`**.
- Kişilik yapılandırması (`config.yaml`, `memory/active_facts.py`, `integrations/gemini_research.py`): sıcak, zeki, sadık, doğal Türkçe konuşan kişisel asistan (`role: "daughter"`, `user_call: "Nihat"`, `user_names: ["Nihat", "Burak"]`).
- Ortam değişkenleri ve DB yolu: `GECE_LENA_API_TOKEN`, `GECE_LENA_DB_PATH` (`memory/data/gece_lena.db`), `GeceLenaDB`, `obsidian_templates/GeceLena/`, `docs/GECE_LENA_PROJE.md`, `start_gece_lena.bat`, `tests/test_gece_lena.py`.
- `DESIGN.md` (Palet 2 — Crimson Lab) oluşturuldu; **GL** monogramlı `gece_lena_icon.ico` ve `obsidian_templates/GeceLena/profil/gece-lena-kisilik.md` eklendi.

## [0.2.0] - 2026-12-25
### Eklendi
- **Backend Çekirdeği (`backend/`):** Bearer token doğrulamalı FastAPI + WebSocket (`/ws`) sunucusu, `EventBus`, `Orchestrator`, `CommandRouter`, `AppState`, `config.yaml`, `.env.example` ve `requirements.txt`.
  - Uçlar: `/healthz`, `/api/stats`, `/api/commands/{launch,terminal,light,spotify,blog,adb}`, `/api/screen/{capture,analyze}`, `/api/research`, `/api/health/heart-rate{,/latest}`, `/api/expenses{,/summary}`, `/api/memory/{facts,opinion-change,history,search}`.
- **Windows Kontrol & Tepsi (`windows_control/`, `windows_app/`):** Türkçe/İngilizce takma adlı uygulama başlatıcı (`launcher.py`), ekran yakalama (`screenshot.py`), CPU/RAM/RTX 3060 GPU istatistikleri (`system_stats.py`), güvenli PowerShell çalıştırıcı (`terminal_agent.py`), pencere yardımcısı (`ui_agent.py`), `pystray` sistem tepsisi (`tray.py`) ve `autostart.py`.
- **İki Katmanlı Hafıza & Finans (`memory/`, `obsidian_templates/`):** SQLite WAL + FTS5 tabanlı veritabanı, zaman damgalı `ActiveFactsStore` (`active` / `superseded`), Türkçe fikir değişikliği algılayıcı (`contradiction.py`), path-traversal korumalı `ObsidianSync`, hibrit arama (`vector_store.py`), `ExpenseTracker`, `receipt_parser.py`, `ProjectTracker` ve örnek Obsidian şablonları.
- **Entegrasyonlar, Ses & Scriptler (`integrations/`, `voice/`, `scripts/`):** Spotify, Tuya (`tinytuya`), `exile-blog` MCP, Gemini araştırma/OCR, ADB ve `scrcpy` köprü adaptörleri; Faster-Whisper/RealtimeSTT, RealtimeTTS (SAPI yedekli) ve openWakeWord sarmalayıcıları; doğrulama scriptleri.
- **Testler:** 15/15 `pytest` ve 53/53 `py_compile` kontrolü başarıyla geçti.

### İyileştirildi
- `backend/main.py` lifespan kapanış (`finally`) bloğunda `obsidian_sync.stop_watching()` ile birlikte `app_state.db.close()` güvenli şekilde çağrılıyor.
- `.gitignore` dosyasına `.venv/`, `data/`, `*.db-wal` ve `*.db-shm` açıkça eklendi.

## [0.1.0] - 2026-12-25
### Eklendi
- Proje için GitHub deposu oluşturuldu.
- Sistem gereksinimleri, iki katmanlı hafıza/Obsidian tasarımı, harcama/dekont çekirdeği ve hedef ağaç yapısı dokümante edildi.
- 1920×1080 (16:9) mimari blueprint görseli (`assets/fiyakali_architecture_1920x1080.png`) oluşturuldu ve `README.md` içine eklendi.
- 15 açık kaynak GitHub projesini içeren referans rehberi [docs/REFERANS_GITHUB_PROJELERI.md](docs/REFERANS_GITHUB_PROJELERI.md) olarak depoya eklendi.
- `exile-blog` MCP OAuth 2.0 bağlantısı doğrulandı ve test gönderisi ile onaylandı.
