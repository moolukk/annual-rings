---
name: annual-rings
description: Generate a 100% local, privacy-first cross-agent year-in-review archival journal ("年轮 · Annual Rings") from all active and legacy AI coding/chat agent histories on the user's machine (Claude Code, Codex, Antigravity, Cursor, Gemini CLI, WorkBuddy, Cline, Roo Code, Copilot, Continue, OpenCode, and uninstalled/leftover footprints). Use when the user asks for an annual review, year-in-review, 年终总结, 年度回顾, 人机共生年报, Vibe Coding 年报, "少说了多少话", Vibe Coder MBTI, or Agent Wrapped.
---

# Annual Rings (年轮)

Generate a refined, zero-upload, single-file HTML archival journal that turns a year of local human–agent conversations into an interactive **10-sheet tactile drafting magazine** (defaulting to a poised, keyboard/wheel-driven **Stage Story Flip Mode** with one-click toggle to **Full Scroll Journal View**; supports both `--lang zh` and `--lang en`):

1. **Cover Preface & Interactive Annual Rings Dial** — restrained editorial preface + smooth 12-month concentric rings × 24h clock dial with radial polar hit-testing and `01–12` month rail.
2. **Tokens, API Cost Valuation & Playful Equivalents** — observed tokens, cache-aware API cost estimate, clickable real-world equivalents (`iPhone Duo` / `Max 订阅` / `Elon Musk` / `精品手冲`), and daily action-mix breakdown.
3. **Active Days, Streak & Filterable 52-Week Heatmap** — clickable KPI spotlight cards + filterable matrix (`全年` / `点亮连击` / `高频日` / `Q2–Q4`).
4. **Unspoken Speech (少说了多少话) + `FIG. 01`** — strict natural-language short-phrase slice (`我觉得` / `是不是` / `为什么` / `你觉得`) with live per-Agent breakdown on click/hover.
5. **Vibe Coder MBTI Persona & Dialogue Style** — deterministic 16-type MBTI archetype computed transparently from local telemetry (`I/E`, `N/S`, `T/F`, `J/P` interactive spectrum bars + real evidence line), `L1–L5` delegation leverage, and tactile quote slips.
6. **Scrubbable 24-Hour Circadian Elevation** — interactive vertical hairline readout + toggle between all turns and living natural-language turns + latest/earliest typed moments.
7. **Seasonal Drift, Brief Obsessions + `FIG. 02`** — selectable quarterly cards with ambient Monet light shift.
8. **Frontier Models, Tool Roster & Benchmark Shockwaves (刷榜瘫坐时刻)** — dual-tab studio contrasting the year's public benchmark saturation leaps + local wow moments against the user's real chronological model-hopping timeline, vendor-filterable agent table, and local digital archaeology.
9. **Notes from Your Agent (Agent 给你的明年建议)** — 4 candid, telemetry-backed notes written from the Agent's seat across the desk (work habits, late-night guardrails, harness switching, reusable context), ending with a grounded sign-off.
10. **3D Collector's Card, Multi-Format Export & Opt-In Community Leaderboard** — 4 card decks (`年度年轮` / `Vibe 人格` / `少说的话` / `换过的 AI`), 3 print editions, 2 ratios, native HD PNG export, X share intent, privacy-stripped public HTML export, local `#me=` preview & 1v1 PK on the GitHub Pages community leaderboard (`https://moolukk.github.io/annual-rings/`), and a zero-privacy JSON/Markdown receipt for opt-in Issue submission.

A subtle **cursor-reactive architectural ASCII field** rests quietly as sparse drafting dots and awakens softly along the user's pointer hover wake and concentric click ripples (with zero idle CPU usage), paired with drafting hairline tabs throughout.

## Core Principles

1. **100% Local & Read-Only**: Never upload conversation logs to any external service. Never open a leaderboard preview or submit statistics automatically — only the user can opt in from their local report. Only read local history files via `scripts/harvest.py`. Never load raw full session logs directly into model context.
2. **Honest Metrics Only**: Never fabricate or extrapolate metrics where logs were pruned (for example, rolling-window session files). Clearly distinguish full-year append-only history metrics from partial-window tool/token observations.
3. **Privacy by Default on Share Artifacts**: Private quotes, raw prompts, and local file paths must never leak into `share_card_verdict`, PNG cards, leaderboard receipts, or exported public HTML.
4. **Strict Brand Neutrality**: Keep the journal completely neutral and personal. Never reference third-party note/workspace brand names in prompts, copy, or assets.

## Execution Workflow (3 Phases)

Locate this skill's directory (`<SKILL_DIR>`), typically `~/.agents/skills/annual-rings` (or the directory containing this `SKILL.md`).

### Phase 1: Harvest Local Cross-Agent Logs

Run the zero-dependency Python 3 harvester to scan all active and leftover/uninstalled AI tool directories on the user's machine:

```bash
python3 <SKILL_DIR>/scripts/harvest.py --year <YEAR> --output <WORKDIR>/digest.json
```

- Default `<YEAR>` to the target review year (e.g., current year, or the year requested by the user).
- Read `<WORKDIR>/digest.json` (or run with `--summary-only` first if context is tight) to inspect the verified numbers, `vibe_mbti`, `models_timeline`, `models_roster`, 12-month ring breakdown, 24-hour clock distribution, language fingerprint (`classic_four` + `personal_catchphrases`), quarterly drift, multi-agent roster, and local footprints.
- If `total_records_in_year == 0`, check `meta.available_years` and ask the user which year to render.

### Phase 2: Adaptive Abstract Editorial Ink Illustrations (Conditional)

Check whether your current Agent environment has an image generation tool or image-generator subagent available.

- **If image generation IS available**: Generate **2 bespoke abstract conceptual spot illustrations** (`fig_01`, `fig_02`) grounded in the user's actual year:
  - **Style specification (strict — abstract & symbolic, NOT literal realistic people/rooms)**: Clean, confident, uniform medium-bold rounded charcoal-black ink line art (`#1C1C19`) on a completely flat, solid warm off-white paper background (`#FAF8F3`), with 20%+ empty negative space around the centered vignette. Allow **only 2–3 tiny restrained pastel spot-color accents** (e.g., pale sky blue `#8CC8EC`, warm honey yellow `#F4C85E`, pale mint `#93D6A7`, or soft lavender `#C2B5F2`). Zero literal human realism, zero crosshatching, zero drop shadows, zero gray tint, zero text, zero letters, zero numbers, zero outer border/frame.
  - **`fig_01` theme (Unspoken Thoughts → Clarity)**: An abstract tangled ink-yarn scribble cloud unwinding along a dotted trajectory arc into floating rounded index cards, clean concentric ripple rings, and a tiny four-point sparkle star.
  - **`fig_02` theme (Drifting Focus & Quiet Night)**: Abstract geometric paper planes and stacked modular tiles orbiting loosely along a hand-drawn dashed loop around a minimalist compass-dial circle and a tiny crescent moon.
  - Visually inspect the generated images if possible to confirm there is no stray text, border, literal clutter, or gray background cast.
- **If image generation is NOT available**: Skip this phase silently. Do not ask the user to install anything; `scripts/render.py` automatically renders built-in abstract ink + spot-color vector SVG plates.

### Phase 3: Write Editorial Narrative & Render Single-File HTML

Draft `<WORKDIR>/narrative.json` following the schema and **Editorial Voice Rules** below, then invoke `render.py`:

```bash
python3 <SKILL_DIR>/scripts/render.py \
  --digest <WORKDIR>/digest.json \
  --narrative <WORKDIR>/narrative.json \
  [--lang zh|en] \
  [--fig1 <PATH_TO_FIG_01>] \
  [--fig2 <PATH_TO_FIG_02>] \
  [--public] \
  --output <OUTPUT_DIR>/annual-rings-<YEAR>.html
```

Present the clickable path to `<OUTPUT_DIR>/annual-rings-<YEAR>.html` (and open it in a browser if the user asks or expects a live preview).

## Editorial Voice Rules (Critical — Restrained Literary Warmth, Zero AI-PM Cliché)

Aim for the exact sweet spot between **quiet humanities warmth ("适当文青")** and **sharp concrete facts** — never pretentious melodrama, and never dry AI product-manual prose.

1. **Tight, Warm Opening First (Strict Length Cap)**:
   - Open with **2 crisp short paragraphs (total <= 130 Chinese characters or <= 75 English words)** — zero walls of text. Lead with the year's real texture (days active, words typed, model hops, short-sentence cadence) in a calm, human voice.
   - Close `forward_wish` gently: 「时间落成新的年轮，期待明年继续和你一起，取得更大的进步。」
2. **Avoid Both Extremes**:
   - **Avoid heavy melodrama**: no `静音共鸣箱`, `赛博替身`, `数字镜像`, `灵魂共振`, `双向奔赴`, `键盘一直温热`, `深度赋能`, `满载而归`, or exclamation marks (`！`).
   - **Avoid dry AI feature-instruction headings**: never write robotic functional CTAs as titles (e.g., avoid `挑一张发朋友圈、发 X，或直接挂到个人网站` or `支持 3 套主题单卡与脱敏导出`). Use human editorial titles like `把 2026 折成一张可以带走的卡片`.
3. **Restrained "Unspoken Speech" Closing**:
   - Acknowledge that hundreds of small confirmations and half-formed questions landed in the terminal instead of interrupting colleagues or friends, then gently step back — "当然，这也只是推测。很多问题在以前，也许只是自己搜两下，或者干脆就不问了。"
4. **Honest Benchmark Shocks (`benchmark_shocks`)**:
   - For the target review `<YEAR>`, cite **4–6 real, verified public benchmark progressions** (e.g., SWE-bench Verified, Terminal-Bench, ARC-AGI-2, GPQA Diamond, Humanity's Last Exam, WebDev Arena) along with the **current verified `#1` leading model** (`leader` + `leader_family`) via web search or verified knowledge for that year. Never fabricate scores or leaders; if unsure for an older/unusual year, omit `benchmark_shocks` and let the template fall back cleanly.
5. **Share-Card Hygiene**:
   - `share_card_verdict` must be <= 46 Chinese characters (or <= 90 English characters), contain **zero private project names, zero colleague names, and zero private quotes**, and work gracefully on X / WeChat / personal websites.

## `narrative.json` Schema

```json
{
  "headline": "克制而有温度的中文衬线主标题（12–22 字，带真实数字）",
  "preface_paragraphs": [
    "第一段（约 55 字）：从今年最早的记录、出勤天数与手打字数切入，点出短句直给的真实质地。",
    "第二段（约 55 字）：串起工具切换、调遣过的模型数量与这一年亲历的刷榜震荡。"
  ],
  "forward_wish": "时间落成新的年轮，期待明年继续和你一起，取得更大的进步。",
  "monthly_notes": {
    "1": "该月 1 句克制纪要（无数据时说明本地留白）",
    "4": "例如：记录起点，Cursor 与 Claude Code 并行起步。"
  },
  "token_valuation_note": "一句克制客观的算力补充说明。",
  "cadence_subtitle": "概括全年活跃天数、出勤率与连击节奏的一句短评。",
  "unspoken_subtitle": "说明短句过滤口径的一句副标题。",
  "classic_four_notes": {
    "我觉得": "一句平实解读",
    "为什么": "一句平实解读",
    "是不是": "一句平实解读",
    "你觉得": "一句平实解读"
  },
  "unspoken_closing": "克制且带自我消解的收尾段落（2–3 句，无感叹号）。",
  "mbti_summary_override": "可选：用一句更贴合该用户的自然评语覆写默认 Vibe MBTI 一句话总结",
  "style_quotes_curated": [
    {"text": "从 digest.local_only_samples.style_quotes 中精选 4–5 句干净脱敏的代表性短句", "tag": "边界收敛 / 迅速纠偏 / 架构追问 / 克制拍板"}
  ],
  "style_assessment": "2–3 句平实犀利的对话风格评估，指出用户如何定边界、如何纠偏与拍板。",
  "autonomy_title": "基于 action_leverage_ratio 的客观协作模式命名（例如：L5 · 高杠杆异步委派）",
  "autonomy_desc": "1–2 句基于真实杠杆比（每轮撬动多少次行动）与动作构成的客观说明。",
  "fig_01_caption": "FIG. 01 图注（1 句，简洁克制）",
  "fig_02_caption": "FIG. 02 图注（1 句，简洁克制）",
  "clock_subtitle": "概括用户的昼夜节律与高峰时段（基于真实 hourly_counts）。",
  "seasonal_drift": [
    {
      "period": "Q2",
      "span": "04 – 06 月",
      "title": "本季主线短标题",
      "summary": "1–2 句事实性回顾本季核心项目与转向。",
      "tags": ["tag1", "tag2", "tag3"]
    }
  ],
  "brief_obsessions_notes": [
    "可选：把 digest.topics.brief_obsessions 整理成 3–5 条精炼可读标签"
  ],
  "benchmark_shocks": [
    {
      "name": "SWE-bench Verified",
      "start": 75,
      "end": 96,
      "unit": "%",
      "start_label": "年初 ~75%",
      "end_label": "年末 ~96% · 刷穿",
      "leader": "Claude Opus 5 / Fable 5",
      "leader_family": "Anthropic",
      "note": "一句结合当年模型发布浪潮的克制评注。"
    }
  ],
  "roster_subtitle": "客观描述用户在多端工具与前沿模型间的迁徙，点出不变的沟通底色。",
  "agent_advice": {
    "title": "如果由 Agent 给明年的你提四条建议",
    "subtitle": "基于全年跨端记录里的真实模式，不讲客套，只留四条实在备忘。",
    "notes": [
      {
        "evidence": "具体数据依据（如：20 个模型 · 6 端切换 / 深夜 1,071 轮）",
        "heading": "直白短标题（<= 16 字）",
        "body": "2 句实在、不迎合的具体建议，直指一个值得明年调整的真实习惯。"
      }
    ],
    "closing": "一句克制、有温度的 Agent 收尾寄语。",
    "signoff": "— 你的终端协作者 · 2026 年末"
  },
  "share_card_verdict": "一句克制、无私密信息、适合印在年轮卡片上的年度结语。"
}
```

## Optional Final Step: SaveSlot Artifact (Passive Detection Only)

Only perform this check **after** the HTML journal has been generated and verified:

- Check whether SaveSlot is present in the user's environment (either `saveslot_*` MCP tools are available in the current session, or `digest.json` reports `meta.saveslot_local_detected == true`).
- **If SaveSlot is NOT present**: Do **not** mention SaveSlot at all. End cleanly with the generated HTML file.
- **If SaveSlot IS present**: Append one brief, low-key sentence at the end of your reply noting that SaveSlot is detected locally and offering to save a structured annual summary artifact/record into SaveSlot if the user wants (never write to SaveSlot silently without user confirmation; follow SaveSlot's schema/write confirmation rules when they accept).
