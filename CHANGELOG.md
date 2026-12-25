# Değişiklik Günlüğü (CHANGELOG)

## [0.2.0] - 2026-12-25
### Eklendi
- **Backend Çekirdeği (`backend/`):** Bearer token doğrulamalı FastAPI + WebSocket (`/ws`) sunucusu, `EventBus`, `Orchestrator`, `CommandRouter`, `AppState`, `config.yaml`, `.env.example` ve `requirements.txt`.
  - Uçlar: `/healthz`, `/api/stats`, `/api/commands/{launch,terminal,light,spotify,blog,adb}`, `/api/screen/{capture,analyze}`, `/api/research`, `/api/health/heart-rate{,/latest}`, `/api/expenses{,/summary}`, `/api/memory/{facts,opinion-change,history,search}`.
- **Windows Kontrol & Tepsi (`windows_control/`, `windows_app/`):** Türkçe/İngilizce takma adlı uygulama başlatıcı (`launcher.py`), ekran yakalama (`screenshot.py`), CPU/RAM/RTX 3060 GPU istatistikleri (`system_stats.py`), güvenli PowerShell çalıştırıcı (`terminal_agent.py`), pencere yardımcısı (`ui_agent.py`), `pystray` sistem tepsisi (`tray.py`), çoklu çözünürlüklü ikon (`fiyakali_icon.ico`) ve `autostart.py`.
- **İki Katmanlı Hafıza & Finans (`memory/`, `obsidian_templates/`):** SQLite WAL + FTS5 tabanlı `FiyakaliDB`, zaman damgalı `ActiveFactsStore` (`active` / `superseded`), Türkçe fikir değişikliği algılayıcı (`contradiction.py`), path-traversal korumalı `ObsidianSync`, hibrit arama (`vector_store.py`), `ExpenseTracker`, `receipt_parser.py`, `ProjectTracker` ve örnek Obsidian şablonları.
- **Entegrasyonlar, Ses & Scriptler (`integrations/`, `voice/`, `scripts/`, `start_fiyakali.bat`):** Spotify, Tuya (`tinytuya`), `exile-blog` MCP, Gemini araştırma/OCR, ADB ve `scrcpy` köprü adaptörleri; Faster-Whisper/RealtimeSTT, RealtimeTTS (SAPI yedekli) ve openWakeWord sarmalayıcıları; doğrulama scriptleri.
- **Testler (`tests/test_fiyakali.py`):** 15/15 `pytest` ve 53/53 `py_compile` kontrolü başarıyla geçti.

### İyileştirildi
- `backend/main.py` lifespan kapanış (`finally`) bloğunda `obsidian_sync.stop_watching()` ile birlikte `app_state.db.close()` güvenli şekilde çağrılıyor.
- `.gitignore` dosyasına `.venv/`, `data/`, `*.db-wal` ve `*.db-shm` açıkça eklendi.

### Sıradaki Adımlar
- Canlı `.env` yapılandırması ve **Tailscale** kurulumu / cihaz eşleştirme.
- Faz 7: Ana Android uygulaması (Kotlin).
- Faz 8: Samsung Galaxy Watch8 Classic (Wear OS) uygulaması.

## [0.1.0] - 2026-12-25
### Eklendi
- **Fiyakalı** projesi için GitHub deposu oluşturuldu.
- Sistem gereksinimleri, iki katmanlı hafıza/Obsidian tasarımı, harcama/dekont çekirdeği ve hedef ağaç yapısı [docs/FIYAKALI_PROJE.md](docs/FIYAKALI_PROJE.md) dosyasına yazıldı.
- 1920×1080 (16:9) mimari blueprint görseli (`assets/fiyakali_architecture_1920x1080.png`) oluşturuldu ve `README.md` içine eklendi.
- 15 açık kaynak GitHub projesini içeren referans rehberi [docs/REFERANS_GITHUB_PROJELERI.md](docs/REFERANS_GITHUB_PROJELERI.md) olarak depoya eklendi.
- `exile-blog` MCP OAuth 2.0 bağlantısı doğrulandı ve test gönderisi ile onaylandı.
