#!/usr/bin/env python3
"""Merge the WhatsApp / voice / security snippet into ~/.hermes/config.yaml.

Creates a timestamped backup first. Never prints secret values.
Reads owner number and group JID from the environment / tools .env.
"""
from __future__ import annotations

import os
import shutil
import sys
from datetime import datetime
from pathlib import Path

try:
    import yaml
except ImportError:
    sys.exit("Lỗi: cần PyYAML (pip install pyyaml).")


def load_env() -> None:
    candidates = []
    if os.environ.get("HERMES_TOOLS_ENV"):
        candidates.append(Path(os.path.expanduser(os.environ["HERMES_TOOLS_ENV"])))
    root = Path(__file__).resolve().parents[1]
    here_tools = Path(os.path.expanduser(os.environ.get("HERMES_TOOLS_DIR", "/home/box/hermes-tools")))
    candidates.extend(
        [
            here_tools / ".env",
            root / "scripts" / ".env",
            Path.home() / ".hermes" / ".env",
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
        for line in path.read_text(encoding="utf-8").splitlines():
            line = line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            k, v = line.split("=", 1)
            k, v = k.strip(), v.strip().strip('"').strip("'")
            if k and k not in os.environ:
                os.environ[k] = v


def main() -> int:
    load_env()
    cfg_path = Path(os.path.expanduser(os.environ.get("HERMES_CONFIG", "~/.hermes/config.yaml")))
    if not cfg_path.is_file():
        print(f"Lỗi: không thấy {cfg_path}. Cài Hermes Agent trước.", file=sys.stderr)
        return 1
    owner = (os.environ.get("HERMES_OWNER_NUMBER") or "").strip()
    group = (os.environ.get("HERMES_GROUP_JID") or "").strip()
    if owner and not owner.startswith("+"):
        owner_fmt = "+" + owner
    else:
        owner_fmt = owner

    voice_file = Path(__file__).resolve().parents[1] / "config" / "voice_instructions.example.txt"
    voice = voice_file.read_text(encoding="utf-8").strip() if voice_file.is_file() else ""

    backup = cfg_path.with_name(
        cfg_path.name + ".bak-" + datetime.now().strftime("%Y%m%d-%H%M%S")
    )
    shutil.copy2(cfg_path, backup)
    data = yaml.safe_load(cfg_path.read_text(encoding="utf-8")) or {}

    plugins = data.setdefault("plugins", {})
    enabled = list(plugins.get("enabled") or [])
    if "hermes-whatsapp-voice" not in enabled:
        enabled.append("hermes-whatsapp-voice")
    plugins["enabled"] = enabled
    entries = plugins.setdefault("entries", {})
    entry = entries.setdefault("hermes-whatsapp-voice", {})
    settings = entry.setdefault("settings", {})
    if owner_fmt:
        settings["owner_number"] = owner_fmt
    settings.setdefault("speech_language", "vi-VN")
    settings.setdefault("languages", "vi-VN, en-US")
    settings.setdefault("pause_before_reply_ms", 350)
    if voice and not settings.get("voice_instructions"):
        settings["voice_instructions"] = voice

    wa = data.setdefault("whatsapp", {})
    wa.setdefault("unauthorized_dm_behavior", "ignore")
    wa["group_policy"] = "allowlist"
    allow = list(wa.get("group_allow_from") or [])
    if group and group not in allow:
        allow.append(group)
    wa["group_allow_from"] = allow

    sec = data.setdefault("security", {})
    ranges = list(sec.get("fake_ip_ranges") or [])
    if "198.18.0.0/15" not in ranges:
        ranges.append("198.18.0.0/15")
    sec["fake_ip_ranges"] = ranges

    cfg_path.write_text(
        yaml.safe_dump(data, sort_keys=False, allow_unicode=True, width=1000),
        encoding="utf-8",
    )
    os.chmod(cfg_path, 0o600)
    print(f"Updated {cfg_path}")
    print(f"Backup: {backup}")
    print("Merged: plugins.hermes-whatsapp-voice, whatsapp.group_policy=allowlist, security.fake_ip_ranges.")
    print("Restart gateway + sidecar after this change.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
