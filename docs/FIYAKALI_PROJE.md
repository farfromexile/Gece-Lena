# FİYAKALI — Proje Spesifikasyonu ve Teknik Mimari

**Proje Adı:** Fiyakalı  
**Çatı:** Exile CyberLabs  
**Hedef Platformlar:** Windows (7/24 Çekirdek + Sistem Tepsisi) • Android (2 Telefon) • Wear OS (Samsung Galaxy Watch8 Classic)  
**Maliyet Hedefi:** %100 Ücretsiz (Lokal ağırlıklı + ücretsiz API katmanları)

---

## 1. Doğrulanmış Gereksinimler Listesi

- [ ] **Dışarıdan (Mobil Veri) Erişim:** Aynı ağda değilken evdeki sürekli açık ve kilitsiz PC'ye güvenli erişim (**Tailscale**).
- [ ] **Uygulama ve Medya Kontrolü:** Antigravity, ChatGPT, OBS, Gemini, Steam, YouTube ve **Spotify Premium** (resmi Web API) kontrolü.
- [ ] **Arka Plan Araştırma ve Raporlama:** Telefondan gönderilen konuların **Gemini API (ücretsiz katman)** ile araştırılıp rapor olarak sunulması.
- [ ] **Anlık Ekran Görüntüsü (SS):** Canlı video yerine talep edildiğinde tüm PC ekranının SS alınıp telefona gönderilmesi ve istenirse yorumlanması.
- [ ] **Windows Sistem Tepsisi:** Pencere kapatıldığında kapanmayıp arka planda tepside çalışan masaüstü uygulaması.
- [ ] **Çift Telefon Mimarisi:**
  - **1. Telefon:** Sürekli ADB bağlı (`Mobile MCP` / `Mobilerun` / `scrcpy --new-display`).
  - **2. Telefon (Ana):** Android Kotlin uygulaması; dışarıdan PC kontrolü, rapor ve SS görüntüleme, dekont gönderme.
- [ ] **Dikte (STT) & Sesli Yanıt (TTS):**
  - PC'de RTX 3060 üzerinde lokal `RealtimeSTT` (Faster-Whisper), `RealtimeTTS` ve `openWakeWord` (*"Hey Fiyakalı"*).
  - Android'de pil tasarrufu için yalnızca uygulama açıkken çalışan dikte.
- [ ] **Galaxy Watch8 Classic (Wear OS):**
  - `Health Services API` ile dakikada 1 nabız aktarımı.
  - Tek dokunuşla PC durumu (CPU/GPU/RAM/aktif proje) ve hızlı komutlar.
  - Evde doğrudan Wi-Fi, dışarıda telefon üzerinden (`Wearable Data Layer`) bağlantı.
- [ ] **Akıllı Ev (Ttec / Tuya Işık):** `tinytuya` üzerinden yerel ağda doğrudan kontrol (aç/kapa, parlaklık, renk).
- [x] **Blog Yayınlama (`exile-blog` MCP):** OAuth 2.0 doğrulandı ve deneme yazısı ile test edildi.
- [ ] **Obsidian Çift Yönlü Hafıza:** Notların `watchdog` ile izlenmesi, okunması ve güncellenmesi.
- [ ] **Fikir Değişikliği Algılama (Temporal Memory):** Eski kararların `superseded` işaretlenmesi ve yanıtların yalnızca aktif kararlara göre üretilmesi.
- [ ] **Kişisel Profil & Oda Tasarımı:** Oda yerleşimi, sistem ekipmanları, kahve/sigara tercihleri gibi bilgilerin yapılandırılmış takibi.
- [ ] **Harcama & Dekont Takibi:** Dekont fotoğrafı/PDF veya metinden kayıt çıkarımı, SQLite üzerinden gerçek toplam/özet hesaplama.

---

## 2. İki Katmanlı Hafıza ve Finans Çekirdeği

Klasik vektör arama (RAG), fikir değiştirildiğinde hem eski hem yeni notu aynı anda getirebilir. **Fiyakalı** bu sorunu şu iki katmanla çözer:

1. **Aktif Gerçekler Tablosu (SQLite — Zaman Damgalı):**
   - Alanlar: `subject`, `key`, `value`, `valid_from`, `valid_to`, `status` (`active` | `superseded`), `source`, `confidence`.
   - *"Artık X değil, Y"* veya *"fikrimi değiştirdim"* gibi ifadelerde eski kayıt `superseded` yapılır, yeni kayıt `active` olarak eklenir ve Obsidian notu güncellenir.
   - Yanıt üretiminde öncelik her zaman `active` kayıtlardadır.
2. **Obsidian & Semantik Arşiv (`FTS5` + Lokal Embedding):**
   - Proje notları, geçmiş sohbetler, oda tasarımı ve ekipman dökümleri güncellik ağırlıklı aranır.
3. **Harcama & Dekont Veritabanı (SQLite):**
   - Dekont fotoğrafı/PDF (`Gemini Vision` / lokal OCR) → `{date, amount, currency, merchant, category, note}`.
   - Toplamlar LLM tahminiyle değil SQL sorgularıyla hesaplanır ve istenirse `Fiyakali/harcamalar/YYYY-MM.md` dosyasına özet olarak yazılır.

---

## 3. Hedef Proje Ağaç Yapısı

```text
Fiyakali/
├── .env.example                          # API anahtarları, Tailscale, Spotify, Tuya, Gemini, MCP ayarları
├── config.yaml                           # Sistem, port, wake-word, model ve Obsidian yolu yapılandırması
├── requirements.txt                      # Python bağımlılıkları
├── start_fiyakali.bat                    # Windows başlangıcında sessiz başlatma scripti
│
├── backend/                              # Merkezi Windows 7/24 Beyin & API Katmanı
│   ├── main.py                           # FastAPI + WebSocket ana sunucusu (Token korumalı)
│   ├── router.py                         # Komut / niyet yönlendirici
│   ├── orchestrator.py                   # Görev ve arka plan iş kuyruğu (Leon AI yaklaşımı)
│   ├── auth.py                           # Token doğrulama ve cihaz yetkilendirme
│   ├── event_bus.py                      # Anlık olay akışı
│   ├── models/                           # Pydantic şemaları ve sistem durumu
│   └── api/                              # commands, screen, research, health, expenses, memory uçları
│
├── windows_control/                      # Windows Tam Sistem Kontrol Katmanı
│   ├── launcher.py                       # Uygulama başlatıcı (Antigravity, ChatGPT, OBS, Steam, vb.)
│   ├── terminal_agent.py                 # Yönetici komut yürütme (Open Interpreter mantığı)
│   ├── ui_agent.py                       # UIA/Win32 arayüz kontrolü (Microsoft UFO mantığı)
│   ├── vision_parser.py                  # Opsiyonel görsel ayrıştırıcı (OmniParser)
│   ├── screenshot.py                     # Hızlı tam ekran SS yakalama
│   └── system_stats.py                   # CPU, GPU (RTX 3060), RAM ve aktif pencere bilgisi
│
├── voice/                                # Lokal Ses, Dikte ve Wake-Word Motoru (RTX 3060)
│   ├── stt_service.py                    # RealtimeSTT + Faster-Whisper (Türkçe dikte)
│   ├── tts_service.py                    # RealtimeTTS (akışkan sesli yanıt)
│   ├── wakeword.py                       # openWakeWord ("Hey Fiyakalı")
│   └── models/                           # Eğitilmiş wake-word modeli (.onnx)
│
├── memory/                               # İki Katmanlı Kişisel Hafıza & Finans Çekirdeği
│   ├── db.py                             # SQLite bağlantı ve şema yönetimi
│   ├── active_facts.py                   # Zaman damgalı aktif gerçekler
│   ├── contradiction.py                  # Fikir değişikliği algılama (superseded → yeni aktif)
│   ├── obsidian_sync.py                  # watchdog ile çift yönlü Obsidian senkronizasyonu
│   ├── vector_store.py                   # Hybrid arama (FTS5 + lokal embedding)
│   ├── project_tracker.py                # Proje ve Git değişiklik özeti çıkarıcı
│   ├── expense_tracker.py                # SQLite harcama kayıtları ve özet sorguları
│   └── receipt_parser.py                 # Dekont fotoğrafı/PDF OCR
│
├── integrations/                         # Dış Servis, Akıllı Ev ve 1. Telefon Köprüleri
│   ├── spotify_client.py                 # Spotify Premium Web API
│   ├── tuya_light.py                     # Ttec / Tuya ampul yerel kontrol (tinytuya)
│   ├── exile_blog_mcp.py                 # Exile CyberLabs MCP istemcisi
│   ├── gemini_research.py                # Gemini API (ücretsiz) araştırma ve rapor üretici
│   ├── adb_phone.py                      # 1. Telefon (Mobile MCP / Mobilerun köprüsü)
│   └── scrcpy_runner.py                  # scrcpy --new-display sanal ekran yöneticisi
│
├── windows_app/                          # Windows Masaüstü & Sistem Tepsisi Uygulaması
│   ├── tray.py                           # pystray tepsi ikonu
│   ├── panel.py                          # Hafif durum/rapor/hafıza paneli
│   ├── autostart.py                      # Windows başlangıç yöneticisi
│   └── assets/                           # Tepsi ikonu
│
├── mobile_wear/                          # Ortak Kotlin Projesi (Ana Telefon + Watch8 Classic)
│   ├── shared/                           # Ortak veri modelleri ve istemci
│   ├── android-app/                      # Ana Telefon uygulaması
│   └── wear-app/                         # Samsung Galaxy Watch8 Classic (Wear OS) uygulaması
│
├── obsidian_templates/                   # Hazır Obsidian şablonları (tercihler, oda, sistem, harcamalar)
└── scripts/                              # Kurulum, test ve bakım scriptleri
```

---

## 4. Geliştirme Fazları

1. [x] **Faz 1:** Proje iskeleti, FastAPI + WebSocket çekirdeği (`backend/`, `config.yaml`, `.env.example`, `requirements.txt`). *(Canlı `.env` ve Tailscale kurulumu bekliyor.)*
2. [x] **Faz 2:** Windows tam kontrol (`windows_control/`) ve anlık ekran görüntüsü (SS) — **15/15 pytest OK**.
3. [x] **Faz 3:** Spotify Premium, Ttec/Tuya ışık, `exile-blog` MCP ve Gemini araştırma adaptörleri (`integrations/`). *(Canlı API anahtarları `.env`'de bekleniyor.)*
4. [x] **Faz 4:** İki katmanlı hafıza, Obsidian senkron, harcama/dekont DB (`memory/`, `obsidian_templates/`) ve lokal ses sarmalayıcıları (`voice/`).
5. [x] **Faz 5:** Windows sistem tepsisi (`windows_app/`, `pystray`, ikon ve `autostart.py`).
6. [x] **Faz 6:** 1. Telefon sürekli ADB / `scrcpy` köprüsü adaptörleri (`adb_phone.py`, `scrcpy_runner.py`).
7. [ ] **Faz 7:** Ana Android uygulaması (Kotlin).
8. [ ] **Faz 8:** Galaxy Watch8 Classic (Wear OS) uygulaması.
9. [ ] **Faz 9:** Canlı `.env`/Tailscale ile uçtan uca cihaz testi, hata kurtarma ve Windows otomatik başlangıç kaydı.

---

## 5. Mimari Şema

![FİYAKALI Sistem Mimarisi](../assets/fiyakali_architecture_1920x1080.png)
