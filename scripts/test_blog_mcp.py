"""exile-blog MCP istemcisi ve taslak üretimi doğrulama scripti."""

from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from integrations.exile_blog_mcp import ExileBlogClient  # noqa: E402


def main() -> int:
    parser = argparse.ArgumentParser(description="Gece Lena exile-blog MCP testi")
    parser.add_argument("--repo", default=str(ROOT), help="Özet çıkarılacak Git deposu")
    parser.add_argument("--title", default=None, help="Opsiyonel yazı başlığı")
    args = parser.parse_args()

    client = ExileBlogClient(
        server_url=os.getenv("EXILE_BLOG_MCP_URL", "https://exilecyberlabs.com/blog/mcp"),
        token=os.getenv("EXILE_BLOG_MCP_TOKEN"),
    )
    draft = client.prepare_post_from_repo(repo_path=args.repo, title=args.title, publish=False)
    output = {
        "configured": client.is_configured(),
        "token_present": client.token is not None,
        "draft": draft,
    }
    print(json.dumps(output, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
