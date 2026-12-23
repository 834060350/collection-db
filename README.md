# collection-db · 收藏库

> 把"收藏吃灰"变成 SQLite 数据库：结构化入库 → 标签 → 周报（吃灰清单）→ 检索转行动。

一个可安装的 **AI 技能（Agent Skill）**：`SKILL.md` + 参考文档 + 示例，适用于 DSH / Claude Code / 任何读取 `SKILL.md` 的 agent。

## 它解决什么

收藏夹/稍后读/微信收藏越囤越多：只有标题没有行动、找不到、想不起来用。缺的不是工具，是"每周处理一次"的流程和"可执行点"。

## 什么时候用

- "收藏夹太乱 / 收藏吃灰 / 整理我的收藏或稍后读 / 建一个知识库 / 把收藏变成能用的东西"

## 特性

- SQLite 库（本机、离线、可备份），仅用 Python 标准库
- 字段：title/url/source/type/tags/note/action/status/added/reviewed
- 状态流：inbox → read → actionable → done / archive
- 每周 10 分钟：`digest` 出「吃灰清单（>14 天）+ 可行动 + 本周挑 3 条（做/删/转）」
- `search` / `list --stale 14` / `list --status actionable` / `stats` / `export`
- JSONL 批量导入 + 去重（同 url 合并）

## 安装

```bash
# 方式 A：复制到 DSH 技能目录（目录名需为 collection-db）
cp -r . ~/.dsh/skills/collection-db
# 方式 B：用 skills CLI（如环境支持）
npx skills add 834060350/collection-db
```

装好后直接说触发词即可；也可以打开 `SKILL.md`，把流程/输出格式/硬规则贴给任意大模型手动使用。

## 示例

| 示例文件 | 内容 |
|---|---|
| `examples/demo-items.jsonl` | 15 条演示收藏（设计/AI/家教/接单） |
| `examples/digest-weekly.md` | 实际跑出来的周报：未看 10 / 可行动 2 / 吃过期 7 条 |

## 参考与文件

```
collection-db/
├─ SKILL.md
├─ references/
│  └─ schema.md
├─ examples/
├─ LICENSE
└─ README.md
```

- `references/schema.md` — 字段、状态流转、标签体系、命令速查
- `scripts/vault.py` — 命令行工具

## 边界与注意

- 示例链接为演示占位；真实使用请替换成自己的收藏
- 摘要/可执行点需来自原文（抓不到写 `[待确认]`）
- 数据库在本机，导出前自行检查敏感内容


## 平台优化（小红书 / 抖音 / B站）

- **小红书（重点）**：识别 `/explore/<id>` 与 `xhslink.com`；`folder` = 收藏夹名；`hook` = 标题钩子；`points` = 可复用点；`action` 写「仿/改/用」；短链无 ID 时先拿完整链接
- **抖音**：识别 `/video/<id>`、分享文本「【xxx的作品】」提作者；提取前 3 秒钩子 / 结构
- **B站**：识别 BV 号；`folder` 常为「稍后再看」；`points` 记时间戳与工具清单

字段新增：`platform / author / folder / pid / hook / points / published / content_type`；旧库自动 ALTER 迁移。

新命令：

```bash
python scripts/vault.py parse "分享文本"                 # 识别平台/ID/标题
python scripts/vault.py parse --add --folder "配色" "分享文本"
python scripts/vault.py folders                          # 收藏夹清单
python scripts/vault.py list --platform xiaohongshu --folder "作品集参考"
python scripts/vault.py stats                            # 含按平台统计
```

参考：`references/platforms/xiaohongshu.md`、`douyin.md`、`bilibili.md`；样例：`examples/share-texts.md`、`examples/demo-items.jsonl`（18 条：小红书 11 / 抖音 3 / B站 3 / 网页 1）。

演示实测：导入 18 条；按平台：小红书 11（未处理 10）/ 抖音 3 / B站 3；收藏夹 13 个；`parse` 三平台识别正确。

## 相关

- 合集仓库：[834060350/ai-studio-skills](https://github.com/834060350/ai-studio-skills) —— 全部 10 个技能、工作台、演示与需求调研
- 需求来源与调研方法见合集 `docs/`

## License

MIT
