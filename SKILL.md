---
name: collection-db
description: 把"收藏吃灰"变成可用的个人数据库，针对小红书、抖音、B站做了字段与流程优化（尤其小红书）。当用户说"收藏夹太乱""收藏吃灰""整理我的收藏/稍后读""建一个知识库""把收藏变成能用的东西"时使用。把链接/分享文本/笔记结构化入库（SQLite），生成每周"吃灰清单→行动卡"，支持检索与转输出。
---

# collection-db · 收藏库（小红书 / 抖音 / B站 优化版）

## 这个技能做什么

把散落在**小红书、抖音、B站**等地的收藏，收进**一个结构化数据库**，并**每周推动它变成动作或输出**——不是越囤越多。

- 一个 SQLite 文件（本机、离线、可备份）
- 每条 = 标题 / 链接 / **平台** / **内容 ID** / **收藏夹** / 作者 / 钩子 / 一句话 / **可复用点** / 可执行动作 / 状态 / 日期
- 分享文本可直接 `parse`：自动识别平台、内容 ID、标题
- 每周出「吃灰清单」：超过 14 天没处理的，挑 3 条：做、删、转输出
- 支持按 **平台 / 收藏夹 / 标签 / 状态 / 吃灰** 检索

配套脚本：`scripts/vault.py`（Python 3 标准库，仅需 sqlite3）。

## 什么时候用

- "我的收藏/稍后读全在吃灰，怎么用起来"
- **小红书收藏夹满了**：作品集参考、配色、标题钩子、教程、AI 工具……
- 抖音收藏的口播/剪辑/选题；B站「稍后再看」的教程和课程
- 想按主题（配色 / 排版 / AI / 备课 / 作品集）快速找资料

## 平台优先级

| 平台 | 优先级 | 为什么 |
|---|---|---|
| **小红书** | ⭐ 最高 | 设计参考/配色/封面/标题/教程/AI 工具的主战场；收藏夹最容易堆到爆 |
| B站 | 高 | 教程/课程类；稍后再看=吃灰重灾区 |
| 抖音 | 中 | 口播/剪辑/选题/好物；内容短，提取钩子与结构 |

## 输入要什么

**必需**：收藏（分享文本 / 链接 / 标题 / 截图里的文字）。

**可选**：收藏夹名（`folder`）、标签、一句话摘要、可复用点、本周动作。

> 抓不到/没看内容时，`note` / `points` 写 `[待确认]`，不要编。

## 数据库字段

| 字段 | 必填 | 说明 |
|---|---|---|
| `title` | ✅ | 标题（parse 自动取；没有就手填） |
| `url` | 否 | 原链接（去重键） |
| `platform` | 自动 | xiaohongshu / douyin / bilibili / web / other |
| `pid` | 自动 | 平台内容 ID：小红书笔记 ID / 抖音视频 ID / B站 BV 号 |
| `folder` | 强烈建议 | **收藏夹名**（作品集参考 / 配色 / 标题钩子 / 稍后再看…） |
| `source` | 自动 | 小红书 / 抖音 / B站 / 微信 / 浏览器 / 书 |
| `type` | 否 | article / video / image / tool / book / prompt / case / course / other |
| `content_type` | 否 | 图文 / 视频 |
| `author` | 否 | 作者 / UP主 |
| `hook` | 小红书/抖音建议 | 标题钩子 / 前 3 秒 / 为什么点进去 |
| `tags` | 否 | 逗号分隔，≤5 个；标签总数 ≤30 |
| `note` | 否 | 一句话：这条讲了什么（≤40 字） |
| `points` | 小红书/B站强烈建议 | **可复用点**：配色/版式/结构/步骤/时间戳/工具清单 |
| `action` | 强烈建议 | **动词开头**，一周内能做：仿 1 个版式 / 跑一次工具 / 改 3 个标题 |
| `status` | 自动 | inbox 未看 / read 看过 / actionable 可行动 / done 已用 / archive 归档 |
| `added` / `reviewed` | 自动 | 加入日 / 最近处理日 |

## 处理流程（每周 10 分钟）

1. **收**：把分享文本 / 链接 / JSONL 导入：
   ```bash
   python scripts/vault.py parse --add --folder "作品集参考" --tags "排版,毕设" \
     --note "…" --points "…" --action "仿 1 个版式" "分享文本"
   ```
2. **洗**：去重（同 URL / 同平台 ID / 同标题）；短链解析不到 ID 时先拿完整链接
3. **入库**：每条填 `folder`、`note`（一句话）、`action`（动词开头）——**没 action 的收藏就是吃灰预备役**
4. **打标**：标签 ≤30 个，按"主题/用途"而不是"好文"
5. **周报**：`vault.py digest` → 吃灰清单 + 可行动 + 本周挑 3 条（做一条、删一条、转一条输出）
6. **用**：`vault.py search "配色"` 或 `vault.py list --platform xiaohongshu --folder "配色"` → 把 3–5 条合成 1 张行动卡 / 1 段大纲 / 1 个版式方案

## 常用命令

```bash
python scripts/vault.py init
python scripts/vault.py parse "分享文本或链接"                 # 只识别
python scripts/vault.py parse --add --folder "配色" "分享文本"  # 识别并入库
python scripts/vault.py add --title "…" --url "…" --platform xiaohongshu --folder "作品集参考" \
  --tags "排版,毕设" --note "…" --points "…" --action "仿 1 个版式"
python scripts/vault.py import items.jsonl
python scripts/vault.py search "配色"
python scripts/vault.py list --platform xiaohongshu --folder "作品集参考"
python scripts/vault.py list --stale 14
python scripts/vault.py folders
python scripts/vault.py stats
python scripts/vault.py digest --out weekly.md
python scripts/vault.py action <id> / done <id> / archive <id>
python scripts/vault.py export --out vault.md
```

## 输出格式（周报）

```markdown
# 收藏库周报 YYYY-MM-DD
## 概况
- 共 X 条 ｜ 未看 ● ｜ 看过 ● ｜ 可行动 ● ｜ 已用 ●
- 按平台：小红书 ●（未处理 ●）｜ B站 ● ｜ 抖音 ●
## 吃灰清单（> 14 天未处理，先救 3 条）
1. 标题（平台 · 📁收藏夹，N 天）— 一句话
   - 行动：…
## 可行动
- …
## 本周新入（7 天）
## 本周挑 3 条
- 做 / 删 / 转
```

## 硬规则

- **不编造**：摘要/可复用点/action 只能来自原文；链接抓不到或没看就 `[待确认]`
- **一物一条**：同一链接/同一平台 ID 只留一条；重复的合并
- **先处理再添加**：未处理（inbox+read）> 50 条时，暂停新增，先清 20 条
- **标签收敛**：同一意思不加第二个标签
- **action 必须动词开头**，且一周内能做
- **收藏 ≠ 知识**：没有 action 的条目，周日复盘时优先删
- **合规采集**：只处理你自己手动收藏的链接；不批量爬取、不绕过登录；引用保留作者与链接；仿作注明参考来源
- **本地存储**：数据库就在本机，不外传

## 参考

- `references/schema.md`：字段、状态流转、标签体系
- `references/platforms/xiaohongshu.md`：**小红书专项**（链接形态、字段、采集流程、5 类信息、action 模板、坑）
- `references/platforms/douyin.md`：抖音专项
- `references/platforms/bilibili.md`：B站专项（BV 号、时间戳、稍后再看）
- `examples/share-texts.md`：三平台分享文本样例（可直接 `parse` 测试）
- `examples/demo-items.jsonl`：18 条演示收藏（含平台/收藏夹/可复用点）
- `examples/digest-weekly.md`：跑出来的周报
- `scripts/vault.py`：命令行工具
