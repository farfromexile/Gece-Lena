# Değişiklik Günlüğü (CHANGELOG)

## [0.3.0] - 2026-12-25
### Değişti (Büyük Marka & Kişilik Güncellemesi)
- Proje ve asistanın adı **Gece Lena** olarak güncellendi.
- Wake-word listesi: **`gece`**, **`lena`**, **`gece lena`**.
- Kişilik yapılandırması (`config.yaml`, `memory/active_facts.py`, `integrations/gemini_research.py`): sıcak, zeki, sadık, doğal Türkçe konuşan kişisel asistan (`role: "daughter"`, `user_call: "baba"`).
- Ortam değişkenleri ve DB yolu: `GECE_LENA_API_TOKEN`, `GECE_LENA_DB_PATH` (`memory/data/gece_lena.db`), `GeceLenaDB`, `obsidian_templates/GeceLena/`, `docs/GECE_LENA_PROJE.md`, `start_gece_lena.bat`, `tests/test_gece_lena.py`.

### Eklendi
- **Crimson Lab Masaüstü Paneli (`web_ui/`, `DESIGN.md`):**
  - Palet 2 — **Crimson Lab** (`#09080A`, `#131115`, `#1E1B21`, `#312B36`, `#FAF8F5`, `#9A929E`, `#F25C7A`, `#C8EB78`, `#EFEA6E`, `#4EC5D4`) + **Exile Cyber Labs (ECL)** logosu ve neon amblem.
  - 5 sekme: Komuta Merkezi, Ekran & Dikte (`tr-TR`), Hafıza & Obsidian, Harcama & Dekont, Araştırma / Blog & ADB.
- **Backend Masaüstü Desteği (`backend/`):**
  - `GET /` → `web_ui/index.html`, `/ui` statik dosya yayını.
  - `GET /api/config/ui-bootstrap` → yalnızca yerel loopback (`127.0.0.1`, `::1`, `localhost`) isteklerine aktif token, `wake_words` ve `persona` bilgisi döner (dış IP'lere `403 Forbidden`).
  - `/api/commands/adb` için `action="list"` desteği eklendi.
- **Windows Masaüstü Başlatıcı (`windows_app/`):**
  - `desktop_launcher.py` (`--app` modunda bağımsız pencere), Crimson Lab **"GL"** monogramlı `gece_lena_icon.ico`, ve varsayılan **"Gece Lena Panelini Aç"** tepsi menüsü.
- **Obsidian Kişilik Şablonu:** `obsidian_templates/GeceLena/profil/gece-lena-kisilik.md`.

### Sıradaki Adımlar
- Canlı `.env` yapılandırması ve **Tailscale** kurulumu / cihaz eşleştirme.
- Faz 7: Ana Android uygulaması (Kotlin).
- Faz 8: Samsung Galaxy Watch8 Classic (Wear OS) uygulaması.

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
