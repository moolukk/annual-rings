<p align="center">
  <img src="./assets/cover.png" alt="年轮 · Annual Rings" width="100%" />
</p>

<h1 align="center">年轮 · Annual Rings</h1>

<p align="center">
  100% 本地、零上传的跨端 AI 对话年度档案 Skill（Claude Code · Codex · Cursor · Antigravity 等）
</p>

<p align="center">
  <a href="./README.md">English</a> &nbsp;|&nbsp; 中文
  &nbsp;&nbsp;·&nbsp;&nbsp;
  <a href="https://moolukk.github.io/annual-rings/demo/moolukk-2026.html">2026 公开年报示例</a>
  &nbsp;·&nbsp;
  <a href="https://moolukk.github.io/annual-rings/demo/moolukk-2026-en.html">English Demo</a>
  &nbsp;·&nbsp;
  <a href="https://moolukk.github.io/annual-rings/">2026 社区榜</a>
</p>

---

## 安装

零第三方依赖，仅需 Python 3.9+：

```bash
git clone https://github.com/moolukk/annual-rings.git ~/.agents/skills/annual-rings

# 如需在 Claude Code / Codex 中同步使用
ln -s ~/.agents/skills/annual-rings ~/.claude/skills/annual-rings
ln -s ~/.agents/skills/annual-rings ~/.codex/skills/annual-rings
```

对你的 Agent 说：

> 「用 annual-rings 给我生成 2026 年终总结」

不限年底——任何时候想复盘自己过去一段时间的跨端会话，都可以随时跑一遍。

---

## 做了什么

- **跨端只读审查**：直接读取本机 Claude Code、Codex、Antigravity、Cursor、Gemini CLI、Cline、Copilot 等本地日志与历史痕迹，不上传任何对话。
- **10 页单文件 HTML 档案**：汇总对话轮次、Token 与 API 估值、活跃脉络、口头禅、Vibe 人格、换模与刷榜时刻、**Agent 给你的明年建议**，以及可导出的卡片 PNG，支持 `--lang zh` / `--lang en`。
- **彻底脱敏公开页**：点击「导出公开网页」或运行 `render.py --public`，抹除所有私人原句、本机路径与项目名，可直接挂到个人网站或 GitHub Pages。

## 目录

```text
annual-rings/
├── SKILL.md                      # Agent 执行规范
├── README.md / README.zh.md
├── docs/                         # GitHub Pages 公开示例与社区榜
│   ├── index.html
│   └── demo/
├── scripts/
│   ├── harvest.py                # 本地只读采集器
│   ├── render.py                 # 单文件 HTML 装配器（--lang zh|en, --public）
│   └── update_leaderboard.py
└── assets/                       # 模板与品牌素材
```
