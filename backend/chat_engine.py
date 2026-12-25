"""Gece Lena akıllı sohbet beyni ve otomatik araç çağırıcı (tool router)."""

from __future__ import annotations

import asyncio
import logging
import re
from datetime import datetime, timezone
from typing import Any

from backend.models.state import AppState

logger = logging.getLogger(__name__)


def _utc_now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def _tr_lower(text: str) -> str:
    return text.replace("I", "ı").replace("İ", "i").lower()


def _safe_short(val: Any, max_len: int = 240) -> str:
    s = str(val or "").strip()
    return s if len(s) <= max_len else s[: max_len - 1] + "…"


class ChatEngine:
    """Kullanıcı mesajlarını bağlam + gerçek araçlarla birleştirip Gece Lena yanıtı üretir."""

    _APP_PATTERNS: tuple[tuple[str, tuple[str, ...]], ...] = (
        ("antigravity", ("antigravity",)),
        ("chatgpt", ("chatgpt", "chat gpt")),
        ("obs", ("obs", "obs studio")),
        ("gemini", ("gemini",)),
        ("steam", ("steam",)),
        ("spotify", ("spotify",)),
        ("youtube", ("youtube", "yt")),
    )

    def __init__(self, state: AppState) -> None:
        self.state = state

    # ------------------------------------------------------------------ #
    # Yardımcı niyet / bağlam fonksiyonları                               #
    # ------------------------------------------------------------------ #
    def _gather_context(self, message: str) -> dict[str, Any]:
        facts_context = ""
        active_facts: list[dict[str, Any]] = []
        if self.state.active_facts is not None:
            try:
                active_facts = self.state.active_facts.get_active_facts() or []
            except Exception:
                active_facts = []
            try:
                facts_context = str(self.state.active_facts.build_prompt_context() or "")
            except Exception:
                facts_context = ""

        obsidian_notes: list[dict[str, Any]] = []
        if self.state.obsidian_sync is not None and len(message.strip()) >= 2:
            try:
                obsidian_notes = self.state.obsidian_sync.search_notes(message, limit=4) or []
            except Exception as exc:
                logger.debug("Obsidian arama atlandı: %s", exc)

        latest_hr = self.state.get_latest_heart_rate()

        expense_summary: dict[str, Any] | None = None
        if self.state.expense_tracker is not None:
            try:
                expense_summary = self.state.expense_tracker.get_summary(period="month")
            except Exception:
                expense_summary = None

        pc_stats: dict[str, Any] | None = None
        try:
            from windows_control.system_stats import get_system_stats  # type: ignore

            pc_stats = get_system_stats()
        except Exception:
            pc_stats = None

        recent_chat = self.state.list_chat_messages(limit=6)

        return {
            "active_facts": active_facts,
            "facts_context": facts_context,
            "obsidian_notes": obsidian_notes,
            "latest_hr": latest_hr,
            "expense_summary": expense_summary,
            "pc_stats": pc_stats,
            "recent_chat": recent_chat,
        }

    async def _run_tools(
        self,
        message: str,
        include_screen: bool,
        ctx: dict[str, Any],
    ) -> list[dict[str, Any]]:
        actions: list[dict[str, Any]] = []
        low = _tr_lower(message)

        # 1) Harcama kaydı vs harcama sorgusu
        is_expense_query = any(
            kw in low
            for kw in (
                "ne kadar harcad",
                "harcama özet",
                "harcama toplam",
                "toplam harcama",
                "bu ay ne kadar",
                "masraf",
                "ne harcadım",
            )
        )
        has_expense_verb = any(
            kw in low for kw in ("verdim", "harcadım", "ödedim", "aldım", "tutar")
        )
        has_money_unit = bool(re.search(r"\d+(?:[.,]\d{1,2})?\s*(?:tl|try|₺|usd|\$|eur|€)\b", low))

        expense_added = False
        if not is_expense_query and (has_expense_verb or has_money_unit) and "?" not in message:
            parsed: dict[str, Any] | None = None
            try:
                from memory.receipt_parser import parse_expense_text  # type: ignore

                parsed = parse_expense_text(message)
            except Exception:
                parsed = None
            if parsed and parsed.get("amount") and self.state.expense_tracker is not None:
                try:
                    added = await asyncio.to_thread(
                        self.state.expense_tracker.add_expense,
                        amount=float(parsed["amount"]),
                        merchant=str(parsed.get("merchant") or message[:60]),
                        category=str(parsed.get("category") or "genel"),
                        currency=str(parsed.get("currency") or "TRY"),
                        date=parsed.get("date"),
                        note=message,
                        source="chat",
                    )
                    expense_added = True
                    summary_txt = (
                        f"{added.get('amount')} {added.get('currency', 'TRY')} "
                        f"({added.get('category', 'genel')}) kaydedildi"
                    )
                    actions.append(
                        {
                            "tool": "expense_add",
                            "label": "Harcama",
                            "ok": True,
                            "summary": summary_txt,
                            "data": added,
                        }
                    )
                    await self.state.event_bus.publish("expense.added", added, source="chat")
                except Exception as exc:
                    actions.append(
                        {
                            "tool": "expense_add",
                            "label": "Harcama",
                            "ok": False,
                            "summary": f"Kaydedilemedi: {exc}",
                        }
                    )

        if is_expense_query and ctx.get("expense_summary") is not None:
            es = ctx["expense_summary"]
            totals = es.get("totals_by_currency") or {}
            total_str = (
                ", ".join(f"{v:.2f} {k}" for k, v in totals.items())
                if isinstance(totals, dict) and totals
                else f"{es.get('total_amount', es.get('total', 0))} TRY"
            )
            actions.append(
                {
                    "tool": "expense_summary",
                    "label": "Harcama",
                    "ok": True,
                    "summary": f"Bu ay toplam: {total_str} ({es.get('count', 0)} kayıt)",
                    "data": es,
                }
            )

        # 2) Fikir değişikliği (harcama kaydı değilse)
        if not expense_added and not is_expense_query and self.state.active_facts is not None:
            try:
                from memory.contradiction import ContradictionDetector  # type: ignore

                detector = ContradictionDetector()
                res = await asyncio.to_thread(
                    detector.detect_and_apply, message, self.state.active_facts, "chat"
                )
                if res.get("applied"):
                    chg = res.get("change") or {}
                    old_val = (
                        (chg.get("old") or {}).get("value")
                        if isinstance(chg.get("old"), dict)
                        else chg.get("old_value")
                    )
                    new_val = (
                        (chg.get("new") or {}).get("value")
                        if isinstance(chg.get("new"), dict)
                        else chg.get("new_value")
                    )
                    actions.append(
                        {
                            "tool": "opinion_change",
                            "label": "Hafıza",
                            "ok": True,
                            "summary": (
                                f"Fikir güncellendi: {old_val or '—'} → {new_val or 'yeni değer'}"
                            ),
                            "data": chg,
                        }
                    )
                    await self.state.event_bus.publish(
                        "memory.opinion_changed", chg, source="chat"
                    )
            except Exception as exc:
                logger.debug("Contradiction algılama atlandı: %s", exc)

        # 3) Nabız sorgusu
        if any(kw in low for kw in ("nabzım", "nabız", "kalp atış", "bpm")):
            hr = ctx.get("latest_hr")
            if hr:
                actions.append(
                    {
                        "tool": "heart_rate",
                        "label": "Nabız",
                        "ok": True,
                        "summary": f"Son nabız: {hr.get('bpm')} BPM ({hr.get('source_device', 'watch8')})",
                        "data": hr,
                    }
                )
            else:
                actions.append(
                    {
                        "tool": "heart_rate",
                        "label": "Nabız",
                        "ok": False,
                        "summary": "Henüz nabız kaydı yok.",
                    }
                )

        # 4) PC durum sorgusu
        if any(kw in low for kw in ("pc durum", "sistem durum", "cpu", "gpu", "sıcaklık")):
            st = ctx.get("pc_stats") or {}
            gpu = st.get("gpu") or {}
            summary_parts = []
            if st.get("cpu_percent") is not None:
                summary_parts.append(f"CPU %{st['cpu_percent']}")
            if st.get("ram_percent") is not None:
                summary_parts.append(f"RAM %{st['ram_percent']}")
            if isinstance(gpu, dict) and gpu.get("temperature_c") is not None:
                summary_parts.append(f"GPU {gpu['temperature_c']}°C")
            actions.append(
                {
                    "tool": "system_stats",
                    "label": "Sistem",
                    "ok": bool(st),
                    "summary": " · ".join(summary_parts) if summary_parts else "Durum alındı",
                    "data": st,
                }
            )

        # 5) Spotify / müzik doğal Türkçe kontrolü ("spotify" kelimesi geçmese bile!)
        spotify_action: str | None = None
        spotify_query: str | None = None
        spotify_vol: int | None = None

        has_music_ctx = any(
            kw in low for kw in ("spotify", "şarkı", "şarkıyı", "müzik", "müziği", "parça", "parçayı")
        )
        has_bare_play_cmd = any(
            kw in low for kw in ("devam ettir", "devam et", "kaldığı yerden", "duraklat")
        )

        if has_music_ctx or has_bare_play_cmd:
            is_pause = any(kw in low for kw in ("duraklat", "durdur", "pause", "sustur"))
            is_next = any(kw in low for kw in ("sonraki", "atla", "şarkıyı değiştir", "next", "parçayı değiştir"))
            is_prev = any(kw in low for kw in ("önceki", "başa al", "prev"))
            is_volume = any(kw in low for kw in ("sesini", "ses seviyes", "ses ", "sesi "))
            is_resume_or_play = any(
                kw in low
                for kw in (
                    "devam ettir",
                    "devam et",
                    "kaldığı yerden",
                    "oynat",
                    "çal",
                    "başlat",
                    "play",
                    "resume",
                    "sürdür",
                )
            )
            # Yalın "spotify aç" (oynatma fiili olmadan) uygulama başlatıcıya gitsin
            if is_pause:
                spotify_action = "pause"
            elif is_next:
                spotify_action = "next"
            elif is_prev:
                spotify_action = "prev"
            elif is_volume and re.search(r"\d{1,3}", low):
                m_vol = re.search(r"(\d{1,3})", low)
                spotify_action = "volume"
                spotify_vol = max(0, min(100, int(m_vol.group(1)))) if m_vol else 50
            elif is_resume_or_play:
                m_q = re.search(
                    r"spotify(?:'da|da|\s+üzerinde|\s+içinde)?\s+(.+?)\s+(?:çal|oynat|play)",
                    message,
                    flags=re.IGNORECASE,
                )
                generic_targets = {"şarkı", "şarkıyı", "müzik", "müziği", "parça", "parçayı"}
                if m_q and _tr_lower(m_q.group(1).strip()) not in generic_targets:
                    spotify_action = "track"
                    spotify_query = m_q.group(1).strip()
                else:
                    spotify_action = "play"

        if spotify_action and self.state.router is not None:
            sp_res = await self.state.router.execute_spotify(
                action=spotify_action,
                query=spotify_query,
                volume=spotify_vol,
                source="chat",
            )
            actions.append(
                {
                    "tool": "spotify",
                    "label": "Spotify",
                    "ok": bool(sp_res.get("ok", False)),
                    "summary": _safe_short(
                        sp_res.get("message") or sp_res.get("error") or f"Spotify: {spotify_action}"
                    ),
                    "data": sp_res,
                }
            )

        # 6) Uygulama açma (Spotify oynatma komutu değilse)
        if not spotify_action and (
            any(kw in low for kw in (" aç", "aç ", "aç.", "başlat", "çalıştır"))
            or re.match(r"^(?:obs|steam|chatgpt|antigravity|gemini|spotify|youtube)\s+aç\b", low)
        ):
            matched_app: str | None = None
            for app_id, aliases in self._APP_PATTERNS:
                if any(re.search(rf"\b{re.escape(al)}\b", low) for al in aliases):
                    matched_app = app_id
                    break
            if matched_app and self.state.router is not None:
                app_res = await self.state.router.execute_launch(
                    app_name=matched_app, dry_run=False, source="chat"
                )
                actions.append(
                    {
                        "tool": "launch_app",
                        "label": "Uygulama",
                        "ok": bool(app_res.get("ok", False)),
                        "summary": _safe_short(
                            app_res.get("message")
                            or app_res.get("error")
                            or f"{matched_app} başlatıldı"
                        ),
                        "data": app_res,
                    }
                )

        # 7) Ekran görme (SS + Gemini Vision)
        wants_screen = include_screen or any(
            kw in low
            for kw in ("ekranda ne var", "ekranımı gör", "ekran görüntüsü", "ss al", "ekrana bak")
        )
        if wants_screen:
            try:
                from windows_control.screenshot import capture_screen  # type: ignore

                img_bytes, mime_type = await asyncio.to_thread(capture_screen, "jpeg", 75, 1600)
                if self.state.gemini is not None and self.state._call_is_configured(self.state.gemini):
                    desc = await asyncio.to_thread(
                        self.state.gemini.describe_screenshot, img_bytes, message
                    )
                    desc_txt = (
                        desc.get("answer")
                        or desc.get("description")
                        or desc.get("text")
                        or desc.get("message")
                        or desc.get("error")
                        or "Ekran incelendi."
                        if isinstance(desc, dict)
                        else str(desc)
                    )
                    actions.append(
                        {
                            "tool": "screen_analyze",
                            "label": "Ekran",
                            "ok": bool(desc.get("ok", True)) if isinstance(desc, dict) else True,
                            "summary": _safe_short(desc_txt, 800),
                            "data": {"mime_type": mime_type, "size_bytes": len(img_bytes), "analysis": desc},
                        }
                    )
                else:
                    actions.append(
                        {
                            "tool": "screen_capture",
                            "label": "Ekran",
                            "ok": True,
                            "summary": f"Ekran görüntüsü alındı ({len(img_bytes)} bayt); Gemini API anahtarı tanımlı değil.",
                            "data": {"mime_type": mime_type, "size_bytes": len(img_bytes)},
                        }
                    )
            except Exception as exc:
                actions.append(
                    {
                        "tool": "screen_analyze",
                        "label": "Ekran",
                        "ok": False,
                        "summary": f"Ekran alınamadı: {exc}",
                    }
                )

        # 8) Arka plan araştırma
        if any(kw in low for kw in ("araştır", "raporla", "rapor hazırla")) and self.state.orchestrator is not None:
            topic = re.sub(
                r"\b(?:araştır(?:ır mısın|abilir misin)?|raporla|rapor hazırla|lütfen)\b",
                "",
                message,
                flags=re.IGNORECASE,
            ).strip(" .,!?")
            if len(topic) >= 2:
                report = self.state.create_research_report(topic=topic, status="queued")
                report_id = int(report["id"])
                from backend.api.research import _run_research_job

                task = self.state.orchestrator.submit(
                    kind="research",
                    title=f"Araştırma: {topic}",
                    coro_factory=lambda: _run_research_job(self.state, report_id, topic),
                    meta={"report_id": report_id, "topic": topic},
                )
                actions.append(
                    {
                        "tool": "research",
                        "label": "Araştırma",
                        "ok": True,
                        "summary": f"Araştırma kuyruğa eklendi: {topic}",
                        "data": {"report_id": report_id, "task_id": task.task_id},
                    }
                )

        # 9) Akıllı ışık (Ttec / Tuya)
        if any(kw in low for kw in ("ışığı", "ışık", "lambayı", "lamba", "ampul")):
            if any(kw in low for kw in ("kapat", "söndür", "off")):
                light_res = await self.state.router.execute_light(action="power", on=False, source="chat")
                actions.append(
                    {
                        "tool": "light",
                        "label": "Işık",
                        "ok": bool(light_res.get("ok", False)),
                        "summary": _safe_short(
                            light_res.get("message") or light_res.get("error") or "Işık kapatıldı."
                        ),
                        "data": light_res,
                    }
                )
            elif any(kw in low for kw in ("aç", "yak", "on")):
                light_res = await self.state.router.execute_light(action="power", on=True, source="chat")
                actions.append(
                    {
                        "tool": "light",
                        "label": "Işık",
                        "ok": bool(light_res.get("ok", False)),
                        "summary": _safe_short(
                            light_res.get("message") or light_res.get("error") or "Işık açıldı."
                        ),
                        "data": light_res,
                    }
                )

        # 10) Blog
        if any(kw in low for kw in ("blogda yayınla", "blog taslağı", "blog yazısı")):
            publish = "yayınla" in low
            blog_res = await self.state.router.execute_blog(
                action="prepare", publish=publish, source="chat"
            )
            actions.append(
                {
                    "tool": "blog",
                    "label": "Blog",
                    "ok": bool(blog_res.get("ok", False)),
                    "summary": _safe_short(
                        blog_res.get("message") or blog_res.get("error") or "Blog taslağı hazırlandı."
                    ),
                    "data": blog_res,
                }
            )

        return actions

    def _build_fallback_reply(
        self,
        message: str,
        actions: list[dict[str, Any]],
        obsidian_hits: int,
    ) -> str:
        user_call = str(self.state.config.persona.get("user_call") or "Nihat")
        if actions:
            parts = [f"Hemen ilgilendim {user_call}."]
            for act in actions:
                prefix = "✓" if act.get("ok") else "!"
                parts.append(f"{prefix} [{act.get('label')}] {act.get('summary')}")
            if obsidian_hits:
                parts.append(f"Obsidian notlarından {obsidian_hits} ilgili kayıt buldum.")
            return " ".join(parts)

        if obsidian_hits:
            return (
                f"Mesajını aldım {user_call}. Obsidian kasanda konuyla ilgili {obsidian_hits} not "
                "buldum; Gemini bağlantısı çevrimdışı olduğu için özet çıkaramadım ama notları "
                "Hafıza sekmesinden hemen açabiliriz."
            )
        return (
            f"Buradayım {user_call}, mesajını aldım: \"{_safe_short(message, 120)}\". "
            "Şu an Gemini bağlantısı aktif değil ama harcama, fikir değişikliği, uygulama açma, "
            "nabız ve PC durumu gibi işlemleri doğrudan yapabilirim."
        )

    async def _generate_reply(
        self,
        message: str,
        actions: list[dict[str, Any]],
        ctx: dict[str, Any],
    ) -> str:
        gemini = self.state.gemini
        obsidian_notes = ctx.get("obsidian_notes") or []
        obsidian_hits = len(obsidian_notes)

        if gemini is None or not self.state._call_is_configured(gemini):
            return self._build_fallback_reply(message, actions, obsidian_hits)

        persona = self.state.config.persona
        user_call = str(persona.get("user_call") or "Nihat")
        user_names = persona.get("user_names") or ["Nihat", "Burak"]
        names_str = " veya ".join(str(n) for n in user_names)

        notes_snippet = "\n".join(
            f"- {n.get('title') or n.get('path', 'Not')}: {_safe_short(n.get('snippet') or n.get('content', ''), 180)}"
            for n in obsidian_notes[:4]
        ) or "İlgili not bulunmadı."

        actions_snippet = "\n".join(
            f"- [{a.get('label')}] (ok={a.get('ok')}): {a.get('summary')}"
            for a in actions
        ) or "Bu mesajda ek araç çalıştırılmadı."

        hr = ctx.get("latest_hr")
        hr_text = f"{hr.get('bpm')} BPM ({hr.get('source_device', 'watch8')})" if hr else "Yok"

        es = ctx.get("expense_summary") or {}
        totals = es.get("totals_by_currency") or {}
        exp_text = (
            ", ".join(f"{v:.2f} {k}" for k, v in totals.items())
            if isinstance(totals, dict) and totals
            else f"{es.get('total_amount', es.get('total', 0))} TRY"
        )

        st = ctx.get("pc_stats") or {}
        gpu = st.get("gpu") or {}
        pc_text = (
            f"CPU %{st.get('cpu_percent', '?')}, RAM %{st.get('ram_percent', '?')}, "
            f"GPU {gpu.get('temperature_c', '?')}°C"
            if isinstance(gpu, dict)
            else f"CPU %{st.get('cpu_percent', '?')}, RAM %{st.get('ram_percent', '?')}"
        )

        recent = ctx.get("recent_chat") or []
        hist_lines = "\n".join(
            f"{'Kullanıcı' if m.get('role') == 'user' else 'Gece Lena'}: {_safe_short(m.get('content', ''), 180)}"
            for m in recent[-6:]
        )

        prompt = (
            f"Sen Gece Lena'sın — sıcak, sadık, zeki ve doğal Türkçe konuşan kişisel asistansın. "
            f"Kullanıcıya KESİNLİKLE 'baba' veya 'babacığım' deme; sadece {names_str} "
            f"(varsayılan: {user_call}) diye hitap et. "
            "Çalıştırılan araçlar listesi boşsa asla bir işlemi yaptığını iddia etme. "
            "Yanıtların kısa, öz, sıcak ve eylem odaklı olsun (genellikle 2-4 cümle).\n\n"
            f"=== AKTİF GERÇEKLER (Öncelikli) ===\n{ctx.get('facts_context') or 'Henüz kayıtlı aktif gerçek yok.'}\n\n"
            f"=== ANLIK DURUM ===\n- PC: {pc_text}\n- Son Nabız: {hr_text}\n- Aylık Harcama: {exp_text}\n\n"
            f"=== OBSIDIAN NOTLARI ({obsidian_hits}) ===\n{notes_snippet}\n\n"
            f"=== BU MESAJDA ÇALIŞTIRILAN GERÇEK ARAÇLAR ===\n{actions_snippet}\n\n"
            f"=== SON SOHBET ===\n{hist_lines or 'Yeni sohbet.'}\n\n"
            f"Kullanıcı mesajı: {message}\n\nGece Lena yanıtı:"
        )

        try:
            res = await asyncio.to_thread(
                gemini._generate_content, [{"text": prompt}], 30.0
            )
            if isinstance(res, dict) and res.get("ok") and res.get("text"):
                return str(res["text"]).strip()
        except Exception as exc:
            logger.warning("Gemini sohbet yanıtı üretilemedi: %s", exc)

        return self._build_fallback_reply(message, actions, obsidian_hits)

    # ------------------------------------------------------------------ #
    # Ana giriş noktası                                                   #
    # ------------------------------------------------------------------ #
    async def handle_message(
        self,
        message: str,
        speak_reply: bool = False,
        include_screen: bool = False,
        source: str = "desktop",
    ) -> dict[str, Any]:
        cleaned = (message or "").strip()
        if not cleaned:
            return {"ok": False, "error": "Mesaj boş olamaz."}

        ctx = await asyncio.to_thread(self._gather_context, cleaned)
        self.state.add_chat_message(role="user", content=cleaned, actions=[], source=source)

        actions = await self._run_tools(cleaned, include_screen=include_screen, ctx=ctx)
        reply = await self._generate_reply(cleaned, actions, ctx)
        created_at = _utc_now_iso()

        self.state.add_chat_message(
            role="assistant",
            content=reply,
            actions=actions,
            source=source,
        )

        spoken = False
        if speak_reply:
            try:
                from voice import tts_service  # type: ignore

                tts_res = await asyncio.to_thread(tts_service.speak, reply)
                spoken = bool(tts_res.get("ok", True)) if isinstance(tts_res, dict) else bool(tts_res)
            except Exception as exc:
                logger.debug("TTS sesli okuma atlandı: %s", exc)

        obsidian_hits = len(ctx.get("obsidian_notes") or [])
        result = {
            "ok": True,
            "reply": reply,
            "actions": actions,
            "obsidian_hits": obsidian_hits,
            "spoken": spoken,
            "created_at": created_at,
        }
        await self.state.event_bus.publish(
            "chat.replied",
            {"source": source, "actions_count": len(actions), "obsidian_hits": obsidian_hits},
            source="chat",
        )
        return result
