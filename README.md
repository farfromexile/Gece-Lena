# FİYAKALI

**Windows 7/24 çekirdeği, çift Android telefon ve Samsung Galaxy Watch8 Classic için %100 ücretsiz, lokal ağırlıklı kişisel yapay zeka asistanı.**

> *Exile CyberLabs* altında geliştirilen **Fiyakalı**; dışarıdayken evdeki bilgisayarı kontrol etmek, anlık ekran görüntüsü almak, sesli dikte kullanmak, Obsidian tabanlı zaman damgalı kişisel hafızayı yönetmek, harcama/dekont takibi yapmak, akıllı ev ışıklarını kontrol etmek, saatten nabız verisi toplamak ve projelerdeki değişiklikleri otomatik olarak blogda yayınlamak için tasarlanmıştır.

![FİYAKALI Sistem Mimarisi](assets/fiyakali_architecture_1920x1080.png)

---

## Temel Yetenekler

- **7/24 Windows Çekirdeği & Sistem Tepsisi:** Kapatıldığında arka planda (`pystray`) çalışmaya devam eden, otomatik başlayan ve sürekli açık PC'yi yöneten merkezi sunucu.
- **Dışarıdan (Mobil Veri) Kontrol:** Ücretsiz **Tailscale** şifreli ağı ile ev dışından PC'ye güvenli erişim.
- **Uygulama & Medya Kontrolü:** Antigravity, ChatGPT, OBS, Gemini, Steam, YouTube ve **Spotify Premium Web API** entegrasyonu.
- **Anlık Ekran Görme (SS):** Canlı video akışı gerektirmeden tüm ekranın anlık görüntüsünü alıp telefona gönderme ve yorumlama.
- **Ses, Dikte & Wake-Word:** RTX 3060 üzerinde lokal **RealtimeSTT** (Faster-Whisper), **RealtimeTTS** ve **openWakeWord** (*"Hey Fiyakalı"*). Android'de yalnızca uygulama açıkken çalışan dikte.
- **Çift Telefon Mimarisi:**
  - **1. Telefon (Sürekli ADB):** `Mobile MCP` / `Mobilerun` ve `scrcpy --new-display` ile PC'den tam kontrol.
  - **Ana Telefon (2. Telefon — Kotlin):** Uzaktan kontrol, dikte, anlık SS, araştırma raporları ve dekont gönderme.
- **Galaxy Watch8 Classic (Wear OS):** `Health Services API` ile dakikada 1 nabız aktarımı, tek dokunuşla PC durumu ve döner çerçeve destekli hızlı komutlar.
- **İki Katmanlı Hafıza & Obsidian Entegrasyonu:**
  - Obsidian kasası ile çift yönlü (`watchdog`) senkronizasyon.
  - Zaman damgalı **Aktif Gerçekler DB** (`aktif` / `eski` — fikir değiştirildiğinde eski fikir yerine güncel karar kullanılır).
  - Oda tasarımı, sistem ekipmanları, tercihler ve proje özetleri.
- **Harcama & Dekont Takibi:** Dekont fotoğrafı/PDF veya metin üzerinden çıkarım, **SQLite** ile gerçek günlük/aylık toplam hesaplama.
- **Arka Plan Araştırma:** **Gemini API (ücretsiz katman)** ile dışarıdan verilen konuları araştırıp rapor hazırlama.
- **Akıllı Ev (Ttec / Tuya Işık):** Google Home kısıtına takılmadan yerel ağdan `tinytuya` ile aç/kapa, parlaklık ve renk kontrolü.
- **Blog Yayınlama (`exile-blog` MCP):** Projelerdeki Git değişikliklerini özetleyip `ExileCyberLabs.com` üzerinde otomatik yayınlama (**Bağlı & test edildi**).

---

## Hızlı Kurulum ve Çalıştırma

```powershell
# 1. Sanal ortam ve temel bağımlılıklar
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt

# 2. Ortam değişkenlerini hazırlayın (asla git'e eklemeyin)
Copy-Item .env.example .env

# 3. API sunucusunu başlatın (varsayılan: http://127.0.0.1:8765)
uvicorn backend.main:app --host 0.0.0.0 --port 8765

# 4. Veya Windows sistem tepsisi uygulamasını başlatın
python -m windows_app.tray

# 5. Testleri çalıştırın
pytest -v
```

> Opsiyonel GPU ses/dikte (`RealtimeSTT`, `faster-whisper`, `RealtimeTTS`, `openwakeword`) ve donanım paketleri (`tinytuya`, `spotipy`, `mss`) `requirements.txt` içinde yorumlu olarak listelenmiştir.

---

## İlerleme Durumu

| Faz | Modül | Durum |
| :--- | :--- | :---: |
| Hazırlık | Mimari tasarım, ağaç yapısı, 1920×1080 blueprint görseli | ✅ Tamamlandı |
| Hazırlık | `exile-blog` MCP OAuth bağlantısı & deneme yayını testi | ✅ Tamamlandı |
| Faz 1 | Proje iskeleti, FastAPI + WebSocket çekirdek (`backend/`), token doğrulama | ✅ Çekirdek hazır (15/15 pytest) |
| Faz 2 | Windows tam kontrol (`windows_control/`) & anlık ekran görüntüsü | ✅ Çekirdek hazır (15/15 pytest) |
| Faz 3 | Spotify, Ttec/Tuya ışık, `exile-blog` MCP & Gemini araştırma adaptörleri (`integrations/`) | ✅ Adaptörler hazır (15/15 pytest) |
| Faz 4 | İki katmanlı hafıza, Obsidian senkron, harcama DB (`memory/`) & lokal ses sarmalayıcıları (`voice/`) | ✅ Çekirdek hazır (15/15 pytest) |
| Faz 5 | Windows sistem tepsisi uygulaması (`windows_app/`, `pystray`, ikon & autostart) | ✅ Çekirdek hazır (15/15 pytest) |
| Faz 6 | 1. Telefon sürekli ADB / `scrcpy` köprüsü (`integrations/adb_phone.py`, `scrcpy_runner.py`) | ✅ Çekirdek hazır (15/15 pytest) |
| Kurulum | Canlı `.env` yapılandırması & **Tailscale** kurulumu / cihaz eşleştirme | ⏳ Bekliyor |
| Faz 7 | Ana Android uygulaması (Kotlin) | ⏳ Bekliyor |
| Faz 8 | Galaxy Watch8 Classic (Wear OS) uygulaması | ⏳ Bekliyor |
| Faz 9 | Uçtan uca canlı cihaz testi & Windows otomatik başlangıç kaydı | ⏳ Bekliyor |

---

## Dokümantasyon

- [Proje Spesifikasyonu, Hafıza Mimarisi ve Ağaç Yapısı](docs/FIYAKALI_PROJE.md)
- [Referans Alınan 15 Açık Kaynak GitHub Projesi](docs/REFERANS_GITHUB_PROJELERI.md)
- [Değişiklik Günlüğü](CHANGELOG.md)

---

## Teknik İlkeler

- **%100 Ücretsiz Altyapı:** Tüm çekirdek servisler lokalde veya ücretsiz katmanlarla çalışır.
- **Gizlilik Öncelikli:** Kişisel notlar, Obsidian kasası, veritabanı dosyaları, API anahtarları ve `.env` dosyaları depoya **asla** eklenmez.
- **Otomatik Güncelleme:** Her geliştirme adımı sonunda bu `README.md`, `CHANGELOG.md` ve ilgili dokümanlar güncellenerek GitHub'a gönderilir.
