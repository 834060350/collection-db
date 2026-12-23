# 字段与状态（collection-db）

## 一、字段

| 字段 | 必填 | 说明 | 例 |
|---|---|---|---|
| title | ✅ | 标题（原样或精简到 30 字内） | 毕设展板秃头自救指南 |
| url | 否 | 原链接（去重键） | https://… |
| source | 否 | 来源 | 小红书 / 知乎 / 微信 / 浏览器 / 书 / 视频 |
| type | 否 | article / tool / book / video / prompt / case / course / other | article |
| tags | 否 | 逗号分隔，≤5 个，复用已有标签 | 毕设,排版,打印 |
| note | 否 | 一句话：讲了什么（≤40 字） | 展板尺寸/字号/打印翻车清单 |
| action | 否 | **动词开头**的可执行点；一周内能做 | 把清单转成《打印前 10 查》 |
| status | 否 | 见下 | inbox |
| added / reviewed | 自动 | 加入日 / 最近处理日 | 2026-12-01 |

## 二、状态流转

```
inbox（未看） ──看/扫──► read（看过）
                         │
                         ├─ 有用 ──► actionable（可行动）──► done（已用）
                         │
                         └─ 没用 ──► archive（归档）
```

- 一条收藏如果 **14 天** 停留在 `inbox`/`read`，进入周报「吃灰清单」
- 每周至少处理 3 条吃灰：**做 / 删 / 转输出**
- `done` = 已用于某个产出（文章、作品、课、决策）

## 三、标签体系（控制在 30 个以内）

按"主题/用途"打，不按"好文/干货"打：

| 类 | 例子 |
|---|---|
| 设计 | 平面、排版、配色、字体、UI、建筑、服装、产品 |
| 内容 | 内容、封面、标题、文案 |
| AI | AI、提示词、skill、工具 |
| 教育 | 备课、家教、数学、课后反馈 |
| 产出 | 毕设、作品集、简历、接单 |
| 知识 | 知识管理、读书 |

规则：同一意思不加第二个标签（"配色"和"色彩"只留一个）；新标签先问"以后还会用吗"。

## 四、命令速查

```
vault.py init                                 建库
vault.py add --title … --url … --tags …      加一条
vault.py import items.jsonl                   批量导入（JSONL）
vault.py search 关键词                         关键词搜索（标题/摘要/标签/行动）
vault.py list --status actionable             看可行动
vault.py list --stale 14                      看吃灰（>14 天）
vault.py list --tag 配色                       按标签
vault.py stats                                概况
vault.py digest --out weekly.md               周报
vault.py action <id> / done <id> / archive <id>   改状态
vault.py export --out vault.md                导出
```

## 五、什么时候该新增条目

- 未处理（inbox+read）> 50 条：**暂停新增**，先清 20 条
- 同一主题已有 5 条以上：先读完/合并，再收新的
- 只有"标题+链接"没有 note：要么当场补一句，要么不收

---

## 平台字段（小红书 / 抖音 / B站 优化）

| 字段 | 说明 |
|---|---|
| `platform` | xiaohongshu / douyin / bilibili / web / other（`parse`/`add` 自动识别） |
| `pid` | 平台内容 ID：小红书 24 位笔记 ID / 抖音视频 ID / B站 BV 号（去重键之一） |
| `folder` | **收藏夹名**（小红书最重要：作品集参考 / 配色 / 标题钩子 / 稍后再看…） |
| `author` | 作者 / UP主 |
| `hook` | 标题钩子 / 前 3 秒 / 为什么点进去 |
| `points` | **可复用点**：配色/版式/结构/步骤/时间戳/工具清单 |
| `published` | 发布日期（可选） |
| `content_type` | 图文 / 视频 |

旧库用 `ALTER TABLE` 自动迁移（`init` 或任意命令首次运行即补列）。

## 新增命令

```bash
vault.py parse "分享文本或链接"                  # 识别平台/ID/标题
vault.py parse --add --folder "配色" "分享文本"   # 识别并入库
vault.py folders                                 # 收藏夹清单（含未处理数）
vault.py list --platform xiaohongshu --folder "作品集参考"
vault.py list --stale 14
vault.py stats                                   # 含按平台统计
```

## 平台细节

- 小红书：见 `platforms/xiaohongshu.md`（分享文本格式、短链无 ID、5 类信息、action 模板、坑）
- 抖音：见 `platforms/douyin.md`
- B站：见 `platforms/bilibili.md`

## 合规

只处理自己手动收藏的链接；不批量爬取、不绕过登录；引用保留作者与链接；仿作注明参考来源。
