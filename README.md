<p align="center">
  <img src="assets/gece_lena_avatar.png" alt="Gece Lena — Resmi Karakter Görünümü" width="220" />
  &nbsp;&nbsp;&nbsp;&nbsp;
  <img src="assets/gece_lena_logo.png" alt="Gece Lena — Nocturne Crescent Monogram" width="160" />
</p>

# GECE LENA

**Windows 7/24 çekirdeği, %100 Native Flutter (Windows + Android + Galaxy Watch8 Classic) arayüzü ve çift telefon desteğiyle %100 ücretsiz, lokal ağırlıklı kişisel yapay zeka asistanı.**

> *Exile Cyber Labs (ECL)* altında geliştirilen **Gece Lena**; **"Gece"**, **"Lena"** veya **"Gece Lena"** diye seslenebileceğin, **Nihat** / **Burak** hitabını kullanan sıcak, sadık, zeki ve doğal Türkçe konuşan kişisel asistandır. Dışarıdayken evdeki bilgisayarı kontrol etmek, anlık ekran görüntüsü almak, sesli dikte kullanmak, Obsidian tabanlı zaman damgalı kişisel hafızayı yönetmek, harcama/dekont takibi yapmak, akıllı ev ışıklarını kontrol etmek, saatten nabız verisi toplamak ve projelerdeki değişiklikleri otomatik olarak blogda yayınlamak için tasarlanmıştır.

![Gece Lena Sistem Mimarisi](assets/fiyakali_architecture_1920x1080.png)

---

## Kimlik & Tasarım

- **İsim & Hitap:** Gece Lena (`Gece`, `Lena`, `Gece Lena`)
- **Kişilik:** Sıcak, zeki, sadık, doğal Türkçe konuşan kişisel asistan (`role: "daughter"`, `user_call: "Nihat"`, `user_names: ["Nihat", "Burak"]`)
- **Tasarım Sistemi:** **Palet 2 — Crimson Lab** ([DESIGN.md](DESIGN.md)) — Kömür `#09080A`, Karanfil Mercan `#F25C7A`, Asit Yeşil `#C8EB78`, Siber Cyan `#4EC5D4`
- **Arayüz Mimarisi:** **%100 Native Flutter** (`flutter_app/` Windows + Android, `wear_app/` Galaxy Watch8 Classic Wear OS) — tarayıcı / web UI yok!
- **Çatı Marka:** **Exile Cyber Labs (ECL)**

---

## Temel Yetenekler

- **7/24 Windows Çekirdeği & Sistem Tepsisi:** Arka planda FastAPI + WebSocket (`/ws`) sunucusu; Native Flutter masaüstü uygulaması kapatıldığında sistem tepsisine gizlenir (`window_manager` + `tray_manager`).
- **Native Flutter Masaüstü & Mobil (`flutter_app/`):** 6 adaptif ekran (**Gece Lena Sohbet**, Komuta Merkezi, Ekran & Dikte, Hafıza & Obsidian, Harcama & Dekont, Araştırma/Blog/ADB). Windows'ta `/api/config/ui-bootstrap` loopback token alır; Android'de native `tr-TR` dikte (`RECORD_AUDIO` + `RecognizerIntent`) ve Tailscale URL + token kullanır.
- **Galaxy Watch8 Classic (`wear_app/`):** Wear OS AMOLED Crimson Lab yuvarlak arayüz, fiziksel döner çerçeve (**rotary bezel**) ile sayfa geçişi, native Kotlin `Sensor.TYPE_HEART_RATE` nabız köprüsü, dakikada 1 otomatik PC gönderimi (`POST /api/health/heart-rate`), PC durumu ve hızlı komutlar.
- **Dışarıdan (Mobil Veri) Kontrol:** Ücretsiz **Tailscale** şifreli ağı ile ev dışından PC'ye güvenli erişim (`/api/config/ui-bootstrap` yalnızca yerel loopback isteklerine açıktır).
- **Uygulama & Medya Kontrolü:** Antigravity, ChatGPT, OBS, Gemini, Steam, YouTube ve **Spotify Premium Web API** entegrasyonu.
- **Anlık Ekran Görme (SS):** Canlı video akışı gerektirmeden tüm ekranın anlık görüntüsünü alıp native uygulamaya/telefona gönderme ve yorumlama.
- **Ses, Dikte & Wake-Word:** RTX 3060 CUDA üzerinde lokal **Faster-Whisper** (`small` / `float16`, canlı mikrofon dikte + TTS Windows SAPI) ve **openWakeWord** (*"Gece"*, *"Lena"*, *"Gece Lena"*). `POST /api/voice/{record,transcribe,speak}` ve `GET /api/voice/status` uçlarıyla masaüstü + mobil panelden doğrudan kontrol edilir.
- **Çift Telefon Mimarisi:**
  - **1. Telefon (Sürekli ADB):** `adb_phone.py` ve `scrcpy --new-display` ile PC'den tam kontrol.
  - **Ana Telefon (2. Telefon — Native Flutter Android):** Uzaktan kontrol, anlık SS, araştırma raporları ve dekont gönderme.
- **İki Katmanlı Hafıza & Obsidian Entegrasyonu:**
  - Obsidian kasası ile çift yönlü (`watchdog`) senkronizasyon.
  - Zaman damgalı **Aktif Gerçekler DB** (`active` / `superseded` — fikir değiştirildiğinde eski fikir yerine güncel karar kullanılır).
- **Harcama & Dekont Takibi:** Dekont fotoğrafı/PDF veya metin üzerinden çıkarım, **SQLite** ile gerçek günlük/aylık toplam hesaplama.
- **Arka Plan Araştırma:** **Gemini API (ücretsiz katman)** ile verilen konuları araştırıp rapor hazırlama.
- **Akıllı Ev (Ttec / Tuya Işık):** Yerel ağdan `tinytuya` ile aç/kapa, parlaklık ve renk kontrolü.
- **Blog Yayınlama (`exile-blog` MCP):** Projelerdeki Git değişikliklerini özetleyip `ExileCyberLabs.com` üzerinde otomatik yayınlama.

---

## Hızlı Kurulum ve Çalıştırma

```powershell
# 1. Python sanal ortam ve backend bağımlılıkları
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
Copy-Item .env.example .env

# 2. Tek tıkla sessiz başlatma (Backend :8787 + Native Flutter Windows .exe)
#    veya masaüstündeki "Gece Lena" kısayolunu kullanın:
.\start_gece_lena.bat

# İsteğe bağlı: Masaüstü kısayolunu yeniden oluşturun
powershell -ExecutionPolicy Bypass -File .\scripts\create_desktop_shortcut.ps1

# 3. Backend testleri
pytest -v

# 4. Native Flutter Windows derlemesi (geliştiriciler için)
cd flutter_app
flutter pub get
flutter analyze
flutter test
flutter build windows --release

# 5. Wear OS (Galaxy Watch8 Classic) doğrulama
cd ..\wear_app
flutter pub get
flutter analyze
flutter test
flutter build apk --debug
```

---

## İlerleme Durumu

| Faz | Modül | Durum |
| :--- | :--- | :---: |
| Hazırlık | Mimari tasarım, ağaç yapısı, 1920×1080 blueprint görseli | ✅ Tamamlandı |
| Hazırlık | `exile-blog` MCP OAuth bağlantısı & deneme yayını testi | ✅ Tamamlandı |
| Faz 1 | Proje iskeleti, FastAPI + WebSocket çekirdek (`backend/`), token doğrulama | ✅ Hazır |
| Faz 2 | Windows tam kontrol (`windows_control/`) & anlık ekran görüntüsü | ✅ Hazır |
| Faz 3 | Spotify, Ttec/Tuya ışık, `exile-blog` MCP & Gemini araştırma adaptörleri (`integrations/`) | ✅ Adaptörler hazır |
| Faz 4 | İki katmanlı hafıza (`GeceLenaDB`), Obsidian senkron, harcama DB (`memory/`) & lokal ses (`voice/`) | ✅ Hazır |
| Faz 5 | Windows sistem tepsisi (`windows_app/`, **GL** Crimson Lab ikon, native `.exe` başlatıcı) | ✅ Hazır |
| Faz 6 | 1. Telefon sürekli ADB / `scrcpy` köprüsü (`integrations/adb_phone.py`, `scrcpy_runner.py`) | ✅ Hazır |
| Faz 7 | **Native Flutter Windows + Android Uygulaması** (`flutter_app/`, port `8787`, Galaxy A54 canlı yüklü) | ✅ Canlı |
| Faz 8 | **Native Flutter Wear OS Uygulaması** (`wear_app/`, port `8787`, Watch8 Classic canlı yüklü) | ✅ Canlı |
| Faz 9 | Canlı Obsidian (9.712 not), RTX 3060 STT/TTS, Tuya/Spotify paketleri | ✅ Hazır |
| Faz 10 | **Akıllı Sohbet Beyni (`/api/chat`) + Otomatik Araç Çağırma + Android `tr-TR` Dikte** | ✅ Canlı |
| Faz 11 | **`S:\GeceLena` Göçü + Resmi Gece Lena Karakter Avatarı (Desktop / A54 / Watch8)** | ✅ Canlı |
| Faz 12 | **Tailscale** ev dışı canlı doğrulama & Tuya ampul / Spotify OAuth tamamlama | ⏳ Bekliyor |

---

## Dokümantasyon

- [Tasarım Sistemi — Palet 2: Crimson Lab](DESIGN.md)
- [Proje Spesifikasyonu, Hafıza Mimarisi ve Ağaç Yapısı](docs/GECE_LENA_PROJE.md)
- [Referans Alınan 15 Açık Kaynak GitHub Projesi](docs/REFERANS_GITHUB_PROJELERI.md)
- [Değişiklik Günlüğü](CHANGELOG.md)

---

## Teknik İlkeler

- **%100 Ücretsiz Altyapı:** Tüm çekirdek servisler lokalde veya ücretsiz katmanlarla çalışır.
- **Gizlilik Öncelikli:** Kişisel notlar, Obsidian kasası, veritabanı dosyaları, API anahtarları ve `.env` dosyaları depoya **asla** eklenmez.
- **Otomatik Güncelleme:** Her geliştirme adımı sonunda `README.md`, `CHANGELOG.md` ve ilgili dokümanlar güncellenerek GitHub'a gönderilir.
