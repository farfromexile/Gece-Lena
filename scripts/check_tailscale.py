"""Tailscale kurulum ve bağlantı doğrulama scripti."""

from __future__ import annotations

import json
import shutil
import subprocess
import sys
from typing import Any


def check_tailscale() -> dict[str, Any]:
    cli = shutil.which("tailscale")
    if not cli:
        return {
            "ok": False,
            "installed": False,
            "message": (
                "Tailscale kurulu değil veya PATH üzerinde bulunamadı. "
                "Kurmak için: winget install Tailscale.Tailscale"
            ),
        }

    result: dict[str, Any] = {"ok": True, "installed": True, "cli": cli}
    try:
        ip_proc = subprocess.run(
            [cli, "ip", "-4"],
            capture_output=True,
            text=True,
            timeout=10,
        )
        result["ipv4"] = ip_proc.stdout.strip() if ip_proc.returncode == 0 else None

        status_proc = subprocess.run(
            [cli, "status", "--json"],
            capture_output=True,
            text=True,
            timeout=10,
        )
        if status_proc.returncode == 0 and status_proc.stdout.strip():
            data = json.loads(status_proc.stdout)
            result["backend_state"] = data.get("BackendState")
            self_node = data.get("Self") or {}
            result["hostname"] = self_node.get("HostName")
            result["dns_name"] = self_node.get("DNSName")
            result["online"] = self_node.get("Online")
            result["peer_count"] = len(data.get("Peer") or {})
        else:
            result["ok"] = False
            result["message"] = status_proc.stderr.strip() or "Tailscale durumu alınamadı."
            return result
        result["message"] = f"Tailscale durumu: {result.get('backend_state')}"
    except Exception as exc:
        result["ok"] = False
        result["error"] = str(exc)
        result["message"] = f"Tailscale kontrolü sırasında hata: {exc}"
    return result


def main() -> int:
    info = check_tailscale()
    print(json.dumps(info, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
