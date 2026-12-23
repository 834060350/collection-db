---
name: collection-db
description: 把"收藏吃灰"变成可用的个人数据库。当用户说"收藏夹太乱""收藏吃灰""整理我的收藏/稍后读""建一个知识库""把收藏变成能用的东西"时使用。把链接/笔记/截图文字结构化入库（SQLite），生成每周"吃灰清单→行动卡"，支持检索与转输出。
---

# collection-db · 收藏库

## 这个技能做什么

把散落在各处（小红书/知乎/微信/浏览器/稍后读/截图）的收藏，收进**一个结构化数据库**，并且**每周推动它变成动作或输出**——而不是越囤越多。

- 一个 SQLite 文件（本机、离线、可备份）
- 每条 = 标题/链接/来源/类型/标签/一句话/可执行点/状态/日期
- 每周出「吃灰清单」：超过 14 天没处理的，挑 3 条：做、删、转输出
- 支持检索（按词/标签/状态）并合成清单/大纲

配套脚本：`scripts/vault.py`（Python 3 标准库，仅需 sqlite3）。

## 什么时候用

- "我的收藏/稍后读全在吃灰，怎么用起来"
- "帮我把这些链接整理成库"
- 想按主题（配色 / AI 工具 / 备课 / 作品集）快速找资料
- 每周固定复盘：这周从收藏里做了什么

## 输入要什么

**必需**：一堆收藏（链接/标题/一段文字/截图里的文字）。

**可选**：已有的标签习惯、想解决的主题、每周可投入的时间（默认 10 分钟）。

> 链接打不开或只有标题时，**摘要/可执行点写 `[待确认]`**，不要编内容。

## 数据库字段（`references/schema.md`）

| 字段 | 说明 |
|---|---|
| `title` | 标题（原样或精简） |
| `url` | 原链接（去重键，可空） |
| `source` | 来源：小红书/知乎/微信/浏览器/书/视频… |
| `type` | article / tool / book / video / prompt / case / course / other |
| `tags` | 逗号分隔，≤5 个；标签总数控制在 30 个以内 |
| `note` | 一句话：这条讲了什么（≤40 字） |
| `action` | 可执行点：动词开头，一句话；没有就空 |
| `status` | inbox 未看 / read 看过 / actionable 可行动 / done 已用 / archive 归档 |
| `added` / `reviewed` | 加入日期 / 最近处理日期 |

## 处理流程（每周 10 分钟）

1. **收**：把新收藏贴出来 / 导成 JSONL → `vault.py import`
2. **洗**：去重（同链接合并）；抓不到内容的标 `[待确认]`
3. **入库**：一条一条写 `note`（一句话）和 `action`（动词开头）——**没 action 的收藏就是吃灰预备役**
4. **打标**：标签控制在 30 个以内，用"主题/用途"而不是"好文"
5. **周报**：`vault.py digest` → 吃灰清单 + 可行动 + 本周挑 3 条（做一条、删一条、转一条输出）
6. **用**：`vault.py search --tag 配色` → 把 3–5 条合成 1 张行动卡 / 1 段清单 / 1 个大纲

## 常用命令

```bash
python scripts/vault.py init
python scripts/vault.py add --title "…" --url "…" --source 小红书 --type article --tags "配色,作品集" --note "…" --action "把3个配色法试一次"
python scripts/vault.py import items.jsonl
python scripts/vault.py search "配色"
python scripts/vault.py list --status actionable
python scripts/vault.py digest --out weekly.md
python scripts/vault.py stats
```

## 输出格式（周报）

```markdown
# 收藏库周报 YYYY-MM-DD
## 概况
- 共 X 条 · 未看 A · 看过 B · 可行动 C · 已用 D
## 吃灰清单（>14 天未处理）
1. …
## 可行动
- …
## 本周挑 3 条
- 做：…
- 删：…
- 转：…
```

## 硬规则

- **不编造**：摘要/可执行点只能来自原文；链接内容抓不到就 `[待确认]`
- **一物一条**：同一链接只留一条；重复的合并
- **先处理再添加**：库里未处理 > 50 条时，暂停新增，先清 20 条
- **标签收敛**：同一意思不加第二个标签
- **action 必须动词开头**，且一周内能做
- **收藏 ≠ 知识**：没有 action 的条目，周日复盘时优先删
- **本地存储**：数据库就在本机，不外传；导出前自行检查敏感内容

## 参考

- `references/schema.md`：字段、状态流转、标签体系
- `examples/raw-collections.md`：15 条原始收藏
- `examples/digest-weekly.md`：跑出来的周报
- `scripts/vault.py`：命令行工具（init/add/import/search/list/stats/digest/action/export）
