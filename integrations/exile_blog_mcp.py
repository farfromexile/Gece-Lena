"""Exile CyberLabs blog MCP istemcisi.

Git deposundaki son değişikliklerden otomatik Markdown taslağı üretir ve
istenirse `exile-blog` MCP uç noktasına JSON-RPC çağrısı ile gönderir.
"""

from __future__ import annotations

import shutil
import subprocess
from pathlib import Path
from typing import Any

try:
    import httpx
except ImportError:  # pragma: no cover - opsiyonel bağımlılık
    httpx = None  # type: ignore[assignment]


class ExileBlogClient:
    """`exile-blog` MCP sunucusu ile taslak hazırlama ve yayınlama istemcisi."""

    def __init__(
        self,
        server_url: str = "https://exilecyberlabs.com/blog/mcp",
        token: str | None = None,
    ) -> None:
        self.server_url = (server_url or "https://exilecyberlabs.com/blog/mcp").strip()
        self.token = token.strip() if isinstance(token, str) and token.strip() else None

    def is_configured(self) -> bool:
        """Sunucu adresinin geçerli olup olmadığını kontrol eder."""
        return bool(self.server_url.startswith(("http://", "https://")))

    @staticmethod
    def _run_git(repo_path: Path, args: list[str]) -> tuple[bool, str]:
        if shutil.which("git") is None:
            return False, "git bulunamadı"
        try:
            proc = subprocess.run(
                ["git", "-C", str(repo_path), *args],
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
                timeout=15,
            )
            if proc.returncode != 0:
                return False, (proc.stderr or proc.stdout).strip()
            return True, proc.stdout.strip()
        except Exception as exc:
            return False, str(exc)

    def prepare_post_from_repo(
        self,
        repo_path: str,
        title: str | None = None,
        publish: bool = False,
    ) -> dict[str, Any]:
        """Yerel proje/Git deposundan blog yazısı taslağı oluşturur."""
        path = Path(repo_path).expanduser().resolve()
        if not path.exists() or not path.is_dir():
            return {
                "ok": False,
                "error": "repo_not_found",
                "repo_path": str(path),
                "message": f"Belirtilen proje klasörü bulunamadı: {path}",
            }

        ok_branch, branch = self._run_git(path, ["rev-parse", "--abbrev-ref", "HEAD"])
        ok_log, commits_raw = self._run_git(path, ["log", "-n", "10", "--oneline"])
        ok_status, status_raw = self._run_git(path, ["status", "--short"])

        commits = [line.strip() for line in commits_raw.splitlines() if line.strip()] if ok_log else []
        changed_files = [line.strip() for line in status_raw.splitlines() if line.strip()] if ok_status else []

        post_title = (title or f"{path.name} — Geliştirme Güncellemesi").strip()
        lines = [
            f"# {post_title}",
            "",
            f"**Proje:** `{path.name}`  ",
            f"**Dal (Branch):** `{branch if ok_branch else 'bilinmiyor'}`",
            "",
            "## Son Commitler",
            "",
        ]
        if commits:
            lines.extend(f"- `{item}`" for item in commits)
        else:
            lines.append("- Henüz commit kaydı bulunamadı veya Git deposu değil.")

        lines.extend(["", "## Değişen Dosyalar", ""])
        if changed_files:
            lines.extend(f"- `{item}`" for item in changed_files[:30])
        else:
            lines.append("- Çalışma dizini temiz.")

        body = "\n".join(lines) + "\n"
        draft = {
            "ok": True,
            "published": False,
            "repo_path": str(path),
            "branch": branch if ok_branch else None,
            "title": post_title,
            "body": body,
            "commit_count": len(commits),
            "changed_count": len(changed_files),
            "message": "Blog yazısı taslağı Git özetinden hazırlandı.",
        }

        if publish:
            pub_result = self.publish_post(
                title=post_title,
                body=body,
                category="devlog",
                publish=True,
            )
            draft["publish_result"] = pub_result
            draft["published"] = bool(pub_result.get("ok"))
            draft["ok"] = bool(pub_result.get("ok"))
            draft["message"] = pub_result.get("message", draft["message"])
        return draft

    def publish_post(
        self,
        title: str,
        body: str,
        category: str | None = None,
        publish: bool = False,
    ) -> dict[str, Any]:
        """Blog yazısını taslak olarak tutar veya `exile-blog` MCP üzerinden yayınlar."""
        clean_title = (title or "").strip()
        clean_body = (body or "").strip()
        if not clean_title or not clean_body:
            return {
                "ok": False,
                "error": "invalid_post",
                "message": "Blog başlığı ve içeriği boş olamaz.",
            }

        if not publish:
            return {
                "ok": True,
                "published": False,
                "mode": "draft",
                "server_url": self.server_url,
                "title": clean_title,
                "category": category or "genel",
                "body_preview": clean_body[:400],
                "message": "Yazı taslak olarak hazırlandı (publish=False).",
            }

        if not self.is_configured():
            return {
                "ok": False,
                "error": "blog_mcp_not_configured",
                "message": "Exile Blog MCP sunucu URL'si geçersiz veya eksik.",
            }

        if not self.token:
            return {
                "ok": False,
                "configured": False,
                "error": "blog_mcp_token_missing",
                "message": (
                    "exile-blog MCP yayınlama için OAuth/Bearer token eksik "
                    "(EXILE_BLOG_MCP_TOKEN). Yazı yayınlanmadı."
                ),
            }

        if httpx is None:
            return {
                "ok": False,
                "error": "httpx_not_installed",
                "message": (
                    "MCP HTTP çağrısı için 'httpx' paketi kurulu değil. "
                    "Kurmak için: pip install httpx"
                ),
            }

        payload = {
            "jsonrpc": "2.0",
            "id": 1,
            "method": "tools/call",
            "params": {
                "name": "create_post",
                "arguments": {
                    "title": clean_title,
                    "content": clean_body,
                    "category": category or "devlog",
                    "status": "published",
                },
            },
        }
        headers = {
            "Authorization": f"Bearer {self.token}",
            "Content-Type": "application/json",
            "Accept": "application/json, text/event-stream",
        }
        try:
            resp = httpx.post(self.server_url, json=payload, headers=headers, timeout=30.0)
            if resp.status_code >= 400:
                return {
                    "ok": False,
                    "published": False,
                    "status_code": resp.status_code,
                    "error": "blog_mcp_http_error",
                    "detail": resp.text[:500],
                    "message": f"exile-blog MCP HTTP hatası ({resp.status_code}).",
                }
            data = resp.json() if "application/json" in resp.headers.get("content-type", "") else resp.text
            return {
                "ok": True,
                "published": True,
                "server_url": self.server_url,
                "title": clean_title,
                "response": data,
                "message": f"Yazı exile-blog MCP üzerinden gönderildi: {clean_title}",
            }
        except Exception as exc:
            return {
                "ok": False,
                "published": False,
                "error": "blog_mcp_error",
                "detail": str(exc),
                "message": f"exile-blog MCP bağlantısında hata oluştu: {exc}",
            }
