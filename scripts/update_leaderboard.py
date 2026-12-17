#!/usr/bin/env python3
"""
Annual Rings — Community Leaderboard Updater (Zero external dependencies)
Validates a zero-privacy JSON receipt from an approved GitHub Issue or JSON file,
upserts it into docs/data/<year>.json, and regenerates the Top-10 Markdown table
between <!-- LEADERBOARD:START --> and <!-- LEADERBOARD:END --> in README.md.
"""

import argparse
import datetime
import json
import re
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional


def extract_json_from_text(text: str) -> Dict[str, Any]:
    m = re.search(r"```json\s*(\{[\s\S]*?\})\s*```", text, re.IGNORECASE)
    raw = m.group(1) if m else None
    if not raw:
        m2 = re.search(r"(\{[\s\S]*\})", text)
        if not m2:
            raise ValueError("No JSON object found in submission body.")
        raw = m2.group(1)
    return json.loads(raw)


def extract_issue_field(body: str, heading_keyword: str) -> str:
    pat = re.compile(rf"###\s*[^\n]*{re.escape(heading_keyword)}[^\n]*\n+([\s\S]*?)(?=\n###\s|\Z)", re.IGNORECASE)
    m = pat.search(body)
    if not m:
        return ""
    val = m.group(1).strip()
    if val in ("_No response_", "None", "null"):
        return ""
    return val


def sanitize_url(url: str) -> str:
    u = (url or "").strip()
    if u.startswith("./"):
        return u
    if re.match(r"^https?://[^\s<>\"']+$", u):
        return u
    return ""


def normalize_entry(raw: Dict[str, Any], author_login: Optional[str] = None, issue_body: str = "") -> Dict[str, Any]:
    handle = (author_login or str(raw.get("handle") or "")).lstrip("@").strip()
    if not handle or handle.lower() in ("your-github-handle", "local-builder"):
        raise ValueError("Invalid GitHub handle.")
    if not re.match(r"^[A-Za-z0-9][A-Za-z0-9\-]{0,38}$", handle):
        raise ValueError(f"Unsupported handle format: {handle}")

    mbti_code = str(raw.get("mbti_code") or "").upper().strip()
    mbti_title = str(raw.get("mbti_title") or "").strip()
    if not mbti_code and isinstance(raw.get("vibe_mbti"), str):
        parts = [p.strip() for p in raw["vibe_mbti"].split("·")]
        mbti_code = (parts[0] if parts else "INTJ").upper()
        mbti_title = parts[1] if len(parts) > 1 else "终端协作者"
    if not re.match(r"^[IE][NS][TF][JP]$", mbti_code):
        mbti_code = "INTJ"
    mbti_title = mbti_title[:16] or "终端协作者"

    leverage_level = str(raw.get("leverage_level") or "").upper().strip()
    leverage_ratio = raw.get("leverage_ratio")
    if leverage_ratio is None and isinstance(raw.get("leverage"), str):
        ml = re.search(r"L\d", raw["leverage"], re.IGNORECASE)
        mr = re.search(r"([\d.]+)\s*[x×]", raw["leverage"], re.IGNORECASE)
        leverage_level = ml.group(0).upper() if ml else "L4"
        leverage_ratio = float(mr.group(1)) if mr else 0.0
    leverage_ratio = round(max(0.0, min(500.0, float(leverage_ratio or 0.0))), 1)
    if not re.match(r"^L[1-5]$", leverage_level):
        leverage_level = "L5" if leverage_ratio >= 18 else ("L4" if leverage_ratio >= 8 else "L3")

    tokens_yi = round(max(0.0, min(500000.0, float(raw.get("tokens_yi") or 0.0))), 1)
    est_api_usd = int(round(max(0.0, min(10_000_000.0, float(raw.get("est_api_usd") or 0.0)))))
    active_days = int(max(0, min(366, int(raw.get("active_days") or 0))))
    longest_streak = int(max(0, min(366, int(raw.get("longest_streak") or 0))))
    exchanges = int(max(0, min(5_000_000, int(raw.get("exchanges") or 0))))
    models_used = int(max(0, min(200, int(raw.get("models_used") or 0))))
    late_night_msgs = int(max(0, min(500_000, int(raw.get("late_night_msgs") or 0))))
    peak_day_msgs = int(max(0, min(50_000, int(raw.get("peak_day_msgs") or 0))))
    peak_day_date = str(raw.get("peak_day_date") or "").strip()[:16]

    primary_agent = str(raw.get("primary_agent") or "CLI Agent").strip()[:32]
    span = str(raw.get("span") or "").strip()[:32]

    monthly = raw.get("monthly_msgs") if isinstance(raw.get("monthly_msgs"), list) else []
    monthly_clean = [max(0, int(x)) for x in monthly[:12]]
    weekly = raw.get("weekly_52") if isinstance(raw.get("weekly_52"), list) else []
    weekly_clean = [max(0, int(x)) for x in weekly[:53]]

    pub_url = sanitize_url(str(raw.get("public_url") or "") or extract_issue_field(issue_body, "公开年报链接"))
    note = (str(raw.get("note") or "").strip() or extract_issue_field(issue_body, "一句话摘记"))[:180]
    note = re.sub(r"\s+", " ", note)

    return {
        "handle": handle,
        "display_name": handle,
        "mbti_code": mbti_code,
        "mbti_title": mbti_title,
        "tokens_yi": tokens_yi,
        "est_api_usd": est_api_usd,
        "active_days": active_days,
        "longest_streak": longest_streak,
        "exchanges": exchanges,
        "leverage_level": leverage_level,
        "leverage_ratio": leverage_ratio,
        "models_used": models_used,
        "late_night_msgs": late_night_msgs,
        "peak_day_msgs": peak_day_msgs,
        "peak_day_date": peak_day_date,
        "primary_agent": primary_agent,
        "span": span,
        "monthly_msgs": monthly_clean,
        "weekly_52": weekly_clean,
        "public_url": pub_url,
        "note": note,
        "verified_public": bool(pub_url),
        "submitted_at": datetime.date.today().isoformat(),
    }


def rebuild_readme_table(readme_path: Path, entries: List[Dict[str, Any]]) -> None:
    if not readme_path.exists():
        return
    txt = readme_path.read_text(encoding="utf-8")
    start_marker = "<!-- LEADERBOARD:START -->"
    end_marker = "<!-- LEADERBOARD:END -->"
    if start_marker not in txt or end_marker not in txt:
        return

    rows = [
        "| # | 开发者 | Vibe MBTI | 观测算力 / API 估值 | 活跃 / 连击 | 协同杠杆 | 主力端 & 模型 | 年报 |",
        "| :-: | :--- | :--- | :--- | :--- | :--- | :--- | :-: |",
    ]
    for idx, e in enumerate(entries[:10], start=1):
        pub = e.get("public_url") or ""
        if pub.startswith("./"):
            pub_link = f"[查看](https://moolukk.github.io/annual-rings/{pub[2:]})"
        elif pub:
            pub_link = f"[查看]({pub})"
        else:
            pub_link = "—"
        rows.append(
            f"| {idx} | `@{e['handle']}` | **{e['mbti_code']}** {e['mbti_title']} "
            f"| {e['tokens_yi']} 亿 (≈${e['est_api_usd']:,}) "
            f"| {e['active_days']}d / {e['longest_streak']}d "
            f"| {e['leverage_level']} · {e['leverage_ratio']}× "
            f"| {e['primary_agent']} ({e['models_used']} models) | {pub_link} |"
        )
    table_block = start_marker + "\n" + "\n".join(rows) + "\n" + end_marker
    new_txt = re.sub(
        re.escape(start_marker) + r"[\s\S]*?" + re.escape(end_marker),
        table_block,
        txt,
        count=1,
    )
    readme_path.write_text(new_txt, encoding="utf-8")


def main() -> int:
    parser = argparse.ArgumentParser(description="Update Annual Rings leaderboard JSON and README table")
    parser.add_argument("--data", default="docs/data/2026.json", help="Path to leaderboard JSON")
    parser.add_argument("--readme", default="README.md", help="Path to README.md")
    parser.add_argument("--issue-body-file", default="", help="Path to text file containing GitHub Issue body")
    parser.add_argument("--author", default="", help="GitHub author handle (overrides handle in JSON)")
    parser.add_argument("--sync-readme-only", action="store_true", help="Only regenerate README table from existing JSON")
    args = parser.parse_args()

    data_path = Path(args.data)
    data = json.loads(data_path.read_text(encoding="utf-8")) if data_path.exists() else {"year": 2026, "entries": []}
    entries: List[Dict[str, Any]] = data.get("entries") or []

    rank_out = None
    if not args.sync_readme_only:
        if not args.issue_body_file:
            print("Error: provide --issue-body-file or --sync-readme-only", file=sys.stderr)
            return 1
        body = Path(args.issue_body_file).read_text(encoding="utf-8")
        raw = extract_json_from_text(body)
        entry = normalize_entry(raw, author_login=args.author or None, issue_body=body)
        entries = [e for e in entries if str(e.get("handle", "")).lower() != entry["handle"].lower()]
        entries.append(entry)
        entries.sort(key=lambda x: (-float(x.get("tokens_yi") or 0), -int(x.get("active_days") or 0)))
        data["updated_at"] = datetime.date.today().isoformat()
        data["entries"] = entries
        data_path.parent.mkdir(parents=True, exist_ok=True)
        data_path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        rank_out = next(i + 1 for i, e in enumerate(entries) if e["handle"].lower() == entry["handle"].lower())
        print(f"UPGRADED @{entry['handle']} -> Rank #{rank_out} / {len(entries)}")
    else:
        entries.sort(key=lambda x: (-float(x.get("tokens_yi") or 0), -int(x.get("active_days") or 0)))

    rebuild_readme_table(Path(args.readme), entries)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
