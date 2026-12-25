"""Yerel Git depolarından proje özeti ve diff bilgisi çıkaran yardımcı modül."""

from __future__ import annotations

import subprocess
from pathlib import Path
from typing import Any


class ProjectTracker:
    """Belirtilen yerel Git deposunun son commit, branch ve değişiklik özetini üretir."""

    def __init__(self, timeout: int = 15) -> None:
        self.timeout = max(3, int(timeout))

    def _run_git(self, repo_path: Path, args: list[str]) -> tuple[int, str, str]:
        try:
            proc = subprocess.run(
                ["git", "-C", str(repo_path), *args],
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
                timeout=self.timeout,
            )
            return proc.returncode, proc.stdout.strip(), proc.stderr.strip()
        except FileNotFoundError:
            return 127, "", "Sistemde git komutu bulunamadı."
        except subprocess.TimeoutExpired:
            return 124, "", "Git komutu zaman aşımına uğradı."
        except Exception as exc:
            return 1, "", str(exc)

    def get_git_summary(
        self,
        repo_path: str | Path,
        commit_limit: int = 10,
        max_diff_chars: int = 2000,
    ) -> dict[str, Any]:
        """Yerel Git deposu için özet bilgi sözlüğü döndürür."""
        target = Path(repo_path).expanduser().resolve()
        if not target.exists():
            return {
                "ok": False,
                "repo_path": str(target),
                "error": f"Klasör bulunamadı: {target}",
            }

        rc, root_out, root_err = self._run_git(target, ["rev-parse", "--show-toplevel"])
        if rc != 0:
            return {
                "ok": False,
                "repo_path": str(target),
                "error": root_err or "Belirtilen klasör bir Git deposu değil.",
            }

        repo_root = Path(root_out).resolve()
        rc_branch, branch_out, _ = self._run_git(repo_root, ["branch", "--show-current"])
        branch = branch_out if (rc_branch == 0 and branch_out) else "HEAD"
        if branch == "HEAD":
            rc_sha, sha_out, _ = self._run_git(repo_root, ["rev-parse", "--short", "HEAD"])
            if rc_sha == 0 and sha_out:
                branch = f"detached@{sha_out}"

        # Son commitler
        safe_limit = max(1, min(int(commit_limit), 50))
        fmt = "%h%x1f%an%x1f%aI%x1f%s"
        rc_log, log_out, _ = self._run_git(
            repo_root,
            ["log", f"-n{safe_limit}", f"--pretty=format:{fmt}"],
        )
        recent_commits: list[dict[str, str]] = []
        if rc_log == 0 and log_out:
            for line in log_out.splitlines():
                parts = line.split("\x1f")
                if len(parts) == 4:
                    recent_commits.append(
                        {
                            "hash": parts[0],
                            "author": parts[1],
                            "date": parts[2],
                            "subject": parts[3],
                        }
                    )

        # Çalışma ağacı durumu
        _, status_out, _ = self._run_git(repo_root, ["status", "--porcelain"])
        changed_files: list[dict[str, str]] = []
        untracked_count = 0
        staged_count = 0
        modified_count = 0
        if status_out:
            for line in status_out.splitlines():
                if len(line) < 4:
                    continue
                code = line[:2]
                file_path = line[3:].strip()
                changed_files.append({"status": code.strip() or code, "path": file_path})
                if code == "??":
                    untracked_count += 1
                else:
                    if code[0] != " ":
                        staged_count += 1
                    if code[1] != " ":
                        modified_count += 1

        # Kısa diff özeti
        _, diff_stat, _ = self._run_git(repo_root, ["diff", "--stat"])
        _, staged_stat, _ = self._run_git(repo_root, ["diff", "--cached", "--stat"])
        combined_stat = "\n".join(part for part in (staged_stat, diff_stat) if part).strip()

        _, diff_text, _ = self._run_git(repo_root, ["diff", "--no-color"])
        if len(diff_text) > max_diff_chars:
            diff_preview = diff_text[:max_diff_chars].rstrip() + "\n... (kısaltıldı)"
        else:
            diff_preview = diff_text

        rc_rem, remote_url, _ = self._run_git(repo_root, ["remote", "get-url", "origin"])

        return {
            "ok": True,
            "repo_name": repo_root.name,
            "repo_path": str(repo_root),
            "branch": branch,
            "remote_url": remote_url if rc_rem == 0 else None,
            "is_dirty": bool(changed_files),
            "changed_files": changed_files,
            "untracked_count": untracked_count,
            "staged_count": staged_count,
            "modified_count": modified_count,
            "recent_commits": recent_commits,
            "diff_stat": combined_stat,
            "diff_preview": diff_preview,
        }
