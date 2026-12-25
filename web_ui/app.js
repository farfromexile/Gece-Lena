/* ==========================================================================
   GECE LENA — Crimson Lab Desktop UI Client
   Sıfır build, saf ES2022, gerçek FastAPI + WebSocket bağlantısı
   ========================================================================== */

(() => {
  "use strict";

  const TAB_META = {
    command: { eyebrow: "GECE LENA · SİSTEM TELEMETRİSİ", title: "Komuta Merkezi" },
    screen: { eyebrow: "GECE LENA · GÖRSEL & SESLİ KONTROL", title: "Ekran & Dikte" },
    memory: { eyebrow: "GECE LENA · İKİ KATMANLI HAFIZA", title: "Hafıza & Obsidian" },
    expenses: { eyebrow: "GECE LENA · GERÇEK SQL TAKİP", title: "Harcama & Dekont" },
    ops: { eyebrow: "GECE LENA · OTOMASYON & CİHAZLAR", title: "Araştırma, Blog & ADB" },
  };

  const state = {
    token: null,
    activeTab: "command",
    expensePeriod: "month",
    ws: null,
    wsRetryMs: 1200,
    wsTimer: null,
    statsTimer: null,
    lastCapture: null, // { base64, mimeType, sizeBytes }
    factsCache: [],
    selectedReceiptFile: null,
    recognition: null,
    isListening: false,
    eventsCount: 0,
  };

  const $ = (sel) => document.querySelector(sel);
  const $$ = (sel) => Array.from(document.querySelectorAll(sel));

  /* ---------- Yardımcılar ---------- */

  function escapeHtml(value) {
    return String(value ?? "")
      .replaceAll("&", "&amp;")
      .replaceAll("<", "&lt;")
      .replaceAll(">", "&gt;")
      .replaceAll('"', "&quot;")
      .replaceAll("'", "&#39;");
  }

  function formatCurrency(amount, currency = "TRY") {
    const num = Number(amount ?? 0);
    const safe = Number.isFinite(num) ? num : 0;
    try {
      return new Intl.NumberFormat("tr-TR", {
        style: "currency",
        currency: currency || "TRY",
        minimumFractionDigits: 2,
        maximumFractionDigits: 2,
      }).format(safe);
    } catch {
      return `${safe.toFixed(2)} ${currency || "TRY"}`;
    }
  }

  function formatBytes(bytes) {
    const b = Number(bytes ?? 0);
    if (!b || b < 0) return "0 KB";
    if (b < 1024) return `${b} B`;
    if (b < 1024 * 1024) return `${(b / 1024).toFixed(1)} KB`;
    return `${(b / (1024 * 1024)).toFixed(2)} MB`;
  }

  function formatUptime(seconds) {
    const s = Math.max(0, Math.floor(Number(seconds ?? 0)));
    const h = Math.floor(s / 3600);
    const m = Math.floor((s % 3600) / 60);
    const sec = s % 60;
    if (h > 0) return `${h}s ${m}dk`;
    if (m > 0) return `${m}dk ${sec}sn`;
    return `${sec}sn`;
  }

  function formatTime(iso) {
    if (!iso) return new Date().toLocaleTimeString("tr-TR");
    const d = new Date(iso);
    if (Number.isNaN(d.getTime())) return String(iso).slice(11, 19) || "—";
    return d.toLocaleTimeString("tr-TR", { hour: "2-digit", minute: "2-digit", second: "2-digit" });
  }

  function toast(message, type = "ok") {
    const stack = $("#toast-stack");
    if (!stack) return;
    const el = document.createElement("div");
    el.className = "toast";
    el.dataset.type = type;
    el.textContent = message;
    stack.appendChild(el);
    setTimeout(() => {
      el.style.opacity = "0";
      el.style.transition = "opacity 180ms ease";
      setTimeout(() => el.remove(), 200);
    }, 3400);
  }

  function eventKind(type) {
    const t = String(type || "").toLowerCase();
    if (t.startsWith("health")) return "health";
    if (t.startsWith("expense")) return "expense";
    if (t.startsWith("screen")) return "screen";
    if (t.startsWith("memory")) return "memory";
    if (t.startsWith("research")) return "research";
    if (t.startsWith("command")) return "command";
    return "system";
  }

  function pushEvent(type, payload = {}) {
    const feed = $("#event-feed");
    if (!feed) return;
    if (state.eventsCount === 0) {
      feed.innerHTML = "";
    }
    state.eventsCount += 1;

    const item = document.createElement("div");
    item.className = "event-item";
    item.dataset.kind = eventKind(type);
    const preview =
      typeof payload === "string"
        ? payload
        : JSON.stringify(payload).slice(0, 220);

    item.innerHTML = `
      <div class="event-top">
        <span class="event-type">${escapeHtml(type)}</span>
        <span class="event-time tabular">${escapeHtml(formatTime())}</span>
      </div>
      <div class="event-body">${escapeHtml(preview)}</div>
    `;
    feed.prepend(item);

    while (feed.children.length > 45) {
      feed.lastElementChild?.remove();
    }
  }

  /* ---------- API & Bootstrap ---------- */

  async function apiFetch(path, options = {}) {
    const headers = new Headers(options.headers || {});
    if (state.token && !headers.has("Authorization")) {
      headers.set("Authorization", `Bearer ${state.token}`);
    }
    if (options.body && !(options.body instanceof FormData) && !headers.has("Content-Type")) {
      headers.set("Content-Type", "application/json");
    }

    const res = await fetch(path, { ...options, headers });
    const contentType = res.headers.get("content-type") || "";
    const data = contentType.includes("application/json")
      ? await res.json().catch(() => ({}))
      : { text: await res.text().catch(() => "") };

    if (!res.ok) {
      const detail = data?.detail || data?.error || data?.message || `HTTP ${res.status}`;
      throw new Error(typeof detail === "string" ? detail : JSON.stringify(detail));
    }
    return data;
  }

  async function bootstrapAuth() {
    try {
      const res = await fetch("/api/config/ui-bootstrap", { cache: "no-store" });
      if (!res.ok) throw new Error(`Bootstrap HTTP ${res.status}`);
      const data = await res.json();
      if (!data?.token) throw new Error("Token alınamadı.");
      state.token = data.token;
      const appName = data.app_name || "Gece Lena";
      const wakeWords = Array.isArray(data.wake_words) && data.wake_words.length
        ? data.wake_words
            .map((w) =>
              String(w)
                .trim()
                .split(/\s+/)
                .map((part) => part.charAt(0).toLocaleUpperCase("tr-TR") + part.slice(1))
                .join(" ")
            )
            .join(", ")
        : "Gece, Lena, Gece Lena";
      const userCall = data.persona?.user_call || "baba";
      const greetEl = $("#persona-greeting-text");
      if (greetEl) {
        greetEl.textContent = `${wakeWords} diye seslenebilirsin · Merhaba ${userCall}, hazırım`;
      }
      pushEvent("ui.bootstrap", { app: appName, theme: data.theme || "crimson-lab" });
      return true;
    } catch (err) {
      setWsStatus("offline", "Token Yok");
      pushEvent("ui.bootstrap_error", err.message);
      toast(`Yerel oturum başlatılamadı: ${err.message}`, "error");
      return false;
    }
  }

  function setWsStatus(mode, text, count = null) {
    const badge = $("#ws-status-badge");
    const label = $("#ws-status-text");
    const meta = $("#ws-clients-count");
    if (badge) badge.dataset.state = mode;
    if (label) label.textContent = text;
    if (meta && count !== null) meta.textContent = `${count} istemci`;
  }

  function connectWebSocket() {
    if (!state.token) return;
    if (state.ws && (state.ws.readyState === WebSocket.OPEN || state.ws.readyState === WebSocket.CONNECTING)) {
      return;
    }

    const proto = window.location.protocol === "https:" ? "wss:" : "ws:";
    const url = `${proto}//${window.location.host}/ws?token=${encodeURIComponent(state.token)}`;
    setWsStatus("connecting", "Bağlanıyor…");

    const ws = new WebSocket(url);
    state.ws = ws;

    ws.addEventListener("open", () => {
      state.wsRetryMs = 1200;
      setWsStatus("connected", "Canlı");
    });

    ws.addEventListener("message", (evt) => {
      let msg;
      try {
        msg = JSON.parse(evt.data);
      } catch {
        return;
      }
      const type = msg?.type || "event";
      if (type === "pong") return;

      pushEvent(type, msg?.data || msg?.payload || msg);

      // Canlı veri yenileme kancaları
      if (type === "health.heart_rate") {
        renderLatestHeartRate(msg.data || msg);
      } else if (type === "expense.added") {
        loadExpenses();
      } else if (type === "memory.fact_set" || type === "memory.opinion_changed") {
        loadFacts();
      } else if (type === "research.updated" || type === "research.queued" || type === "research.failed") {
        loadResearch();
      }
    });

    ws.addEventListener("close", () => {
      setWsStatus("offline", "Yeniden…");
      clearTimeout(state.wsTimer);
      state.wsTimer = setTimeout(connectWebSocket, state.wsRetryMs);
      state.wsRetryMs = Math.min(state.wsRetryMs * 1.6, 12000);
    });

    ws.addEventListener("error", () => {
      ws.close();
    });
  }

  /* ---------- Sekme Yönetimi ---------- */

  function switchTab(tabKey) {
    if (!TAB_META[tabKey]) return;
    state.activeTab = tabKey;

    $$(".nav-item").forEach((btn) => {
      const active = btn.dataset.tab === tabKey;
      btn.classList.toggle("is-active", active);
      btn.setAttribute("aria-selected", String(active));
    });

    $$(".tab-panel").forEach((panel) => {
      panel.classList.toggle("is-active", panel.id === `panel-${tabKey}`);
    });

    $("#page-eyebrow").textContent = TAB_META[tabKey].eyebrow;
    $("#page-title").textContent = TAB_META[tabKey].title;

    if (tabKey === "memory") loadFacts();
    if (tabKey === "expenses") loadExpenses();
    if (tabKey === "ops") loadResearch();
  }

  /* ---------- Sekme 1: Telemetri & Kontroller ---------- */

  function renderLatestHeartRate(record) {
    if (!record || record.bpm == null) return;
    $("#kpi-hr").textContent = String(record.bpm);
    $("#kpi-hr-time").textContent = formatTime(record.recorded_at || record.created_at);
  }

  async function loadStats() {
    if (!state.token) return;
    try {
      const data = await apiFetch("/api/stats");
      const sys = data.system || {};
      const cpu = sys.cpu || {};
      const mem = sys.memory || {};
      const gpu = sys.gpu || {};

      $("#meta-uptime").textContent = formatUptime(data.uptime_seconds);
      $("#meta-host").textContent = sys.hostname || "localhost";
      setWsStatus(
        state.ws?.readyState === WebSocket.OPEN ? "connected" : "connecting",
        state.ws?.readyState === WebSocket.OPEN ? "Canlı" : "Bağlanıyor…",
        data.ws_clients ?? 0
      );

      // CPU
      const cpuPct = cpu.percent ?? sys.cpu_percent;
      $("#kpi-cpu").textContent = cpuPct != null ? `${Number(cpuPct).toFixed(1)}%` : "—%";
      $("#kpi-cpu-cores").textContent = cpu.cores_logical ? `${cpu.cores_logical} çekirdek` : "—";
      $("#meter-cpu").style.width = `${Math.max(0, Math.min(100, Number(cpuPct || 0)))}%`;

      // RAM
      const ramPct = mem.percent ?? sys.ram_percent;
      $("#kpi-ram").textContent = ramPct != null ? `${Number(ramPct).toFixed(0)}%` : "—%";
      if (mem.used_mb != null && mem.total_mb != null) {
        $("#kpi-ram-detail").textContent = `${(mem.used_mb / 1024).toFixed(1)} / ${(mem.total_mb / 1024).toFixed(1)} GB`;
      }
      $("#meter-ram").style.width = `${Math.max(0, Math.min(100, Number(ramPct || 0)))}%`;

      // GPU
      if (gpu.available) {
        const vUsed = gpu.vram_used_mb != null ? `${Math.round(gpu.vram_used_mb)} MB` : "—";
        const vTotal = gpu.vram_total_mb != null ? `${Math.round(gpu.vram_total_mb / 1024)}G` : "";
        $("#kpi-gpu-temp").textContent = gpu.temperature_c != null ? `${Math.round(gpu.temperature_c)} °C` : "— °C";
        $("#kpi-gpu-vram").textContent = vTotal ? `${vUsed} / ${vTotal}` : vUsed;
        $("#meter-gpu").style.width = `${Math.max(0, Math.min(100, Number(gpu.vram_percent || gpu.utilization_percent || 0)))}%`;
      } else {
        $("#kpi-gpu-temp").textContent = "Yok";
        $("#kpi-gpu-vram").textContent = "GPU Kapalı";
        $("#meter-gpu").style.width = "0%";
      }

      if (data.latest_heart_rate) {
        renderLatestHeartRate(data.latest_heart_rate);
      }
    } catch (err) {
      pushEvent("stats.error", err.message);
    }
  }

  async function loadLatestHeartRate() {
    if (!state.token) return;
    try {
      const data = await apiFetch("/api/health/heart-rate/latest");
      if (data.latest) renderLatestHeartRate(data.latest);
    } catch {
      /* sessiz geç */
    }
  }

  async function launchApp(appName) {
    const query = $("#launch-query").value.trim() || null;
    const dryRun = $("#launch-dry-run").checked;
    try {
      const res = await apiFetch("/api/commands/launch", {
        method: "POST",
        body: JSON.stringify({ app_name: appName, query, dry_run: dryRun }),
      });
      const ok = res?.ok !== false;
      $("#launch-result").textContent = `${appName}: ${res?.message || res?.command || (dryRun ? "Önizleme hazır" : "Başlatıldı")}`;
      toast(ok ? `${appName} ${dryRun ? "önizlendi" : "başlatıldı"}.` : `${appName}: ${res?.error || "Hata"}`, ok ? "ok" : "error");
    } catch (err) {
      $("#launch-result").textContent = `Hata: ${err.message}`;
      toast(`Başlatma hatası: ${err.message}`, "error");
    }
  }

  async function sendLight(payload, label) {
    try {
      const res = await apiFetch("/api/commands/light", {
        method: "POST",
        body: JSON.stringify(payload),
      });
      const ok = res?.ok !== false;
      toast(ok ? `Işık: ${label}` : `Işık hatası: ${res?.error || "Bilinmeyen"}`, ok ? "ok" : "warn");
    } catch (err) {
      toast(`Işık kontrol hatası: ${err.message}`, "error");
    }
  }

  async function sendSpotify(payload, label) {
    try {
      const res = await apiFetch("/api/commands/spotify", {
        method: "POST",
        body: JSON.stringify(payload),
      });
      const ok = res?.ok !== false;
      const trackInfo = res?.track?.name || res?.now_playing || "";
      toast(ok ? `Spotify: ${trackInfo || label}` : `Spotify: ${res?.error || "Hata"}`, ok ? "ok" : "warn");
    } catch (err) {
      toast(`Spotify hatası: ${err.message}`, "error");
    }
  }

  /* ---------- Sekme 2: Ekran & Dikte ---------- */

  async function captureScreen() {
    const format = $("#screen-format").value || "jpeg";
    const btn = $("#btn-capture-screen");
    btn.disabled = true;
    btn.textContent = "Yakalanıyor…";
    try {
      const data = await apiFetch(`/api/screen/capture?format=${encodeURIComponent(format)}&quality=82`);
      if (!data.image_base64) throw new Error("Görsel verisi boş döndü.");

      const mime = data.mime_type || `image/${format}`;
      const dataUrl = `data:${mime};base64,${data.image_base64}`;
      state.lastCapture = {
        base64: data.image_base64,
        mimeType: mime,
        sizeBytes: data.size_bytes,
      };

      const img = $("#screen-preview");
      img.src = dataUrl;
      img.classList.remove("is-hidden");
      $("#screen-placeholder").classList.add("is-hidden");

      const ext = format === "jpeg" ? "jpg" : format;
      const dl = $("#screen-download");
      dl.href = dataUrl;
      dl.download = `gece-lena-ekran-${Date.now()}.${ext}`;
      dl.classList.remove("is-hidden");

      $("#screen-meta").textContent = `Format: ${mime} · Boyut: ${formatBytes(data.size_bytes)} · ${formatTime()}`;
      toast("Ekran görüntüsü yakalandı.", "ok");
    } catch (err) {
      toast(`Ekran görüntüsü hatası: ${err.message}`, "error");
    } finally {
      btn.disabled = false;
      btn.textContent = "Anlık Ekran Görüntüsü Al";
    }
  }

  async function analyzeScreen(overrideQuestion = null) {
    const question = (overrideQuestion ?? $("#screen-question").value).trim() || "Ekranda ne var? Kısa ve net özetle.";
    const out = $("#screen-analysis-output");
    out.textContent = "Gemini ekranı analiz ediyor…";

    const body = {
      question,
      format: $("#screen-format").value || "jpeg",
    };
    if (state.lastCapture?.base64) {
      body.image_base64 = state.lastCapture.base64;
      body.mime_type = state.lastCapture.mimeType;
    }

    try {
      const data = await apiFetch("/api/screen/analyze", {
        method: "POST",
        body: JSON.stringify(body),
      });
      const analysis = data.analysis;
      if (typeof analysis === "string") {
        out.textContent = analysis;
      } else if (analysis && typeof analysis === "object") {
        out.textContent =
          analysis.text ||
          analysis.description ||
          analysis.answer ||
          analysis.summary ||
          analysis.error ||
          JSON.stringify(analysis, null, 2);
      } else {
        out.textContent = data.error || JSON.stringify(data, null, 2);
      }
      toast(data.ok ? "Ekran analizi tamamlandı." : "Analiz yapılandırılmamış/başarısız.", data.ok ? "ok" : "warn");
    } catch (err) {
      out.textContent = `Hata: ${err.message}`;
      toast(`Analiz hatası: ${err.message}`, "error");
    }
  }

  function setupDictation() {
    const SpeechRec = window.SpeechRecognition || window.webkitSpeechRecognition;
    const toggleBtn = $("#btn-toggle-dictation");
    const label = $("#dictation-btn-label");
    const pill = $("#dictation-state");

    if (!SpeechRec) {
      pill.textContent = "Tarayıcı Desteği Yok";
      toggleBtn.disabled = true;
      return;
    }

    const rec = new SpeechRec();
    rec.lang = "tr-TR";
    rec.continuous = true;
    rec.interimResults = true;
    state.recognition = rec;

    rec.addEventListener("start", () => {
      state.isListening = true;
      toggleBtn.classList.add("is-listening");
      label.textContent = "Dinleniyor… (Durdur)";
      pill.textContent = "Canlı tr-TR";
      pill.className = "pill pill-failed";
    });

    rec.addEventListener("end", () => {
      state.isListening = false;
      toggleBtn.classList.remove("is-listening");
      label.textContent = "Dikteyi Başlat (tr-TR)";
      pill.textContent = "Hazır";
      pill.className = "pill";
    });

    rec.addEventListener("result", (evt) => {
      let transcript = "";
      for (let i = 0; i < evt.results.length; i += 1) {
        transcript += evt.results[i][0].transcript;
      }
      $("#dictation-text").value = transcript.trim();
    });

    rec.addEventListener("error", (evt) => {
      toast(`Dikte hatası: ${evt.error}`, "warn");
    });

    toggleBtn.addEventListener("click", () => {
      if (state.isListening) {
        rec.stop();
      } else {
        try {
          rec.start();
        } catch (err) {
          toast(`Mikrofon başlatılamadı: ${err.message}`, "error");
        }
      }
    });
  }

  async function runDictationCommand() {
    const text = $("#dictation-text").value.trim();
    const out = $("#dictation-output");
    if (!text) {
      toast("Önce bir komut konuşun veya yazın.", "warn");
      return;
    }

    let target = $("#command-target").value;
    const lower = text.toLocaleLowerCase("tr-TR");
    if (target === "auto") {
      if (/(tl|₺|lira|verdim|harcadım|ödedim)/.test(lower)) target = "expense";
      else if (/(araştır|araştırma)/.test(lower)) target = "research";
      else if (/(ekran|görüntü|ne var)/.test(lower)) target = "analyze";
      else if (/(aç|başlat)/.test(lower)) target = "launch";
      else target = "terminal";
    }

    try {
      let res;
      if (target === "expense") {
        res = await apiFetch("/api/expenses", { method: "POST", body: JSON.stringify({ text }) });
        loadExpenses();
      } else if (target === "research") {
        res = await apiFetch("/api/research", { method: "POST", body: JSON.stringify({ topic: text }) });
        loadResearch();
      } else if (target === "analyze") {
        await analyzeScreen(text);
        out.textContent = "Ekran analizi kutusu güncellendi.";
        return;
      } else if (target === "launch") {
        const cleaned = lower.replace(/\b(aç|başlat|uygulamasını|programını)\b/g, "").trim() || text;
        res = await apiFetch("/api/commands/launch", { method: "POST", body: JSON.stringify({ app_name: cleaned }) });
      } else {
        res = await apiFetch("/api/commands/terminal", { method: "POST", body: JSON.stringify({ command: text }) });
      }
      out.textContent = JSON.stringify(res, null, 2);
      toast(`Komut (${target}) gönderildi.`, "ok");
    } catch (err) {
      out.textContent = `Hata: ${err.message}`;
      toast(`Komut hatası: ${err.message}`, "error");
    }
  }

  /* ---------- Sekme 3: Hafıza & Obsidian ---------- */

  function renderFactsList(facts) {
    const container = $("#facts-list");
    if (!facts || facts.length === 0) {
      container.innerHTML = `<div class="empty-state">Kayıtlı aktif gerçek bulunamadı.</div>`;
      return;
    }

    container.innerHTML = facts
      .map(
        (f) => `
      <article class="record-card is-clickable" data-subject="${escapeHtml(f.subject)}" data-key="${escapeHtml(f.key)}" data-value="${escapeHtml(f.value)}">
        <div class="record-top">
          <span class="record-key">${escapeHtml(f.subject)} · ${escapeHtml(f.key)}</span>
          <span class="pill pill-active">${escapeHtml(f.status || "active")}</span>
        </div>
        <div class="record-val">${escapeHtml(f.value)}</div>
        <div class="record-meta">
          <span>Kaynak: ${escapeHtml(f.source || "user")} · Güven: ${Number(f.confidence ?? 1).toFixed(2)}</span>
          <span>Geçmişi gör →</span>
        </div>
      </article>`
      )
      .join("");

    container.querySelectorAll(".record-card").forEach((card) => {
      card.addEventListener("click", () => {
        const subject = card.dataset.subject;
        const key = card.dataset.key;
        $("#op-subject").value = subject;
        $("#op-key").value = key;
        loadFactHistory(subject, key);
      });
    });
  }

  async function loadFacts() {
    if (!state.token) return;
    const subject = $("#facts-filter").value.trim();
    const qs = subject ? `?subject=${encodeURIComponent(subject)}` : "";
    try {
      const data = await apiFetch(`/api/memory/facts${qs}`);
      state.factsCache = data.facts || [];
      renderFactsList(state.factsCache);
    } catch (err) {
      $("#facts-list").innerHTML = `<div class="empty-state">Hata: ${escapeHtml(err.message)}</div>`;
    }
  }

  async function loadFactHistory(subject, key) {
    if (!subject || !key) return;
    const box = $("#fact-history-list");
    try {
      const data = await apiFetch(
        `/api/memory/history?subject=${encodeURIComponent(subject)}&key=${encodeURIComponent(key)}`
      );
      const rows = data.history || [];
      if (rows.length === 0) {
        box.innerHTML = `<div class="empty-state">Bu anahtar için geçmiş bulunamadı.</div>`;
        return;
      }
      box.innerHTML = rows
        .map((r) => {
          const st = String(r.status || "active").toLowerCase();
          const pillCls = st === "superseded" ? "pill-superseded" : "pill-active";
          return `
            <div class="record-card">
              <div class="record-top">
                <span class="record-key">${escapeHtml(r.subject)} · ${escapeHtml(r.key)}</span>
                <span class="pill ${pillCls}">${escapeHtml(st)}</span>
              </div>
              <div class="record-val">${escapeHtml(r.value)}</div>
              <div class="record-meta">
                <span>${escapeHtml(r.reason || r.source || "—")}</span>
                <span>${escapeHtml(formatTime(r.updated_at || r.created_at))}</span>
              </div>
            </div>`;
        })
        .join("");
    } catch (err) {
      box.innerHTML = `<div class="empty-state">Geçmiş hatası: ${escapeHtml(err.message)}</div>`;
    }
  }

  async function submitOpinionChange(evt) {
    evt.preventDefault();
    const subject = $("#op-subject").value.trim();
    const key = $("#op-key").value.trim();
    const newValue = $("#op-value").value.trim();
    const reason = $("#op-reason").value.trim() || null;

    try {
      const data = await apiFetch("/api/memory/opinion-change", {
        method: "POST",
        body: JSON.stringify({ subject, key, new_value: newValue, reason, source: "desktop-ui" }),
      });
      const ch = data.change || {};
      const superseded = ch.superseded || ch.previous || (Array.isArray(ch.superseded_facts) ? ch.superseded_facts[0] : null);
      const banner = $("#opinion-diff-banner");
      banner.classList.remove("is-hidden");
      banner.innerHTML = `
        <strong>Fikir Değişikliği Uygulandı (${escapeHtml(subject)} · ${escapeHtml(key)})</strong>
        <div class="diff-line">
          <span class="pill pill-superseded">superseded</span>
          <span>${escapeHtml(superseded?.value ?? "Önceki kayıt")}</span>
          <span>→</span>
          <span class="pill pill-active">active</span>
          <span>${escapeHtml(newValue)}</span>
        </div>
      `;
      $("#op-value").value = "";
      $("#op-reason").value = "";
      toast("Fikir değişikliği kaydedildi (eski kayıt superseded).", "ok");
      await loadFacts();
      await loadFactHistory(subject, key);
    } catch (err) {
      toast(`Fikir değişikliği hatası: ${err.message}`, "error");
    }
  }

  async function submitNewFact(evt) {
    evt.preventDefault();
    const subject = $("#fact-subject").value.trim();
    const key = $("#fact-key").value.trim();
    const value = $("#fact-value").value.trim();
    const source = $("#fact-source").value.trim() || "desktop-ui";
    const confidence = Number($("#fact-confidence").value || 1);

    try {
      await apiFetch("/api/memory/facts", {
        method: "POST",
        body: JSON.stringify({ subject, key, value, source, confidence }),
      });
      $("#fact-value").value = "";
      toast("Yeni gerçek kaydedildi.", "ok");
      await loadFacts();
      await loadFactHistory(subject, key);
    } catch (err) {
      toast(`Gerçek kayıt hatası: ${err.message}`, "error");
    }
  }

  async function runMemorySearch(evt) {
    evt.preventDefault();
    const q = $("#memory-search-input").value.trim();
    if (!q) return;
    const container = $("#memory-search-results");
    container.innerHTML = `<div class="empty-state">Aranıyor…</div>`;
    try {
      const data = await apiFetch(`/api/memory/search?q=${encodeURIComponent(q)}&limit=12`);
      const facts = data.active_facts || [];
      const notes = data.notes || [];

      if (facts.length === 0 && notes.length === 0) {
        container.innerHTML = `<div class="empty-state">"${escapeHtml(q)}" için eşleşme bulunamadı.</div>`;
        return;
      }

      const factHtml = facts
        .map(
          (f) => `
        <div class="record-card">
          <div class="record-top">
            <span class="record-key">${escapeHtml(f.subject)} · ${escapeHtml(f.key)}</span>
            <span class="pill pill-active">aktif gerçek</span>
          </div>
          <div class="record-val">${escapeHtml(f.value)}</div>
        </div>`
        )
        .join("");

      const noteHtml = notes
        .map(
          (n) => `
        <div class="record-card">
          <div class="record-top">
            <span class="record-key">${escapeHtml(n.title || n.path || "Not")}</span>
            <span class="pill">obsidian</span>
          </div>
          <div class="record-val muted">${escapeHtml(n.snippet || n.content || "")}</div>
          <div class="record-meta"><span>${escapeHtml(n.path || "")}</span></div>
        </div>`
        )
        .join("");

      container.innerHTML = factHtml + noteHtml;
    } catch (err) {
      container.innerHTML = `<div class="empty-state">Arama hatası: ${escapeHtml(err.message)}</div>`;
    }
  }

  /* ---------- Sekme 4: Harcama & Dekont ---------- */

  async function loadExpenses() {
    if (!state.token) return;
    try {
      const [sumRes, listRes] = await Promise.all([
        apiFetch(`/api/expenses/summary?period=${encodeURIComponent(state.expensePeriod)}`),
        apiFetch("/api/expenses?limit=50"),
      ]);

      const sum = sumRes.summary || {};
      const primary = sum.primary_currency || "TRY";
      const totalFormatted = formatCurrency(sum.total_amount ?? 0, primary);
      const cats = sum.category_breakdown || [];
      const topCat = cats[0]?.category || "—";

      // KPI şeridi (Komuta Merkezi + Harcama sekmesi)
      if (state.expensePeriod === "month") {
        $("#kpi-expense-total").textContent = totalFormatted;
        $("#kpi-expense-count").textContent = `${sum.count ?? 0} kayıt`;
        $("#kpi-expense-top").textContent = `Kategori: ${topCat}`;
      }

      $("#exp-sum-total").textContent = totalFormatted;
      $("#exp-sum-count").textContent = String(sum.count ?? 0);
      $("#exp-sum-top-cat").textContent = topCat;
      $("#exp-sum-currency").textContent = primary;

      // Kategori barları
      const barWrap = $("#expense-category-bars");
      if (cats.length === 0) {
        barWrap.innerHTML = `<div class="empty-state">Bu dönemde harcama kaydı yok.</div>`;
      } else {
        const maxVal = Math.max(...cats.map((c) => Number(c.total || 0)), 1);
        const fills = ["fill-crimson", "fill-cyan", "fill-acid", "fill-flame"];
        barWrap.innerHTML = cats
          .map((c, idx) => {
            const pct = Math.max(4, Math.round((Number(c.total || 0) / maxVal) * 100));
            return `
              <div class="bar-item">
                <div class="bar-head">
                  <span class="bar-name">${escapeHtml(c.category)} <span class="muted">(${c.count})</span></span>
                  <span class="bar-amount tabular">${escapeHtml(formatCurrency(c.total, c.currency || primary))}</span>
                </div>
                <div class="meter"><div class="meter-fill ${fills[idx % fills.length]}" style="width:${pct}%"></div></div>
              </div>`;
          })
          .join("");
      }

      // Son harcamalar tablosu
      const items = listRes.expenses || [];
      $("#expenses-table-count").textContent = `${items.length} satır`;
      const tbody = $("#expenses-tbody");
      if (items.length === 0) {
        tbody.innerHTML = `<tr><td colspan="5" class="empty-cell">Henüz harcama kaydı bulunmuyor.</td></tr>`;
      } else {
        tbody.innerHTML = items
          .map(
            (item) => `
          <tr>
            <td class="mono muted tabular">${escapeHtml(item.date)}</td>
            <td>${escapeHtml(item.merchant)}</td>
            <td><span class="pill">${escapeHtml(item.category)}</span></td>
            <td class="mono muted">${escapeHtml(item.source || "text")}</td>
            <td class="num">${escapeHtml(formatCurrency(item.amount, item.currency || "TRY"))}</td>
          </tr>`
          )
          .join("");
      }
    } catch (err) {
      toast(`Harcama verisi alınamadı: ${err.message}`, "error");
    }
  }

  async function submitExpenseText(evt) {
    evt.preventDefault();
    const input = $("#expense-text-input");
    const text = input.value.trim();
    if (!text) return;
    try {
      await apiFetch("/api/expenses", {
        method: "POST",
        body: JSON.stringify({ text }),
      });
      input.value = "";
      toast("Harcama SQLite'a kaydedildi.", "ok");
      await loadExpenses();
    } catch (err) {
      toast(`Harcama eklenemedi: ${err.message}`, "error");
    }
  }

  function setSelectedReceipt(file) {
    state.selectedReceiptFile = file || null;
    const label = $("#receipt-selected");
    if (file) {
      label.textContent = `Seçili dosya: ${file.name} (${formatBytes(file.size)})`;
      label.classList.remove("is-hidden");
    } else {
      label.classList.add("is-hidden");
      label.textContent = "";
    }
  }

  async function uploadReceipt() {
    if (!state.selectedReceiptFile) {
      toast("Önce bir dekont görseli veya PDF seçin.", "warn");
      return;
    }
    const fd = new FormData();
    fd.append("file", state.selectedReceiptFile);
    const amount = $("#receipt-amount").value.trim();
    const merchant = $("#receipt-merchant").value.trim();
    if (amount) fd.append("amount", amount);
    if (merchant) fd.append("merchant", merchant);

    try {
      await apiFetch("/api/expenses", { method: "POST", body: fd });
      setSelectedReceipt(null);
      $("#receipt-file").value = "";
      $("#receipt-amount").value = "";
      $("#receipt-merchant").value = "";
      toast("Dekont yüklendi ve kaydedildi.", "ok");
      await loadExpenses();
    } catch (err) {
      toast(`Dekont yükleme hatası: ${err.message}`, "error");
    }
  }

  /* ---------- Sekme 5: Araştırma, Blog & ADB ---------- */

  async function loadResearch() {
    if (!state.token) return;
    const list = $("#research-list");
    try {
      const data = await apiFetch("/api/research?limit=25");
      const reports = data.reports || [];
      if (reports.length === 0) {
        list.innerHTML = `<div class="empty-state">Henüz araştırma raporu yok.</div>`;
        return;
      }

      list.innerHTML = reports
        .map((r) => {
          const st = String(r.status || "queued").toLowerCase();
          return `
            <article class="record-card is-clickable" data-report-id="${escapeHtml(r.id)}">
              <div class="record-top">
                <span class="record-key">#${escapeHtml(r.id)} · ${escapeHtml(r.topic)}</span>
                <span class="pill pill-${escapeHtml(st)}">${escapeHtml(st)}</span>
              </div>
              <div class="record-val muted">${escapeHtml(r.summary || "Özet bekleniyor…")}</div>
              <div class="record-meta">
                <span>${escapeHtml(formatTime(r.updated_at || r.created_at))}</span>
                <span>Detayı aç →</span>
              </div>
            </article>`;
        })
        .join("");

      list.querySelectorAll(".record-card").forEach((card, idx) => {
        card.addEventListener("click", () => {
          const r = reports[idx];
          const detail = $("#research-detail");
          detail.classList.remove("is-hidden");
          detail.textContent = `# ${r.topic}\nDurum: ${r.status}\n\n${r.content || r.summary || "İçerik henüz oluşturulmadı."}`;
        });
      });
    } catch (err) {
      list.innerHTML = `<div class="empty-state">Hata: ${escapeHtml(err.message)}</div>`;
    }
  }

  async function submitResearch(evt) {
    evt.preventDefault();
    const topic = $("#research-topic").value.trim();
    const context = $("#research-context").value.trim() || null;
    if (!topic) return;
    try {
      await apiFetch("/api/research", {
        method: "POST",
        body: JSON.stringify({ topic, context }),
      });
      $("#research-topic").value = "";
      $("#research-context").value = "";
      toast("Araştırma arka plan kuyruğuna eklendi.", "ok");
      await loadResearch();
    } catch (err) {
      toast(`Araştırma hatası: ${err.message}`, "error");
    }
  }

  async function runBlogAction(action, publishFlag) {
    const out = $("#blog-output");
    const payload = {
      action,
      title: $("#blog-title").value.trim() || null,
      category: $("#blog-category").value.trim() || null,
      body: $("#blog-body").value.trim() || null,
      repo_path: $("#blog-repo").value.trim() || null,
      publish: publishFlag,
    };
    try {
      const res = await apiFetch("/api/commands/blog", {
        method: "POST",
        body: JSON.stringify(payload),
      });
      out.textContent = JSON.stringify(res, null, 2);
      toast(action === "publish" ? "Blog yayın isteği gönderildi." : "Blog taslağı hazırlandı.", "ok");
    } catch (err) {
      out.textContent = `Hata: ${err.message}`;
      toast(`Blog hatası: ${err.message}`, "error");
    }
  }

  async function runAdb(action) {
    const out = $("#adb-output");
    const payload = {
      action,
      serial: $("#adb-serial").value.trim() || null,
      package: $("#adb-package").value.trim() || null,
      text: $("#adb-text").value.trim() || null,
    };
    try {
      const res = await apiFetch("/api/commands/adb", {
        method: "POST",
        body: JSON.stringify(payload),
      });
      out.textContent = JSON.stringify(res, null, 2);

      if (action === "list_devices") {
        const devices = res?.devices || [];
        const wrap = $("#adb-devices");
        if (!Array.isArray(devices) || devices.length === 0) {
          wrap.innerHTML = `<div class="empty-state">Bağlı ADB cihazı algılanmadı.</div>`;
        } else {
          wrap.innerHTML = devices
            .map((d) => {
              const serial = typeof d === "string" ? d : d.serial || d.id || JSON.stringify(d);
              const status = typeof d === "object" ? d.status || d.state || "device" : "device";
              return `
                <div class="record-card is-clickable" data-serial="${escapeHtml(serial)}">
                  <div class="record-top">
                    <span class="record-key">${escapeHtml(serial)}</span>
                    <span class="pill pill-active">${escapeHtml(status)}</span>
                  </div>
                </div>`;
            })
            .join("");
          wrap.querySelectorAll(".record-card").forEach((c) => {
            c.addEventListener("click", () => {
              $("#adb-serial").value = c.dataset.serial || "";
              toast(`Seçili cihaz: ${c.dataset.serial}`, "info");
            });
          });
        }
      }
      toast(`ADB: ${action} tamamlandı.`, "ok");
    } catch (err) {
      out.textContent = `Hata: ${err.message}`;
      toast(`ADB hatası: ${err.message}`, "error");
    }
  }

  /* ---------- Olay Bağlayıcıları ---------- */

  function bindEvents() {
    // Sol navigasyon
    $$(".nav-item").forEach((btn) => {
      btn.addEventListener("click", () => switchTab(btn.dataset.tab));
    });

    $("#btn-global-refresh").addEventListener("click", () => {
      loadStats();
      loadLatestHeartRate();
      loadExpenses();
      if (state.activeTab === "memory") loadFacts();
      if (state.activeTab === "ops") loadResearch();
      toast("Veriler yenilendi.", "info");
    });

    // Başlatıcı
    $$("#launcher-grid .launch-btn").forEach((btn) => {
      btn.addEventListener("click", () => launchApp(btn.dataset.app));
    });

    // Işık
    $("#light-on-btn").addEventListener("click", () => sendLight({ action: "power", on: true }, "Açıldı"));
    $("#light-off-btn").addEventListener("click", () => sendLight({ action: "power", on: false }, "Kapatıldı"));
    $("#light-status-btn").addEventListener("click", () => sendLight({ action: "status" }, "Durum sorgulandı"));
    $("#light-level").addEventListener("input", (e) => {
      $("#light-level-val").textContent = `${e.target.value}%`;
    });
    $("#light-level").addEventListener("change", (e) => {
      sendLight({ action: "brightness", level: Number(e.target.value) }, `Parlaklık %${e.target.value}`);
    });
    $$(".swatch-btn").forEach((sw) => {
      sw.addEventListener("click", () => {
        const [r, g, b] = sw.dataset.rgb.split(",").map(Number);
        sendLight({ action: "color", r, g, b }, `Renk (${r}, ${g}, ${b})`);
      });
    });

    // Spotify
    $$("[data-spotify]").forEach((btn) => {
      btn.addEventListener("click", () => {
        const action = btn.dataset.spotify;
        sendSpotify({ action }, action);
      });
    });
    $("#spotify-search-play").addEventListener("click", () => {
      const q = $("#spotify-query").value.trim();
      sendSpotify({ action: "play", query: q || null }, q ? `"${q}"` : "Oynat");
    });
    $("#spotify-volume").addEventListener("input", (e) => {
      $("#spotify-vol-val").textContent = `${e.target.value}%`;
    });
    $("#spotify-volume").addEventListener("change", (e) => {
      sendSpotify({ action: "volume", volume: Number(e.target.value) }, `Ses %${e.target.value}`);
    });

    // Olay akışı temizle
    $("#clear-events-btn").addEventListener("click", () => {
      state.eventsCount = 0;
      $("#event-feed").innerHTML = `<div class="empty-state">Akış temizlendi.</div>`;
    });

    // Ekran & Dikte
    $("#btn-capture-screen").addEventListener("click", captureScreen);
    $("#btn-analyze-screen").addEventListener("click", () => analyzeScreen());
    $$(".preset-chip").forEach((chip) => {
      chip.addEventListener("click", () => {
        $("#screen-question").value = chip.dataset.q;
      });
    });
    $("#btn-run-dictation").addEventListener("click", runDictationCommand);
    $("#btn-clear-dictation").addEventListener("click", () => {
      $("#dictation-text").value = "";
    });
    setupDictation();

    // Hafıza & Obsidian
    $("#btn-refresh-facts").addEventListener("click", loadFacts);
    $("#facts-filter").addEventListener("input", () => {
      const q = $("#facts-filter").value.trim().toLocaleLowerCase("tr-TR");
      if (!q) {
        renderFactsList(state.factsCache);
        return;
      }
      renderFactsList(
        state.factsCache.filter((f) =>
          `${f.subject} ${f.key} ${f.value}`.toLocaleLowerCase("tr-TR").includes(q)
        )
      );
    });
    $$("[data-mem-mode]").forEach((btn) => {
      btn.addEventListener("click", () => {
        const mode = btn.dataset.memMode;
        $$("[data-mem-mode]").forEach((b) => b.classList.toggle("is-active", b === btn));
        $("#opinion-change-form").classList.toggle("is-hidden", mode !== "opinion");
        $("#fact-create-form").classList.toggle("is-hidden", mode !== "fact");
      });
    });
    $("#opinion-change-form").addEventListener("submit", submitOpinionChange);
    $("#fact-create-form").addEventListener("submit", submitNewFact);
    $("#memory-search-form").addEventListener("submit", runMemorySearch);

    // Harcama & Dekont
    $$("#expense-period-bar [data-period]").forEach((btn) => {
      btn.addEventListener("click", () => {
        state.expensePeriod = btn.dataset.period;
        $$("#expense-period-bar [data-period]").forEach((b) => b.classList.toggle("is-active", b === btn));
        loadExpenses();
      });
    });
    $("#btn-refresh-expenses").addEventListener("click", loadExpenses);
    $("#expense-text-form").addEventListener("submit", submitExpenseText);

    const dropzone = $("#receipt-dropzone");
    const fileInput = $("#receipt-file");
    $("#btn-pick-receipt").addEventListener("click", () => fileInput.click());
    fileInput.addEventListener("change", () => setSelectedReceipt(fileInput.files?.[0]));
    dropzone.addEventListener("dragover", (e) => {
      e.preventDefault();
      dropzone.classList.add("is-dragover");
    });
    dropzone.addEventListener("dragleave", () => dropzone.classList.remove("is-dragover"));
    dropzone.addEventListener("drop", (e) => {
      e.preventDefault();
      dropzone.classList.remove("is-dragover");
      const file = e.dataTransfer?.files?.[0];
      if (file) setSelectedReceipt(file);
    });
    $("#btn-upload-receipt").addEventListener("click", uploadReceipt);

    // Araştırma, Blog, ADB
    $("#research-form").addEventListener("submit", submitResearch);
    $("#btn-refresh-research").addEventListener("click", loadResearch);
    $("#btn-blog-prepare").addEventListener("click", () => runBlogAction("prepare", false));
    $("#btn-blog-publish").addEventListener("click", () => runBlogAction("publish", true));
    $("#btn-adb-list").addEventListener("click", () => runAdb("list_devices"));
    $("#btn-adb-launch").addEventListener("click", () => runAdb("launch_app"));
    $("#btn-adb-send").addEventListener("click", () => runAdb("send_text"));
    $("#btn-adb-screencap").addEventListener("click", () => runAdb("screencap"));
  }

  /* ---------- Başlatma ---------- */

  async function init() {
    bindEvents();
    const ok = await bootstrapAuth();
    if (!ok) return;

    connectWebSocket();
    await Promise.all([loadStats(), loadLatestHeartRate(), loadExpenses()]);

    // 5 saniyede bir hafif telemetri yenileme
    state.statsTimer = setInterval(() => {
      if (document.visibilityState === "visible") {
        loadStats();
      }
    }, 5000);
  }

  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", init);
  } else {
    init();
  }
})();
