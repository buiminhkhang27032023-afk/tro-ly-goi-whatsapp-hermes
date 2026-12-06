#!/usr/bin/env python3
"""Summarize Facebook ads (read-only) from a daily TSV snapshot and/or a local sheet export.

Sources (override with env):
  FB_ADS_TSV_DIR      directory of rows_YYYY-MM-DD.tsv
  FB_ADS_SHEET_XLSX   workbook export
  FB_ADS_ACCOUNT_MAP  JSON object mapping account_id -> short label

Usage: fb_ads_status.py [YYYY-MM-DD]
"""
from __future__ import annotations

import collections
import datetime
import glob
import json
import os
import re
import sys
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


def load_account_map() -> dict[str, str]:
    path = os.environ.get("FB_ADS_ACCOUNT_MAP")
    if path:
        p = Path(os.path.expanduser(path))
        if p.is_file():
            data = json.loads(p.read_text(encoding="utf-8"))
            return {str(k): str(v) for k, v in data.items()}
    raw = os.environ.get("FB_ADS_ACCOUNT_MAP_JSON")
    if raw:
        data = json.loads(raw)
        return {str(k): str(v) for k, v in data.items()}
    return {}


def num(s):
    if s is None:
        return None
    s = str(s).strip()
    if not s or s.startswith("không"):
        return None
    m = re.match(r"^-?[\d.,]+", s)
    if not m:
        return None
    t = m.group(0).replace(".", "").replace(",", ".")
    try:
        return float(t)
    except ValueError:
        return None


def k(v):
    return "?" if v is None else f"{v:,.0f}đ".replace(",", ".")


def load_tsv(path, acc):
    rows = []
    with open(path, encoding="utf-8") as f:
        hdr = f.readline().rstrip("\n").split("\t")
        for line in f:
            p = line.rstrip("\n").split("\t")
            if len(p) < 8:
                continue
            d = dict(zip(hdr, p))
            rows.append(
                dict(
                    acc=acc.get(d["account_id"], d.get("account_label", d["account_id"])),
                    name=d["campaign_name"],
                    status=d["status"],
                    res=num(d["results"]) or 0,
                    spend=num(d["spend"]) or 0,
                    budget=d.get("daily_budget", ""),
                    cpm=num(d.get("cpm")),
                )
            )
    return rows


def load_xlsx_day(day, xlsx, acc):
    import openpyxl

    wb = openpyxl.load_workbook(xlsx, data_only=True, read_only=True)
    rows = []
    for r in wb["Chi tiết theo ngày"].iter_rows(min_row=2, values_only=True):
        if not r or not isinstance(r[0], datetime.datetime) or r[0].date() != day:
            continue
        if r[5] != "Tin nhắn":
            continue
        aid = str(int(r[1])) if r[1] else ""
        rows.append(
            dict(
                acc=acc.get(aid, str(r[1])),
                name=r[2],
                status=r[4],
                res=r[6] or 0,
                spend=r[9] or 0,
                budget=str(r[15] or ""),
                cpm=r[13],
            )
        )
    return rows


def sheet_days(xlsx, n=4):
    import openpyxl

    wb = openpyxl.load_workbook(xlsx, data_only=True, read_only=True)
    out = []
    for r in wb["Tổng theo ngày"].iter_rows(min_row=3, max_row=3 + n - 1, values_only=True):
        if isinstance(r[0], datetime.datetime):
            out.append(r)
    return out


def main() -> int:
    load_env()
    tsv_dir = os.path.expanduser(os.environ.get("FB_ADS_TSV_DIR", "/workspace/qc-chot"))
    xlsx = os.path.expanduser(
        os.environ.get("FB_ADS_SHEET_XLSX", "/home/box/hermes-tools-data/qc_sheet.xlsx")
    )
    acc = load_account_map()

    tsvs = sorted(glob.glob(f"{tsv_dir}/rows_20??-??-??.tsv"))
    days = {os.path.basename(p)[5:15]: p for p in tsvs}
    want = sys.argv[1] if len(sys.argv) > 1 else None
    have_x = os.path.exists(xlsx)
    xl_latest = None
    if have_x:
        try:
            sd = sheet_days(xlsx, 1)
            xl_latest = sd[0][0].date().isoformat() if sd else None
        except Exception:
            pass
    cands = list(days) + ([xl_latest] if xl_latest else [])
    day = want or (max(cands) if cands else None)
    if not day:
        print("Chưa có dữ liệu quảng cáo.")
        return 0
    d = datetime.date.fromisoformat(day)
    if day in days:
        rows = load_tsv(days[day], acc)
        src = "bot quảng cáo đọc từ Ads Manager"
        mt = datetime.datetime.fromtimestamp(os.path.getmtime(days[day]))
    elif have_x:
        rows = load_xlsx_day(d, xlsx, acc)
        src = "sheet kế toán quảng cáo"
        mt = datetime.datetime.fromtimestamp(os.path.getmtime(xlsx))
    else:
        print("Không có dữ liệu cho ngày", day)
        return 0
    today = datetime.date.today()
    print(f"SỐ LIỆU QC FACEBOOK NGÀY {d:%d/%m/%Y} (nguồn: {src}; cập nhật {mt:%H:%M %d/%m}).")
    if d < today:
        print(f"Lưu ý: đây là số cả ngày {d:%d/%m}, chưa có số liệu realtime của hôm nay {today:%d/%m}.")
    if not rows:
        print("Không có chiến dịch nào có chi tiêu.")
        return 0
    tot_s = sum(r["spend"] for r in rows)
    tot_m = sum(r["res"] for r in rows)
    print(
        f"TỔNG: chi {k(tot_s)}, {tot_m:.0f} tin nhắn, {k(tot_s/tot_m) if tot_m else 'chưa có tin'}/tin, {len(rows)} chiến dịch có chi."
    )
    by = collections.OrderedDict()
    for r in rows:
        by.setdefault(r["acc"], []).append(r)
    for a, rs in by.items():
        s = sum(x["spend"] for x in rs)
        m = sum(x["res"] for x in rs)
        print(f"- {a}: chi {k(s)}, {m:.0f} tin, {k(s/m) if m else 'chưa có tin'}/tin")
    on = [r for r in rows if "tắt" not in r["status"].lower()]
    off = [r for r in rows if "tắt" in r["status"].lower()]
    print("Đang chạy:")
    for r in sorted(on, key=lambda r: -r["spend"]):
        c = r["spend"] / r["res"] if r["res"] else None
        print(f"  {r['acc']} | {r['name']} | chi {k(r['spend'])} | {r['res']:.0f} tin | {k(c) if c else 'chưa có tin'}/tin")
    if off:
        print(
            "Đã tắt (có chi trong ngày): "
            + "; ".join(f"{r['acc']} {r['name']} ({k(r['spend'])}, {r['res']:.0f} tin)" for r in off)
        )
    flags = []
    for r in rows:
        c = r["spend"] / r["res"] if r["res"] else None
        if "tắt" in r["status"].lower():
            continue
        if r["res"] == 0 and r["spend"] >= 45000:
            flags.append(f"{r['name']} ({r['acc']}) chi {k(r['spend'])} mà 0 tin")
        elif c and c >= 40000:
            flags.append(f"{r['name']} ({r['acc']}) {k(c)}/tin đắt")
    cheap = sorted([r for r in rows if r["res"]], key=lambda r: r["spend"] / r["res"])[:2]
    if cheap:
        print("Rẻ nhất: " + "; ".join(f"{r['name']} ({r['acc']}) {k(r['spend']/r['res'])}/tin" for r in cheap))
    print("Cảnh báo: " + ("; ".join(flags) if flags else "không có camp đắt/chi nhiều mà 0 tin."))
    mdp = f"{tsv_dir}/totals_{day}.md"
    if os.path.exists(mdp):
        for line in open(mdp, encoding="utf-8"):
            if line.startswith("Banners:"):
                print(line.strip())
    else:
        print("Lỗi/banner tài khoản: chưa có ghi nhận cho ngày này (bot quảng cáo sẽ báo '[LỖI QC FACEBOOK]' khi có lỗi).")
    if have_x:
        try:
            sd = sheet_days(xlsx, 4)
            print("Các ngày gần nhất trong sheet (chi / tin / CP-tin / SĐT):")
            for r in sd:
                print(f"  {r[0]:%d/%m}: {k(r[1])} / {r[2]:.0f} tin / {k(r[3])} / {r[9] if r[9] is not None else '?'} SĐT")
        except Exception:
            pass
    return 0


if __name__ == "__main__":
    sys.exit(main())
