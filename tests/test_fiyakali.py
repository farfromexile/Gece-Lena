"""Fiyakalı uçtan uca ve birim doğrulama testleri."""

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
from memory.db import FiyakaliDB
from memory.expense_tracker import ExpenseTracker
from memory.obsidian_sync import ObsidianSync
from windows_control.launcher import SUPPORTED_APPS, launch_app
from windows_control.screenshot import capture_screen

PROJECT_ROOT = Path(__file__).resolve().parent.parent
TEST_TOKEN = "test-fiyakali-secret-token"


@pytest.fixture()
def isolated_env(tmp_path: Path):
    """Üretim verilerine dokunmayan izole AppConfig + AppState + TestClient üretir."""
    db_path = tmp_path / "test_fiyakali.db"
    receipts_dir = tmp_path / "receipts"
    vault_dir = tmp_path / "obsidian_vault"
    vault_dir.mkdir(parents=True, exist_ok=True)

    cfg = AppConfig(
        app_name="Fiyakalı-Test",
        version="0.1.0",
        env="development",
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

    # Public /healthz 200 OK
    resp = client.get("/healthz")
    assert resp.status_code == 200
    body = resp.json()
    assert body["status"] == "ok"

    # Token olmadan /api/stats 401
    unauth = client.get("/api/stats")
    assert unauth.status_code == 401

    # Hatalı token ile /api/stats 401
    bad_auth = client.get("/api/stats", headers={"Authorization": "Bearer wrong-token"})
    assert bad_auth.status_code == 401


# ---------------------------------------------------------------------------
# b) Aktif Gerçekler DB (set_fact -> apply_opinion_change)
# ---------------------------------------------------------------------------
def test_active_facts_opinion_change(tmp_path: Path) -> None:
    db = FiyakaliDB(tmp_path / "facts.db")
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
    assert "zümrüt yeşili" in prompt_ctx
    assert "lacivert" not in prompt_ctx


# ---------------------------------------------------------------------------
# c) ObsidianSync: geçici klasörde .md yazma, sync_once ve FTS5 arama
# ---------------------------------------------------------------------------
def test_obsidian_sync_and_fts5_search(tmp_path: Path) -> None:
    db = FiyakaliDB(tmp_path / "obsidian.db")
    assert db.fts_enabled is True

    vault = tmp_path / "vault"
    vault.mkdir()
    sync = ObsidianSync(db, vault)

    # Path traversal koruması
    with pytest.raises(ValueError):
        sync.write_note("../kacak.md", "izinsiz")

    # Geçici .md dosyaları yaz (biri index_immediately=False ile sync_once testi için)
    sync.write_note(
        "profil/tercihler.md",
        "# Kullanıcı Tercihleri\nSabahları filtre kahve ve sade çalışma masası severim.\n",
        index_immediately=False,
    )
    sync.write_note(
        "projeler/fiyakali.md",
        "# Fiyakalı Asistan\nRTX 3060 üzerinde lokal ses ve SQLite FTS5 hafıza kullanır.\n",
        index_immediately=False,
    )

    stats = sync.sync_once()
    assert stats["ok"] is True
    assert stats["scanned"] == 2
    assert stats["indexed"] == 2
    assert stats["fts_enabled"] is True

    # İkinci sync değişmeyen dosyaları atlamalı
    stats2 = sync.sync_once()
    assert stats2["ok"] is True
    assert stats2["skipped"] == 2

    # FTS5 araması
    results = sync.search_notes("filtre kahve", limit=5)
    assert len(results) >= 1
    assert results[0]["path"] == "profil/tercihler.md"

    results_fts = sync.search_notes("FTS5", limit=5)
    assert len(results_fts) >= 1
    assert results_fts[0]["path"] == "projeler/fiyakali.md"

    # notes_fts tablosunun doğrudan dolu olduğunu doğrula
    with db.connection() as conn:
        fts_count = conn.execute("SELECT COUNT(*) FROM notes_fts").fetchone()[0]
    assert fts_count == 2


# ---------------------------------------------------------------------------
# d) ExpenseTracker: 3 harcama, gerçek SQL toplam ve kategori kırılımı
# ---------------------------------------------------------------------------
def test_expense_tracker_sql_totals_and_categories(tmp_path: Path) -> None:
    db_path = tmp_path / "expenses.db"
    db = FiyakaliDB(db_path)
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

    # Doğrudan SQL ile bağımsız doğrulama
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

    # /api/stats
    stats_resp = client.get("/api/stats", headers=auth_headers)
    assert stats_resp.status_code == 200
    stats_body = stats_resp.json()
    assert stats_body["ok"] is True
    assert "system" in stats_body
    assert "active_tasks" in stats_body

    # /api/commands/launch (dry_run=True)
    launch_resp = client.post(
        "/api/commands/launch",
        headers=auth_headers,
        json={"app_name": "youtube", "query": "fiyakali", "dry_run": True},
    )
    assert launch_resp.status_code == 200
    launch_body = launch_resp.json()
    assert launch_body["ok"] is True
    assert launch_body["launched"] is False
    assert launch_body["dry_run"] is True

    # /api/health/heart-rate & latest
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

    # /api/expenses (metin + JSON + summary)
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

    exp_summary = client.get("/api/expenses/summary?period=all", headers=auth_headers)
    assert exp_summary.status_code == 200
    assert exp_summary.json()["summary"]["count"] == 2
    assert exp_summary.json()["summary"]["total_amount"] == pytest.approx(200.0)

    # /api/memory/facts -> /api/memory/opinion-change -> /api/memory/facts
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

    # /api/screen/capture (base64)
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

    # /api/screen/capture (raw)
    scr_raw = client.get(
        "/api/screen/capture?format=jpeg&quality=70&max_width=800&raw=true",
        headers=auth_headers,
    )
    assert scr_raw.status_code == 200
    assert scr_raw.headers["content-type"].startswith("image/jpeg")
    assert len(scr_raw.content) > 500


# ---------------------------------------------------------------------------
# g) windows_app/assets/fiyakali_icon.ico mevcut ve geçerli mi?
# ---------------------------------------------------------------------------
def test_fiyakali_icon_valid() -> None:
    ico_path = PROJECT_ROOT / "windows_app" / "assets" / "fiyakali_icon.ico"
    assert ico_path.is_file(), f"İkon dosyası eksik: {ico_path}"
    assert ico_path.stat().st_size > 1000

    with Image.open(ico_path) as img:
        assert img.format == "ICO"
        assert img.width >= 16 and img.height >= 16
        sizes = img.info.get("sizes", set())
        assert len(sizes) >= 1
