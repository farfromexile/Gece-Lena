"""Ttec / Tuya akıllı ampul yerel bağlantı doğrulama scripti."""

from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from integrations.tuya_light import TuyaLightClient  # noqa: E402


def main() -> int:
    parser = argparse.ArgumentParser(description="Gece Lena Tuya ışık testi")
    parser.add_argument("--power", choices=["on", "off"], default=None)
    parser.add_argument("--brightness", type=int, default=None)
    parser.add_argument("--color", type=str, default=None, help="r,g,b formatında (ör. 0,255,180)")
    args = parser.parse_args()

    client = TuyaLightClient(
        device_id=os.getenv("TUYA_DEVICE_ID", ""),
        ip=os.getenv("TUYA_IP", ""),
        local_key=os.getenv("TUYA_LOCAL_KEY", ""),
        version=float(os.getenv("TUYA_VERSION", "3.3")),
    )

    output = {"status": client.status()}
    if args.power is not None:
        output["power"] = client.set_power(args.power == "on")
    if args.brightness is not None:
        output["brightness"] = client.set_brightness(args.brightness)
    if args.color:
        parts = [int(p.strip()) for p in args.color.split(",")]
        if len(parts) == 3:
            output["color"] = client.set_color(*parts)

    print(json.dumps(output, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
