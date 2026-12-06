#!/usr/bin/env python3
"""Hand a voice-originated task to the ads bot via a signed webhook.

Usage: fb_ads_task.py "<task>" [call_id]
"""
from __future__ import annotations

import hashlib
import hmac
import json
import os
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path


def load_env() -> None:
    candidates = []
    if os.environ.get("HERMES_TOOLS_ENV"):
        candidates.append(Path(os.path.expanduser(os.environ["HERMES_TOOLS_ENV"])))
    here = Path(__file__).resolve().parent
    candidates.extend(
        [
            here / ".env",
            Path(os.path.expanduser(os.environ.get("HERMES_TOOLS_DIR", str(here)))) / ".env",
            Path(os.path.expanduser("~/.hermes/.env")),
        ]
    )
    seen: set[str] = set()
    for path in candidates:
        try:
            path = path.expanduser().resolve()
        except OSError:
            continue
        key = str(path)
        if key in seen or not path.is_file():
            continue
        seen.add(key)
        try:
            for line in path.read_text(encoding="utf-8").splitlines():
                line = line.strip()
                if not line or line.startswith("#") or "=" not in line:
                    continue
                k, v = line.split("=", 1)
                k, v = k.strip(), v.strip().strip('"').strip("'")
                if k and k not in os.environ:
                    os.environ[k] = v
        except OSError:
            continue


def main() -> int:
    if len(sys.argv) < 2 or not sys.argv[1].strip():
        print("Lỗi: thiếu nội dung việc cần giao.")
        return 2
    load_env()
    url = os.environ.get("HERMES_TASK_WEBHOOK_URL")
    sec = os.environ.get("HERMES_TASK_WEBHOOK_SECRET")
    if not url or not sec:
        print("Lỗi: chưa cấu hình webhook giao việc (HERMES_TASK_WEBHOOK_URL / HERMES_TASK_WEBHOOK_SECRET).")
        return 3
    body = json.dumps(
        {
            "task": sys.argv[1],
            "call_id": sys.argv[2] if len(sys.argv) > 2 else "",
            "source": "whatsapp-voice",
        },
        ensure_ascii=False,
    ).encode()
    t = str(int(time.time()))
    sig = hmac.new(sec.encode(), t.encode() + b"." + body, hashlib.sha256).hexdigest()
    req = urllib.request.Request(
        url,
        data=body,
        method="POST",
        headers={
            "Content-Type": "application/json",
            "X-Hermes-Signature": f"t={t},v1={sig}",
            "User-Agent": "hermes-fb-ads-task/1.0",
        },
    )
    try:
        with urllib.request.urlopen(req, timeout=20) as r:
            code = r.status
            if 200 <= code < 300:
                print(
                    f"Đã chuyển việc cho bot quảng cáo (HTTP {code}). Kết quả sẽ báo qua tin nhắn WhatsApp."
                )
                return 0
            print(f"Lỗi: webhook trả HTTP {code}.")
            return 1
    except urllib.error.HTTPError as e:
        print(f"Lỗi: webhook trả HTTP {e.code}.")
        return 1
    except Exception as e:
        print(f"Lỗi kết nối webhook: {type(e).__name__}.")
        return 1


if __name__ == "__main__":
    sys.exit(main())
