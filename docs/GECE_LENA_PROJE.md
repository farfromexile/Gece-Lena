# GECE LENA — Proje Spesifikasyonu ve Teknik Mimari

**Proje Adı:** Gece Lena  
**Proje Kökü:** `S:\GeceLena`  
**Resmi Karakter Avatarı:** `assets/gece_lena_avatar.png` (1024×1024 şeffaf RGBA)  
**Resmi Monogram:** `assets/gece_lena_logo.png` (Konsept 1 — Nocturne Crescent Monogram)  
**Hitap / Wake Words:** `Gece`, `Lena`, `Gece Lena`  
**Kişilik:** Sıcak, zeki, sadık, doğal Türkçe konuşan kişisel asistan (`role: "daughter"`, `user_call: "Nihat"`, `user_names: ["Nihat", "Burak"]`)  
**Tasarım Teması:** Palet 2 — **Crimson Lab** (`#09080A`, `#F25C7A`, `#C8EB78`, `#4EC5D4`)  
**Arayüz Mimarisi:** **%100 Native Flutter** (`flutter_app/` Windows + Android, `wear_app/` Galaxy Watch8 Classic Wear OS)  
**Çatı:** Exile Cyber Labs (ECL)  
**Maliyet Hedefi:** %100 Ücretsiz (Lokal ağırlıklı + ücretsiz API katmanları)

---

## 1. Doğrulanmış Gereksinimler Listesi

- [ ] **Dışarıdan (Mobil Veri) Erişim:** Aynı ağda değilken evdeki sürekli açık ve kilitsiz PC'ye güvenli erişim (**Tailscale**).
- [x] **%100 Native Flutter Windows + Android Uygulaması (`flutter_app/`):** 5 adaptif ekran, şeffaf beyaz ECL logosu, neon amblem, sistem tepsisi gizlenme ve loopback-only `/api/config/ui-bootstrap` güvenliği.
- [x] **Native Flutter Wear OS Uygulaması (`wear_app/`):** Galaxy Watch8 Classic AMOLED Crimson Lab arayüz, native Kotlin `Sensor.TYPE_HEART_RATE` nabız köprüsü, dakikada 1 nabız aktarımı.
- [x] **Uygulama ve Medya Kontrolü:** Antigravity, ChatGPT, OBS, Gemini, Steam, YouTube ve **Spotify Premium** (resmi Web API) adaptörleri.
- [x] **Arka Plan Araştırma ve Raporlama:** **Gemini API (ücretsiz katman)** araştırma kuyruğu ve SQLite `research_reports` saklama.
- [x] **Anlık Ekran Görüntüsü (SS):** Talep edildiğinde tüm PC ekranının SS alınıp native uygulamaya/telefona gönderilmesi ve yorumlanması.
- [x] **Windows Sistem Tepsisi & Native Başlatıcı:** Pencere kapatıldığında kapanmayıp arka planda tepside çalışan masaüstü uygulaması (`windows_app/tray.py`, `desktop_launcher.py`, `flutter_app`).
- [x] **1. Telefon Sürekli ADB Köprüsü:** `adb_phone.py` ve `scrcpy_runner.py` hazır.
- [x] **Dikte (STT) & Sesli Yanıt (TTS) Altyapısı:** PC'de RTX 3060 üzerinde lokal `RealtimeSTT` (Faster-Whisper), `RealtimeTTS` (SAPI yedekli) ve `openWakeWord` (*"Gece"*, *"Lena"*, *"Gece Lena"*) sarmalayıcıları.
- [x] **Akıllı Ev (Ttec / Tuya Işık):** `tinytuya` yerel ağ kontrol adaptörü.
- [x] **Blog Yayınlama (`exile-blog` MCP):** OAuth 2.0 doğrulandı ve deneme yazısı ile test edildi.
- [x] **Obsidian Çift Yönlü Hafıza:** Notların `watchdog` ile izlenmesi, okunması ve güncellenmesi.
- [x] **Fikir Değişikliği Algılama (Temporal Memory):** Eski kararların `superseded` işaretlenmesi ve yanıtların yalnızca aktif kararlara göre üretilmesi.
- [x] **Kişisel Profil & Gece Lena Kişiliği:** Oda yerleşimi, sistem ekipmanları, tercihler ve kişilik şablonları.
- [x] **Harcama & Dekont Takibi:** Dekont fotoğrafı/PDF veya metinden kayıt çıkarımı, SQLite üzerinden gerçek toplam/özet hesaplama.

---

## 2. İki Katmanlı Hafıza ve Finans Çekirdeği

Klasik vektör arama (RAG), fikir değiştirildiğinde hem eski hem yeni notu aynı anda getirebilir. **Gece Lena** bu sorunu şu iki katmanla çözer:

1. **Aktif Gerçekler Tablosu (SQLite — Zaman Damgalı):**
   - Alanlar: `subject`, `key`, `value`, `valid_from`, `valid_to`, `status` (`active` | `superseded`), `source`, `confidence`.
   - *"Artık X değil, Y"* veya *"fikrimi değiştirdim"* gibi ifadelerde eski kayıt `superseded` yapılır, yeni kayıt `active` olarak eklenir ve Obsidian notu güncellenir.
   - Yanıt üretiminde öncelik her zaman `active` kayıtlardadır ve `build_prompt_context()` Gece Lena kişilik yönergesini taşır.
2. **Obsidian & Semantik Arşiv (`FTS5` + Lokal TF-IDF):**
   - Proje notları, geçmiş sohbetler, oda tasarımı ve ekipman dökümleri güncellik ağırlıklı aranır.
3. **Harcama & Dekont Veritabanı (SQLite):**
   - Dekont fotoğrafı/PDF (`Gemini Vision` / lokal ayrıştırıcı) → `{date, amount, currency, merchant, category, note}`.
   - Toplamlar LLM tahminiyle değil SQL sorgularıyla hesaplanır ve istenirse `GeceLena/harcamalar/YYYY-MM.md` dosyasına özet olarak yazılır.

---

## 3. Proje Ağaç Yapısı

```text
Gece-Lena/
├── .env.example                          # API anahtarları, Tailscale, Spotify, Tuya, Gemini, MCP ayarları
├── config.yaml                           # Gece Lena persona (Nihat/Burak), wake words, port, model, Obsidian yolu
├── DESIGN.md                             # Palet 2 — Crimson Lab Native Flutter tasarım sistemi
├── requirements.txt                      # Python backend bağımlılıkları
├── start_gece_lena.bat                   # Backend + Native Flutter gece_lena.exe başlatma scripti
│
├── flutter_app/                          # %100 Native Flutter (Windows Desktop + Android Mobil)
│   ├── pubspec.yaml
│   ├── assets/images/                    # Şeffaf beyaz ECL logosu + Gece Lena amblemi
│   └── lib/
│       ├── theme/crimson_theme.dart      # Palet 2 — Crimson Lab Material 3 dark tema
│       ├── services/                     # api_client.dart, tray_service.dart
│       ├── widgets/main_shell.dart       # Adaptive yan ray (Windows) / alt bar (Android)
│       └── screens/                      # Komuta, Ekran/Dikte, Hafıza, Harcama, Entegrasyonlar
│
├── wear_app/                             # Native Flutter + Kotlin Wear OS (Galaxy Watch8 Classic)
│   ├── android/                          # minSdk 30, Sensor.TYPE_HEART_RATE MethodChannel köprüsü
│   └── lib/                              # AMOLED yuvarlak saat arayüzü (BPM, PC durumu, hızlı komut)
│
├── backend/                              # Merkezi Windows 7/24 Beyin & API Katmanı (port 8787)
│   ├── main.py                           # FastAPI + WebSocket + JSON / + ui-bootstrap (loopback-only)
│   ├── router.py                         # Komut / niyet yönlendirici
│   ├── orchestrator.py                   # Görev ve arka plan iş kuyruğu
│   ├── auth.py                           # Bearer token & WebSocket doğrulama
│   ├── event_bus.py                      # Anlık olay akışı
│   ├── models/                           # Pydantic şemaları ve AppState
│   └── api/                              # commands, screen, research, health, expenses, memory, stats
│
├── windows_control/                      # Windows Tam Sistem Kontrol Katmanı
│   ├── launcher.py                       # Uygulama başlatıcı (Antigravity, ChatGPT, OBS, Steam, vb.)
│   ├── terminal_agent.py                 # Güvenli PowerShell komut yürütme
│   ├── ui_agent.py                       # Hafif Win32 pencere yardımcısı
│   ├── screenshot.py                     # Hızlı tam ekran SS yakalama
│   └── system_stats.py                   # CPU, GPU (RTX 3060), RAM ve uptime bilgisi
│
├── voice/                                # Lokal Ses, Dikte ve Wake-Word Motoru (RTX 3060)
│   ├── stt_service.py                    # RealtimeSTT + Faster-Whisper (Türkçe dikte)
│   ├── tts_service.py                    # RealtimeTTS / Windows SAPI yedeği
│   └── wakeword.py                       # openWakeWord ("Gece", "Lena", "Gece Lena")
│
├── memory/                               # İki Katmanlı Kişisel Hafıza & Finans Çekirdeği
│   ├── db.py                             # GeceLenaDB (SQLite WAL + FTS5)
│   ├── active_facts.py                   # Zaman damgalı aktif gerçekler & Gece Lena prompt bağlamı
│   ├── contradiction.py                  # Fikir değişikliği algılama (superseded → yeni aktif)
│   ├── obsidian_sync.py                  # watchdog ile çift yönlü Obsidian senkronizasyonu
│   ├── vector_store.py                   # Hybrid arama (FTS5 + TF-IDF)
│   ├── project_tracker.py                # Proje ve Git değişiklik özeti çıkarıcı
│   ├── expense_tracker.py                # SQLite harcama kayıtları ve özet sorguları
│   └── receipt_parser.py                 # Metin / dekont ayrıştırıcı
│
├── integrations/                         # Dış Servis, Akıllı Ev ve 1. Telefon Köprüleri
│   ├── spotify_client.py                 # Spotify Premium Web API
│   ├── tuya_light.py                     # Ttec / Tuya ampul yerel kontrol (tinytuya)
│   ├── exile_blog_mcp.py                 # Exile Cyber Labs MCP istemcisi
│   ├── gemini_research.py                # Gemini API (ücretsiz) araştırma ve rapor üretici
│   ├── adb_phone.py                      # 1. Telefon ADB köprüsü
│   └── scrcpy_runner.py                  # scrcpy --new-display sanal ekran yöneticisi
│
├── windows_app/                          # Python Yardımcı Tepsi & Native Flutter Başlatıcı
│   ├── tray.py                           # pystray tepsi ikonu (--backend-only destekli)
│   ├── desktop_launcher.py               # Native Flutter gece_lena.exe başlatıcısı
│   ├── icon_gen.py                       # Crimson Lab "GL" ikon üretici
│   ├── autostart.py                      # Windows başlangıç yöneticisi (GeceLena)
│   └── assets/gece_lena_icon.ico         # Tepsi ikonu
│
├── obsidian_templates/GeceLena/          # Hazır Obsidian şablonları (kişilik, tercihler, oda, sistem, harcamalar)
├── scripts/                              # Kurulum ve doğrulama scriptleri
└── tests/test_gece_lena.py               # Uçtan uca pytest doğrulama paketi
```

---

## 4. Geliştirme Fazları

1. [x] **Faz 1:** Proje iskeleti, FastAPI + WebSocket çekirdeği (`backend/`, `config.yaml`, `.env.example`, `requirements.txt`).
2. [x] **Faz 2:** Windows tam kontrol (`windows_control/`) ve anlık ekran görüntüsü (SS).
3. [x] **Faz 3:** Spotify Premium, Ttec/Tuya ışık, `exile-blog` MCP ve Gemini araştırma adaptörleri (`integrations/`).
4. [x] **Faz 4:** İki katmanlı hafıza (`GeceLenaDB`), Obsidian senkron, harcama/dekont DB (`memory/`, `obsidian_templates/GeceLena/`) ve lokal ses sarmalayıcıları (`voice/`).
5. [x] **Faz 5:** Windows sistem tepsisi (`windows_app/`, **GL** Crimson Lab ikon, native `.exe` başlatıcı ve `autostart.py`).
6. [x] **Faz 6:** 1. Telefon sürekli ADB / `scrcpy` köprüsü adaptörleri.
7. [x] **Faz 7:** **Native Flutter Windows + Android uygulaması** (`flutter_app/`, port `8787`, Galaxy A54 Release APK canlı yüklü).
8. [x] **Faz 8:** **Native Flutter Wear OS uygulaması** (`wear_app/`, port `8787`, Galaxy Watch8 Classic Release APK canlı yüklü, `BODY_SENSORS` aktif).
9. [ ] **Faz 9:** Canlı `.env`/Tailscale ile ev dışı uçtan uca test, hata kurtarma ve Windows otomatik başlangıç kaydı.

---

## 5. Mimari Şema

![Gece Lena Sistem Mimarisi](../assets/fiyakali_architecture_1920x1080.png)
