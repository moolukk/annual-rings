<p align="center">
  <img src="./assets/cover.png" alt="年轮 · Annual Rings" width="100%" />
</p>

<h1 align="center">年轮 · Annual Rings</h1>

<p align="center">
  100% 本地、零上传的跨端 AI 对话年度档案 Skill（Claude Code · Codex · Cursor · Antigravity 等）
</p>

<p align="center">
  <a href="https://moolukk.github.io/annual-rings/"><strong>2026 社区年轮榜</strong></a>
  &nbsp;·&nbsp;
  <a href="https://moolukk.github.io/annual-rings/demo/moolukk-2026.html">2026 公开年报示例</a>
  &nbsp;·&nbsp;
  <a href="https://github.com/moolukk/annual-rings/issues/new?template=leaderboard.yml">提交上榜 ↗</a>
</p>

---

## 2026 社区年轮榜

**[https://moolukk.github.io/annual-rings/](https://moolukk.github.io/annual-rings/)**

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

---

## 做了什么

- **跨端只读扫描**：直接读取本机 Claude Code、Codex、Antigravity、Cursor、Gemini CLI、Cline、Copilot 等本地日志与历史痕迹，不上传任何对话。
- **单文件 HTML 年报**：汇总全年的对话轮次、Token 与 API 估值、活跃脉络、口头禅、Vibe 人格与换模轨迹，支持直接导出卡片 PNG。
- **彻底脱敏公开页**：点击「导出公开网页」或运行 `render.py --public`，抹除所有私人原句、本机路径与项目名，可直接挂到个人网站或 GitHub Pages。

## 目录

```text
annual-rings/
├── SKILL.md                      # Agent 执行规范
├── README.md
├── docs/                         # GitHub Pages 社区榜与公开示例
│   ├── index.html
│   ├── data/2026.json
│   └── demo/moolukk-2026.html
├── scripts/
│   ├── harvest.py                # 本地只读采集器
│   ├── render.py                 # 单文件 HTML 装配器（支持 --public 脱敏）
│   └── update_leaderboard.py     # Issue 审核后自动更新榜单数据
├── .github/workflows/            # Pages 自动部署与榜单自动合入
└── assets/                       # 模板与品牌矢量素材
```
