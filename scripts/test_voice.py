"""Ses katmanı (STT, TTS, wake-word) donanım ve paket doğrulama scripti."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from voice.stt_service import STTService  # noqa: E402
from voice.tts_service import TTSService  # noqa: E402
from voice.wakeword import WakeWordListener  # noqa: E402


def main() -> int:
    parser = argparse.ArgumentParser(description="Gece Lena ses donanımı testi")
    parser.add_argument("--speak", default=None, help="İsteğe bağlı TTS test metni")
    args = parser.parse_args()

    stt = STTService()
    tts = TTSService()
    wake = WakeWordListener()

    report = {
        "stt": stt.get_status(),
        "tts": tts.get_status(),
        "wakeword": wake.get_status(),
    }
    if args.speak:
        report["speak_result"] = tts.speak(args.speak)

    print(json.dumps(report, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
