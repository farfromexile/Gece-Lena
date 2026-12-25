"""Gece Lena v0.4.0 uçtan uca, Native Flutter (Windows/Android/Wear OS) ve birim testleri."""

from __future__ import annotations

import base64
import io
import sqlite3
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from PIL import Image

from backend.config_loader import AppConfig
from backend.main import create_app
from backend.models.state import AppState
from memory.active_facts import ActiveFactsStore
from memory.db import GeceLenaDB
from memory.expense_tracker import ExpenseTracker
from memory.obsidian_sync import ObsidianSync
from voice.wakeword import DEFAULT_WAKE_WORDS
from windows_control.launcher import SUPPORTED_APPS, launch_app
from windows_control.screenshot import capture_screen

PROJECT_ROOT = Path(__file__).resolve().parent.parent
TEST_TOKEN = "test-gece-lena-secret-token"


@pytest.fixture()
def isolated_env(tmp_path: Path):
    """Üretim verilerine dokunmayan izole AppConfig + AppState + TestClient üretir."""
    db_path = tmp_path / "test_gece_lena.db"
    receipts_dir = tmp_path / "receipts"
    vault_dir = tmp_path / "obsidian_vault"
    vault_dir.mkdir(parents=True, exist_ok=True)

    cfg = AppConfig(
        app_name="Gece Lena",
        version="0.4.0",
        env="development",
        theme="crimson-lab",
        wake_words=["gece", "lena", "gece lena"],
        persona={
            "name": "Gece Lena",
            "role": "daughter",
            "user_call": "Nihat",
            "user_names": ["Nihat", "Burak"],
            "tone": "sıcak, zeki, sadık, doğal Türkçe",
            "greeting": "Merhaba Nihat, hazırım.",
        },
        api_token=TEST_TOKEN,
        using_default_token=False,
        project_root=PROJECT_ROOT,
        db_path=db_path,
        receipts_dir=receipts_dir,
        obsidian_vault_path=vault_dir,
        obsidian_watch_enabled=False,
        obsidian_auto_sync=False,
    )
    state = AppState(config=cfg)
    app = create_app(config=cfg, state=state)
    with TestClient(app) as client:
        yield client, state, cfg, vault_dir


@pytest.fixture()
def auth_headers() -> dict[str, str]:
    return {"Authorization": f"Bearer {TEST_TOKEN}"}


# ---------------------------------------------------------------------------
# a) Sağlık ucu ve Bearer token koruması
# ---------------------------------------------------------------------------
def test_healthz_and_auth_protection(isolated_env) -> None:
    client, _state, _cfg, _vault = isolated_env

    resp = client.get("/healthz")
    assert resp.status_code == 200
    body = resp.json()
    assert body["status"] == "ok"
    assert body["app"] == "Gece Lena"

    unauth = client.get("/api/stats")
    assert unauth.status_code == 401

    bad_auth = client.get("/api/stats", headers={"Authorization": "Bearer wrong-token"})
    assert bad_auth.status_code == 401


# ---------------------------------------------------------------------------
# b) Aktif Gerçekler DB + Gece Lena kişilik bağlamı (Nihat / Burak)
# ---------------------------------------------------------------------------
def test_active_facts_opinion_change(tmp_path: Path) -> None:
    db = GeceLenaDB(tmp_path / "facts.db")
    store = ActiveFactsStore(db)

    initial = store.set_fact(
        subject="oda",
        key="duvar_rengi",
        value="lacivert",
        source="user",
        confidence=0.95,
    )
    assert initial["status"] == "active"
    assert initial["value"] == "lacivert"

    change = store.apply_opinion_change(
        subject="oda",
        key="duvar_rengi",
        new_value="zümrüt yeşili",
        reason="Daha ferah duruyor",
        source="user",
    )
    assert change["changed"] is True
    assert change["old_value"] == "lacivert"
    assert change["new_value"] == "zümrüt yeşili"
    assert change["previous"]["status"] == "superseded"
    assert change["previous"]["valid_to"] is not None
    assert change["current"]["status"] == "active"
    assert change["current"]["value"] == "zümrüt yeşili"

    active_facts = store.get_active_facts(subject="oda")
    assert len(active_facts) == 1
    assert active_facts[0]["value"] == "zümrüt yeşili"
    assert all(f["value"] != "lacivert" for f in active_facts)
    assert all(f["status"] == "active" for f in active_facts)

    history = store.get_history(subject="oda", key="duvar_rengi")
    assert len(history) == 2
    assert history[0]["status"] == "superseded"
    assert history[0]["value"] == "lacivert"
    assert history[1]["status"] == "active"
    assert history[1]["value"] == "zümrüt yeşili"

    prompt_ctx = store.build_prompt_context(subject="oda")
    assert "Gece Lena" in prompt_ctx
    assert "Nihat" in prompt_ctx
    assert "Burak" in prompt_ctx
    assert "baba" not in prompt_ctx.lower()
    assert "zümrüt yeşili" in prompt_ctx
    assert "lacivert" not in prompt_ctx
    db.close()


# ---------------------------------------------------------------------------
# c) ObsidianSync: geçici klasörde .md yazma, sync_once ve FTS5 arama
# ---------------------------------------------------------------------------
def test_obsidian_sync_and_fts5_search(tmp_path: Path) -> None:
    db = GeceLenaDB(tmp_path / "obsidian.db")
    assert db.fts_enabled is True

    vault = tmp_path / "vault"
    vault.mkdir()
    sync = ObsidianSync(db, vault)

    with pytest.raises(ValueError):
        sync.write_note("../kacak.md", "izinsiz")

    sync.write_note(
        "profil/tercihler.md",
        "# Kullanıcı Tercihleri\nSabahları filtre kahve ve sade çalışma masası severim.\n",
        index_immediately=False,
    )
    sync.write_note(
        "projeler/gece-lena.md",
        "# Gece Lena Asistan\nRTX 3060 üzerinde lokal ses ve SQLite FTS5 hafıza kullanır.\n",
        index_immediately=False,
    )

    stats = sync.sync_once()
    assert stats["ok"] is True
    assert stats["scanned"] == 2
    assert stats["indexed"] == 2
    assert stats["fts_enabled"] is True

    stats2 = sync.sync_once()
    assert stats2["ok"] is True
    assert stats2["skipped"] == 2

    results = sync.search_notes("filtre kahve", limit=5)
    assert len(results) >= 1
    assert results[0]["path"] == "profil/tercihler.md"

    results_fts = sync.search_notes("FTS5", limit=5)
    assert len(results_fts) >= 1
    assert results_fts[0]["path"] == "projeler/gece-lena.md"

    with db.connection() as conn:
        fts_count = conn.execute("SELECT COUNT(*) FROM notes_fts").fetchone()[0]
    assert fts_count == 2
    db.close()


# ---------------------------------------------------------------------------
# d) ExpenseTracker: 3 harcama, gerçek SQL toplam ve kategori kırılımı
# ---------------------------------------------------------------------------
def test_expense_tracker_sql_totals_and_categories(tmp_path: Path) -> None:
    db_path = tmp_path / "expenses.db"
    db = GeceLenaDB(db_path)
    tracker = ExpenseTracker(db)

    tracker.add_expense(
        amount=140.50,
        merchant="Starbucks",
        category="yeme-icme",
        currency="TRY",
        date="2026-12-10",
        note="Sabah kahvesi",
    )
    tracker.add_expense(
        amount=359.50,
        merchant="Migros",
        category="yeme-icme",
        currency="TRY",
        date="2026-12-12",
        note="Market alışverişi",
    )
    tracker.add_expense(
        amount=250.00,
        merchant="Uber",
        category="ulasim",
        currency="TRY",
        date="2026-12-15",
        note="Havaalanı ulaşım",
    )

    summary = tracker.get_summary(period="month", year=2026, month=12)
    assert summary["count"] == 3
    assert summary["total_amount"] == pytest.approx(750.00)
    assert summary["by_currency"]["TRY"] == pytest.approx(750.00)
    assert summary["by_category"]["yeme-icme"] == pytest.approx(500.00)
    assert summary["by_category"]["ulasim"] == pytest.approx(250.00)

    with sqlite3.connect(db_path) as conn:
        sql_cnt, sql_sum = conn.execute(
            "SELECT COUNT(*), SUM(amount) FROM expenses"
        ).fetchone()
    assert sql_cnt == 3
    assert sql_sum == pytest.approx(750.00)

    md = tracker.export_monthly_markdown(2026, 12)
    assert "750.00 TRY" in md
    assert "yeme-icme" in md
    assert "ulasim" in md
    db.close()


# ---------------------------------------------------------------------------
# e) Launcher dry-run (7 uygulama) ve screenshot boyut/MIME doğrulaması
# ---------------------------------------------------------------------------
@pytest.mark.parametrize("app_name", SUPPORTED_APPS)
def test_launcher_dry_run_all_supported(app_name: str) -> None:
    res = launch_app(app_name, dry_run=True)
    assert res["ok"] is True
    assert res["app"] == app_name
    assert res["dry_run"] is True
    assert res["launched"] is False
    assert res["target"]
    assert res["command"]


def test_launcher_queries_aliases_and_unknown() -> None:
    yt = launch_app("youtube", query="python fastapi", dry_run=True)
    assert yt["ok"] is True
    assert "youtube.com/results?search_query=" in yt["target"]

    sp = launch_app("müzik", query="Daft Punk", dry_run=True)
    assert sp["ok"] is True
    assert sp["app"] == "spotify"
    assert sp["target"].startswith("spotify:search:")

    unknown = launch_app("bilinmeyen_uygulama_xyz", dry_run=True)
    assert unknown["ok"] is False
    assert unknown["launched"] is False


def test_capture_screen_size_and_mime() -> None:
    raw_bytes, mime_type = capture_screen(format="jpeg", quality=75, max_width=1280)
    assert mime_type == "image/jpeg"
    assert isinstance(raw_bytes, bytes)
    assert len(raw_bytes) > 500

    with Image.open(io.BytesIO(raw_bytes)) as img:
        assert img.format == "JPEG"
        assert img.width > 0 and img.height > 0
        assert img.width <= 1280


# ---------------------------------------------------------------------------
# f) FastAPI TestClient uçtan uca API testleri
# ---------------------------------------------------------------------------
def test_api_e2e_endpoints(isolated_env, auth_headers: dict[str, str]) -> None:
    client, _state, _cfg, _vault = isolated_env

    stats_resp = client.get("/api/stats", headers=auth_headers)
    assert stats_resp.status_code == 200
    stats_body = stats_resp.json()
    assert stats_body["ok"] is True
    assert "system" in stats_body
    assert "active_tasks" in stats_body

    launch_resp = client.post(
        "/api/commands/launch",
        headers=auth_headers,
        json={"app_name": "youtube", "query": "gece lena", "dry_run": True},
    )
    assert launch_resp.status_code == 200
    launch_body = launch_resp.json()
    assert launch_body["ok"] is True
    assert launch_body["launched"] is False
    assert launch_body["dry_run"] is True

    hr_post = client.post(
        "/api/health/heart-rate",
        headers=auth_headers,
        json={"bpm": 74, "source_device": "watch8-classic"},
    )
    assert hr_post.status_code == 200
    assert hr_post.json()["ok"] is True
    assert hr_post.json()["record"]["bpm"] == 74

    hr_latest = client.get("/api/health/heart-rate/latest", headers=auth_headers)
    assert hr_latest.status_code == 200
    assert hr_latest.json()["latest"]["bpm"] == 74

    exp_text = client.post(
        "/api/expenses",
        headers=auth_headers,
        json={"text": "kahveye 140 TL verdim"},
    )
    assert exp_text.status_code == 200
    assert exp_text.json()["ok"] is True
    assert exp_text.json()["expense"]["amount"] == pytest.approx(140.0)

    exp_json = client.post(
        "/api/expenses",
        headers=auth_headers,
        json={"amount": 60.0, "merchant": "Simit Sarayı", "category": "yeme-icme"},
    )
    assert exp_json.status_code == 200
    assert exp_json.json()["ok"] is True

    exp_list = client.get("/api/expenses?limit=10", headers=auth_headers)
    assert exp_list.status_code == 200
    exp_list_body = exp_list.json()
    assert exp_list_body["ok"] is True
    assert isinstance(exp_list_body["expenses"], list)
    assert len(exp_list_body["expenses"]) == 2

    exp_summary = client.get("/api/expenses/summary?period=all", headers=auth_headers)
    assert exp_summary.status_code == 200
    assert exp_summary.json()["summary"]["count"] == 2
    assert exp_summary.json()["summary"]["total_amount"] == pytest.approx(200.0)

    adb_list = client.post(
        "/api/commands/adb",
        headers=auth_headers,
        json={"action": "list"},
    )
    assert adb_list.status_code == 200
    assert adb_list.json()["ok"] is True
    assert isinstance(adb_list.json()["devices"], list)

    fact_resp = client.post(
        "/api/memory/facts",
        headers=auth_headers,
        json={"subject": "editör", "key": "tema", "value": "açık"},
    )
    assert fact_resp.status_code == 200
    assert fact_resp.json()["ok"] is True

    oc_resp = client.post(
        "/api/memory/opinion-change",
        headers=auth_headers,
        json={
            "subject": "editör",
            "key": "tema",
            "new_value": "koyu",
            "reason": "Gözleri yormuyor",
        },
    )
    assert oc_resp.status_code == 200
    oc_body = oc_resp.json()
    assert oc_body["ok"] is True
    assert oc_body["change"]["previous"]["status"] == "superseded"
    assert oc_body["change"]["current"]["status"] == "active"
    assert oc_body["change"]["current"]["value"] == "koyu"

    facts_get = client.get("/api/memory/facts?subject=editör", headers=auth_headers)
    assert facts_get.status_code == 200
    facts_list = facts_get.json()["facts"]
    assert len(facts_list) == 1
    assert facts_list[0]["value"] == "koyu"

    scr_resp = client.get(
        "/api/screen/capture?format=jpeg&quality=70&max_width=1024",
        headers=auth_headers,
    )
    assert scr_resp.status_code == 200
    scr_body = scr_resp.json()
    assert scr_body["ok"] is True
    assert scr_body["mime_type"] == "image/jpeg"
    decoded = base64.b64decode(scr_body["image_base64"])
    assert len(decoded) == scr_body["size_bytes"]
    assert len(decoded) > 500

    scr_raw = client.get(
        "/api/screen/capture?format=jpeg&quality=70&max_width=800&raw=true",
        headers=auth_headers,
    )
    assert scr_raw.status_code == 200
    assert scr_raw.headers["content-type"].startswith("image/jpeg")
    assert len(scr_raw.content) > 500


# ---------------------------------------------------------------------------
# g) Native Flutter API sözleşmesi, web_ui temizliği ve Nihat/Burak hitabı
# ---------------------------------------------------------------------------
def test_native_flutter_api_and_bootstrap(isolated_env) -> None:
    client, _state, _cfg, _vault = isolated_env

    # web_ui tamamen kaldırılmış olmalı
    assert not (PROJECT_ROOT / "web_ui").exists()

    # GET / temiz JSON (native-flutter)
    home = client.get("/")
    assert home.status_code == 200
    home_body = home.json()
    assert home_body["status"] == "ok"
    assert home_body["app"] == "Gece Lena"
    assert home_body["ui"] == "native-flutter"
    assert home_body["theme"] == "crimson-lab"

    # Loopback ui-bootstrap 200 OK + token + Nihat/Burak
    boot = client.get("/api/config/ui-bootstrap")
    assert boot.status_code == 200
    boot_body = boot.json()
    assert boot_body["token"] == TEST_TOKEN
    assert boot_body["app_name"] == "Gece Lena"
    assert boot_body["theme"] == "crimson-lab"
    assert "gece" in boot_body["wake_words"]
    assert "lena" in boot_body["wake_words"]
    assert "Nihat" in boot_body["persona"]["user_names"]
    assert "Burak" in boot_body["persona"]["user_names"]
    assert boot_body["persona"]["user_call"] == "Nihat"

    # Dış IP (X-Forwarded-For) 403 Forbidden
    remote_boot = client.get(
        "/api/config/ui-bootstrap",
        headers={"X-Forwarded-For": "100.64.0.9"},
    )
    assert remote_boot.status_code == 403

    # DESIGN.md: Crimson Lab + Native Flutter + Nihat/Burak (yasaklı hitap yok)
    design_md = PROJECT_ROOT / "DESIGN.md"
    assert design_md.is_file()
    design_text = design_md.read_text(encoding="utf-8")
    for token in ("#09080A", "#F25C7A", "#C8EB78", "Gece Lena", "Flutter", "Nihat", "Burak"):
        assert token in design_text, f"DESIGN.md içinde eksik token: {token}"
    assert "baba" not in design_text.lower()


# ---------------------------------------------------------------------------
# h) Flutter Windows Release (.exe), Wear OS APK, ikonlar ve varlıklar
# ---------------------------------------------------------------------------
def test_flutter_artifacts_and_wear_manifest() -> None:
    # Windows native Release .exe (PE/MZ başlığı)
    exe_path = (
        PROJECT_ROOT / "flutter_app" / "build" / "windows" / "x64" / "runner" / "Release" / "gece_lena.exe"
    )
    assert exe_path.is_file(), f"Flutter Windows Release .exe eksik: {exe_path}"
    exe_bytes = exe_path.read_bytes()
    assert len(exe_bytes) > 50_000
    assert exe_bytes[:2] == b"MZ"

    # Temizlenmiş şeffaf beyaz ECL logosu ve kare Gece Lena amblemi
    ecl_path = PROJECT_ROOT / "flutter_app" / "assets" / "images" / "ecl_logo_white.png"
    emblem_path = PROJECT_ROOT / "flutter_app" / "assets" / "images" / "gece_lena_emblem.png"
    assert ecl_path.is_file()
    assert emblem_path.is_file()
    with Image.open(ecl_path) as ecl_img:
        assert ecl_img.mode == "RGBA"
        alpha_extrema = ecl_img.getchannel("A").getextrema()
        assert alpha_extrema[0] == 0 and alpha_extrema[1] == 255
    with Image.open(emblem_path) as emb_img:
        assert emb_img.width == emb_img.height and emb_img.width >= 256

    # Wear OS APK (release veya debug) & manifest
    apk_release = PROJECT_ROOT / "wear_app" / "build" / "app" / "outputs" / "flutter-apk" / "app-release.apk"
    apk_debug = PROJECT_ROOT / "wear_app" / "build" / "app" / "outputs" / "flutter-apk" / "app-debug.apk"
    apk_path = apk_release if apk_release.is_file() else apk_debug
    assert apk_path.is_file(), f"Wear OS APK eksik: {apk_release} / {apk_debug}"
    assert apk_path.stat().st_size > 1_000_000

    manifest_path = PROJECT_ROOT / "wear_app" / "android" / "app" / "src" / "main" / "AndroidManifest.xml"
    manifest_text = manifest_path.read_text(encoding="utf-8")
    assert "android.hardware.type.watch" in manifest_text
    assert "com.google.android.wearable.standalone" in manifest_text
    assert "BODY_SENSORS" in manifest_text

    # İkon ve yeniden adlandırma kontrolleri
    ico_path = PROJECT_ROOT / "windows_app" / "assets" / "gece_lena_icon.ico"
    assert ico_path.is_file()
    with Image.open(ico_path) as img:
        assert img.format == "ICO"
        assert img.width >= 16 and img.height >= 16
        assert len(img.info.get("sizes", set())) >= 1

    assert not (PROJECT_ROOT / "windows_app" / "assets" / "fiyakali_icon.ico").exists()
    assert not (PROJECT_ROOT / "start_fiyakali.bat").exists()
    assert not (PROJECT_ROOT / "docs" / "FIYAKALI_PROJE.md").exists()
    assert not (PROJECT_ROOT / "obsidian_templates" / "Fiyakali").exists()

    assert (PROJECT_ROOT / "start_gece_lena.bat").is_file()
    assert (PROJECT_ROOT / "docs" / "GECE_LENA_PROJE.md").is_file()
    assert (PROJECT_ROOT / "obsidian_templates" / "GeceLena" / "profil" / "gece-lena-kisilik.md").is_file()
    lowered_ww = [w.lower() for w in DEFAULT_WAKE_WORDS]
    assert "gece" in lowered_ww and "lena" in lowered_ww and "gece lena" in lowered_ww


# ---------------------------------------------------------------------------
# i) v0.5.0: /api/voice/status ve /api/memory/obsidian/sync uçları
# ---------------------------------------------------------------------------
def test_voice_status_and_obsidian_sync_endpoints(
    isolated_env, auth_headers: dict[str, str]
) -> None:
    client, _state, _cfg, vault_dir = isolated_env

    # Bearer token koruması
    assert client.get("/api/voice/status").status_code == 401
    assert client.post("/api/memory/obsidian/sync").status_code == 401

    # /api/voice/status
    vs = client.get("/api/voice/status", headers=auth_headers)
    assert vs.status_code == 200
    vs_body = vs.json()
    assert vs_body["ok"] is True
    assert isinstance(vs_body["stt_ready"], bool)
    assert isinstance(vs_body["tts_ready"], bool)
    assert vs_body["device"] in {"cuda", "cpu"}
    assert isinstance(vs_body["model"], str) and vs_body["model"]
    assert isinstance(vs_body["mic_available"], bool)
    assert "mic_name" in vs_body

    # /api/memory/obsidian/sync (izole geçici kasada)
    (vault_dir / "not1.md").write_text("# Not 1\nGece Lena FTS5 testi.\n", encoding="utf-8")
    (vault_dir / "not2.md").write_text("# Not 2\nCrimson Lab notu.\n", encoding="utf-8")

    sync1 = client.post("/api/memory/obsidian/sync", headers=auth_headers)
    assert sync1.status_code == 200
    s1 = sync1.json()
    assert s1["ok"] is True
    assert s1["vault_path"] == str(vault_dir.resolve())
    assert s1["indexed"] == 2
    assert s1["skipped"] == 0
    assert s1["total"] == 2

    sync2 = client.post("/api/memory/obsidian/sync", headers=auth_headers)
    assert sync2.status_code == 200
    s2 = sync2.json()
    assert s2["ok"] is True
    assert s2["indexed"] == 0
    assert s2["skipped"] == 2
    assert s2["total"] == 2


# ---------------------------------------------------------------------------
# j) v0.6.0: Gece Lena sohbet beyni (/api/chat & /api/chat/history)
# ---------------------------------------------------------------------------
def test_chat_brain_actions_and_history(
    isolated_env, auth_headers: dict[str, str]
) -> None:
    client, state, _cfg, _vault_dir = isolated_env

    # Bearer token koruması
    assert client.post("/api/chat", json={"message": "merhaba"}).status_code == 401
    assert client.get("/api/chat/history").status_code == 401

    # 1) Doğal Türkçe harcama ekleme
    r_exp = client.post(
        "/api/chat",
        headers=auth_headers,
        json={"message": "kahveye 140 TL verdim", "source": "test"},
    )
    assert r_exp.status_code == 200
    b_exp = r_exp.json()
    assert b_exp["ok"] is True
    assert isinstance(b_exp["reply"], str) and b_exp["reply"]
    assert "baba" not in b_exp["reply"].lower()
    assert any(a["tool"] == "expense_add" and a["ok"] is True for a in b_exp["actions"])

    expenses = state.expense_tracker.list_expenses(limit=10)
    assert len(expenses) == 1
    assert expenses[0]["amount"] == pytest.approx(140.0)

    # 2) Doğal Türkçe fikir değişikliği
    state.active_facts.set_fact("tercihler", "kahve", "latte", source="user")
    r_oc = client.post(
        "/api/chat",
        headers=auth_headers,
        json={"message": "artık latte değil filtre kahve", "source": "test"},
    )
    assert r_oc.status_code == 200
    b_oc = r_oc.json()
    assert b_oc["ok"] is True
    assert "baba" not in b_oc["reply"].lower()
    assert any(a["tool"] == "opinion_change" and a["ok"] is True for a in b_oc["actions"])

    active = state.active_facts.get_active_facts(subject="tercihler")
    assert len(active) == 1
    assert "filtre kahve" in active[0]["value"].lower()
    history_fact = state.active_facts.get_history("tercihler", "kahve")
    assert history_fact[0]["status"] == "superseded"
    assert history_fact[1]["status"] == "active"

    # 3) Sohbet geçmişi doğrulaması
    hist = client.get("/api/chat/history?limit=10", headers=auth_headers)
    assert hist.status_code == 200
    h_body = hist.json()
    assert h_body["ok"] is True
    assert h_body["count"] == 4
    assert len(h_body["messages"]) == 4
    assert h_body["messages"][0]["role"] == "user"
    assert h_body["messages"][1]["role"] == "assistant"
    assert isinstance(h_body["messages"][1]["actions"], list)


# ---------------------------------------------------------------------------
# k) v0.6.1: Spotify doğal Türkçe yönlendirme ve ekran `answer` aktarımı
# ---------------------------------------------------------------------------
def test_chat_spotify_intents_and_screen_answer(
    isolated_env, auth_headers: dict[str, str]
) -> None:
    client, state, _cfg, _vault_dir = isolated_env

    recorded_calls: list[tuple[str, str | None, int | None]] = []

    class _FakeSpotify:
        def is_configured(self) -> bool:
            return True

        def control(self, action: str, value: int | None = None) -> dict:
            recorded_calls.append((action, None, value))
            return {"ok": True, "action": action, "message": f"Spotify komutu uygulandı: {action}"}

        def play_track(self, query: str) -> dict:
            recorded_calls.append(("track", query, None))
            return {"ok": True, "track": query, "message": f"Çalınıyor: {query}"}

    class _FakeGemini:
        def is_configured(self) -> bool:
            return True

        def describe_screenshot(self, image_bytes: bytes, question: str = "") -> dict:
            return {
                "ok": True,
                "answer": "Ekranda Crimson Lab kodu ve Gece Lena terminali açık.",
            }

        def generate_text(self, *_args, **_kwargs) -> dict:
            return {"ok": False}

    state.spotify = _FakeSpotify()
    state.gemini = _FakeGemini()

    for msg, expected_action in (
        ("şarkıyı da devam ettir", "play"),
        ("şarkıyı durdur", "pause"),
        ("Spotify içinde şarkıyı başlatabilir misin", "play"),
    ):
        resp = client.post(
            "/api/chat",
            headers=auth_headers,
            json={"message": msg, "source": "test"},
        )
        assert resp.status_code == 200
        body = resp.json()
        assert body["ok"] is True
        sp_actions = [a for a in body["actions"] if a["tool"] == "spotify"]
        assert len(sp_actions) == 1, f"Beklenen spotify aksiyonu yok: {msg} -> {body['actions']}"
        assert sp_actions[0]["ok"] is True
        assert sp_actions[0]["data"]["action"] == expected_action

    # Ekran analizi: desc["answer"] kaybolmadan özet ve yanıta taşınmalı
    scr = client.post(
        "/api/chat",
        headers=auth_headers,
        json={"message": "Ekranda ne var?", "include_screen": True, "source": "test"},
    )
    assert scr.status_code == 200
    scr_body = scr.json()
    assert scr_body["ok"] is True
    scr_actions = [a for a in scr_body["actions"] if a["tool"] == "screen_analyze"]
    assert len(scr_actions) == 1
    assert "Crimson Lab kodu" in scr_actions[0]["summary"]
    assert "Crimson Lab kodu" in scr_body["reply"]
    assert "baba" not in scr_body["reply"].lower()


# ---------------------------------------------------------------------------
# l) v0.7.0: Resmi Gece Lena karakter avatarları (S:\GeceLena)
# ---------------------------------------------------------------------------
def test_gece_lena_character_avatars() -> None:
    expected_avatars = [
        (PROJECT_ROOT / "assets" / "gece_lena_avatar.png", 1024),
        (PROJECT_ROOT / "flutter_app" / "assets" / "images" / "gece_lena_avatar.png", 768),
        (PROJECT_ROOT / "wear_app" / "assets" / "images" / "gece_lena_avatar.png", 256),
    ]
    for avatar_path, expected_size in expected_avatars:
        assert avatar_path.is_file(), f"Karakter avatarı eksik: {avatar_path}"
        assert avatar_path.stat().st_size > 10_000
        with Image.open(avatar_path) as img:
            assert img.mode == "RGBA", f"Avatar RGBA değil: {avatar_path} ({img.mode})"
            assert img.width == expected_size and img.height == expected_size
            alpha_min, alpha_max = img.getchannel("A").getextrema()
            assert alpha_min == 0 and alpha_max == 255




