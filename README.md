<p align="center">
  <img src="./assets/cover.png" alt="Annual Rings" width="100%" />
</p>

<h1 align="center">Annual Rings (年轮)</h1>

<p align="center">
  100% local, zero-upload cross-agent year-in-review skill (Claude Code · Codex · Cursor · Antigravity &amp; more)
</p>

<p align="center">
  English &nbsp;|&nbsp; <a href="./README.zh.md">中文</a>
  &nbsp;&nbsp;·&nbsp;&nbsp;
  <a href="https://moolukk.github.io/annual-rings/demo/moolukk-2026-en.html">Live 2026 Demo (EN)</a>
  &nbsp;·&nbsp;
  <a href="https://moolukk.github.io/annual-rings/demo/moolukk-2026.html">中文示例</a>
  &nbsp;·&nbsp;
  <a href="https://moolukk.github.io/annual-rings/">2026 Board</a>
</p>

---

## Install

Zero external dependencies (Python 3.9+):

```bash
git clone https://github.com/moolukk/annual-rings.git ~/.agents/skills/annual-rings

# Optional: link for Claude Code / Codex
ln -s ~/.agents/skills/annual-rings ~/.claude/skills/annual-rings
ln -s ~/.agents/skills/annual-rings ~/.codex/skills/annual-rings
```

Then ask your agent:

> "Use annual-rings to generate my 2026 year in review."

Works anytime you want to audit your local sessions — end of year, mid-year, or after rotating through a few new models.

---

## What It Does

- **Cross-agent local audit**: Reads existing logs and leftover footprints across Claude Code, Codex, Antigravity, Cursor, Gemini CLI, Cline, Roo Code, Copilot, Continue, and OpenCode. Nothing leaves your machine.
- **Single-file HTML chronicle**: Turns local history into an interactive 10-sheet journal covering active days, token & API cost estimates, unspoken short phrases, Vibe Coder MBTI, 24h rhythm, 2026 benchmark shocks, candid advice from your agent for next year, and exportable PNG cards. Supports `--lang en` and `--lang zh`.
- **Clean public export**: Run `render.py --public` (or click Export Public HTML) to strip all raw prompts, local paths, and project names before sharing online.

## Structure

```text
annual-rings/
├── SKILL.md                      # Agent execution spec
├── README.md / README.zh.md
├── docs/                         # GitHub Pages live demos & board
│   ├── index.html
│   └── demo/
├── scripts/
│   ├── harvest.py                # Local read-only log harvester
│   ├── render.py                 # Single-file HTML renderer (--lang zh|en, --public)
│   └── update_leaderboard.py
└── assets/                       # Template & brand assets
```
