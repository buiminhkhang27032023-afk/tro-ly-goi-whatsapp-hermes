#!/usr/bin/env python3
"""Scan Drive links from a WhatsApp group and maintain a video post ledger.

Inbound group text that Hermes accepted is in ~/.hermes/state.db
(tables sessions + messages). This script cannot list Google Drive folders;
a routine with the Drive connector should list a folder, then call `add`.

Usage:
  scan_group_videos.py scan
      Print JSON of Drive links found in the group (deduped) and record them
      in the ledger. Highlights links not previously stored.

  scan_group_videos.py add '<json of files>'
  scan_group_videos.py add @/path/to/files.json
  scan_group_videos.py add -   # stdin
      Merge Drive file objects into the ledger as pending (existing statuses
      are kept). Accepts a list, or {"files": [...]}. Optional flags:
        --folder-id ID   --folder-url URL

  scan_group_videos.py pick [N]
      Print the next pending videos in natural EP order and mark them
      assigned with today's date (Asia/Bangkok). Counts videos already
      given assigned_date=today (any status) so a second pick the same
      day only fills the remainder up to N (default 3).

  scan_group_videos.py mark <file_id> posted|failed|pending [note...]
      Update one video's status.

  scan_group_videos.py status
      Print ledger counts and the video list.
"""
from __future__ import annotations

import argparse
import fcntl
import json
import os
import re
import sqlite3
import sys
import tempfile
from datetime import datetime, timezone, timedelta
from pathlib import Path
from typing import Any
from urllib.parse import parse_qs, urlparse, unquote

ICT = timezone(timedelta(hours=7))


def _load_tools_env() -> None:
    """Load KEY=VALUE from tools .env files without overriding existing env."""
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


_load_tools_env()


def _require_group_jid() -> str:
    jid = (os.environ.get("HERMES_GROUP_JID") or "").strip()
    if not jid:
        raise SystemExit("Lỗi: chưa đặt biến môi trường HERMES_GROUP_JID.")
    return jid


def _default_data_dir() -> Path:
    return Path(os.path.expanduser(os.environ.get("HERMES_TOOLS_DATA", "/home/box/hermes-tools-data")))


def _default_log_dir() -> Path:
    return Path(os.path.expanduser(os.environ.get("HERMES_VOICE_LOG_DIR", "/workspace/hermes-voice")))


GROUP_JID = os.environ.get("HERMES_GROUP_JID", "").strip()
STATE_DB = Path(os.environ.get("HERMES_STATE_DB", os.path.expanduser("~/.hermes/state.db")))
LEDGER_PATH = Path(
    os.environ.get("VIDEO_POST_LEDGER")
    or str(_default_data_dir() / "video_post_ledger.json")
)
AGENT_LOG = Path(os.path.expanduser("~/.hermes/logs/agent.log"))
GATEWAY_LOG = _default_log_dir() / "gateway.log"
GATEWAY_LOG_ALT = Path(os.path.expanduser("~/.hermes/logs/gateway.log"))

DRIVE_URL_RE = re.compile(
    r"""https?://(?:(?:drive|docs)\.google\.com)[^\s<>"'\)\]]+""",
    re.I,
)
EP_RE = re.compile(r"(?i)\bEP\s*0*(\d+)\b")
STATUSES = ("pending", "assigned", "posted", "failed")


def now_ict() -> datetime:
    return datetime.now(ICT)


def iso(dt: datetime | None = None) -> str:
    if dt is None:
        dt = now_ict()
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=ICT)
    return dt.isoformat(timespec="seconds")


def today_ict() -> str:
    return now_ict().date().isoformat()


def ts_to_iso(ts: float | int | str) -> str:
    try:
        return datetime.fromtimestamp(float(ts), tz=ICT).isoformat(timespec="seconds")
    except (TypeError, ValueError, OSError):
        return str(ts)


# ---------- Drive URL parsing ----------

def clean_url(url: str) -> str:
    url = unquote(url).rstrip(".,;:!?)\"]}'")
    # strip common trailing punctuation / WhatsApp formatting
    return url.split("&usp=")[0].split("?usp=")[0]


def parse_drive_url(url: str) -> dict[str, str] | None:
    raw = clean_url(url.strip())
    if not raw.lower().startswith("http"):
        return None
    try:
        p = urlparse(raw)
    except Exception:
        return None
    host = (p.netloc or "").lower()
    if "drive.google.com" not in host and "docs.google.com" not in host:
        return None
    path = p.path or ""
    qs = parse_qs(p.query)

    folder = re.search(r"/folders/([A-Za-z0-9_-]+)", path)
    if folder:
        did = folder.group(1)
        return {
            "url": f"https://drive.google.com/drive/folders/{did}",
            "kind": "folder",
            "drive_id": did,
        }
    file_m = re.search(r"/file/d/([A-Za-z0-9_-]+)", path)
    if file_m:
        did = file_m.group(1)
        return {
            "url": f"https://drive.google.com/file/d/{did}/view",
            "kind": "file",
            "drive_id": did,
        }
    open_m = re.search(r"/open/?$", path)
    did = (qs.get("id") or [None])[0]
    if did and (open_m or "id" in qs):
        # open?id= can be file or folder; treat as file unless /folders already matched
        kind = "folder" if "folders" in path else "file"
        if kind == "folder":
            canon = f"https://drive.google.com/drive/folders/{did}"
        else:
            canon = f"https://drive.google.com/file/d/{did}/view"
        return {"url": canon, "kind": kind, "drive_id": did}
    uc = re.search(r"/uc/?$", path) or "uc?id=" in raw
    if did and uc:
        return {
            "url": f"https://drive.google.com/file/d/{did}/view",
            "kind": "file",
            "drive_id": did,
        }
    return None


def extract_drive_links(text: str) -> list[dict[str, str]]:
    if not text:
        return []
    found: list[dict[str, str]] = []
    seen: set[str] = set()
    for m in DRIVE_URL_RE.finditer(text):
        parsed = parse_drive_url(m.group(0))
        if not parsed:
            continue
        key = parsed["kind"] + ":" + parsed["drive_id"]
        if key in seen:
            continue
        seen.add(key)
        found.append(parsed)
    return found


# ---------- Ledger I/O ----------

def empty_ledger() -> dict[str, Any]:
    return {
        "updated_at": iso(),
        "group_jid": GROUP_JID,
        "links": [],
        "videos": [],
    }


def load_ledger() -> dict[str, Any]:
    if not LEDGER_PATH.exists():
        return empty_ledger()
    try:
        data = json.loads(LEDGER_PATH.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, OSError) as e:
        raise SystemExit(f"Không đọc được ledger {LEDGER_PATH}: {e}")
    if not isinstance(data, dict):
        raise SystemExit(f"Ledger không phải object JSON: {LEDGER_PATH}")
    data.setdefault("group_jid", GROUP_JID)
    data.setdefault("links", [])
    data.setdefault("videos", [])
    return data


def atomic_write(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(prefix=".ledger.", suffix=".tmp", dir=str(path.parent))
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            f.write(text)
            f.flush()
            os.fsync(f.fileno())
        os.replace(tmp, path)
    except Exception:
        try:
            os.unlink(tmp)
        except OSError:
            pass
        raise


def save_ledger(ledger: dict[str, Any]) -> None:
    ledger["updated_at"] = iso()
    ledger["group_jid"] = ledger.get("group_jid") or GROUP_JID
    atomic_write(LEDGER_PATH, json.dumps(ledger, ensure_ascii=False, indent=2) + "\n")


class LedgerLock:
    def __init__(self) -> None:
        self.path = LEDGER_PATH.with_suffix(LEDGER_PATH.suffix + ".lock")
        self.fd: int | None = None

    def __enter__(self) -> "LedgerLock":
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.fd = os.open(str(self.path), os.O_CREAT | os.O_RDWR, 0o644)
        fcntl.flock(self.fd, fcntl.LOCK_EX)
        return self

    def __exit__(self, *exc: object) -> None:
        if self.fd is not None:
            fcntl.flock(self.fd, fcntl.LOCK_UN)
            os.close(self.fd)
            self.fd = None


# ---------- Scan sources ----------

def query_state_db(group_jid: str) -> list[dict[str, Any]]:
    if not STATE_DB.exists():
        return []
    uri = f"file:{STATE_DB}?mode=ro"
    con = sqlite3.connect(uri, uri=True, timeout=10)
    con.row_factory = sqlite3.Row
    try:
        rows = con.execute(
            """
            SELECT m.id, m.session_id, m.role, m.timestamp, m.content,
                   m.platform_message_id, s.chat_id, s.session_key,
                   s.origin_json, s.display_name
            FROM messages m
            JOIN sessions s ON s.id = m.session_id
            WHERE s.source = 'whatsapp'
              AND s.chat_type = 'group'
              AND s.chat_id = ?
              AND m.role = 'user'
            ORDER BY m.timestamp, m.id
            """,
            (group_jid,),
        ).fetchall()
    finally:
        con.close()

    hits: list[dict[str, Any]] = []
    for r in rows:
        text = r["content"] or ""
        sender = None
        try:
            origin = json.loads(r["origin_json"] or "{}")
            sender = origin.get("user_id") or origin.get("user_name")
        except (json.JSONDecodeError, TypeError):
            origin = {}
        for link in extract_drive_links(text):
            hits.append(
                {
                    **link,
                    "first_seen": ts_to_iso(r["timestamp"]),
                    "platform_message_id": r["platform_message_id"],
                    "session_id": r["session_id"],
                    "message_id": r["id"],
                    "sender": sender,
                    "source": "state.db",
                    "raw": text.strip()[:300],
                }
            )
    return hits


def _iter_log_lines(path: Path):
    if not path.exists():
        return
    try:
        with path.open("r", encoding="utf-8", errors="replace") as f:
            for line in f:
                yield line
    except OSError:
        return


def query_logs(group_jid: str) -> list[dict[str, Any]]:
    """Fallback: agent/gateway logs may mention a Drive URL with the group JID."""
    hits: list[dict[str, Any]] = []
    short_jid = group_jid.split("@")[0]
    ts_re = re.compile(r"^(\d{4}-\d{2}-\d{2} \d{2}:\d{2}:\d{2})")
    for path in (AGENT_LOG, GATEWAY_LOG, GATEWAY_LOG_ALT):
        for line in _iter_log_lines(path) or []:
            if short_jid not in line and group_jid not in line:
                if "drive.google.com" not in line and "docs.google.com" not in line:
                    continue
                # Only keep log lines that are clearly about this group, or
                # conversation-turn lines that already went into state.db.
                if "whatsapp:group:" + group_jid not in line and f"chat={group_jid}" not in line:
                    continue
            if "drive.google.com" not in line and "docs.google.com" not in line:
                continue
            ts = None
            m = ts_re.search(line)
            if m:
                try:
                    ts = datetime.strptime(m.group(1), "%Y-%m-%d %H:%M:%S").replace(tzinfo=ICT).isoformat(timespec="seconds")
                except ValueError:
                    ts = m.group(1)
            for link in extract_drive_links(line):
                hits.append(
                    {
                        **link,
                        "first_seen": ts,
                        "platform_message_id": None,
                        "session_id": None,
                        "message_id": None,
                        "sender": None,
                        "source": str(path),
                        "raw": None,
                    }
                )
    return hits


def dedup_links(items: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Keep earliest occurrence per kind:id. Prefer state.db over logs."""
    rank = {"state.db": 0}
    best: dict[str, dict[str, Any]] = {}
    order: list[str] = []
    for it in items:
        key = f"{it['kind']}:{it['drive_id']}"
        if key not in best:
            best[key] = it
            order.append(key)
            continue
        cur = best[key]
        # Prefer a source with a message id / earlier timestamp / state.db
        cur_rank = rank.get(cur.get("source") or "", 1)
        new_rank = rank.get(it.get("source") or "", 1)
        cur_seen = cur.get("first_seen") or "9999"
        new_seen = it.get("first_seen") or "9999"
        better = False
        if new_rank < cur_rank:
            better = True
        elif new_rank == cur_rank and new_seen < cur_seen:
            better = True
        if better:
            # keep earliest first_seen even when replacing for source quality
            if cur_seen < (it.get("first_seen") or cur_seen):
                it = dict(it)
                it["first_seen"] = cur.get("first_seen")
            best[key] = it
    return [best[k] for k in order]


def merge_links_into_ledger(ledger: dict[str, Any], links: list[dict[str, Any]]) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    existing = {f"{x.get('kind')}:{x.get('drive_id')}" for x in ledger.get("links") or []}
    new_links: list[dict[str, Any]] = []
    already: list[dict[str, Any]] = []
    keep_fields = (
        "url",
        "kind",
        "drive_id",
        "first_seen",
        "platform_message_id",
        "session_id",
        "sender",
        "source",
    )
    for link in links:
        slim = {k: link.get(k) for k in keep_fields}
        key = f"{slim['kind']}:{slim['drive_id']}"
        if key in existing:
            already.append(slim)
            continue
        ledger.setdefault("links", []).append(slim)
        existing.add(key)
        new_links.append(slim)
    return new_links, already


# ---------- Videos / EP order ----------

def ep_key(name: str) -> tuple[int, int, str]:
    """Sort key: numbered EPs first (by number), then untitled clips by name."""
    m = EP_RE.search(name or "")
    if m:
        return (0, int(m.group(1)), name.lower())
    return (1, 0, (name or "").lower())


def video_index(ledger: dict[str, Any]) -> dict[str, dict[str, Any]]:
    return {v["id"]: v for v in ledger.get("videos") or [] if v.get("id")}


def cmd_scan(args: argparse.Namespace) -> int:
    group_jid = _require_group_jid()
    with LedgerLock():
        db_hits = query_state_db(group_jid)
        log_hits = query_logs(group_jid)
        links = dedup_links(db_hits + log_hits)
        ledger = load_ledger()
        new_links, already = merge_links_into_ledger(ledger, links)
        ledger["group_jid"] = group_jid
        save_ledger(ledger)
        out = {
            "group_jid": group_jid,
            "scanned_at": iso(),
            "state_db": str(STATE_DB),
            "ledger": str(LEDGER_PATH),
            "counts": {
                "from_state_db": len(db_hits),
                "from_logs": len(log_hits),
                "unique_links": len(links),
                "new": len(new_links),
                "already_known": len(already),
            },
            "links": links,
            "new_links": new_links,
        }
        print(json.dumps(out, ensure_ascii=False, indent=2))
        return 0


def _load_add_payload(raw: str) -> Any:
    text = raw
    if raw == "-":
        text = sys.stdin.read()
    elif raw.startswith("@"):
        text = Path(raw[1:]).read_text(encoding="utf-8")
    elif Path(raw).is_file() and not raw.strip().startswith("{") and not raw.strip().startswith("["):
        text = Path(raw).read_text(encoding="utf-8")
    return json.loads(text)


def normalize_file(item: dict[str, Any], folder_id: str | None, folder_url: str | None) -> dict[str, Any]:
    fid = item.get("id") or item.get("file_id") or item.get("drive_id") or item.get("driveFileId")
    if not fid:
        raise ValueError(f"File object thiếu id: {item!r}"[:200])
    name = item.get("name") or item.get("title") or fid
    folder = (
        folder_id
        or item.get("folder_id")
        or item.get("folderId")
        or item.get("folder")
        or (item.get("parents") or [None])[0]
    )
    if isinstance(folder, dict):
        folder = folder.get("id")
    url = item.get("webViewLink") or item.get("url") or f"https://drive.google.com/file/d/{fid}/view"
    size = item.get("size")
    try:
        size = int(size) if size is not None and str(size) != "" else None
    except (TypeError, ValueError):
        size = None
    furl = folder_url or item.get("folder_url") or item.get("folderUrl")
    if folder and not furl:
        furl = f"https://drive.google.com/drive/folders/{folder}"
    return {
        "id": fid,
        "name": name,
        "folder_id": folder,
        "folder_url": furl,
        "webViewLink": url,
        "mimeType": item.get("mimeType") or item.get("mime_type") or "video/mp4",
        "size": size,
        "status": "pending",
        "added_at": iso(),
        "assigned_at": None,
        "assigned_date": None,
        "posted_at": None,
        "failed_at": None,
        "notes": item.get("notes"),
        "post_urls": item.get("post_urls") or [],
    }


def cmd_add(args: argparse.Namespace) -> int:
    try:
        payload = _load_add_payload(args.json)
    except (json.JSONDecodeError, OSError) as e:
        print(f"Lỗi: không đọc được JSON: {e}", file=sys.stderr)
        return 2
    if isinstance(payload, dict) and "files" in payload:
        files = payload["files"]
        folder_id = args.folder_id or payload.get("folder_id") or payload.get("folderId")
        folder_url = args.folder_url or payload.get("folder_url")
    elif isinstance(payload, list):
        files = payload
        folder_id = args.folder_id
        folder_url = args.folder_url
    elif isinstance(payload, dict) and (payload.get("id") or payload.get("file_id")):
        files = [payload]
        folder_id = args.folder_id
        folder_url = args.folder_url
    else:
        print("Lỗi: JSON phải là list file, {files: [...]}, hoặc một object file.", file=sys.stderr)
        return 2

    added, updated, skipped = [], [], []
    with LedgerLock():
        ledger = load_ledger()
        index = video_index(ledger)
        for item in files:
            if not isinstance(item, dict):
                skipped.append({"error": "not an object", "item": item})
                continue
            try:
                rec = normalize_file(item, folder_id, folder_url)
            except ValueError as e:
                skipped.append({"error": str(e)})
                continue
            # skip non-video if mime is clearly not video and name isn't media-like
            mime = (rec.get("mimeType") or "").lower()
            if mime and not mime.startswith("video/") and not mime.endswith("octet-stream"):
                if not re.search(r"\.(mp4|mov|m4v|webm|mkv)$", rec["name"], re.I):
                    skipped.append({"id": rec["id"], "name": rec["name"], "reason": f"not a video ({mime})"})
                    continue
            existing = index.get(rec["id"])
            if existing is None:
                ledger.setdefault("videos", []).append(rec)
                index[rec["id"]] = rec
                added.append({"id": rec["id"], "name": rec["name"], "status": "pending"})
            else:
                # refresh metadata, keep status/dates
                for k in ("name", "folder_id", "folder_url", "webViewLink", "mimeType", "size"):
                    if rec.get(k) is not None:
                        existing[k] = rec[k]
                updated.append({"id": existing["id"], "name": existing["name"], "status": existing.get("status")})
        save_ledger(ledger)
    print(
        json.dumps(
            {
                "ledger": str(LEDGER_PATH),
                "added": added,
                "updated": updated,
                "skipped": skipped,
                "counts": {
                    "added": len(added),
                    "updated": len(updated),
                    "skipped": len(skipped),
                    "videos_total": len(load_ledger().get("videos") or []),
                },
            },
            ensure_ascii=False,
            indent=2,
        )
    )
    return 0


def cmd_pick(args: argparse.Namespace) -> int:
    n = args.n
    if n < 1:
        print("Lỗi: số video phải >= 1", file=sys.stderr)
        return 2
    with LedgerLock():
        ledger = load_ledger()
        videos = ledger.get("videos") or []
        day = today_ict()
        # Count anything already assigned today, any status, to avoid a second
        # daily pick (e.g. after a 17:00 run or a retry at 21:00).
        already = [v for v in videos if v.get("assigned_date") == day]
        need = max(0, n - len(already))
        pending = [v for v in videos if v.get("status") == "pending"]
        pending.sort(key=lambda v: ep_key(v.get("name") or ""))
        chosen = pending[:need]
        stamp = iso()
        for v in chosen:
            v["status"] = "assigned"
            v["assigned_at"] = stamp
            v["assigned_date"] = day
        save_ledger(ledger)
        today_videos = already + chosen
        print(
            json.dumps(
                {
                    "picked_at": stamp,
                    "assigned_date": day,
                    "requested": n,
                    "already_today": len(already),
                    "picked": len(chosen),
                    "remaining_pending": max(0, len(pending) - len(chosen)),
                    "videos": chosen,
                    "today_videos": today_videos,
                },
                ensure_ascii=False,
                indent=2,
            )
        )
        # Exit 0 when the daily quota is already filled, even if nothing new
        # was picked. Exit 1 only when we still needed videos and had none.
        if chosen or len(already) >= n or n == 0:
            return 0
        return 1


def cmd_mark(args: argparse.Namespace) -> int:
    file_id = args.file_id
    status = args.status
    note = " ".join(args.note).strip() or None
    if status not in STATUSES:
        print(f"Lỗi: status phải là một trong {STATUSES}", file=sys.stderr)
        return 2
    with LedgerLock():
        ledger = load_ledger()
        rec = video_index(ledger).get(file_id)
        if rec is None:
            print(f"Lỗi: không thấy file_id {file_id} trong ledger.", file=sys.stderr)
            return 1
        prev = rec.get("status")
        rec["status"] = status
        stamp = iso()
        if status == "posted":
            rec["posted_at"] = stamp
            rec["failed_at"] = None
        elif status == "failed":
            rec["failed_at"] = stamp
        elif status == "pending":
            rec["assigned_at"] = None
            rec["assigned_date"] = None
            rec["posted_at"] = None
            rec["failed_at"] = None
        if note:
            rec["notes"] = note
        save_ledger(ledger)
        print(
            json.dumps(
                {
                    "id": rec["id"],
                    "name": rec.get("name"),
                    "previous_status": prev,
                    "status": rec["status"],
                    "assigned_date": rec.get("assigned_date"),
                    "posted_at": rec.get("posted_at"),
                    "failed_at": rec.get("failed_at"),
                    "notes": rec.get("notes"),
                },
                ensure_ascii=False,
                indent=2,
            )
        )
        return 0


def cmd_status(_args: argparse.Namespace) -> int:
    ledger = load_ledger()
    videos = list(ledger.get("videos") or [])
    videos_sorted = sorted(videos, key=lambda v: ep_key(v.get("name") or ""))
    counts = {s: 0 for s in STATUSES}
    for v in videos:
        st = v.get("status") or "pending"
        counts[st] = counts.get(st, 0) + 1
    slim = [
        {
            "id": v.get("id"),
            "name": v.get("name"),
            "status": v.get("status"),
            "folder_id": v.get("folder_id"),
            "assigned_date": v.get("assigned_date"),
            "posted_at": v.get("posted_at"),
            "failed_at": v.get("failed_at"),
            "webViewLink": v.get("webViewLink"),
        }
        for v in videos_sorted
    ]
    print(
        json.dumps(
            {
                "ledger": str(LEDGER_PATH),
                "updated_at": ledger.get("updated_at"),
                "group_jid": ledger.get("group_jid"),
                "links": len(ledger.get("links") or []),
                "videos": len(videos),
                "counts": counts,
                "items": slim,
            },
            ensure_ascii=False,
            indent=2,
        )
    )
    return 0


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        description="Scan WhatsApp group Drive links and maintain the video post ledger."
    )
    sub = p.add_subparsers(dest="cmd", required=True)

    s = sub.add_parser("scan", help="Extract Drive links from the group; print JSON")
    s.set_defaults(func=cmd_scan)

    a = sub.add_parser("add", help="Merge Drive file JSON into the ledger")
    a.add_argument("json", help="JSON list/object, @file, path, or - for stdin")
    a.add_argument("--folder-id", default=None)
    a.add_argument("--folder-url", default=None)
    a.set_defaults(func=cmd_add)

    k = sub.add_parser("pick", help="Pick next N pending videos in EP order and mark assigned")
    k.add_argument("n", nargs="?", type=int, default=3)
    k.set_defaults(func=cmd_pick)

    m = sub.add_parser("mark", help="Mark a file posted|failed|pending")
    m.add_argument("file_id")
    m.add_argument("status", choices=STATUSES)
    m.add_argument("note", nargs="*")
    m.set_defaults(func=cmd_mark)

    t = sub.add_parser("status", help="Show ledger counts and list")
    t.set_defaults(func=cmd_status)
    return p


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    sys.exit(main())
