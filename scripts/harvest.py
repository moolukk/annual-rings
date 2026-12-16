#!/usr/bin/env python3
"""
Annual Rings (年轮) — Cross-Agent Local History Harvester
Zero third-party dependencies (Python 3.9+ stdlib only).
Read-only scanner across active, legacy, and uninstalled AI agent data directories.
"""

import argparse
import collections
import datetime
import glob
import hashlib
import json
import math
import os
import platform
import re
import sqlite3
import sys
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional, Set, Tuple


# ---------------------------------------------------------------------------
# Time & Path Helpers
# ---------------------------------------------------------------------------

LOCAL_TZ = datetime.datetime.now().astimezone().tzinfo


def parse_timestamp(val: Any) -> Optional[datetime.datetime]:
    """Parse unix seconds, unix ms, or ISO-8601 strings into local timezone datetime."""
    if val is None or val == "":
        return None
    try:
        if isinstance(val, (int, float)):
            ts = float(val)
            if ts > 1e14:  # microseconds
                ts /= 1e6
            elif ts > 1e11:  # milliseconds
                ts /= 1e3
            if ts < 1_500_000_000 or ts > 2_200_000_000:
                return None
            return datetime.datetime.fromtimestamp(ts, tz=LOCAL_TZ)
        if isinstance(val, str):
            s = val.strip()
            if not s:
                return None
            if s.isdigit():
                return parse_timestamp(float(s))
            if s.endswith("Z"):
                s = s[:-1] + "+00:00"
            dt = datetime.datetime.fromisoformat(s)
            if dt.tzinfo is None:
                dt = dt.replace(tzinfo=LOCAL_TZ)
            else:
                dt = dt.astimezone(LOCAL_TZ)
            return dt
    except Exception:
        return None
    return None


def file_identity(path: str) -> Optional[Tuple[int, int]]:
    try:
        st = os.stat(path)
        return (st.st_dev, st.st_ino)
    except OSError:
        return None


def open_sqlite_ro(path: str) -> Optional[sqlite3.Connection]:
    """Open SQLite safely in read-only mode (fallback to immutable if locked)."""
    try:
        return sqlite3.connect(f"file:{path}?mode=ro", uri=True, timeout=2.0)
    except Exception:
        try:
            return sqlite3.connect(f"file:{path}?mode=ro&immutable=1", uri=True, timeout=2.0)
        except Exception:
            return None


def app_support_roots() -> List[Path]:
    home = Path.home()
    sys_name = platform.system()
    roots: List[Path] = []
    if sys_name == "Darwin":
        roots.append(home / "Library" / "Application Support")
    elif sys_name == "Windows":
        for env_key in ("APPDATA", "LOCALAPPDATA"):
            v = os.environ.get(env_key)
            if v:
                roots.append(Path(v))
    else:
        roots.append(home / ".config")
        roots.append(home / ".local" / "share")
    return [r for r in roots if r.exists()]


def normalize_project_name(raw_path: Optional[str]) -> Optional[str]:
    if not raw_path or not isinstance(raw_path, str):
        return None
    p = raw_path.strip().rstrip("/\\")
    if not p:
        return None
    home_str = str(Path.home())
    if p == home_str or p in ("/", "~", "."):
        return None
    parts = [x for x in re.split(r"[/\\]+", p) if x]
    if not parts:
        return None
    name = parts[-1]
    if name in ("Users", "home", "admin", "root", "Desktop", "Documents", "Downloads", "tmp", "scratch"):
        return None
    # Strip trailing UUID-like worktree suffixes if obvious
    if len(parts) >= 2 and parts[-2] in (".worktrees", "worktrees"):
        return parts[-3] if len(parts) >= 3 else name
    return name


# ---------------------------------------------------------------------------
# Text Cleaning & Privacy Sanitization
# ---------------------------------------------------------------------------

URL_RE = re.compile(r"https?://\S+|www\.\S+", re.IGNORECASE)
CODE_FENCE_RE = re.compile(r"```[\s\S]*?```")
STACKTRACE_RE = re.compile(
    r"(Traceback \(most recent call last\)|^\s+at\s+\S+\s+\(|Error:\s+\S+\n\s+at\s|exit code \d+|Command exited with code)",
    re.MULTILINE,
)
SYSTEM_WRAPPER_RE = re.compile(
    r"^(<command-message>|<local-command|<task-notification>|<system-reminder>|\[Message\] timestamp=|# AGENTS\.md|This session is being continued)",
    re.IGNORECASE,
)
USER_REQ_EXTRACT_RE = re.compile(r"<USER_REQUEST>\s*([\s\S]*?)\s*</USER_REQUEST>", re.IGNORECASE)
META_STRIP_RE = re.compile(r"<(?:ADDITIONAL_METADATA|USER_SETTINGS_CHANGE|SYSTEM_MESSAGE)>[\s\S]*?</(?:ADDITIONAL_METADATA|USER_SETTINGS_CHANGE|SYSTEM_MESSAGE)>", re.IGNORECASE)


def unwrap_agent_envelope(text: str) -> str:
    """Strip host-injected XML envelopes (e.g. Antigravity <USER_REQUEST>) to recover pure user text."""
    if not text:
        return ""
    m = USER_REQ_EXTRACT_RE.search(text)
    if m:
        return m.group(1).strip()
    cleaned = META_STRIP_RE.sub("", text).strip()
    return cleaned
SECRET_RE = re.compile(
    r"(sk-[A-Za-z0-9_\-]{16,}|ghp_[A-Za-z0-9]{20,}|xox[baprs]-[A-Za-z0-9\-]{16,}|Bearer\s+[A-Za-z0-9._\-]{16,}|AIza[0-9A-Za-z\-_]{25,})"
)
EMAIL_RE = re.compile(r"[A-Za-z0-9._%+\-]+@[A-Za-z0-9.\-]+\.[A-Za-z]{2,}")
PHONE_RE = re.compile(r"(?<!\d)(?:\+?86[- ]?)?1[3-9]\d{9}(?!\d)")
ABS_PATH_RE = re.compile(r"(/Users/[^/\s\"']+|/home/[^/\s\"']+|[A-Za-z]:\\Users\\[^\\\s\"']+)")
HEX_ID_RE = re.compile(r"\b[0-9a-fA-F]{24,}\b")
CJK_RE = re.compile(r"[\u4e00-\u9fff]")


def sanitize_snippet(text: str, max_len: int = 96) -> str:
    s = re.sub(r"\s+", " ", text).strip()
    s = SECRET_RE.sub("[REDACTED_TOKEN]", s)
    s = EMAIL_RE.sub("[email]", s)
    s = PHONE_RE.sub("[phone]", s)
    s = URL_RE.sub("[link]", s)
    s = ABS_PATH_RE.sub("~", s)
    s = HEX_ID_RE.sub("[id]", s)
    if len(s) > max_len:
        s = s[: max_len - 1].rstrip() + "…"
    return s


def extract_text_from_content(content: Any) -> str:
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        parts = []
        for item in content:
            if isinstance(item, str):
                parts.append(item)
            elif isinstance(item, dict):
                t = item.get("text") or item.get("content") or item.get("input_text")
                if isinstance(t, str):
                    parts.append(t)
        return "\n".join(parts)
    if isinstance(content, dict):
        for k in ("text", "content", "message", "display", "prompt"):
            v = content.get(k)
            if isinstance(v, str):
                return v
    return ""


def classify_message(text: str, has_pasted_flag: bool = False) -> Dict[str, Any]:
    raw = (text or "").strip()
    length = len(raw)
    lines = raw.count("\n") + 1 if raw else 0
    cjk_count = len(CJK_RE.findall(raw))
    word_count = len(re.findall(r"[A-Za-z0-9_]+", raw))

    is_empty = length == 0
    is_slash = raw.startswith("/") and len(raw.split()[0]) <= 32 if raw else False
    is_system = bool(SYSTEM_WRAPPER_RE.search(raw))
    has_url = bool(URL_RE.search(raw))
    has_code = bool(CODE_FENCE_RE.search(raw) or STACKTRACE_RE.search(raw))
    # Heuristic paste detection: explicit flag, or very dense multi-line / code-like paste
    code_punct = sum(raw.count(ch) for ch in "{}[];=<>")
    looks_pasted = (
        has_pasted_flag
        or has_code
        or lines >= 8
        or (length > 260 and code_punct >= 16)
        or (raw.startswith("{") and raw.endswith("}") and length > 40)
        or (raw.startswith("[") and raw.endswith("]") and length > 40)
    )
    # Path-only or filename-only prompt
    is_path_only = bool(re.fullmatch(r"[\s~./\\A-Za-z0-9_\-:@]+", raw)) and ("/" in raw or "\\" in raw) and cjk_count == 0 and word_count <= 4

    # Living natural language (typed/spoken by a human, not pasted code/logs/urls/commands)
    is_living_base = not (is_empty or is_slash or is_system or has_url or looks_pasted or is_path_only)
    is_cjk_dominant = cjk_count >= 2
    if is_cjk_dominant:
        is_living_short = is_living_base and (2 <= length <= 100)
        is_living_long = is_living_base and (length > 100)
    else:
        is_living_short = is_living_base and (1 <= word_count <= 28) and (2 <= length <= 160)
        is_living_long = is_living_base and (length > 160 or word_count > 28)

    return {
        "length": length,
        "cjk_count": cjk_count,
        "is_cjk": is_cjk_dominant,
        "is_slash": is_slash,
        "is_system": is_system,
        "has_url": has_url,
        "looks_pasted": looks_pasted,
        "is_living_short": is_living_short,
        "is_living_long": is_living_long,
    }


# ---------------------------------------------------------------------------
# Record Model
# ---------------------------------------------------------------------------

class Record:
    __slots__ = ("agent", "ts", "text", "project", "session_id", "has_pasted", "source_file")

    def __init__(
        self,
        agent: str,
        ts: datetime.datetime,
        text: str,
        project: Optional[str] = None,
        session_id: Optional[str] = None,
        has_pasted: bool = False,
        source_file: str = "",
    ):
        self.agent = agent
        self.ts = ts
        self.text = text
        self.project = project
        self.session_id = session_id
        self.has_pasted = has_pasted
        self.source_file = source_file


# ---------------------------------------------------------------------------
# Per-Agent Parsers
# ---------------------------------------------------------------------------

def harvest_claude_code(
    seen_files: Set[Tuple[int, int]],
    footprints: List[Dict[str, Any]],
    deep_stats: Dict[str, Dict[str, Any]],
) -> List[Record]:
    records: List[Record] = []
    home = Path.home()
    root = home / ".claude"
    if not root.exists():
        return records

    hist = root / "history.jsonl"
    status = "footprint_only"
    count = 0
    if hist.exists():
        fid = file_identity(str(hist))
        if fid and fid not in seen_files:
            seen_files.add(fid)
            with open(hist, "r", encoding="utf-8", errors="ignore") as f:
                for line in f:
                    line = line.strip()
                    if not line:
                        continue
                    try:
                        obj = json.loads(line)
                    except Exception:
                        continue
                    dt = parse_timestamp(obj.get("timestamp"))
                    text = obj.get("display") or ""
                    if not dt or not isinstance(text, str):
                        continue
                    pasted = bool(obj.get("pastedContents"))
                    proj = normalize_project_name(obj.get("project"))
                    sid = obj.get("sessionId")
                    records.append(Record("Claude Code", dt, text, proj, sid, pasted, str(hist)))
                    count += 1
            status = "parsed"

    # Optional rolling-window session stats (tool calls / assistant tokens / models)
    proj_files = glob.glob(str(root / "projects" / "*" / "*.jsonl"))
    tool_calls = 0
    sess_dates: List[str] = []
    cc_models: collections.Counter = collections.Counter()
    cc_model_spans: Dict[str, List[str]] = {}
    for pf in proj_files:
        fid = file_identity(pf)
        if not fid or fid in seen_files:
            continue
        seen_files.add(fid)
        try:
            with open(pf, "r", encoding="utf-8", errors="ignore") as f:
                for line in f:
                    if '"tool_use"' not in line and '"timestamp"' not in line and '"model"' not in line:
                        continue
                    try:
                        obj = json.loads(line)
                    except Exception:
                        continue
                    dt = parse_timestamp(obj.get("timestamp"))
                    day_s = dt.strftime("%Y-%m-%d") if dt else None
                    if day_s:
                        sess_dates.append(day_s)
                    msg = obj.get("message")
                    if isinstance(msg, dict):
                        mod = msg.get("model")
                        if isinstance(mod, str) and mod and not mod.startswith("<"):
                            cc_models[mod] += 1
                            if day_s:
                                sp = cc_model_spans.get(mod)
                                if not sp:
                                    cc_model_spans[mod] = [day_s, day_s]
                                else:
                                    if day_s < sp[0]:
                                        sp[0] = day_s
                                    if day_s > sp[1]:
                                        sp[1] = day_s
                        if isinstance(msg.get("content"), list):
                            for block in msg["content"]:
                                if isinstance(block, dict) and block.get("type") == "tool_use":
                                    tool_calls += 1
        except Exception:
            pass

    if proj_files:
        deep_stats["Claude Code"] = {
            "session_files_retained": len(proj_files),
            "tool_calls_observed": tool_calls,
            "top_models": cc_models.most_common(8),
            "model_spans": cc_model_spans,
            "coverage_note": "rolling_window" if len(proj_files) < 50 and count > 200 else "full",
            "window_range": [min(sess_dates), max(sess_dates)] if sess_dates else None,
        }

    footprints.append({
        "name": "Claude Code",
        "path": "~/.claude",
        "status": status,
        "records_total": count,
    })
    return records


def harvest_codex(
    seen_files: Set[Tuple[int, int]],
    footprints: List[Dict[str, Any]],
    deep_stats: Dict[str, Dict[str, Any]],
) -> List[Record]:
    records: List[Record] = []
    home = Path.home()
    root = home / ".codex"
    if not root.exists():
        # Check capitalized variant on case-sensitive Linux
        alt = home / ".Codex"
        if alt.exists():
            root = alt
        else:
            return records

    # Build thread_id -> meta map from state_*.sqlite if available
    thread_meta: Dict[str, Dict[str, Any]] = {}
    human_thread_ids: Set[str] = set()
    total_tokens = 0
    total_threads = 0
    codex_models: collections.Counter = collections.Counter()
    codex_model_spans: Dict[str, List[str]] = {}
    for db_path in sorted(root.glob("state_*.sqlite"), reverse=True):
        fid = file_identity(str(db_path))
        if not fid or fid in seen_files:
            continue
        seen_files.add(fid)
        conn = open_sqlite_ro(str(db_path))
        if conn:
            try:
                cols = {r[1] for r in conn.execute("PRAGMA table_info(threads)").fetchall()}
                sel_cols = [
                    c for c in ("id", "cwd", "title", "tokens_used", "created_at", "updated_at", "model", "source", "thread_source", "attached_thread_parent_id")
                    if c in cols
                ]
                if "id" in sel_cols:
                    for row in conn.execute(f"SELECT {', '.join(sel_cols)} FROM threads"):
                        d = dict(zip(sel_cols, row))
                        tid = d.get("id")
                        if not tid:
                            continue
                        thread_meta[tid] = d
                        total_threads += 1
                        if isinstance(d.get("tokens_used"), (int, float)):
                            total_tokens += int(d["tokens_used"])
                        mod = d.get("model")
                        if isinstance(mod, str) and mod and "auto-review" not in mod.lower():
                            codex_models[mod] += 1
                            c_dt = parse_timestamp(d.get("created_at") or d.get("updated_at"))
                            if c_dt:
                                day_s = c_dt.strftime("%Y-%m-%d")
                                sp = codex_model_spans.get(mod)
                                if not sp:
                                    codex_model_spans[mod] = [day_s, day_s]
                                else:
                                    if day_s < sp[0]:
                                        sp[0] = day_s
                                    if day_s > sp[1]:
                                        sp[1] = day_s
                        src = str(d.get("source") or "")
                        tsrc = d.get("thread_source")
                        parent = d.get("attached_thread_parent_id")
                        is_human = (
                            parent is None
                            and "subagent" not in src.lower()
                            and src != "exec"
                            and tsrc not in ("automation", "guardian_review", "subagent", "agent_created_thread")
                        )
                        if is_human:
                            human_thread_ids.add(tid)
            except Exception:
                pass
            finally:
                conn.close()
        break

    # Primary user input history (handles both ~/.codex/history.jsonl and ~/.codex/history/history.jsonl)
    count = 0
    hist_fingerprints: Set[Tuple[str, str]] = set()
    hist_text_hashes: Set[str] = set()
    for cand in (root / "history.jsonl", root / "history" / "history.jsonl"):
        if not cand.exists():
            continue
        fid = file_identity(str(cand))
        if not fid or fid in seen_files:
            continue
        seen_files.add(fid)
        with open(cand, "r", encoding="utf-8", errors="ignore") as f:
            for line in f:
                line = line.strip()
                if not line:
                    continue
                try:
                    obj = json.loads(line)
                except Exception:
                    continue
                dt = parse_timestamp(obj.get("ts") or obj.get("timestamp"))
                text = obj.get("text") or ""
                if not dt or not isinstance(text, str):
                    continue
                sid = obj.get("session_id")
                proj = normalize_project_name((thread_meta.get(sid) or {}).get("cwd")) if sid else None
                records.append(Record("Codex", dt, text, proj, sid, False, str(cand)))
                thash = hashlib.md5(text.strip().encode("utf-8", errors="ignore")).hexdigest()[:12]
                hist_fingerprints.add((dt.strftime("%Y-%m-%d"), thash))
                if len(text.strip()) >= 16:
                    hist_text_hashes.add(thash)
                count += 1

    # Deep stats & Codex Desktop/VSCode human messages from thread_history_*.sqlite
    tool_calls = 0
    action_mix: Dict[str, int] = {"commands": 0, "file_edits": 0, "mcp_calls": 0, "web_searches": 0}
    sqlite_user_added = 0
    for th_db in sorted(root.glob("thread_history_*.sqlite"), reverse=True):
        fid = file_identity(str(th_db))
        if not fid or fid in seen_files:
            continue
        seen_files.add(fid)
        conn = open_sqlite_ro(str(th_db))
        if conn:
            try:
                rows = conn.execute(
                    "SELECT item_type, count(*) FROM thread_items GROUP BY item_type"
                ).fetchall()
                for itype, cnt in rows:
                    low = (itype or "").lower()
                    c_int = int(cnt)
                    if low == "commandexecution":
                        action_mix["commands"] += c_int
                        tool_calls += c_int
                    elif low == "filechange":
                        action_mix["file_edits"] += c_int
                        tool_calls += c_int
                    elif low == "mcptoolcall":
                        action_mix["mcp_calls"] += c_int
                        tool_calls += c_int
                    elif low == "websearch":
                        action_mix["web_searches"] += c_int
                        tool_calls += c_int
                    elif any(k in low for k in ("tool", "call", "exec", "patch", "edit", "function")):
                        tool_calls += c_int

                # Recover human turns from Desktop/VSCode threads missing from CLI history.jsonl
                turn_ts_map: Dict[Tuple[str, str], Any] = {}
                try:
                    for tid, turn_id, started_at in conn.execute("SELECT thread_id, turn_id, started_at FROM thread_turns"):
                        if tid in human_thread_ids and started_at:
                            turn_ts_map[(tid, turn_id)] = started_at
                except Exception:
                    pass

                seen_turns: Set[Tuple[str, str]] = set()
                for tid, turn_id, created_ms, item_json in conn.execute(
                    "SELECT thread_id, turn_id, created_at_ms, item_json FROM thread_items WHERE item_type='userMessage'"
                ):
                    if human_thread_ids and tid not in human_thread_ids:
                        continue
                    if (tid, turn_id) in seen_turns:
                        continue
                    seen_turns.add((tid, turn_id))
                    try:
                        obj = json.loads(item_json)
                    except Exception:
                        continue
                    text = extract_text_from_content(obj.get("content"))
                    if not text or not text.strip():
                        continue
                    # Only trust real per-turn started_at (avoid backfilled synthetic created_at_ms pileups)
                    raw_ts = turn_ts_map.get((tid, turn_id))
                    if not raw_ts:
                        continue
                    dt = parse_timestamp(raw_ts)
                    if not dt:
                        continue
                    thash = hashlib.md5(text.strip().encode("utf-8", errors="ignore")).hexdigest()[:12]
                    fp_key = (dt.strftime("%Y-%m-%d"), thash)
                    if fp_key in hist_fingerprints or (len(text.strip()) >= 16 and thash in hist_text_hashes):
                        continue
                    hist_fingerprints.add(fp_key)
                    if len(text.strip()) >= 16:
                        hist_text_hashes.add(thash)
                    proj = normalize_project_name((thread_meta.get(tid) or {}).get("cwd"))
                    records.append(Record("Codex", dt, text, proj, tid, False, str(th_db)))
                    count += 1
                    sqlite_user_added += 1
            except Exception:
                pass
            finally:
                conn.close()
        break

    deep_stats["Codex"] = {
        "threads_total": total_threads,
        "human_threads": len(human_thread_ids),
        "tokens_used_total": total_tokens,
        "tool_calls_observed": tool_calls,
        "action_mix": action_mix,
        "top_models": codex_models.most_common(12),
        "model_spans": codex_model_spans,
        "sqlite_desktop_msgs_added": sqlite_user_added,
        "coverage_note": "full_sqlite" if total_threads > 0 else "history_only",
    }

    footprints.append({
        "name": "Codex",
        "path": "~/.codex",
        "status": "parsed" if count > 0 else "footprint_only",
        "records_total": count,
    })
    return records


def harvest_antigravity(
    seen_files: Set[Tuple[int, int]],
    footprints: List[Dict[str, Any]],
    deep_stats: Dict[str, Dict[str, Any]],
) -> List[Record]:
    records: List[Record] = []
    home = Path.home()
    roots = [
        ("Antigravity", home / ".gemini" / "antigravity"),
        ("Antigravity CLI", home / ".gemini" / "antigravity-cli"),
    ]

    total_count = 0
    total_convos = 0
    total_tool_calls = 0
    total_in_tokens = 0
    total_cache_tokens = 0
    total_out_tokens = 0
    model_counts: collections.Counter = collections.Counter()
    model_spans: Dict[str, List[str]] = {}

    for label, base in roots:
        if not base.exists():
            continue
        brain = base / "brain"
        local_count = 0
        local_convos = 0
        if brain.exists():
            for conv_dir in brain.iterdir():
                if not conv_dir.is_dir():
                    continue
                log_dir = conv_dir / ".system_generated" / "logs"
                t_file = log_dir / "transcript.jsonl"
                if not t_file.exists():
                    t_file = log_dir / "transcript_full.jsonl"
                if not t_file.exists():
                    continue
                fid = file_identity(str(t_file))
                if not fid or fid in seen_files:
                    continue
                seen_files.add(fid)

                conv_id = conv_dir.name
                has_user_msg = False
                conv_last_day: Optional[str] = None
                try:
                    with open(t_file, "r", encoding="utf-8", errors="ignore") as f:
                        for line in f:
                            line = line.strip()
                            if not line:
                                continue
                            try:
                                obj = json.loads(line)
                            except Exception:
                                continue
                            step_type = obj.get("type")
                            if step_type == "USER_INPUT":
                                src = obj.get("source", "")
                                # Only genuine explicit user inputs (skip subagent / automated / system)
                                if src and src != "USER_EXPLICIT":
                                    continue
                                dt = parse_timestamp(obj.get("created_at"))
                                if dt:
                                    conv_last_day = dt.strftime("%Y-%m-%d")
                                raw_text = extract_text_from_content(obj.get("content"))
                                text = unwrap_agent_envelope(raw_text)
                                if not dt or not text:
                                    continue
                                # Infer project name from explicit workspace path mentions if any
                                proj = None
                                m = re.search(r"/(?:Users|home)/[^/\s]+/(?:Demos/|Projects/|code/|workspace/|src/|repos/)?([A-Za-z0-9._\-]+)", text)
                                if m:
                                    cand_proj = normalize_project_name(m.group(0))
                                    if cand_proj and cand_proj not in ("antigravity", ".gemini", "brain", "scratch"):
                                        proj = cand_proj
                                records.append(Record("Antigravity", dt, text, proj, conv_id, False, str(t_file)))
                                local_count += 1
                                has_user_msg = True
                            elif step_type == "PLANNER_RESPONSE":
                                tcs = obj.get("tool_calls")
                                if isinstance(tcs, list):
                                    total_tool_calls += len(tcs)
                                in_tok = obj.get("input_tokens") or 0
                                cache_tok = obj.get("cache_read_tokens") or 0
                                out_tok = obj.get("output_tokens") or 0
                                if isinstance(in_tok, int):
                                    total_in_tokens += in_tok
                                if isinstance(cache_tok, int):
                                    total_cache_tokens += cache_tok
                                if isinstance(out_tok, int):
                                    total_out_tokens += out_tok
                                mod = obj.get("model")
                                if isinstance(mod, str) and mod:
                                    model_counts[mod] += 1
                                    p_dt = parse_timestamp(obj.get("created_at"))
                                    day_s = p_dt.strftime("%Y-%m-%d") if p_dt else conv_last_day
                                    if day_s:
                                        sp = model_spans.get(mod)
                                        if not sp:
                                            model_spans[mod] = [day_s, day_s]
                                        else:
                                            if day_s < sp[0]:
                                                sp[0] = day_s
                                            if day_s > sp[1]:
                                                sp[1] = day_s
                except Exception:
                    pass
                if has_user_msg:
                    local_convos += 1

        total_count += local_count
        total_convos += local_convos
        footprints.append({
            "name": label,
            "path": str(base).replace(str(home), "~"),
            "status": "parsed" if local_count > 0 else "footprint_only",
            "records_total": local_count,
        })

    if total_count > 0 or total_convos > 0:
        deep_stats["Antigravity"] = {
            "conversations_total": total_convos,
            "tool_calls_observed": total_tool_calls,
            "tokens_used_total": total_in_tokens + total_cache_tokens + total_out_tokens,
            "tokens_breakdown": {
                "input": total_in_tokens,
                "cache_read": total_cache_tokens,
                "output": total_out_tokens,
            },
            "top_models": model_counts.most_common(12),
            "model_spans": model_spans,
            "coverage_note": "full_transcripts",
        }
    return records


def harvest_cursor(
    seen_files: Set[Tuple[int, int]],
    footprints: List[Dict[str, Any]],
    deep_stats: Dict[str, Dict[str, Any]],
) -> List[Record]:
    records: List[Record] = []
    home = Path.home()
    found_dir = False
    count = 0
    composers = 0
    assistant_bubbles = 0
    cursor_models: collections.Counter = collections.Counter()
    cursor_model_spans: Dict[str, List[str]] = {}

    for sup in app_support_roots():
        cursor_root = sup / "Cursor" / "User"
        if not cursor_root.exists():
            continue
        found_dir = True
        g_db = cursor_root / "globalStorage" / "state.vscdb"
        if g_db.exists():
            fid = file_identity(str(g_db))
            if fid and fid not in seen_files:
                seen_files.add(fid)
                conn = open_sqlite_ro(str(g_db))
                if conn:
                    try:
                        # Map composerId -> name/date
                        comp_names: Dict[str, str] = {}
                        comp_days: Dict[str, str] = {}
                        for (k, v) in conn.execute(
                            "SELECT key, value FROM cursorDiskKV WHERE key LIKE 'composerData:%'"
                        ):
                            composers += 1
                            try:
                                obj = json.loads(v)
                                cid = k.split(":", 1)[1]
                                if isinstance(obj, dict):
                                    if obj.get("name"):
                                        comp_names[cid] = str(obj["name"])
                                    cdt = parse_timestamp(obj.get("createdAt") or obj.get("lastUpdatedAt"))
                                    if cdt:
                                        comp_days[cid] = cdt.strftime("%Y-%m-%d")
                            except Exception:
                                pass

                        for (k, v) in conn.execute(
                            "SELECT key, value FROM cursorDiskKV WHERE key LIKE 'bubbleId:%'"
                        ):
                            try:
                                obj = json.loads(v)
                            except Exception:
                                continue
                            if not isinstance(obj, dict):
                                continue
                            parts = k.split(":")
                            cid = parts[1] if len(parts) >= 2 else None
                            b_dt = parse_timestamp(
                                obj.get("createdAt")
                                or (obj.get("timingInfo") or {}).get("clientRpcSendTime")
                            )
                            b_day = b_dt.strftime("%Y-%m-%d") if b_dt else (comp_days.get(cid) if cid else None)
                            mi = obj.get("modelInfo")
                            if isinstance(mi, dict):
                                mn = mi.get("modelName")
                                if isinstance(mn, str) and mn and mn.lower() not in ("default", "premium", "auto"):
                                    cursor_models[mn] += 1
                                    if b_day:
                                        sp = cursor_model_spans.get(mn)
                                        if not sp:
                                            cursor_model_spans[mn] = [b_day, b_day]
                                        else:
                                            if b_day < sp[0]:
                                                sp[0] = b_day
                                            if b_day > sp[1]:
                                                sp[1] = b_day
                            btype = obj.get("type")
                            if btype == 2:
                                assistant_bubbles += 1
                                continue
                            if btype != 1:
                                continue
                            text = obj.get("text") or ""
                            if not text and isinstance(obj.get("richText"), str):
                                # Extract plain text from Lexical richText JSON if needed
                                try:
                                    rt = json.loads(obj["richText"])
                                    texts: List[str] = []
                                    stack = [rt]
                                    while stack:
                                        node = stack.pop()
                                        if isinstance(node, dict):
                                            if isinstance(node.get("text"), str):
                                                texts.append(node["text"])
                                            for ch in reversed(node.get("children") or []):
                                                stack.append(ch)
                                    text = "".join(texts)
                                except Exception:
                                    pass
                            dt = b_dt
                            if not dt or not text.strip():
                                continue
                            records.append(Record("Cursor", dt, text, None, cid, False, str(g_db)))
                            count += 1
                    except Exception:
                        pass
                    finally:
                        conn.close()

    if found_dir or (home / ".cursor").exists():
        if count > 0:
            deep_stats["Cursor"] = {
                "composers_total": composers,
                "assistant_bubbles_observed": assistant_bubbles,
                "top_models": cursor_models.most_common(8),
                "model_spans": cursor_model_spans,
                "coverage_note": "global_sqlite",
            }
        footprints.append({
            "name": "Cursor",
            "path": "~/Library/Application Support/Cursor" if platform.system() == "Darwin" else "~/.cursor",
            "status": "parsed" if count > 0 else "footprint_only",
            "records_total": count,
        })
    return records


def harvest_gemini_cli(
    seen_files: Set[Tuple[int, int]],
    footprints: List[Dict[str, Any]],
) -> List[Record]:
    records: List[Record] = []
    home = Path.home()
    tmp_root = home / ".gemini" / "tmp"
    if not tmp_root.exists():
        return records

    chat_files = list(tmp_root.glob("*/chats/*.jsonl")) + list(tmp_root.glob("*/chats/*.json"))
    count = 0
    for cf in chat_files:
        fid = file_identity(str(cf))
        if not fid or fid in seen_files:
            continue
        seen_files.add(fid)
        try:
            if cf.suffix == ".jsonl":
                with open(cf, "r", encoding="utf-8", errors="ignore") as f:
                    for line in f:
                        line = line.strip()
                        if not line:
                            continue
                        try:
                            obj = json.loads(line)
                        except Exception:
                            continue
                        if obj.get("type") == "user" or obj.get("role") == "user":
                            dt = parse_timestamp(obj.get("timestamp"))
                            text = extract_text_from_content(obj.get("content"))
                            if dt and text:
                                records.append(Record("Gemini CLI", dt, text, None, cf.stem, False, str(cf)))
                                count += 1
            else:
                obj = json.loads(cf.read_text(encoding="utf-8", errors="ignore"))
                for msg in (obj.get("messages") or []) if isinstance(obj, dict) else []:
                    if isinstance(msg, dict) and (msg.get("type") == "user" or msg.get("role") == "user"):
                        dt = parse_timestamp(msg.get("timestamp"))
                        text = extract_text_from_content(msg.get("content"))
                        if dt and text:
                            records.append(Record("Gemini CLI", dt, text, None, cf.stem, False, str(cf)))
                            count += 1
        except Exception:
            pass

    if chat_files:
        footprints.append({
            "name": "Gemini CLI",
            "path": "~/.gemini/tmp",
            "status": "parsed" if count > 0 else "footprint_only",
            "records_total": count,
        })
    return records


def harvest_vscode_extensions_and_ides(
    seen_files: Set[Tuple[int, int]],
    footprints: List[Dict[str, Any]],
) -> List[Record]:
    """Scan VS Code / Windsurf / Trae / Kiro / VSCodium for Copilot, Cline, Roo Code, and IDE chat sessions."""
    records: List[Record] = []
    ide_names = ["Code", "Code - Insiders", "Windsurf", "Trae", "Kiro", "VSCodium"]
    ext_map = [
        ("Cline", "saoudrizwan.claude-dev"),
        ("Roo Code", "rooveterinaryinc.roo-cline"),
    ]

    for sup in app_support_roots():
        for ide in ide_names:
            user_dir = sup / ide / "User"
            if not user_dir.exists():
                continue

            # 1. Cline / Roo Code task histories
            for ext_label, ext_id in ext_map:
                tasks_dir = user_dir / "globalStorage" / ext_id / "tasks"
                if not tasks_dir.exists():
                    continue
                cnt = 0
                for ui_file in tasks_dir.glob("*/ui_messages.json"):
                    fid = file_identity(str(ui_file))
                    if not fid or fid in seen_files:
                        continue
                    seen_files.add(fid)
                    try:
                        arr = json.loads(ui_file.read_text(encoding="utf-8", errors="ignore"))
                        if isinstance(arr, list):
                            for item in arr:
                                if isinstance(item, dict) and item.get("say") in ("user_feedback", "task"):
                                    dt = parse_timestamp(item.get("ts"))
                                    text = item.get("text") or ""
                                    if dt and text:
                                        records.append(Record(ext_label, dt, text, None, ui_file.parent.name, False, str(ui_file)))
                                        cnt += 1
                    except Exception:
                        pass
                footprints.append({
                    "name": f"{ext_label} ({ide})",
                    "path": str(tasks_dir).replace(str(Path.home()), "~"),
                    "status": "parsed" if cnt > 0 else "footprint_only",
                    "records_total": cnt,
                })

            # 2. VS Code / Copilot workspace chatSessions/*.json
            ws_dir = user_dir / "workspaceStorage"
            if ws_dir.exists():
                chat_files = list(ws_dir.glob("*/chatSessions/*.json"))
                cnt = 0
                for cf in chat_files:
                    fid = file_identity(str(cf))
                    if not fid or fid in seen_files:
                        continue
                    seen_files.add(fid)
                    try:
                        obj = json.loads(cf.read_text(encoding="utf-8", errors="ignore"))
                        if isinstance(obj, dict) and isinstance(obj.get("requests"), list):
                            base_ts = parse_timestamp(obj.get("creationDate") or obj.get("lastMessageDate"))
                            for req in obj["requests"]:
                                if not isinstance(req, dict):
                                    continue
                                dt = parse_timestamp(req.get("timestamp")) or base_ts
                                msg = req.get("message")
                                text = msg.get("text") if isinstance(msg, dict) else (msg if isinstance(msg, str) else "")
                                if dt and text:
                                    label = "GitHub Copilot" if ide.startswith("Code") else ide
                                    records.append(Record(label, dt, text, None, cf.stem, False, str(cf)))
                                    cnt += 1
                    except Exception:
                        pass
                if cnt > 0:
                    footprints.append({
                        "name": "GitHub Copilot" if ide.startswith("Code") else ide,
                        "path": str(ws_dir).replace(str(Path.home()), "~"),
                        "status": "parsed",
                        "records_total": cnt,
                    })
    return records


def harvest_other_agents_and_leftovers(
    seen_files: Set[Tuple[int, int]],
    footprints: List[Dict[str, Any]],
) -> List[Record]:
    """Scan OpenCode, Continue, WorkBuddy, Zed, and detect uninstalled/legacy AI footprints."""
    records: List[Record] = []
    home = Path.home()

    # 1. WorkBuddy (~/.workbuddy/projects/*/*.jsonl)
    wb_root = home / ".workbuddy"
    if wb_root.exists():
        cnt = 0
        for jf in wb_root.glob("projects/*/*.jsonl"):
            fid = file_identity(str(jf))
            if not fid or fid in seen_files:
                continue
            seen_files.add(fid)
            try:
                with open(jf, "r", encoding="utf-8", errors="ignore") as f:
                    for line in f:
                        line = line.strip()
                        if not line:
                            continue
                        try:
                            obj = json.loads(line)
                        except Exception:
                            continue
                        role = obj.get("role") or obj.get("type")
                        if role == "user" or (isinstance(obj.get("message"), dict) and obj["message"].get("role") == "user"):
                            dt = parse_timestamp(obj.get("timestamp") or obj.get("createdAt") or obj.get("created_at"))
                            text = extract_text_from_content(obj.get("content") or (obj.get("message") or {}).get("content"))
                            if dt and text:
                                records.append(Record("WorkBuddy", dt, text, None, jf.stem, False, str(jf)))
                                cnt += 1
            except Exception:
                pass
        footprints.append({
            "name": "WorkBuddy",
            "path": "~/.workbuddy",
            "status": "parsed" if cnt > 0 else "footprint_only",
            "records_total": cnt,
        })

    # 2. Continue (~/.continue/sessions/*.json)
    cont_dir = home / ".continue" / "sessions"
    if cont_dir.exists():
        cnt = 0
        for sf in cont_dir.glob("*.json"):
            fid = file_identity(str(sf))
            if not fid or fid in seen_files:
                continue
            seen_files.add(fid)
            try:
                obj = json.loads(sf.read_text(encoding="utf-8", errors="ignore"))
                base_ts = parse_timestamp(os.path.getmtime(sf))
                for step in (obj.get("history") or []) if isinstance(obj, dict) else []:
                    msg = step.get("message") if isinstance(step, dict) else None
                    if isinstance(msg, dict) and msg.get("role") == "user":
                        text = extract_text_from_content(msg.get("content"))
                        if base_ts and text:
                            records.append(Record("Continue", base_ts, text, None, sf.stem, False, str(sf)))
                            cnt += 1
            except Exception:
                pass
        footprints.append({
            "name": "Continue",
            "path": "~/.continue",
            "status": "parsed" if cnt > 0 else "footprint_only",
            "records_total": cnt,
        })

    # 3. OpenCode (~/.local/share/opencode)
    oc_dir = home / ".local" / "share" / "opencode"
    if oc_dir.exists():
        cnt = 0
        for mf in oc_dir.glob("storage/message/*/*.json"):
            fid = file_identity(str(mf))
            if not fid or fid in seen_files:
                continue
            seen_files.add(fid)
            try:
                obj = json.loads(mf.read_text(encoding="utf-8", errors="ignore"))
                if isinstance(obj, dict) and obj.get("role") == "user":
                    dt = parse_timestamp((obj.get("time") or {}).get("created") or obj.get("createdAt"))
                    text = extract_text_from_content(obj.get("content") or obj.get("text"))
                    if dt and text:
                        records.append(Record("OpenCode", dt, text, None, obj.get("sessionID"), False, str(mf)))
                        cnt += 1
            except Exception:
                pass
        footprints.append({
            "name": "OpenCode",
            "path": "~/.local/share/opencode",
            "status": "parsed" if cnt > 0 else "footprint_only",
            "records_total": cnt,
        })

    # 4. Leftover / Uninstalled / Desktop AI Footprint Discovery (non-intrusive directory existence check)
    already_named = {fp["name"].lower() for fp in footprints}
    candidate_footprints = [
        ("CodeBuddy", [home / ".codebuddy", *[r / "CodeBuddyExtension" for r in app_support_roots()]]),
        ("Claude Desktop", [r / "Claude" for r in app_support_roots()]),
        ("ChatGPT / OpenAI Desktop", [r / "OpenAI" for r in app_support_roots()] + [r / "com.openai.chat" for r in app_support_roots()]),
        ("OpenClaw", [home / ".openclaw", *[r / "com.openclaw.ooclaw" for r in app_support_roots()]]),
        ("Windsurf", [home / ".codeium", *[r / "Windsurf" for r in app_support_roots()]]),
        ("Trae", [r / "Trae" for r in app_support_roots()]),
        ("Zed", [r / "Zed" for r in app_support_roots()]),
        ("Kiro", [home / ".kiro", *[r / "Kiro" for r in app_support_roots()]]),
        ("Aider", [home / ".aider.chat.history.md", home / ".aider"]),
        ("Goose", [home / ".config" / "goose", home / ".local" / "share" / "goose"]),
        ("Amp", [home / ".amp", home / ".config" / "amp"]),
        ("Cherry Studio", [r / "CherryStudio" for r in app_support_roots()]),
        ("Chatbox", [r / "xyz.chatboxapp.app" for r in app_support_roots()]),
        ("LM Studio", [home / ".lmstudio", home / ".cache" / "lm-studio"]),
        ("Ollama", [home / ".ollama"]),
        ("Warp", [home / ".warp"]),
        ("t3code", [r / "t3code-v2" for r in app_support_roots()]),
        ("Doubao", [home / "Doubao", *[r / "DoubaoIme" for r in app_support_roots()]]),
        ("Kimi Code", [home / ".kimi", home / ".config" / "kimi"]),
        ("Qoder", [home / ".qoder", *[r / "Qoder" for r in app_support_roots()]]),
        ("Pi Coding Agent", [home / ".pi", home / ".config" / "pi"]),
        ("DeepSeek Harness", [home / ".deepseek", home / ".dsh"]),
    ]
    for name, paths in candidate_footprints:
        if name.lower() in already_named:
            continue
        existing = [p for p in paths if p.exists()]
        if existing:
            # Estimate last modified date of the footprint directory
            try:
                mtime = max(p.stat().st_mtime for p in existing)
                last_seen = datetime.datetime.fromtimestamp(mtime, tz=LOCAL_TZ).strftime("%Y-%m-%d")
            except Exception:
                last_seen = None
            footprints.append({
                "name": name,
                "path": str(existing[0]).replace(str(home), "~"),
                "status": "footprint_detected_no_plaintext_logs",
                "records_total": 0,
                "last_modified": last_seen,
            })

    return records


# ---------------------------------------------------------------------------
# Language Fingerprints, Probes, Catchphrase Discovery & Tech Terms
# ---------------------------------------------------------------------------

SOCIAL_PROBES = [
    {"id": "shibushi", "label": "是不是", "category": "confirmation", "patterns": [r"是不是", r"对不对", r"对吗", r"\bis it\b", r"\bright\?"]},
    {"id": "weishenme", "label": "为什么", "category": "curiosity", "patterns": [r"为什么", r"为啥", r"怎么回事", r"\bwhy\b"]},
    {"id": "wojuede", "label": "我觉得", "category": "pitching", "patterns": [r"我觉得", r"我认为", r"我想", r"\bi think\b"]},
    {"id": "nijuede", "label": "你觉得", "category": "sparring", "patterns": [r"你觉得", r"怎么看", r"你认为", r"\bdo you think\b", r"\bwhat do you think\b"]},
]

# Exact single-term probes matching the classic 4-word slice (strict Chinese exact match)
CLASSIC_FOUR = ["是不是", "为什么", "我觉得", "你觉得"]

POLITENESS_RE = re.compile(r"(请|谢谢|感谢|麻烦|劳驾|辛苦|\bplease\b|\bthanks\b|\bthank you\b)", re.IGNORECASE)
PUSHBACK_RE = re.compile(r"(不对|不是这个意思|搞错了|重来|别废话|太丑|好丑|不要这样|错了|还是不行|没生效|\bwrong\b|\bnot what i\b|\bredo\b)", re.IGNORECASE)
WOW_RE = re.compile(
    r"(卧槽|我靠|牛逼|牛掰|太牛|好牛|太强了|好强|真强|绝了|太爽了|好爽|真爽|太丝滑|惊艳|震撼|完美|神器|yyds|\bawesome\b|\binsane\b|\bamazing\b|\bmind\s*blown\b|\bgenius\b)",
    re.IGNORECASE,
)
QUESTION_RE = re.compile(r"([?？]|吗$|呢$|是不是|为什么|怎么|能不能|有没有|可以吗)")


def normalize_model_label(raw: str) -> Optional[Tuple[str, str]]:
    """Normalize internal model identifiers into (vendor_family, clean_readable_name)."""
    if not raw or not isinstance(raw, str):
        return None
    low = raw.strip().lower()
    if not low or low.startswith("<") or "placeholder" in low or low in ("default", "premium", "auto", "unknown"):
        return None
    if low.startswith("gpt-") or "codex" in low or low.startswith("o1") or low.startswith("o3") or low.startswith("o4"):
        clean = re.sub(r"-\d{8}$", "", raw.strip())
        return ("OpenAI", clean)
    if "gemini" in low:
        # Collapse internal tier/effort suffixes into clean display family
        base = re.sub(r"-(tiered|high|medium|low|xhigh|flash|pro)(-high|-xhigh|-medium|-low)?$", "", low)
        if "neon" in low:
            return ("Google", "Gemini 4 Neon")
        if "hydrogen" in low:
            return ("Google", "Gemini 4 Hydrogen")
        return ("Google", base.replace("-", " ").title())
    if "claude" in low:
        clean = re.sub(r"-(medium|high|low|xhigh)?-?thinking(-high|-medium)?$", "", low)
        clean = re.sub(r"-\d{8}$", "", clean)
        parts = [p.capitalize() if not p[0].isdigit() else p for p in clean.split("-")]
        return ("Anthropic", " ".join(parts).replace(" 5 5", " 5.5").replace(" 4 8", " 4.8").replace(" 4 6", " 4.6"))
    if "composer" in low:
        return ("Cursor", raw.strip().replace("-", " ").title())
    if "deepseek" in low:
        return ("DeepSeek", raw.strip())
    if "qwen" in low:
        return ("Qwen", raw.strip())
    if "kimi" in low:
        return ("Moonshot", raw.strip())
    return ("Other", raw.strip())
STANDALONE_Q_RE = re.compile(r"^[?？]+$")

# Stop fragments for auto-discovering personal catchphrases (Chinese 2-4 char openings/phrases)
ZH_STOP_PHRASES = {
    "一个", "这个", "那个", "一下", "可以", "现在", "已经", "没有", "不是", "还是",
    "就是", "然后", "因为", "所以", "如果", "但是", "或者", "以及", "需要", "应该",
    "开始", "继续", "直接", "这里", "那里", "这样", "那样", "里面", "上面", "下面",
    "什么", "怎么", "哪些", "多少", "时候", "问题", "文件", "代码", "页面", "功能",
    "数据", "结果", "内容", "信息", "系统", "脚本", "目录", "路径", "日志", "配置",
    "一下这", "看下这", "帮我看", "看一下", "帮我", "看下", "我们", "你们", "他们",
    "自己", "知道", "出来", "进来", "回去", "过去", "起来", "下来", "之后", "之前",
    "有没有", "能不能", "是不是", "为什么", "我觉得", "你觉得",
}

TECH_VOCAB = {
    "python", "typescript", "javascript", "react", "nextjs", "next.js", "vue", "svelte",
    "tailwind", "css", "html", "svg", "canvas", "webgl", "three.js", "gsap",
    "node", "bun", "deno", "rust", "go", "golang", "swift", "flutter", "dart", "kotlin",
    "sqlite", "postgres", "postgresql", "supabase", "redis", "docker", "vercel", "cloudflare",
    "git", "gitlab", "github", "mcp", "skill", "skills", "agent", "agents", "subagent",
    "prompt", "rag", "llm", "tts", "asr", "whisper", "ffmpeg", "playwright", "chrome",
    "figma", "posthog", "ga4", "seo", "stripe", "feishu", "lark", "obsidian",
    "hyperframes", "remotion", "blender", "video", "audio", "podcast", "trace", "eval",
    "i18n", "l10n", "prd", "api", "oauth", "jwt", "rls", "webhook", "cron", "daemon",
    "codex", "claude", "gemini", "antigravity", "cursor", "windsurf", "cline", "opencode",
    "elevenlabs", "minimax", "deepseek", "openrouter", "vertex", "netlify", "xiaohongshu",
    "tiktok", "reddit", "producthunt", "postiz", "gsheets", "katex", "mermaid", "echarts",
    "xcode", "ios", "android", "tauri", "electron", "fastapi", "prisma", "drizzle",
}


def discover_personal_phrases(living_short_texts: List[str], top_k: int = 8) -> List[Dict[str, Any]]:
    """Find user's genuinely recurring natural Chinese conversational phrases beyond the classic 4."""
    counter: collections.Counter = collections.Counter()
    # Look specifically at clause openers & recurring conversational 2-4 char chunks
    clause_re = re.compile(r"[\u4e00-\u9fff]{2,}")
    opener_whitelist = [
        "帮我看看", "看一下", "看下", "你看看", "先别", "等等", "不对", "其实",
        "好像", "感觉", "或者", "换句话说", "也就是说", "先确认", "直接", "重新",
        "有没有可能", "能不能", "合不合理", "算了", "等等我", "先不管", "帮我写",
        "帮我改", "帮我查", "帮我做", "继续", "太丑了", "好丑", "奇怪", "等等看",
        "我感觉", "我记得", "我想问", "我怀疑", "说白了", "顺便", "先跑", "试一下",
        "对比一下", "整理一下", "梳理一下", "检查一下", "确认一下", "优化一下",
    ]
    for t in living_short_texts:
        for phrase in opener_whitelist:
            if phrase in t:
                counter[phrase] += 1

    # Also mine frequent 3-4 char Chinese clause openers that appear >= 12 times
    mined: collections.Counter = collections.Counter()
    for t in living_short_texts:
        segs = clause_re.findall(t)
        seen_in_msg: Set[str] = set()
        for seg in segs[:2]:
            for n in (4, 3):
                if len(seg) >= n:
                    cand = seg[:n]
                    if cand not in ZH_STOP_PHRASES and cand not in seen_in_msg:
                        if not any(c in cand for c in CLASSIC_FOUR):
                            seen_in_msg.add(cand)
                            mined[cand] += 1
    # Merge mined phrases while rejecting truncated prefixes of longer phrases
    for phrase, cnt in mined.most_common(20):
        if cnt >= 12 and phrase not in counter:
            # Skip if this phrase is a prefix/substring of an already-counted or equally-frequent longer phrase
            if any(phrase != other and phrase in other and mined[other] >= cnt * 0.75 for other in mined):
                continue
            if any(phrase != existing and (phrase in existing or existing in phrase) and counter[existing] >= cnt * 0.75 for existing in counter):
                continue
            counter[phrase] = cnt

    # Final overlap prune: drop truncated prefix if longer phrase captures >= 75% of its count
    items = [(p, c) for p, c in counter.most_common(top_k + 12) if c >= 5 and p not in CLASSIC_FOUR]
    pruned = []
    for p, c in items:
        if any(p != op and p in op and oc >= c * 0.75 for op, oc in items):
            continue
        pruned.append({"phrase": p, "count": c})
        if len(pruned) >= top_k:
            break
    return pruned


# ---------------------------------------------------------------------------
# Main Aggregation Engine
# ---------------------------------------------------------------------------

def aggregate(
    all_records: List[Record],
    year: int,
    footprints: List[Dict[str, Any]],
    deep_stats: Dict[str, Dict[str, Any]],
) -> Dict[str, Any]:
    # Deduplicate by (agent, floor_second, text_hash)
    deduped: List[Record] = []
    seen_keys: Set[Tuple[str, int, str]] = set()
    for r in all_records:
        sec = int(r.ts.timestamp())
        h = hashlib.md5(r.text.strip().encode("utf-8", errors="ignore")).hexdigest()[:12]
        k = (r.agent, sec // 2, h)
        if k in seen_keys:
            continue
        seen_keys.add(k)
        deduped.append(r)

    deduped.sort(key=lambda r: r.ts)

    all_years = sorted({r.ts.year for r in deduped})
    year_records = [r for r in deduped if r.ts.year == year]

    if not year_records:
        return {
            "meta": {
                "year": year,
                "generated_at": datetime.datetime.now(tz=LOCAL_TZ).isoformat(),
                "total_records_in_year": 0,
                "available_years": all_years,
            },
            "footprints": footprints,
            "error": f"No records found for year {year}. Available years: {all_years}",
        }

    # Global accumulators
    daily_counts: collections.Counter = collections.Counter()
    daily_agents: Dict[str, collections.Counter] = collections.defaultdict(collections.Counter)
    daily_projects: Dict[str, collections.Counter] = collections.defaultdict(collections.Counter)
    daily_hours: Dict[str, Set[int]] = collections.defaultdict(set)
    hourly_counts = [0] * 24
    hourly_living = [0] * 24

    monthly_buckets: Dict[int, Dict[str, Any]] = {
        m: {
            "month": m,
            "total": 0,
            "living_short": 0,
            "living_long": 0,
            "active_days": set(),
            "late_night": 0,
            "agents": collections.Counter(),
            "projects": collections.Counter(),
            "tech_terms": collections.Counter(),
            "weekly_bins": [0, 0, 0, 0, 0],
            "samples": [],
            "total_chars": 0,
        }
        for m in range(1, 13)
    }

    agent_buckets: Dict[str, Dict[str, Any]] = collections.defaultdict(
        lambda: {
            "total": 0,
            "living_short": 0,
            "living_long": 0,
            "pasted_or_code": 0,
            "slash_cmds": 0,
            "total_chars": 0,
            "living_chars": 0,
            "questions": 0,
            "politeness": 0,
            "pushback": 0,
            "late_night": 0,
            "active_days": set(),
            "sessions": set(),
            "first_date": None,
            "last_date": None,
            "classic_four": collections.Counter(),
        }
    )

    project_counts: collections.Counter = collections.Counter()
    project_quarters: Dict[str, List[int]] = collections.defaultdict(lambda: [0, 0, 0, 0])
    tech_counts: collections.Counter = collections.Counter()
    tech_quarters: Dict[str, List[int]] = collections.defaultdict(lambda: [0, 0, 0, 0])
    tech_days: Dict[str, Set[str]] = collections.defaultdict(set)

    classic_four_counts: collections.Counter = collections.Counter()
    social_probe_counts: collections.Counter = collections.Counter()
    quarterly_politeness = [{"living": 0, "polite": 0, "pushback": 0} for _ in range(4)]

    living_short_texts: List[str] = []
    living_short_total = 0
    living_long_total = 0
    total_human_chars = 0
    standalone_q_count = 0
    late_night_samples: List[Dict[str, Any]] = []
    earliest_morning: Optional[Tuple[int, Record]] = None
    latest_night: Optional[Tuple[int, Record]] = None
    prev_record_ts: Optional[datetime.datetime] = None
    style_quote_candidates: List[Dict[str, Any]] = []
    wow_moments_count = 0
    wow_word_counts: collections.Counter = collections.Counter()
    wow_samples: List[Dict[str, Any]] = []

    for r in year_records:
        cls = classify_message(r.text, r.has_pasted)
        if cls["is_system"]:
            continue

        day_str = r.ts.strftime("%Y-%m-%d")
        hour = r.ts.hour
        month = r.ts.month
        quarter = (month - 1) // 3
        week_in_month = min(4, (r.ts.day - 1) // 7)

        daily_counts[day_str] += 1
        daily_agents[day_str][r.agent] += 1
        daily_hours[day_str].add(hour)
        if r.project:
            daily_projects[day_str][r.project] += 1
            project_counts[r.project] += 1
            project_quarters[r.project][quarter] += 1

        hourly_counts[hour] += 1
        is_late_night = 0 <= hour < 5

        mb = monthly_buckets[month]
        mb["total"] += 1
        mb["active_days"].add(day_str)
        mb["agents"][r.agent] += 1
        mb["weekly_bins"][week_in_month] += 1
        if r.project:
            mb["projects"][r.project] += 1
        if is_late_night:
            mb["late_night"] += 1

        ab = agent_buckets[r.agent]
        ab["total"] += 1
        ab["active_days"].add(day_str)
        if r.session_id:
            ab["sessions"].add(r.session_id)
        if ab["first_date"] is None or day_str < ab["first_date"]:
            ab["first_date"] = day_str
        if ab["last_date"] is None or day_str > ab["last_date"]:
            ab["last_date"] = day_str
        ab["total_chars"] += cls["length"]
        if cls["is_slash"]:
            ab["slash_cmds"] += 1
        if cls["looks_pasted"]:
            ab["pasted_or_code"] += 1
        if is_late_night:
            ab["late_night"] += 1

        # Tech term detection (case-insensitive word match)
        low_text = r.text.lower()
        found_terms = set(re.findall(r"\b[a-z][a-z0-9.\-]{1,18}\b", low_text)) & TECH_VOCAB
        for term in found_terms:
            tech_counts[term] += 1
            tech_quarters[term][quarter] += 1
            tech_days[term].add(day_str)
            mb["tech_terms"][term] += 1

        if cls["is_living_short"] or cls["is_living_long"]:
            total_human_chars += cls["length"]
            ab["living_chars"] += cls["length"]
            mb["total_chars"] += cls["length"]
            hourly_living[hour] += 1
            w_hits = WOW_RE.findall(r.text)
            if w_hits:
                wow_moments_count += 1
                for w in {x.lower() for x in w_hits}:
                    wow_word_counts[w] += 1
                if len(wow_samples) < 8 and cls["length"] <= 80:
                    wow_samples.append({
                        "date": day_str,
                        "agent": r.agent,
                        "word": w_hits[0],
                        "text": sanitize_snippet(r.text, 64),
                    })

        if cls["is_living_long"]:
            living_long_total += 1
            ab["living_long"] += 1
            mb["living_long"] += 1

        if cls["is_living_short"]:
            living_short_total += 1
            ab["living_short"] += 1
            mb["living_short"] += 1
            living_short_texts.append(r.text.strip())

            # Classic 4 exact Chinese counts (strictly <=100 chars, no URL, no code/paste)
            if cls["is_cjk"] and cls["length"] <= 100:
                for w in CLASSIC_FOUR:
                    if w in r.text:
                        classic_four_counts[w] += 1
                        ab["classic_four"][w] += 1

            # Bilingual grouped probes
            for probe in SOCIAL_PROBES:
                if any(re.search(pat, r.text, re.IGNORECASE) for pat in probe["patterns"]):
                    social_probe_counts[probe["id"]] += 1

            if STANDALONE_Q_RE.match(r.text.strip()):
                standalone_q_count += 1
            if QUESTION_RE.search(r.text.strip()):
                ab["questions"] += 1
            if POLITENESS_RE.search(r.text):
                ab["politeness"] += 1
                quarterly_politeness[quarter]["polite"] += 1
            if PUSHBACK_RE.search(r.text):
                ab["pushback"] += 1
                quarterly_politeness[quarter]["pushback"] += 1
            quarterly_politeness[quarter]["living"] += 1

            # Collect representative sanitized monthly samples (prefer medium 12-65 char natural lines)
            if 10 <= cls["length"] <= 72 and len(mb["samples"]) < 40:
                mb["samples"].append({
                    "date": day_str,
                    "time": r.ts.strftime("%H:%M"),
                    "agent": r.agent,
                    "text": sanitize_snippet(r.text, 72),
                })

            # Track genuine late-night closing (01:00 - 06:59 when continuous from night, or 01:00 - 05:15)
            is_continuous_night = (
                prev_record_ts is not None
                and 0 <= (r.ts - prev_record_ts).total_seconds() <= 5400
                and prev_record_ts.hour in (22, 23, 0, 1, 2, 3, 4, 5, 6)
            )
            if (1 <= hour <= 4 or (hour in (5, 6) and is_continuous_night)) and 6 <= cls["length"] <= 80:
                minute_of_night = hour * 60 + r.ts.minute
                if latest_night is None or minute_of_night > latest_night[0]:
                    latest_night = (minute_of_night, r)
                if len(late_night_samples) < 30:
                    late_night_samples.append({
                        "date": day_str,
                        "time": r.ts.strftime("%H:%M"),
                        "agent": r.agent,
                        "text": sanitize_snippet(r.text, 72),
                    })
            if 6 <= hour <= 9 and not is_continuous_night and 8 <= cls["length"] <= 72:
                minute_of_day = hour * 60 + r.ts.minute
                if earliest_morning is None or minute_of_day < earliest_morning[0]:
                    earliest_morning = (minute_of_day, r)

            # Collect crisp 6-26 char natural conversational style quote candidates
            if cls["is_cjk"] and 6 <= cls["length"] <= 26 and "\n" not in r.text.strip():
                if not re.search(r"[/\\{}\[\]<>]|https?://|@|\.(py|ts|js|json|md|html|css|sql)", r.text):
                    if len(style_quote_candidates) < 200:
                        style_quote_candidates.append({
                            "date": day_str,
                            "agent": r.agent,
                            "text": sanitize_snippet(r.text, 30),
                        })

        prev_record_ts = r.ts

    # Active days & longest streak
    active_dates = sorted(daily_counts.keys())
    longest_streak = 0
    longest_streak_range = None
    cur_streak = 0
    cur_start = None
    prev_dt = None
    for ds in active_dates:
        d = datetime.date.fromisoformat(ds)
        if prev_dt and (d - prev_dt).days == 1:
            cur_streak += 1
        else:
            cur_streak = 1
            cur_start = ds
        if cur_streak > longest_streak:
            longest_streak = cur_streak
            longest_streak_range = [cur_start, ds]
        prev_dt = d

    # Chattiest day
    chattiest_day = None
    if daily_counts:
        top_day, top_cnt = daily_counts.most_common(1)[0]
        hrs = sorted(daily_hours[top_day])
        chattiest_day = {
            "date": top_day,
            "messages": top_cnt,
            "agents": dict(daily_agents[top_day].most_common()),
            "top_project": daily_projects[top_day].most_common(1)[0][0] if daily_projects[top_day] else None,
            "hour_span": [f"{hrs[0]:02d}:00", f"{hrs[-1]:02d}:59"] if hrs else None,
        }

    # Build 12 monthly rings
    max_month_total = max((mb["total"] for mb in monthly_buckets.values()), default=1) or 1
    monthly_rings = []
    for m in range(1, 13):
        mb = monthly_buckets[m]
        # Pick up to 3 well-spaced sanitized samples for the Agent to synthesize a monthly caption
        samples = mb["samples"]
        picked = []
        if samples:
            step = max(1, len(samples) // 3)
            picked = samples[::step][:3]
        monthly_rings.append({
            "month": m,
            "label": f"{year}.{m:02d}",
            "messages": mb["total"],
            "living_short": mb["living_short"],
            "living_long": mb["living_long"],
            "active_days": len(mb["active_days"]),
            "late_night": mb["late_night"],
            "density": round(mb["total"] / max_month_total, 4),
            "weekly_bins": mb["weekly_bins"],
            "top_agent": mb["agents"].most_common(1)[0][0] if mb["agents"] else None,
            "agent_mix": dict(mb["agents"].most_common()),
            "top_projects": [p for p, _ in mb["projects"].most_common(3)],
            "top_terms": [t for t, _ in mb["tech_terms"].most_common(5)],
            "local_samples": picked,
        })

    # Clock peak analysis
    peak_hour = max(range(24), key=lambda h: hourly_counts[h])
    late_hours = [0, 1, 2, 3, 4]
    late_night_total = sum(hourly_counts[h] for h in late_hours)
    peak_late_hour = max(late_hours, key=lambda h: hourly_counts[h])

    # Brief obsessions: domain/tech terms or proper-looking project tokens that flare up
    # sharply inside a short burst window (<= 14 calendar days, <= 8 active days, >= 5 mentions)
    brief_obsessions = []
    generic_en = {
        "the", "and", "for", "that", "this", "with", "from", "have", "not", "you", "your",
        "are", "was", "can", "will", "but", "all", "one", "out", "use", "get", "set", "add",
        "run", "fix", "new", "old", "now", "how", "why", "what", "when", "where", "which",
        "true", "false", "null", "none", "json", "file", "code", "test", "data", "page",
        "user", "text", "list", "type", "name", "path", "line", "time", "date", "item",
        "http", "https", "com", "org", "png", "jpg", "svg", "pdf", "csv", "txt", "log",
        "err", "error", "info", "warn", "debug", "main", "index", "app", "src", "dist",
        "build", "dev", "prod", "local", "check", "update", "create", "delete", "read",
        "write", "open", "close", "start", "stop", "help", "please", "thanks", "yes", "ok",
        "release", "approval", "signed", "requires", "briefly", "acknowledge", "dedicated",
        "review", "change", "changes", "status", "report", "summary", "should", "would",
        "could", "before", "after", "about", "there", "their", "these", "those", "other",
        "first", "second", "third", "final", "draft", "ready", "still", "again", "already",
        "default", "current", "target", "output", "input", "value", "result", "state", "mode",
        "step", "steps", "task", "tasks", "work", "done", "make", "need", "want", "like",
        "look", "keep", "only", "just", "more", "most", "some", "each", "both", "same",
        "also", "then", "into", "over", "under", "next", "last", "here", "back", "down",
        "message", "messages", "response", "request", "session", "context", "system", "model",
    }
    # 1) Check TECH_VOCAB terms for short intense bursts
    for term, cnt in tech_counts.most_common():
        days = sorted(tech_days[term])
        if cnt >= 5 and 1 <= len(days) <= 9:
            span = (datetime.date.fromisoformat(days[-1]) - datetime.date.fromisoformat(days[0])).days + 1
            if span <= 16:
                brief_obsessions.append({
                    "term": term,
                    "mentions": cnt,
                    "active_days": len(days),
                    "window": [days[0], days[-1]],
                })
    # 2) Also check hyphenated/snake/CamelCase tool or project tokens in unique living messages
    seen_burst_lines: Set[str] = set()
    burst_counts: collections.Counter = collections.Counter()
    burst_day_counts: Dict[str, collections.Counter] = collections.defaultdict(collections.Counter)
    for r in year_records:
        c = classify_message(r.text, r.has_pasted)
        if not c["is_living_short"]:
            continue
        norm_line = r.text.strip()[:80]
        if norm_line in seen_burst_lines:
            continue
        seen_burst_lines.add(norm_line)
        day_s = r.ts.strftime("%Y-%m-%d")
        tokens = set(re.findall(r"\b(?:[A-Z][a-zA-Z0-9]{2,18}|[a-z][a-z0-9]*(?:[-_][a-z0-9]+)+)\b", r.text))
        for tok in tokens:
            low = tok.lower()
            if low in generic_en or low in TECH_VOCAB or len(low) < 4:
                continue
            burst_counts[tok] += 1
            burst_day_counts[tok][day_s] += 1

    existing_obs = {b["term"].lower() for b in brief_obsessions}
    for tok, total_cnt in burst_counts.most_common(60):
        if total_cnt < 6 or tok.lower() in existing_obs:
            continue
        days = sorted(burst_day_counts[tok].keys())
        span = (datetime.date.fromisoformat(days[-1]) - datetime.date.fromisoformat(days[0])).days + 1
        if span <= 14 and len(days) <= 7:
            brief_obsessions.append({
                "term": tok,
                "mentions": total_cnt,
                "active_days": len(days),
                "window": [days[0], days[-1]],
            })
            existing_obs.add(tok.lower())
        if len(brief_obsessions) >= 8:
            break
    brief_obsessions.sort(key=lambda x: -x["mentions"])
    brief_obsessions = brief_obsessions[:8]

    # Agent roster summary
    total_valid_msgs = sum(ab["total"] for ab in agent_buckets.values()) or 1
    agents_summary = []
    for name, ab in sorted(agent_buckets.items(), key=lambda kv: -kv[1]["total"]):
        ls = ab["living_short"] or 1
        entry = {
            "name": name,
            "messages": ab["total"],
            "share_pct": round(ab["total"] * 100.0 / total_valid_msgs, 1),
            "active_days": len(ab["active_days"]),
            "sessions_seen": len(ab["sessions"]),
            "date_range": [ab["first_date"], ab["last_date"]],
            "living_short": ab["living_short"],
            "living_long": ab["living_long"],
            "avg_living_chars": round(ab["living_chars"] / max(1, ab["living_short"] + ab["living_long"]), 1),
            "question_pct": round(ab["questions"] * 100.0 / ls, 1),
            "politeness_pct": round(ab["politeness"] * 100.0 / ls, 1),
            "pushback_pct": round(ab["pushback"] * 100.0 / ls, 1),
            "late_night_msgs": ab["late_night"],
            "classic_four": dict(ab["classic_four"]),
            "deep_stats": deep_stats.get(name),
        }
        agents_summary.append(entry)

    # Quarterly politeness trend
    q_trend = []
    for idx, q in enumerate(quarterly_politeness):
        denom = q["living"] or 1
        q_trend.append({
            "quarter": f"Q{idx + 1}",
            "living_short": q["living"],
            "politeness_pct": round(q["polite"] * 100.0 / denom, 1) if q["living"] else None,
            "pushback_pct": round(q["pushback"] * 100.0 / denom, 1) if q["living"] else None,
        })

    # Daily heatmap series (Jan 1 .. Dec 31)
    start_day = datetime.date(year, 1, 1)
    end_day = datetime.date(year, 12, 31)
    heatmap = []
    cur = start_day
    while cur <= end_day:
        ds = cur.isoformat()
        heatmap.append({"d": ds, "n": daily_counts.get(ds, 0)})
        cur += datetime.timedelta(days=1)

    # Personal catchphrase discovery
    personal_phrases = discover_personal_phrases(living_short_texts, top_k=8)

    # Sample up to 6 spread-out late-night local_only moments
    picked_late = []
    if late_night_samples:
        step = max(1, len(late_night_samples) // 6)
        picked_late = late_night_samples[::step][:6]

    # Detect SaveSlot presence (strictly passive boolean for optional Skill tail step)
    saveslot_present = (Path.home() / ".saveslot").exists()

    # Aggregate clean normalized models invoked across all agents + chronological adoption timeline
    models_by_family: Dict[str, collections.Counter] = collections.defaultdict(collections.Counter)
    model_timeline_acc: Dict[Tuple[str, str], Dict[str, Any]] = {}
    for name, ds in deep_stats.items():
        if not ds:
            continue
        spans = ds.get("model_spans") or {}
        for raw_m, cnt in (ds.get("top_models") or []):
            norm = normalize_model_label(raw_m)
            if norm:
                fam, label = norm
                models_by_family[fam][label] += int(cnt)
                sp = spans.get(raw_m)
                key = (fam, label)
                if key not in model_timeline_acc:
                    model_timeline_acc[key] = {
                        "family": fam,
                        "name": label,
                        "hits": 0,
                        "first_seen": sp[0] if sp else None,
                        "last_seen": sp[1] if sp else None,
                        "agents": set(),
                    }
                acc = model_timeline_acc[key]
                acc["hits"] += int(cnt)
                acc["agents"].add(name)
                if sp:
                    if not acc["first_seen"] or sp[0] < acc["first_seen"]:
                        acc["first_seen"] = sp[0]
                    if not acc["last_seen"] or sp[1] > acc["last_seen"]:
                        acc["last_seen"] = sp[1]

    models_roster = [
        {
            "family": fam,
            "models": [{"name": m, "hits": c} for m, c in counter.most_common(6)],
            "model_count": len(counter),
        }
        for fam, counter in sorted(models_by_family.items(), key=lambda kv: -sum(kv[1].values()))
    ]
    models_timeline = sorted(
        [
            {
                "family": v["family"],
                "name": v["name"],
                "hits": v["hits"],
                "first_seen": v["first_seen"],
                "last_seen": v["last_seen"],
                "agents": sorted(v["agents"]),
            }
            for v in model_timeline_acc.values()
            if v["first_seen"] and v["first_seen"].startswith(f"{year}-")
        ],
        key=lambda x: (x["first_seen"], -x["hits"]),
    )
    total_distinct_models = sum(x["model_count"] for x in models_roster)

    # Observed deep metrics aggregate + transparent cache-aware API cost valuation
    observed_tool_calls = 0
    observed_tokens = 0
    estimated_api_cost_usd = 0.0
    covered_msgs_for_leverage = 0
    observed_sources = []
    combined_action_mix = {"commands": 0, "file_edits": 0, "mcp_calls": 0, "web_searches": 0}
    for name, ds in deep_stats.items():
        if not ds:
            continue
        tc = ds.get("tool_calls_observed") or 0
        tk = ds.get("tokens_used_total") or 0
        if tc > 0 or tk > 0:
            observed_tool_calls += tc
            observed_tokens += tk
            if ds.get("coverage_note") in ("full_sqlite", "full_transcripts"):
                covered_msgs_for_leverage += agent_buckets[name]["total"] if name in agent_buckets else 0
            observed_sources.append({"agent": name, "coverage": ds.get("coverage_note", "partial")})
            tb = ds.get("tokens_breakdown")
            if tb:
                # Exact frontier pricing with cache read discount: in $2.50/M, cache $0.25/M, out $15/M
                estimated_api_cost_usd += (
                    (tb.get("input", 0) / 1e6) * 2.50
                    + (tb.get("cache_read", 0) / 1e6) * 0.25
                    + (tb.get("output", 0) / 1e6) * 15.00
                )
            elif tk > 0:
                # Aggregate tokens (high cache-hit agent loop ~88% cached): blended $0.42/M
                estimated_api_cost_usd += (tk / 1e6) * 0.42
            am = ds.get("action_mix") or {}
            for k in combined_action_mix:
                combined_action_mix[k] += am.get(k, 0)

    # Collaboration Autonomy / Leverage Assessment (grounded in real actions per human turn)
    leverage_ratio = round(observed_tool_calls / max(1, covered_msgs_for_leverage), 1) if covered_msgs_for_leverage else None
    if leverage_ratio is None:
        autonomy_level = "L3"
    elif leverage_ratio >= 18:
        autonomy_level = "L5"
    elif leverage_ratio >= 8:
        autonomy_level = "L4"
    elif leverage_ratio >= 3.5:
        autonomy_level = "L3"
    else:
        autonomy_level = "L2"

    # Vibe Coder MBTI Personality (100% deterministic from observable local telemetry)
    def clamp_pct(v: float, lo: int = 14, hi: int = 88) -> int:
        iv = int(round(max(lo, min(hi, v))))
        return iv if iv != 50 else 48

    total_ls_all = sum(ab["living_short"] for ab in agent_buckets.values()) or 1
    total_polite_all = sum(ab["politeness"] for ab in agent_buckets.values())
    total_pushback_all = sum(ab["pushback"] for ab in agent_buckets.values())
    overall_polite_pct = round(total_polite_all * 100.0 / total_ls_all, 1)
    overall_pushback_pct = round(total_pushback_all * 100.0 / total_ls_all, 1)
    overall_avg_chars = round(total_human_chars / max(1, living_short_total + living_long_total), 1)
    wow_rate_pct = (wow_moments_count * 100.0 / total_valid_msgs) if total_valid_msgs else 0.0
    late_pct_val = (late_night_total * 100.0 / total_valid_msgs) if total_valid_msgs else 0.0
    living_pct_val = ((living_short_total + living_long_total) * 100.0 / total_valid_msgs) if total_valid_msgs else 80.0
    why_cnt = classic_four_counts.get("为什么", 0)
    shibushi_cnt = classic_four_counts.get("是不是", 0)
    wojuede_cnt = classic_four_counts.get("我觉得", 0)
    nijuede_cnt = classic_four_counts.get("你觉得", 0)
    why_ratio = (why_cnt * 100.0 / max(1, living_short_total))
    verify_ratio = ((why_cnt + shibushi_cnt) * 100.0 / max(1, living_short_total))

    if active_dates:
        elapsed_days = max(1, (datetime.date.fromisoformat(active_dates[-1]) - datetime.date.fromisoformat(active_dates[0])).days + 1)
    else:
        elapsed_days = 1
    attendance_pct = round(len(active_dates) * 100.0 / elapsed_days, 1)
    stance_ratio = (wojuede_cnt + 1.0) / (nijuede_cnt + 1.0)

    e_pct = clamp_pct(
        50.0
        + (overall_polite_pct - 2.5) * 4.5
        + (wow_rate_pct - 0.5) * 18.0
        + (overall_avg_chars - 58.0) * 0.22
        - (late_pct_val - 5.0) * 1.1
        - (min(longest_streak, 45) - 15) * 0.35
    )
    n_pct = clamp_pct(
        50.0
        + (min(leverage_ratio or 5.0, 24.0) - 6.0) * 1.25
        + (min(total_distinct_models, 16) - 4) * 1.35
        + (why_ratio - 2.0) * 3.2
        + (living_pct_val - 78.0) * 0.45
    )
    t_pct = clamp_pct(
        50.0
        + (3.5 - overall_polite_pct) * 5.5
        + (overall_pushback_pct - 2.5) * 2.8
        + (verify_ratio - 4.5) * 3.0
        + (0.5 - wow_rate_pct) * 8.5
    )
    j_pct = clamp_pct(
        50.0
        + (attendance_pct - 55.0) * 0.42
        + (min(longest_streak, 45) - 14) * 0.50
        + (min(stance_ratio, 3.0) - 1.25) * 9.5
    )

    mbti_code = (
        ("E" if e_pct > 50 else "I")
        + ("N" if n_pct > 50 else "S")
        + ("T" if t_pct > 50 else "F")
        + ("J" if j_pct > 50 else "P")
    )
    MBTI_PROFILES = {
        "INTJ": ("架构总控师", "System Architect", "先立边界再高杠杆委派，少废话、快收敛，把终端当安静的作战室。"),
        "INTP": ("根因解剖师", "Root-Cause Logician", "总爱多问一句「为什么」，顺着调用链一路摸到底层真相。"),
        "ENTJ": ("终端统帅", "Terminal Commander", "多端并行调度、目标极清晰，习惯把大工程拆成节奏紧凑的冲刺。"),
        "ENTP": ("边界爆破手", "Frontier Debater", "热衷高频对撞与模型尝鲜，用密集追问把方案逼出第二层解法。"),
        "ISTJ": ("稳健筑墙人", "Precision Builder", "出勤极稳、口径严谨，习惯一步一验收，把系统垒得结实可靠。"),
        "ISTP": ("冷面修造师", "Quiet Craftsman", "贴近代码与现场排查，出手简短精准，解决完问题立刻收工。"),
        "ESTJ": ("交付监工", "Execution Lead", "节奏明快、要求直给，盯住结果与落地进度，绝不让任务空转。"),
        "ESTP": ("现场热修侠", "Live Patcher", "哪里报错冲哪里，实战直觉极强，擅长在高压对话里快速救火。"),
        "INFJ": ("叙事构建者", "Quiet Visionary", "在克制与留白里推进长期作品，既在意底层结构，也在意人的感受。"),
        "INFP": ("深夜造梦师", "Midnight Maker", "习惯在安静时段与 AI 慢慢磨想法，为作品质感与表达反复推敲。"),
        "ENFJ": ("温柔编排者", "Warm Orchestrator", "把 AI 当真正的协作者，沟通礼貌舒展，善于引导出高完成度产出。"),
        "ENFP": ("灵感漫游者", "Idea Explorer", "兴趣版图广阔、高频试探新工具与新点子，总能聊出意外火花。"),
        "ISFJ": ("细节守夜人", "Detail Steward", "细心核对每一处文案与边界，温和而持久地把体验打磨到妥帖。"),
        "ISFP": ("像素打磨师", "Tactile Artisan", "对视觉手感与交互细节极度敏感，愿意为一点点顺滑反复迭代。"),
        "ESFJ": ("高能搭子王", "Cheerful Partner", "反馈及时、互动热烈，会把 AI 的每一次漂亮输出大方夸出来。"),
        "ESFP": ("即兴抽卡人", "Live Jammer", "想到什么立刻开干，边聊边出原型，享受灵感当场变成作品的爽感。"),
    }
    m_title, m_en, m_desc = MBTI_PROFILES.get(mbti_code, ("终端协作者", "Vibe Coder", "在高频人机对话里走出自己的节奏。"))
    vibe_mbti = {
        "code": mbti_code,
        "title": m_title,
        "en_title": m_en,
        "summary": m_desc,
        "axes": [
            {
                "id": "IE",
                "left": {"code": "I", "label": "静默深潜"},
                "right": {"code": "E", "label": "高频外放"},
                "winner": "E" if e_pct > 50 else "I",
                "pct": e_pct if e_pct > 50 else (100 - e_pct),
                "left_pct": 100 - e_pct,
                "right_pct": e_pct,
                "evidence": f"礼貌词 {overall_polite_pct}% · 均长 {overall_avg_chars} 字 · 最长静默连击 {longest_streak} 天",
            },
            {
                "id": "NS",
                "left": {"code": "N", "label": "架构抽象"},
                "right": {"code": "S", "label": "贴地实操"},
                "winner": "N" if n_pct > 50 else "S",
                "pct": n_pct if n_pct > 50 else (100 - n_pct),
                "left_pct": n_pct,
                "right_pct": 100 - n_pct,
                "evidence": f"每轮撬动 {leverage_ratio or '--'} 步执行 · 尝鲜 {total_distinct_models} 个模型 · {why_cnt} 次「为什么」",
            },
            {
                "id": "TF",
                "left": {"code": "T", "label": "理性边界"},
                "right": {"code": "F", "label": "温度共鸣"},
                "winner": "T" if t_pct > 50 else "F",
                "pct": t_pct if t_pct > 50 else (100 - t_pct),
                "left_pct": t_pct,
                "right_pct": 100 - t_pct,
                "evidence": f"「是不是/为什么」共 {why_cnt + shibushi_cnt} 次 · 直接纠偏 {overall_pushback_pct}% · 礼貌词 {overall_polite_pct}%",
            },
            {
                "id": "JP",
                "left": {"code": "J", "label": "强收敛拍板"},
                "right": {"code": "P", "label": "开放漫游"},
                "winner": "J" if j_pct > 50 else "P",
                "pct": j_pct if j_pct > 50 else (100 - j_pct),
                "left_pct": j_pct,
                "right_pct": 100 - j_pct,
                "evidence": f"出勤率 {attendance_pct}% · 「我觉得」{wojuede_cnt} 次 vs 「你觉得」{nijuede_cnt} 次",
            },
        ],
    }

    # Pick up to 12 diverse short conversational style quotes for Agent curation
    picked_style_quotes = []
    if style_quote_candidates:
        step = max(1, len(style_quote_candidates) // 12)
        seen_q: Set[str] = set()
        for q in style_quote_candidates[::step]:
            if q["text"] not in seen_q:
                seen_q.add(q["text"])
                picked_style_quotes.append(q)
            if len(picked_style_quotes) >= 12:
                break

    return {
        "meta": {
            "year": year,
            "generated_at": datetime.datetime.now(tz=LOCAL_TZ).isoformat(),
            "timezone": str(LOCAL_TZ),
            "available_years": all_years,
            "first_record_date": active_dates[0] if active_dates else None,
            "last_record_date": active_dates[-1] if active_dates else None,
            "saveslot_local_detected": saveslot_present,
        },
        "overview": {
            "total_messages": total_valid_msgs,
            "living_short_messages": living_short_total,
            "living_long_messages": living_long_total,
            "living_ratio_pct": round((living_short_total + living_long_total) * 100.0 / total_valid_msgs, 1),
            "total_human_chars": total_human_chars,
            "active_days": len(active_dates),
            "longest_streak_days": longest_streak,
            "longest_streak_range": longest_streak_range,
            "parsed_agents_count": len(agents_summary),
            "total_footprints_count": len(footprints),
            "observed_tool_calls": observed_tool_calls,
            "observed_tokens": observed_tokens,
            "estimated_api_cost_usd": round(estimated_api_cost_usd),
            "cost_formula_note": "按主流前沿模型公开 API 缓存折算估算（未命中输入 $2.5/M、缓存命中 $0.25/M、输出 $15/M；总量日志按高缓存命中混合口径 $0.42/M），仅计入留存完整 Token 日志的端。",
            "autonomy_level": autonomy_level,
            "action_leverage_ratio": leverage_ratio,
            "action_mix": combined_action_mix,
            "vibe_mbti": vibe_mbti,
            "wow_moments": {
                "count": wow_moments_count,
                "top_words": [{"word": w, "count": c} for w, c in wow_word_counts.most_common(8)],
            },
            "models_used_count": total_distinct_models,
            "models_roster": models_roster,
            "models_timeline": models_timeline,
            "observed_deep_sources": observed_sources,
            "chattiest_day": chattiest_day,
        },
        "language_fingerprint": {
            "filter_rule": "仅统计 100 字以内、不含链接与代码块/粘贴内容的自然语言短输入",
            "living_short_denominator": living_short_total,
            "classic_four": [
                {"phrase": w, "count": classic_four_counts.get(w, 0)}
                for w in sorted(CLASSIC_FOUR, key=lambda x: -classic_four_counts.get(x, 0))
            ],
            "social_probes": [
                {"id": p["id"], "label": p["label"], "category": p["category"], "count": social_probe_counts.get(p["id"], 0)}
                for p in SOCIAL_PROBES
            ],
            "personal_catchphrases": personal_phrases,
            "standalone_question_marks": standalone_q_count,
            "quarterly_tone_trend": q_trend,
        },
        "time_clock": {
            "hourly_counts": hourly_counts,
            "hourly_living": hourly_living,
            "peak_hour": f"{peak_hour:02d}:00",
            "late_night_total": late_night_total,
            "late_night_pct": round(late_night_total * 100.0 / total_valid_msgs, 1),
            "peak_late_hour": f"{peak_late_hour:02d}:00",
            "latest_typed_moment": (
                {
                    "date": latest_night[1].ts.strftime("%Y-%m-%d"),
                    "time": latest_night[1].ts.strftime("%H:%M"),
                    "agent": latest_night[1].agent,
                    "text": sanitize_snippet(latest_night[1].text, 72),
                }
                if latest_night
                else None
            ),
            "earliest_typed_moment": (
                {
                    "date": earliest_morning[1].ts.strftime("%Y-%m-%d"),
                    "time": earliest_morning[1].ts.strftime("%H:%M"),
                    "agent": earliest_morning[1].agent,
                    "text": sanitize_snippet(earliest_morning[1].text, 72),
                }
                if earliest_morning
                else None
            ),
        },
        "monthly_rings": monthly_rings,
        "agents": agents_summary,
        "topics": {
            "top_projects": [
                {"name": name, "messages": cnt, "quarters": project_quarters[name]}
                for name, cnt in project_counts.most_common(12)
            ],
            "top_tech_terms": [
                {"term": term, "mentions": cnt, "quarters": tech_quarters[term]}
                for term, cnt in tech_counts.most_common(18)
            ],
            "brief_obsessions": brief_obsessions,
        },
        "footprints": footprints,
        "daily_heatmap": heatmap,
        "local_only_samples": {
            "late_night_moments": picked_late,
            "style_quotes": picked_style_quotes,
            "wow_samples": wow_samples,
        },
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="Harvest cross-agent local conversation history into digest.json")
    parser.add_argument("--year", type=int, default=datetime.datetime.now().year, help="Target year (default: current year)")
    parser.add_argument("--output", type=str, default="", help="Write digest JSON to file path (default: stdout)")
    parser.add_argument("--summary-only", action="store_true", help="Print compact summary without daily_heatmap/local_samples")
    args = parser.parse_args()

    seen_files: Set[Tuple[int, int]] = set()
    footprints: List[Dict[str, Any]] = []
    deep_stats: Dict[str, Dict[str, Any]] = {}

    records: List[Record] = []
    records.extend(harvest_claude_code(seen_files, footprints, deep_stats))
    records.extend(harvest_codex(seen_files, footprints, deep_stats))
    records.extend(harvest_antigravity(seen_files, footprints, deep_stats))
    records.extend(harvest_cursor(seen_files, footprints, deep_stats))
    records.extend(harvest_gemini_cli(seen_files, footprints))
    records.extend(harvest_vscode_extensions_and_ides(seen_files, footprints))
    records.extend(harvest_other_agents_and_leftovers(seen_files, footprints))

    digest = aggregate(records, args.year, footprints, deep_stats)

    if args.summary_only:
        compact = {k: v for k, v in digest.items() if k not in ("daily_heatmap", "local_only_samples")}
        if "monthly_rings" in compact:
            compact["monthly_rings"] = [
                {k: v for k, v in m.items() if k != "local_samples"}
                for m in compact["monthly_rings"]
            ]
        out_str = json.dumps(compact, ensure_ascii=False, indent=2)
    else:
        out_str = json.dumps(digest, ensure_ascii=False, indent=2)

    if args.output:
        out_path = Path(args.output).expanduser()
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_text(out_str, encoding="utf-8")
        print(f"Wrote digest ({len(out_str):,} bytes) to {out_path}", file=sys.stderr)
    else:
        print(out_str)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
