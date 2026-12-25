# Windows + Android J.A.R.V.I.S. Mimarisi İçin En İyi 15 GitHub Projesi

**Geliştirici Altyapısı & Ajan Referans Rehberi**

Tam yetkili işletim sistemi kontrolü, düşük gecikmeli lokal/API sesli iletişim ve çift yönlü Android ↔ Windows köprüsü için açık kaynak geliştirici çerçeveleri.

> **Kullanım Amacı:** Bu belge, doğrudan Antigravity içerisindeki bir kodlama ajanına referans olarak verilmek üzere hazırlanmıştır. Listelenen 15 açık kaynak depo; Windows üzerinde yönetici düzeyinde tam kontrol, RTX 3060 sınıfı donanımda lokal çalışabilen sesli etkileşim (STT/TTS/Wake-Word) ve Android ↔ Windows çift yönlü haberleşme yeteneklerini tek bir özel J.A.R.V.I.S. sisteminde birleştirmek için seçilmiştir.

---

## Özet Karşılaştırma Tablosu

| Proje | Katman / Rol | Platform | Ajanın Alabileceği Temel Özellik |
| :--- | :--- | :--- | :--- |
| **Microsoft UFO (UFO²/³)** | OS Kontrolü & Orkestrasyon | Windows, Android | Win32/UIA yerel kontrolü + çoklu cihaz DAG akışı |
| **Open Interpreter** | Terminal & Kod Yürütme | Windows (Çapraz) | Yönetici PowerShell/CMD yürütme, lokal LLM, MCP |
| **Agent S (Simular)** | Computer Use Ajanı | Windows, macOS, Linux | Ekran okuma, tıklama, yazma, çok adımlı görevler |
| **Microsoft OmniParser** | Görsel Ekran Ayrıştırma | Lokal (GPU/CPU) | Ekran görüntüsünü tıklanabilir UI koordinatına çevirme |
| **UI-TARS Desktop** | VLM GUI Ajanı (Referans) | Windows, Tarayıcı | Piksel tabanlı GUI kontrolü ve MCP çekirdeği |
| **Pipecat** | Sesli Ajan Boru Hattı | Python + Android SDK | WebRTC/WebSocket gerçek zamanlı ses akışı |
| **LiveKit Agents** | Gerçek Zamanlı Ses Altyapısı | Python/Node + Android | Çok modlu sesli oda, MCP desteği, düşük gecikme |
| **RealtimeSTT** | Lokal Ses-Metin (STT) | Windows (CUDA/CPU) | Faster-Whisper, VAD ve dahili wake-word algılama |
| **RealtimeTTS** | Lokal Metin-Ses (TTS) | Windows (CUDA/CPU) | LLM token akışını anlık sese çevirme |
| **openWakeWord** | Uyanma Kelimesi | Lokal (ONNX/TFLite) | "Hey Jarvis" benzeri özel uyanma kelimesi eğitimi |
| **Mobile MCP** | Android Ajan Köprüsü | Android + MCP İstemci | Ajanların MCP ile gerçek Android cihazı yönetmesi |
| **Mobilerun (Droidrun)** | Mobil Otomasyon Çerçevesi | Android, iOS | Python/CLI/MCP ile yerel telefon otomasyonu |
| **KDE Connect** | Çift Yönlü Cihaz Köprüsü | Windows ↔ Android | TLS ağ paketleri, uzaktan komut, bildirim & pano |
| **scrcpy** | Android Ekran/Giriş Köprüsü | Windows ↔ Android | USB/TCP-IP üzerinden rootsuz ekran ve klavye kontrolü |
| **Leon AI** | Kişisel Asistan Mimarisi | Windows (Çapraz) | Çok katmanlı hafıza, izole worker ve yetenek sistemi |

---

## 1. Windows Tam Sistem Kontrolü & Computer Use Ajanları

### 1.1. Microsoft UFO (UFO² Desktop AgentOS & UFO³ Galaxy)
- **GitHub:** https://github.com/microsoft/ufo
- **Odak:** Yerel Windows UIA/Win32 Kontrolü ve Çoklu Cihaz Orkestrasyonu

Microsoft tarafından geliştirilen UFO, Windows işletim sistemi için en derin yerel entegrasyona sahip açık kaynak çoklu ajan çerçevesidir. UFO², Windows UI Automation (UIA), Win32 ve WinCOM arayüzlerini kullanarak uygulamaları yalnızca görsel olarak değil, doğrudan sistem API'leri üzerinden yönetir. Yeni UFO³ Galaxy katmanı ise Windows ve Android cihazları arasında DAG tabanlı paralel görev orkestrasyonu sunar.

### 1.2. Open Interpreter
- **GitHub:** https://github.com/openinterpreter/openinterpreter
- **Odak:** Doğal Dil ile Terminal, PowerShell ve Kod Yürütme

Dil modellerine bilgisayarda doğrudan Python, PowerShell, CMD ve shell komutları çalıştırma yeteneği kazandırır. Uygulama yükleme/kaldırma (`winget`/`choco`), sistem ayarlarını değiştirme ve yönetici yetkisiyle terminal görevlerini yürütme işleri için en güçlü temel katmandır. Ollama/LM Studio gibi yerel sunucularla ve MCP (Model Context Protocol) araçlarıyla uyumlu çalışır.

### 1.3. Agent S (Simular AI)
- **GitHub:** https://github.com/simular-ai/agent-s
- **Odak:** Açık Kaynak Masaüstü Computer Use Çerçevesi

Doğal dilde verilen karmaşık görevleri ekranı izleyerek, fareyle tıklayarak, klavyeyle yazarak ve pencereler arası geçiş yaparak tamamlayan açık kaynak bir bilgisayar kullanım ajanıdır. Windows üzerinde yerel masaüstü ve web uygulamalarını yönetmek için modüler bir ajan-bilgisayar arayüzü (ACI) mimarisi sunar.

### 1.4. Microsoft OmniParser
- **GitHub:** https://github.com/microsoft/omniparser
- **Odak:** Saf Görsel Tabanlı Ekran Ayrıştırma (Grounding)

Erişilebilirlik ağacı (UIA) sunmayan oyunlar, eski Windows yazılımları veya özel arayüzlerde ekran görüntülerini yapılandırılmış etkileşimli elemanlara dönüştürür. MIT lisanslı YOLOv9-E tabanlı ikon algılama ve açıklama modelleri sayesinde RTX 3060 üzerinde tamamen lokalde çalışarak herhangi bir LLM'in ekrandaki doğru piksele tıklamasını sağlar.

### 1.5. UI-TARS Desktop (ByteDance) — Mimari Referans
- **GitHub:** https://github.com/bytedance/ui-tars-desktop
- **Odak:** Çok Modlu GUI Ajanı ve MCP Çekirdeği

Vision-Language Model (VLM) tabanlı masaüstü ve tarayıcı otomasyon yığınıdır. Depo salt-okunur arşiv durumuna alınmış olsa da, yerel terminal/tarayıcı/OS yürütme adaptörleri, olay akışı (Event Stream) mimarisi ve MCP sunucu bağlama yaklaşımı kendi Jarvis çekirdeğini tasarlarken mükemmel bir kod referansıdır.

---

## 2. Gerçek Zamanlı Sesli İletişim ve Wake-Word Altyapısı

### 2.1. Pipecat
- **GitHub:** https://github.com/pipecat-ai/pipecat
- **Odak:** Modüler Gerçek Zamanlı Sesli Ajan Çerçevesi

Sesli ve çok modlu yapay zeka ajanları geliştirmek için en popüler açık kaynak Python çerçevelerinden biridir. WebSockets ve WebRTC üzerinden ultra düşük gecikmeli ses akışı sağlar. Resmi Kotlin ve React Native istemci SDK'ları sayesinde Android telefonundan Windows bilgisayarına canlı sesli konuşma hattı kurmak için idealdir; hem lokal hem bulut STT/LLM/TTS servisleriyle çalışır.

### 2.2. LiveKit Agents
- **GitHub:** https://github.com/livekit/agents
- **Odak:** WebRTC Tabanlı Gerçek Zamanlı Sesli Ajan Sunucusu

Kendi sunucunda (self-hosted) çalıştırabileceğin WebRTC tabanlı medya ve ajan altyapısıdır. İnsanlar, Android cihazlar ve AI ajanları aynı odaya katılımcı olarak bağlanır. Konuşma sırası algılama (turn detection), arka plan gürültü engelleme, yerel/bulut model eklentileri ve tek satırla MCP sunucusu bağlama özellikleriyle üretime hazır bir Jarvis ses omurgası sunar.

### 2.3. RealtimeSTT
- **GitHub:** https://github.com/KoljaB/RealtimeSTT
- **Odak:** Düşük Gecikmeli Lokal Ses-Metin (STT) Motoru

Gelişmiş ses aktivite algılama (VAD), uyanma kelimesi (wake-word) tetikleme ve anlık yazıya dökme özelliklerini tek bir Python kütüphanesinde birleştirir. RTX 3060 GPU üzerinde Faster-Whisper motoruyla Türkçe dahil çoklu dilde çok düşük gecikmeli lokal konuşma tanıma sağlar.

### 2.4. RealtimeTTS
- **GitHub:** https://github.com/KoljaB/realtimetts
- **Odak:** Akışkan Gerçek Zamanlı Metin-Ses (TTS) Motoru

LLM'den gelen metin token'larını cümlenin tamamlanmasını beklemeden anında sese dönüştürüp oynatan veya başka bir sürece (örneğin Android istemcisine) akıtan Python kütüphanesidir. Yerel nöral ses modellerini, ses klonlama motorlarını ve bulut API'lerini tek bir arayüz altında destekler.

### 2.5. openWakeWord
- **GitHub:** https://github.com/dscripka/openWakeWord
- **Odak:** Lokal Özel Uyanma Kelimesi Algılama

Tamamen lokalde ONNX/TFLite üzerinde çalışan, çok düşük CPU tüketimli açık kaynak wake-word çerçevesidir. Sentetik ses verisiyle kendi özel uyanma kelimeni (örneğin "Hey Jarvis") eğitmene ve sürekli dinleme modunda sistemi sıfır API maliyetiyle tetiklemene olanak tanır.

---

## 3. Android ↔ Windows Çift Yönlü Köprü ve Mobil Ajanlar

### 3.1. Mobile MCP (mobile-next)
- **GitHub:** https://github.com/mobile-next/mobile-mcp
- **Odak:** MCP Protokolü ile Gerçek Android Cihaz Kontrolü

Antigravity, Claude Code ve Gemini dahil tüm MCP uyumlu ajanların yerel ağdaki veya USB'ye bağlı gerçek Android telefonları doğrudan yönetmesini sağlayan açık kaynak MCP sunucusudur. Ajanın telefon ekranını görmesini, erişilebilirlik ağacını okumasını, dokunma/kaydırma/yazma yapmasını ve uygulama açmasını sağlar.

### 3.2. Mobilerun (Droidrun)
- **GitHub:** https://github.com/droidrun/mobilerun
- **Odak:** AI Ajanları İçin Açık Kaynak Mobil Otomasyon Çerçevesi

Yapay zeka ajanlarının gerçek Android telefonları yerel olarak veya bulut üzerinden kontrol etmesi için sıfırdan tasarlanmış bir geliştirici çerçevesidir. Python API, CLI ve MCP arayüzleri sayesinde Windows üzerindeki ana Jarvis ajanının doğrudan telefonunda karmaşık mobil görevleri yürütmesine imkan verir.

### 3.3. KDE Connect (Desktop & Android)
- **GitHub (Masaüstü):** https://github.com/kde/kdeconnect-kde
- **GitHub (Android):** https://github.com/kde/kdeconnect-android
- **Odak:** Çift Yönlü Cihaz Köprüsü ve Ağ Protokolü

Aynı Wi-Fi ağı üzerinde TLS şifrelemesiyle cihazlar arası çift yönlü haberleşme protokolü sunar. Telefondan bilgisayarda önceden tanımlı shell komutlarını tetikleme, Android bildirimlerini Windows'ta okuyup yanıtlama, ortak pano ve anlık dosya paylaşımı özellikleriyle özel bir Android ↔ Windows köprüsü yazarken ağ paketi (`NetworkPacket`) ve eklenti mimarisi açısından altın standart bir referanstır.

### 3.4. scrcpy (Genymobile)
- **GitHub:** https://github.com/genymobile/scrcpy
- **Odak:** Rootsuz Android Ekran/Ses Yansıtma ve Kontrol

USB veya kablosuz TCP/IP (ADB) üzerinden Android cihazın ekranını ve sesini minimum gecikmeyle Windows'a aktarır, bilgisayar klavye/faresiyle tam kontrol sağlar. Sanal ekran oluşturma (`--new-display`) özelliği sayesinde, telefonun ana ekranını meşgul etmeden arka planda bir ajanın Android uygulamalarını çalıştırması için güçlü bir altyapı sunar.

---

## 4. Kişisel Asistan Referans Mimarisi (Hafıza ve Yetenekler)

### 4.1. Leon AI
- **GitHub:** https://github.com/leon-ai/leon
- **Odak:** Modüler Kişisel AI Asistanı Çekirdeği

Kendi bilgisayarında çalışan, hem lokal hem uzak modelleri destekleyen açık kaynak kişisel asistan mimarisidir. Sürekli ajan döngüsü (act-observe-recover), araçları izole worker'larda eşzamanlı çalıştırma, aşamalı bağlam yönetimi ve çok katmanlı kalıcı hafıza (tercihler, günlük özetler, geçmiş konuşmalar) tasarımıyla kendi Jarvis sisteminin "beyin ve hafıza" katmanı için en olgun referanslardan biridir.

---

## Antigravity Ajanı İçin Birleştirme Mimarisi (Blueprint)

Bu belgeyi Antigravity içindeki kodlama ajanına verdiğinde, aşağıdaki 4 katmanlı mimariyi hedefleyerek projelerden ilgili parçaları birleştirmesini isteyebilirsin:

- **Ses ve İletişim Katmanı:** Windows tarafında sürekli dinleme için *openWakeWord* + *RealtimeSTT* (Faster-Whisper, RTX 3060) ve *RealtimeTTS*; Android telefondan Windows'taki Jarvis'e canlı sesli bağlanmak için *Pipecat* veya *LiveKit Agents* WebRTC köprüsü.
- **Beyin, Hafıza ve Orkestrasyon:** *Leon AI*'ın çok katmanlı hafıza ve araç izolasyonu yaklaşımını temel alan, basit işlerde lokal LLM (Ollama), karmaşık planlamalarda bulut API kullanan hibrit bir MCP orkestratörü.
- **Windows Tam Kontrol Katmanı:** Yönetici yetkili terminal, uygulama kurulum/kaldırma ve script yürütme için *Open Interpreter* mantığı; masaüstü arayüz kontrolü için *Microsoft UFO* (UIA/Win32) + görsel yedek olarak *OmniParser*.
- **Android Çift Yönlü Köprü:** Bilgisayardan telefona doğrudan uygulama/UI kontrolü için *Mobile MCP* veya *Mobilerun* (gerekirse *scrcpy* sanal ekranıyla); bildirim, pano, dosya ve telefondan PC'ye hızlı komut tetikleme için *KDE Connect* protokol mantığı.