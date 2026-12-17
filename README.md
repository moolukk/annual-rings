<p align="center">
  <img src="./assets/cover.png" alt="年轮 · Annual Rings" width="100%" />
</p>

<h1 align="center">年轮 · Annual Rings</h1>

<p align="center">
  100% 本地、零上传的跨端 AI 对话年度档案 Skill（Claude Code · Codex · Cursor · Antigravity 等）
</p>

<p align="center">
  <a href="https://moolukk.github.io/annual-rings/"><strong>🏆 打开 2026 交互式排行榜 &amp; 1v1 PK</strong></a>
  &nbsp;·&nbsp;
  <a href="https://moolukk.github.io/annual-rings/demo/moolukk-2026.html">查看 2026 脱敏年报 Demo</a>
  &nbsp;·&nbsp;
  <a href="https://github.com/moolukk/annual-rings/issues/new?template=leaderboard.yml">提交上榜 ↗</a>
</p>

---

## 🏆 2026 社区年轮排行榜

> **完整交互版（四环排名勋章 · 52 周脉冲条 · 7 维工线分榜 · 1v1 好友 PK & 海报导出）**：
> **[https://moolukk.github.io/annual-rings/](https://moolukk.github.io/annual-rings/)**
>
> 默认 100% 本地零上传。在年报末页点击「**查看排行榜 & PK ↗**」仅通过本地浏览器 `#hash` 实时预演你的排名，零数据发往服务器；如需公开收录进全站榜单，点击「**提交上榜**」或粘贴「**复制榜单凭据**」提 Issue，维护者打上 `approved` 标签后由 GitHub Action 自动合入。

<!-- LEADERBOARD:START -->
| # | 开发者 | Vibe MBTI | 观测算力 / API 估值 | 活跃 / 连击 | 协同杠杆 | 主力端 & 模型 | 年报 |
| :-: | :--- | :--- | :--- | :--- | :--- | :--- | :-: |
| 1 | `@moolukk` | **INTJ** 架构总控师 | 466.0 亿 (≈$19,787) | 226d / 38d | L5 · 19.6× | Codex (20 models) | [查看](https://moolukk.github.io/annual-rings/demo/moolukk-2026.html) |
<!-- LEADERBOARD:END -->

---

## 快速安装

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

## 核心特性

- **跨端只读扫描**：Claude Code、Codex、Antigravity、Cursor、Gemini CLI、WorkBuddy、Cline、Roo Code、Copilot、Continue、OpenCode + 本地历史痕迹考古。
- **9 页交互式年报**：有机年轮表盘、API 成本估值、52 周热力带、「少说了多少话」、16 型 Vibe Coder MBTI、24h 滑扫作息、四季漂移、6 大榜单「瘫坐时刻」与 20 模型迁徙、4 套 3D 藏书票 PNG 导出。
- **彻底脱敏公开导出**：点击「导出公开网页」或运行 `render.py --public`，彻底清空 DOM 预渲染节点、所有私人原句、本地路径与内部项目名，可直接托管至个人网站 / GitHub Pages。
- **桌面与移动端自适应**：支持键盘 / 滚轮 / 触屏手势翻页与一键切换通览长卷。

## 目录结构

```text
annual-rings/
├── SKILL.md                          # Agent 执行规范与叙事口径
├── README.md                         # 说明与社区 Top-10 榜单快照
├── docs/                             # GitHub Pages 交互式社区排行榜（零后端）
│   ├── index.html                    # 四环勋章 · 7 维分榜 · 1v1 PK · 海报导出
│   ├── data/2026.json                # 社区排行榜数据源
│   └── demo/moolukk-2026.html        # 彻底脱敏后的 2026 公开年报示例
├── scripts/
│   ├── harvest.py                    # 本地只读日志采集器
│   ├── render.py                     # 单文件 HTML 装配器（支持 --public 彻底脱敏）
│   └── update_leaderboard.py         # GitHub Issue 凭据校验 + JSON/README 自动更新
├── .github/
│   ├── ISSUE_TEMPLATE/leaderboard.yml
│   └── workflows/                    # Pages 自动部署 + approved 自动上榜工作流
└── assets/
    ├── template.html                 # 9 页响应式模板 + 交互 ASCII 场 + PNG/公开页导出
    ├── cover.png                     # 开源封面（2560×1280）
    ├── cover-backdrop.jpg            # 纯净无字底图
    ├── icon.svg                      # 莫奈晨光细棉纸纯矢量主图标
    ├── icon.png                      # 512×512 透明圆角 PNG 主图标
    └── mark.svg                      # 极简单色标识
```
