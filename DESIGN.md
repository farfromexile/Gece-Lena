# DESIGN.md — Gece Lena Masaüstü Komuta Merkezi (Crimson Lab)

> **Marka Çatısı:** Exile Cyber Labs (ECL) · **Asistan:** Gece Lena · **Tema:** Palet 2 — Crimson Lab  
> **Metodoloji:** `web-design-stack` (Awesome DESIGN.md + Impeccable + Awwwards Jury disiplini)  
> **Dil:** %100 Türkçe arayüz, sıfır build adımı (saf HTML5 / CSS3 / ES2022 JS)

---

## 1. Tasarım Yönü, Kimlik ve Kişilik

**Editorial Telemetry Workbench.**  
**Gece Lena**, kullanıcının *"kızım"* diye hitap ettiği; sıcak, sadık, zeki ve doğal Türkçe konuşan kişisel asistanıdır. Hitap / uyandırma kelimeleri **`Gece`**, **`Lena`** ve **`Gece Lena`** olarak tanımlıdır.

Ucuz "AI dashboard" şablonları yerine; karanlık kömür zemin üzerinde 1px yapısal çizgilerle ayrılmış, laboratuvar hassasiyetinde ama sesi ve metin dili sıcak bir kişisel komuta merkezi hedeflenir.

**Altın Oran (60 / 30 / 10):**
- **%60–65:** Canvas Kömür (`#09080A`) ve Surface 1 (`#131115`)
- **%25–30:** Surface 2 (`#1E1B21`), 1px Border (`#312B36`) ve tipografi katmanları (`#FAF8F5`, `#9A929E`)
- **%10:** Fonksiyonel renk vurguları (Karanfil Mercan, Asit Yeşil, Alev Sarısı, Siber Cyan)

---

## 2. Renk Tokenları (Palet 2 — Crimson Lab)

| Token | CSS Değişkeni | Hex | Kullanım Amacı |
| :--- | :--- | :--- | :--- |
| Canvas Kömür | `--bg-canvas` | `#09080A` | Ana pencere arka planı, en derin katman |
| Surface 1 | `--bg-surface-1` | `#131115` | Sol navigasyon rayı, ana panel yüzeyleri |
| Surface 2 | `--bg-surface-2` | `#1E1B21` | Etkileşimli kontroller, inputlar, hover ve alt satırlar |
| Border 1px | `--border` | `#312B36` | Keskin yapısal çizgiler (ayraç ve çerçeve) |
| Text Warm | `--text-primary` | `#FAF8F5` | Birincil başlıklar, değerler, aktif içerik |
| Text Muted | `--text-muted` | `#9A929E` | Etiketler, zaman damgaları, ikincil açıklamalar |
| Karanfil Mercan (Primary) | `--accent-crimson` | `#F25C7A` | Aktif sekme, birincil aksiyonlar, nabız & kritik vurgular |
| Asit Yeşil (Complementary) | `--accent-acid` | `#C8EB78` | Canlı bağlantı, başarı durumu, aktif gerçekler |
| Alev Sarısı (Secondary Warm) | `--accent-flame` | `#EFEA6E` | Fikir değişikliği, taslak, sıcaklık/uyarı göstergeleri |
| Siber Cyan (Cold Contrast) | `--accent-cyan` | `#4EC5D4` | RAM/VRAM, ADB bağlantısı, Gemini araştırma vurguları |

### Yasaklı Renk Kalıpları
- Mor / eflatun / indigo gradyanlar (`#7c3aed`, `#8b5cf6`, `#6366f1` vb.) **kesinlikle yasaktır**.
- Palet 1 veya Palet 3 renkleri **kesinlikle kullanılmaz**.
- Neon kutu gölgeleri (aşırı glow / drop-shadow çorbası) kullanılmaz; vurgular yalnızca 1px kenarlık, ince gösterge çubuğu ve mikro ışık noktalarıyla verilir.

---

## 3. Tipografi Hiyerarşisi

Tüm fontlar Türkçe karakter (`ğ, ü, ş, ı, İ, ö, ç`) desteği yüksek `latin-ext` kümelerinden seçilir ve çevrimdışı çalışma için güvenli sistem yedekleriyle tanımlanır.

- **Display / Başlıklar:** `'Space Grotesk', 'Segoe UI', system-ui, sans-serif` — keskin geometrik başlık karakteri.
- **UI / Gövde:** `'DM Sans', 'Segoe UI', system-ui, sans-serif` — düşük yorgunluk, yüksek okunabilirlik.
- **Telemetri / Sayısal / Kod:** `'JetBrains Mono', 'Cascadia Code', ui-monospace, monospace` — tüm rakamlarda `font-variant-numeric: tabular-nums`.

| Seviye | Boyut | Ağırlık | Satır Yüksekliği | İzleme |
| :--- | :--- | :--- | :--- | :--- |
| Sayfa Başlığı (`h1`) | `1.5rem` (24px) | `600` | `1.2` | `-0.025em` |
| Bölüm Başlığı (`h2`) | `0.9375rem` (15px) | `600` | `1.3` | `-0.01em` |
| Mikro Etiket (`eyebrow`) | `0.6875rem` (11px) | `600` | `1.2` | `0.09em` (BÜYÜK HARF) |
| KPI Ana Değer | `1.875rem` (30px) | `600` | `1.1` | `-0.03em` (`tabular-nums`) |
| Gövde Metni | `0.875rem` (14px) | `400` | `1.55` | `0` |
| Teknik Meta / Zaman | `0.75rem` (12px) | `400` | `1.4` | `0.01em` (`tabular-nums`) |

---

## 4. Yerleşim, Izgara ve Boşluk Sistemi

- **Sol Navigasyon Rayı:** Sabit `236px` genişlik (`#131115`), sağında `1px solid #312B36` ayraç.
  - Üstte: Neon karanfil/alev amblemi + **GECE LENA** kelime markası.
  - Ortada: 5 ana sekme (`Komuta Merkezi`, `Ekran & Dikte`, `Hafıza & Obsidian`, `Harcama & Dekont`, `Araştırma, Blog & ADB`).
  - Altta: **Exile Cyber Labs (ECL)** logosu + canlı WebSocket bağlantı rozeti.
- **Üst Bağlam Çubuğu:** `62px` yükseklik, tek satırda aktif sekme başlığı, Gece Lena sıcak karşılama/hitap şeridi ve hızlı durum göstergeleri.
- **İçerik Alanı:** Maksimum `1460px` genişliğe optimize edilmiş, `24px` dış boşluk, `16px` bileşen aralığı (`gap`).
- **Köşe Yarıçapları:** Keskin laboratuvar dili — ana paneller `6px`, kontroller/butonlar/inputlar `4px`.
- **Responsive Kırılım Noktaları:**
  - `>= 1220px`: 5 sütunlu telemetri şeridi, asimetrik 2 sütunlu çalışma alanı (`1.42fr / 1fr`).
  - `920px – 1219px`: 3+2 telemetri şeridi, dengeli 1–2 sütun.
  - `< 920px`: Sol ray üst yatay sekme şeridine dönüşür, paneller tek sütunda akar.

---

## 5. Hareket Eğrileri ve Mikro Etkileşimler

- **Ana Eğri:** `--ease-out-expo: cubic-bezier(0.22, 1, 0.36, 1)`
- **Hızlı Kontrol Eğrisi:** `--ease-snap: cubic-bezier(0.2, 0, 0, 1)` (`140ms`)
- **Sekme Geçişi:** `opacity: 0 → 1` ve `translateY(6px) → 0` (`220ms`)
- **Canlı Gösterge Nabzı:** Yalnızca canlı WebSocket bağlantı noktasında ve aktif dikte mikrofonunda düşük yoğunluklu CSS pulse.
- **Erişilebilirlik:** `@media (prefers-reduced-motion: reduce)` aktif olduğunda tüm geçiş ve animasyon süreleri `0.01ms` seviyesine indirilir.

---

## 6. Exile Cyber Labs (ECL) ve Gece Lena Marka Kuralları

1. **ECL Logosu (`web_ui/assets/ecl-logo.png`):** Orijinal siyah-beyaz görsel değiştirilmeden kopyalanır; koyu zemin üzerinde `filter: invert(1) contrast(1.12); mix-blend-mode: screen; clip-path: inset(6%);` ile kenar çizgisiz, tertemiz beyaz marka imzası olarak gösterilir.
2. **Gece Lena Amblemi (`web_ui/assets/gece-lena-emblem.jpg`):** Siyah zeminli neon karanfil/alev/yıldız amblemi sol ray üstünde dairesel rozet içinde `object-fit: cover`, `mix-blend-mode: lighten` ve odaklama ölçeğiyle merkezlenir.
3. **Kişilik ve Hitap Dili:** Arayüzün sıcak, doğal ve sadık tonu korunur (*"Gece veya Lena diye seslenebilirsin · Merhaba baba, hazırım"*).

---

## 7. Yasaklı AI-Slop Kalıpları

- İç içe 3+ katman yuvarlatılmış, gölgeli jenerik kart yığınları
- Anlamsız rastgele mor/mavi gradyan arka plan küreleri ("aurora blobs")
- Her yerde aynı ağırlıkta `Inter` veya okunaksız ince gri metinler (`#444` üzerinde `#666`)
- Sahte/hardcoded grafikler ve uydurma telemetri sayıları (veri yoksa net `—` / `Bekleniyor` gösterilir)
- Gereksiz dekoratif ikon yağmuru ve emojili başlık spam'i
- Kontrast oranı WCAG AA (`4.5:1`) altında kalan metinler

---

## 8. Awwwards + Jüri Hedef Kalite Ölçütü

| Kriter | Ağırlık | Hedef |
| :--- | :--- | :--- |
| Tasarım | %40 | Tutarlı Crimson Lab tokenları, keskin 1px grid, kusursuz ECL & Gece Lena marka entegrasyonu |
| Kullanılabilirlik | %30 | 5 sekme arası sıfır gecikmeli geçiş, gerçek API bağlantısı, net hata/toast geri bildirimi, `tr-TR` dikte |
| Yaratıcılık | %20 | Editorial Telemetry Workbench dili, neon karanfil/kömür kontrastı, sıcak Gece Lena kişiliği |
| İçerik | %10 | %100 doğal Türkçe terminoloji, sıfır lorem ipsum, gerçek SQL/sistem/Watch8/ADB verileri |
