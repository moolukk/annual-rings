#!/usr/bin/env python3
"""
Annual Rings (年轮) — Single-File HTML Renderer
Merges digest.json + narrative.json + optional editorial ink illustrations
into a zero-dependency, self-contained single HTML archival journal.
Supports --public to deep-scrub all private quotes, local paths, and internal project names.
"""

import argparse
import base64
import copy
import json
import mimetypes
import re
import sys
from pathlib import Path
from typing import Any, Dict, Optional, Set


SAFE_PUBLIC_TOOLS: Set[str] = {
    "codex", "claude", "claude code", "cursor", "antigravity", "gemini", "openai", "anthropic", "google",
    "python", "typescript", "javascript", "react", "nextjs", "vue", "html", "css", "svg", "canvas",
    "sqlite", "postgres", "supabase", "docker", "git", "github", "gitlab", "mcp", "skill", "skills",
    "agent", "agents", "prompt", "rag", "llm", "tts", "asr", "audio", "podcast", "video", "trace",
    "eval", "api", "ga4", "seo", "figma", "playwright", "node", "rust", "swift", "flutter", "markdown",
}


def scrub_public_payload(digest: Dict[str, Any], narrative: Dict[str, Any], lang: str = "zh") -> tuple[Dict[str, Any], Dict[str, Any]]:
    """Deep-scrub private quotes, local paths, and internal project/repo names for public web hosting."""
    dig = copy.deepcopy(digest)
    nar = copy.deepcopy(narrative)

    private_tokens: Set[str] = set()

    def add_tok(tok: Any) -> None:
        if not isinstance(tok, str):
            return
        clean = tok.strip()
        if len(clean) >= 3 and clean.lower() not in SAFE_PUBLIC_TOOLS:
            private_tokens.add(clean)

    topics = dig.get("topics") or {}
    for p in topics.get("top_projects") or []:
        add_tok(p.get("name"))
    for b in topics.get("brief_obsessions") or []:
        add_tok(b.get("term"))
    for m in dig.get("monthly_rings") or []:
        for p in m.get("top_projects") or []:
            add_tok(p)
        for t in m.get("top_terms") or []:
            add_tok(t)
    chat_day = (dig.get("overview") or {}).get("chattiest_day")
    if isinstance(chat_day, dict):
        add_tok(chat_day.get("top_project"))
    for s in nar.get("seasonal_drift") or []:
        for t in s.get("tags") or []:
            add_tok(t)

    patterns = [
        re.compile(rf"(?<![A-Za-z0-9_]){re.escape(tok)}(?![A-Za-z0-9_])", re.IGNORECASE)
        for tok in sorted(private_tokens, key=len, reverse=True)
    ]

    def scrub_text(text: Any) -> Any:
        if not isinstance(text, str) or not text:
            return text
        out = re.sub(r"/(?:Users|home)/[^\s\"'`]+", "~", text)
        out = re.sub(r"[A-Za-z]:\\Users\\[^\s\"'`]+", "~", out)
        out = re.sub(r"[A-Za-z0-9._%+\-]+@[A-Za-z0-9.\-]+\.[A-Za-z]{2,}", "[email]", out)
        placeholder = "a project" if lang == "en" else "某项目"
        for pat in patterns:
            out = pat.sub(placeholder, out)
        if lang != "en":
            out = re.sub(r"(?:某项目[、,，与和\s/]+)+某项目", "多个核心项目", out)
        return out

    if isinstance(dig.get("meta"), dict):
        dig["meta"].pop("saveslot_local_detected", None)
    dig["local_only_samples"] = {"late_night_moments": [], "style_quotes": [], "wow_samples": []}
    if isinstance(dig.get("topics"), dict):
        dig["topics"]["top_projects"] = []
        dig["topics"]["brief_obsessions"] = []
        dig["topics"]["top_tech_terms"] = [
            x for x in (dig["topics"].get("top_tech_terms") or [])
            if str(x.get("term", "")).lower() in SAFE_PUBLIC_TOOLS
        ]
    if isinstance(chat_day, dict):
        chat_day["top_project"] = None
    for m in dig.get("monthly_rings") or []:
        m["local_samples"] = []
        m["top_projects"] = []
        m["top_terms"] = [t for t in (m.get("top_terms") or []) if str(t).lower() in SAFE_PUBLIC_TOOLS]
    tc = dig.get("time_clock") or {}
    for k in ("latest_typed_moment", "earliest_typed_moment"):
        if isinstance(tc.get(k), dict):
            tc[k].pop("text", None)
    for fp in dig.get("footprints") or []:
        fp.pop("path", None)

    if isinstance(nar.get("preface_paragraphs"), list):
        nar["preface_paragraphs"] = [scrub_text(p) for p in nar["preface_paragraphs"]]
    if isinstance(nar.get("monthly_notes"), dict):
        nar["monthly_notes"] = {k: scrub_text(v) for k, v in nar["monthly_notes"].items()}
    if isinstance(nar.get("seasonal_drift"), list):
        nar["seasonal_drift"] = [
            {
                "period": s.get("period"),
                "span": s.get("span"),
                "title": scrub_text(s.get("title")),
                "summary": scrub_text(s.get("summary")),
                "tags": [t for t in (s.get("tags") or []) if str(t).lower() in SAFE_PUBLIC_TOOLS],
            }
            for s in nar["seasonal_drift"]
        ]
    nar["brief_obsessions_notes"] = []
    if isinstance(nar.get("style_quotes_curated"), list):
        nar["style_quotes_curated"] = [{"text": "", "tag": q.get("tag", "")} for q in nar["style_quotes_curated"]]
    if nar.get("roster_subtitle"):
        nar["roster_subtitle"] = scrub_text(nar["roster_subtitle"])
    if nar.get("share_card_verdict"):
        nar["share_card_verdict"] = scrub_text(nar["share_card_verdict"])
    if isinstance(nar.get("agent_advice"), dict):
        adv = nar["agent_advice"]
        for k in ("title", "subtitle", "closing", "signoff"):
            if adv.get(k):
                adv[k] = scrub_text(adv[k])
        if isinstance(adv.get("notes"), list):
            for item in adv["notes"]:
                if isinstance(item, dict):
                    for k in ("heading", "body", "evidence"):
                        if item.get(k):
                            item[k] = scrub_text(item[k])

    return dig, nar


def encode_image_data_uri(path_str: Optional[str]) -> Optional[str]:
    if not path_str:
        return None
    p = Path(path_str).expanduser()
    if not p.exists() or not p.is_file():
        print(f"[render.py] Warning: illustration not found at {p}, falling back to built-in SVG.", file=sys.stderr)
        return None
    mime, _ = mimetypes.guess_type(str(p))
    if not mime or not mime.startswith("image/"):
        mime = "image/png"
    b64 = base64.b64encode(p.read_bytes()).decode("ascii")
    return f"data:{mime};base64,{b64}"


def safe_json_for_script_tag(obj: dict) -> str:
    """Escape </script> sequences so embedded JSON can never break out of <script type="application/json">."""
    raw = json.dumps(obj, ensure_ascii=False)
    return raw.replace("</", "<\\/")


def main() -> int:
    parser = argparse.ArgumentParser(description="Render Annual Rings self-contained HTML journal")
    parser.add_argument("--digest", required=True, help="Path to digest.json produced by harvest.py")
    parser.add_argument("--narrative", required=True, help="Path to narrative.json written by the Agent")
    parser.add_argument("--fig1", default="", help="Optional path to FIG. 01 illustration")
    parser.add_argument("--fig2", default="", help="Optional path to FIG. 02 illustration")
    parser.add_argument("--template", default="", help="Optional path to template.html (defaults to ../assets/template.html)")
    parser.add_argument("--lang", choices=["zh", "en"], default="zh", help="Output UI language: zh (default) or en")
    parser.add_argument("--public", action="store_true", help="Export deeply sanitized public edition (zero private quotes, paths, or internal projects)")
    parser.add_argument("--output", required=True, help="Destination HTML file path")
    args = parser.parse_args()

    script_dir = Path(__file__).resolve().parent
    tpl_path = Path(args.template).expanduser() if args.template else (script_dir.parent / "assets" / "template.html")
    if not tpl_path.exists():
        print(f"[render.py] Error: template not found at {tpl_path}", file=sys.stderr)
        return 1

    digest = json.loads(Path(args.digest).expanduser().read_text(encoding="utf-8"))
    narrative = json.loads(Path(args.narrative).expanduser().read_text(encoding="utf-8"))

    fig1_path = args.fig1 or (narrative.get("illustrations") or {}).get("fig_01")
    fig2_path = args.fig2 or (narrative.get("illustrations") or {}).get("fig_02")

    if args.public:
        digest, narrative = scrub_public_payload(digest, narrative, lang=args.lang)

    illustrations: Dict[str, Optional[str]] = {
        "fig_01": encode_image_data_uri(fig1_path),
        "fig_02": encode_image_data_uri(fig2_path),
    }

    payload = {
        "lang": args.lang,
        "public_mode": bool(args.public),
        "digest": digest,
        "narrative": narrative,
        "illustrations": illustrations,
    }

    year = str((digest.get("meta") or {}).get("year") or "2026")
    html = tpl_path.read_text(encoding="utf-8")
    if args.lang == "en":
        html = html.replace('<html lang="zh-CN">', '<html lang="en">', 1)
    html = html.replace("{{YEAR}}", year)
    html = html.replace("__ANNUAL_RINGS_PAYLOAD__", safe_json_for_script_tag(payload))

    out_path = Path(args.output).expanduser()
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(html, encoding="utf-8")
    print(
        f"Rendered {out_path} ({len(html):,} bytes, lang={args.lang}, public={args.public}, "
        f"fig_01={'custom' if illustrations['fig_01'] else 'svg'}, "
        f"fig_02={'custom' if illustrations['fig_02'] else 'svg'})",
        file=sys.stderr,
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
