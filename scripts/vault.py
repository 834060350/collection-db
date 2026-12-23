#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""collection-db · 收藏库命令行工具（仅标准库）

支持平台：小红书 / 抖音 / B站 / 其他网页

快速上手：
  python vault.py init
  python vault.py parse "【标题】… - 小红书 https://www.xiaohongshu.com/explore/xxxx"
  python vault.py parse --add --folder "作品集参考" --tags "配色,排版" --note "…" --action "…" "分享文本或链接"
  python vault.py add --title "…" --url "…" --platform xiaohongshu --folder "作品集参考" --tags "配色" --note "…" --points "…" --action "…"
  python vault.py import items.jsonl
  python vault.py search "配色"
  python vault.py list --platform xiaohongshu --folder "作品集参考"
  python vault.py list --stale 14
  python vault.py stats
  python vault.py digest --out weekly.md
  python vault.py action <id> | done <id> | archive <id>
  python vault.py export --out vault.md

默认数据库：当前目录 vault.db；用 --db 指定。
"""
import argparse
import json
import os
import re
import sqlite3
import sys
from datetime import date, datetime, timedelta

TYPES = ["article", "video", "image", "tool", "book", "prompt", "case", "course", "other"]
STATUS = ["inbox", "read", "actionable", "done", "archive"]
STATUS_ZH = {"inbox": "未看", "read": "看过", "actionable": "可行动", "done": "已用", "archive": "归档"}
PLATFORMS = ["xiaohongshu", "douyin", "bilibili", "web", "other"]
PLATFORM_ZH = {"xiaohongshu": "小红书", "douyin": "抖音", "bilibili": "B站", "web": "网页", "other": "其他"}
DEFAULT_DB = os.environ.get("VAULT_DB") or os.path.join(os.getcwd(), "vault.db")

NEW_COLS = ["platform", "author", "folder", "pid", "hook", "points", "published", "content_type"]


# ---------------- 平台识别 ----------------
def detect_platform(text):
    """从链接/分享文本识别平台和内容 ID。返回 (platform, pid)"""
    t = (text or "").strip()
    low = t.lower()
    if "xiaohongshu.com" in low or "xhslink.com" in low:
        m = re.search(r"/(?:explore|discovery/item|notes?)/([0-9a-fA-F]{16,32})", t)
        return "xiaohongshu", (m.group(1) if m else None)
    if "douyin.com" in low or "iesdouyin.com" in low:
        m = re.search(r"/video/(\d+)", t) or re.search(r"modal_id=(\d+)", t)
        return "douyin", (m.group(1) if m else None)
    if "bilibili.com" in low or "b23.tv" in low:
        m = re.search(r"(BV[0-9A-Za-z]{10})", t) or re.search(r"av(\d+)", low)
        return "bilibili", (m.group(1) if m else None)
    if low.startswith("http"):
        return "web", None
    return "other", None


def extract_url(text):
    m = re.search(r"https?://[^\s，。！？、）)】\]]+", text or "")
    return m.group(0).rstrip(".,;，。") if m else ""


def parse_share(text):
    """从分享文本里尽量提取 title / url / platform / pid / author"""
    text = (text or "").strip()
    url = extract_url(text)
    platform, pid = detect_platform(url or text)
    title = ""
    author = ""
    lines = [l.strip() for l in text.splitlines() if l.strip()]
    # 作者：抖音「【xxx的作品】」
    m = re.search(r"【([^】]{1,30})的作品】", text)
    if m:
        author = m.group(1).strip()
    # 小红书：「标题 - 小红书」
    for l in lines:
        if " - 小红书" in l:
            title = l.split(" - 小红书")[0].strip().strip("【】")
            break
    # 抖音：作者括号后面的文案
    if not title and platform == "douyin":
        m = re.search(r"的作品】\s*([^\n]+)", text)
        if m:
            title = m.group(1).strip()
    # 通用：第一行非链接文本
    if not title:
        for l in lines:
            u = extract_url(l)
            if u and l.strip() == u:
                continue
            cand = re.sub(r"https?://\S+", "", l).strip(" ，。!！?？")
            cand = re.sub(r"^复制打开抖音[，,]?\s*看看【[^】]*】\s*", "", cand).strip()
            if cand and len(cand) >= 2:
                title = cand
                break
    # 兜底：任意【…】
    if not title:
        m = re.search(r"【([^】]{2,60})】", text)
        if m and "的作品" not in m.group(1):
            title = m.group(1).strip()
    m = re.search(r"(?:UP主|作者|博主)[：:]\s*([^\s\n，,]{1,30})", text)
    if m and not author:
        author = m.group(1).strip()
    return {"title": title, "url": url, "platform": platform, "pid": pid, "author": author}


# ---------------- 数据库 ----------------
def conn(db):
    c = sqlite3.connect(db)
    c.row_factory = sqlite3.Row
    return c


def init_db(db):
    c = conn(db)
    c.executescript("""
    CREATE TABLE IF NOT EXISTS items (
      id INTEGER PRIMARY KEY AUTOINCREMENT,
      title TEXT NOT NULL,
      url TEXT,
      source TEXT,
      type TEXT DEFAULT 'other',
      tags TEXT,
      note TEXT,
      action TEXT,
      status TEXT DEFAULT 'inbox',
      added TEXT,
      reviewed TEXT
    );
    """)
    cols = [r[1] for r in c.execute("PRAGMA table_info(items)").fetchall()]
    for col in NEW_COLS:
        if col not in cols:
            c.execute(f"ALTER TABLE items ADD COLUMN {col} TEXT")
    c.execute("CREATE INDEX IF NOT EXISTS idx_items_status ON items(status)")
    c.execute("CREATE INDEX IF NOT EXISTS idx_items_url ON items(url)")
    c.execute("CREATE INDEX IF NOT EXISTS idx_items_platform ON items(platform)")
    c.commit()
    c.close()


def today():
    return date.today().isoformat()


def norm_platform(p):
    p = (p or "").strip().lower()
    if p in PLATFORMS:
        return p
    if p in ("小红书", "xhs", "redbook", "red"):
        return "xiaohongshu"
    if p in ("抖音", "dy", "tiktok"):
        return "douyin"
    if p in ("b站", "bilibili", "bili", "哔哩哔哩"):
        return "bilibili"
    return ""


def add_item(c, title, url="", source="", typ="other", tags="", note="", action="", status="inbox",
             platform="", author="", folder="", pid="", hook="", points="", published="", content_type=""):
    url = (url or "").strip()
    title = (title or "").strip()
    if not title:
        return None, "空标题"
    if typ not in TYPES:
        typ = "other"
    if status not in STATUS:
        status = "inbox"
    # 自动补平台/ID
    p, detected_pid = detect_platform(url)
    platform = norm_platform(platform) or (p if p != "other" else "") or ""
    if not pid:
        pid = detected_pid or ""
    if platform == "xiaohongshu" and not source:
        source = "小红书"
    if platform == "douyin" and not source:
        source = "抖音"
    if platform == "bilibili" and not source:
        source = "B站"
    # 去重：同 url 优先；其次同 pid；无则同标题
    row = None
    if url:
        row = c.execute("SELECT id FROM items WHERE url=?", (url,)).fetchone()
    if not row and pid:
        row = c.execute("SELECT id FROM items WHERE pid=?", (pid,)).fetchone()
    if not row and not url and not pid:
        row = c.execute("SELECT id FROM items WHERE title=?", (title,)).fetchone()
    if row:
        old = c.execute("SELECT * FROM items WHERE id=?", (row["id"],)).fetchone()
        sets, vals = [], []
        for k, v in (("source", source), ("platform", platform), ("author", author), ("folder", folder),
                     ("pid", pid), ("hook", hook), ("points", points), ("published", published),
                     ("content_type", content_type), ("tags", tags), ("note", note), ("action", action)):
            if v and not (old[k] or "").strip():
                sets.append(k + "=?"); vals.append(v)
        if sets:
            vals.append(row["id"])
            c.execute("UPDATE items SET " + ", ".join(sets) + " WHERE id=?", vals)
        return row["id"], "已存在，补全空字段"
    cur = c.execute(
        "INSERT INTO items(title,url,source,type,tags,note,action,status,added,platform,author,folder,pid,hook,points,published,content_type)"
        " VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
        (title, url or None, source, typ, tags, note, action, status, today(), platform or None, author, folder,
         pid or None, hook, points, published, content_type))
    return cur.lastrowid, "新增"


def cmd_add(a):
    c = conn(a.db)
    rid, msg = add_item(c, a.title, a.url, a.source, a.type, a.tags, a.note, a.action, a.status,
                        a.platform, a.author, a.folder, a.pid, a.hook, a.points, a.published, a.content_type)
    c.commit()
    print(f"[{msg}] id={rid}  {a.title}")


def cmd_parse(a):
    info = parse_share(a.text)
    print("识别结果：")
    print(f"  平台：{PLATFORM_ZH.get(info['platform'], info['platform'])}  ({info['platform']})")
    print(f"  ID  ：{info['pid'] or '—'}")
    print(f"  标题：{info['title'] or '[待补]'}")
    print(f"  作者：{info['author'] or '—'}")
    print(f"  链接：{info['url'] or '—'}")
    if a.add:
        if not info["title"] and not a.title:
            print("没有解析到标题：请加 --title 手动指定")
            return
        c = conn(a.db)
        rid, msg = add_item(c, a.title or info["title"], info["url"], "", a.type or "other",
                            a.tags, a.note, a.action, a.status or "inbox",
                            info["platform"] if info["platform"] != "other" else "",
                            info["author"] or a.author, a.folder, info["pid"] or a.pid,
                            a.hook, a.points, a.published, a.content_type)
        c.commit()
        print(f"[{msg}] id={rid}  {a.title or info['title']}")


def cmd_import(a):
    c = conn(a.db)
    n_new = n_dup = n_bad = 0
    with open(a.file, encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            try:
                o = json.loads(line)
            except Exception:
                n_bad += 1
                continue
            rid, msg = add_item(c, o.get("title", ""), o.get("url", ""), o.get("source", ""),
                                o.get("type", "other"), o.get("tags", ""), o.get("note", ""),
                                o.get("action", ""), o.get("status", "inbox"),
                                o.get("platform", ""), o.get("author", ""), o.get("folder", ""),
                                o.get("pid", ""), o.get("hook", ""), o.get("points", ""),
                                o.get("published", ""), o.get("content_type", ""))
            if rid is None:
                n_bad += 1
            elif msg == "新增":
                n_new += 1
            else:
                n_dup += 1
            if rid and (o.get("added") or o.get("reviewed")):
                c.execute("UPDATE items SET added=COALESCE(?,added), reviewed=COALESCE(?,reviewed) WHERE id=?",
                          (o.get("added"), o.get("reviewed"), rid))
    c.commit()
    print(f"导入完成：新增 {n_new}，已存在 {n_dup}，失败 {n_bad}")


def row_line(r, extra=""):
    st = STATUS_ZH.get(r["status"], r["status"])
    plat = PLATFORM_ZH.get(r["platform"] or "", r["platform"] or "")
    tags = f" #{r['tags'].replace(',', ' #')}" if r["tags"] else ""
    fol = f"  📁{r['folder']}" if r["folder"] else ""
    act = f"\n      → 行动：{r['action']}" if r["action"] else ""
    pts = f"\n      可复用点：{r['points']}" if r["points"] else ""
    url = f"\n      {r['url']}" if r["url"] else ""
    head = f"  [{st}] {r['title']}  ({plat or r['source'] or '?'}){fol}{tags}{extra}"
    return head + pts + act + url


def cmd_search(a):
    c = conn(a.db)
    q = "%" + a.query + "%"
    rows = c.execute(
        "SELECT * FROM items WHERE title LIKE ? OR note LIKE ? OR tags LIKE ? OR action LIKE ? OR points LIKE ? OR hook LIKE ? ORDER BY status, id DESC",
        (q, q, q, q, q, q)).fetchall()
    print(f"搜索「{a.query}」：{len(rows)} 条")
    for r in rows:
        print(row_line(r))


def cmd_list(a):
    c = conn(a.db)
    sql, vals = "SELECT * FROM items WHERE 1=1", []
    if a.status:
        sql += " AND status=?"; vals.append(a.status)
    if a.tag:
        sql += " AND (','||tags||',') LIKE ?"; vals.append("%," + a.tag + ",%")
    if a.platform:
        sql += " AND platform=?"; vals.append(norm_platform(a.platform) or a.platform)
    if a.folder:
        sql += " AND folder=?"; vals.append(a.folder)
    if a.stale is not None:
        cut = (date.today() - timedelta(days=a.stale)).isoformat()
        sql += " AND status IN ('inbox','read') AND COALESCE(reviewed, added) <= ?"; vals.append(cut)
    sql += " ORDER BY id DESC"
    rows = c.execute(sql, vals).fetchall()
    print(f"{len(rows)} 条")
    for r in rows:
        extra = ""
        base = r["reviewed"] or r["added"]
        try:
            days = (date.today() - datetime.strptime(base[:10], "%Y-%m-%d").date()).days
            extra = f"  · {days} 天未处理"
        except Exception:
            pass
        print(row_line(r, extra))


def cmd_folders(a):
    c = conn(a.db)
    rows = c.execute("SELECT folder, COUNT(*) n, SUM(CASE WHEN status IN ('inbox','read') THEN 1 ELSE 0 END) unread FROM items WHERE folder IS NOT NULL AND folder<>'' GROUP BY folder ORDER BY n DESC").fetchall()
    if not rows:
        print("还没有收藏夹。用 --folder 给条目归到收藏夹里。")
        return
    print("收藏夹：")
    for r in rows:
        print(f"  {r['folder']:<16} {r['n']:>3} 条（未处理 {r['unread']}）")


def cmd_stats(a):
    c = conn(a.db)
    total = c.execute("SELECT COUNT(*) FROM items").fetchone()[0]
    print(f"总条目：{total}")
    print("按状态：")
    for r in c.execute("SELECT status, COUNT(*) n FROM items GROUP BY status ORDER BY n DESC"):
        print(f"  {STATUS_ZH.get(r['status'], r['status']):<4} {r['n']:>3}  ({r['status']})")
    print("按平台：")
    for r in c.execute("SELECT COALESCE(platform,'other') p, COUNT(*) n FROM items GROUP BY p ORDER BY n DESC"):
        print(f"  {PLATFORM_ZH.get(r['p'], r['p']):<6} {r['n']:>3}")
    print("按类型：")
    for r in c.execute("SELECT type, COUNT(*) n FROM items GROUP BY type ORDER BY n DESC"):
        print(f"  {r['type']:<8} {r['n']}")
    print("Top 标签：")
    counts = {}
    for r in c.execute("SELECT tags FROM items WHERE tags IS NOT NULL AND tags<>''"):
        for t in r["tags"].split(","):
            t = t.strip()
            if t:
                counts[t] = counts.get(t, 0) + 1
    for t, n in sorted(counts.items(), key=lambda x: -x[1])[:10]:
        print(f"  #{t}  {n}")
    act = c.execute("SELECT COUNT(*) FROM items WHERE action IS NOT NULL AND action<>''").fetchone()[0]
    n_act = c.execute("SELECT COUNT(*) FROM items WHERE status='actionable'").fetchone()[0]
    print(f"有可执行点的：{act} 条 ｜ 可行动状态：{n_act} 条")


def cmd_digest(a):
    c = conn(a.db)
    days = a.stale_days
    cut = (date.today() - timedelta(days=days)).isoformat()
    total = c.execute("SELECT COUNT(*) FROM items").fetchone()[0]
    by_status = {r["status"]: r["n"] for r in c.execute("SELECT status, COUNT(*) n FROM items GROUP BY status")}
    stale = c.execute(
        "SELECT * FROM items WHERE status IN ('inbox','read') AND COALESCE(reviewed, added) <= ? ORDER BY added", (cut,)).fetchall()
    actionable = c.execute("SELECT * FROM items WHERE status='actionable' ORDER BY id DESC").fetchall()
    recent = c.execute("SELECT * FROM items WHERE added >= ? ORDER BY id DESC", ((date.today() - timedelta(days=7)).isoformat(),)).fetchall()
    L = []
    L.append(f"# 收藏库周报 {today()}")
    L.append("")
    L.append("## 概况")
    L.append(f"- 共 {total} 条 ｜ 未看 {by_status.get('inbox', 0)} ｜ 看过 {by_status.get('read', 0)} ｜ 可行动 {by_status.get('actionable', 0)} ｜ 已用 {by_status.get('done', 0)} ｜ 归档 {by_status.get('archive', 0)}")
    plat_rows = c.execute("SELECT COALESCE(platform,'other') p, COUNT(*) n, SUM(CASE WHEN status IN ('inbox','read') THEN 1 ELSE 0 END) unread FROM items GROUP BY p HAVING n>0 ORDER BY n DESC").fetchall()
    if plat_rows:
        L.append("- 按平台：" + " ｜ ".join(f"{PLATFORM_ZH.get(r['p'], r['p'])} {r['n']}（未处理 {r['unread']}）" for r in plat_rows))
    L.append("")
    L.append(f"## 吃灰清单（> {days} 天未处理，先救 3 条）")
    if not stale:
        L.append("- 没有吃灰的，不错。")
    for i, r in enumerate(stale[:10], 1):
        base = r["reviewed"] or r["added"]
        try:
            d = (date.today() - datetime.strptime(base[:10], "%Y-%m-%d").date()).days
        except Exception:
            d = "?"
        plat = PLATFORM_ZH.get(r["platform"] or "", r["platform"] or "")
        fol = f" · 📁{r['folder']}" if r["folder"] else ""
        act = r["action"] or "[待确认：可执行点]"
        L.append(f"{i}. **{r['title']}**（{plat or r['source'] or '?'}{fol}，{d} 天）— {r['note'] or '[待确认：一句话]'}")
        L.append(f"   - 行动：{act}")
    L.append("")
    L.append("## 可行动")
    if not actionable:
        L.append("- 暂无。挑一条吃灰的标为 actionable（`vault.py action <id>`）。")
    for r in actionable:
        L.append(f"- **{r['title']}** — {r['action'] or '[待确认]'}")
    L.append("")
    L.append("## 本周新入（7 天）")
    if not recent:
        L.append("- 无")
    for r in recent:
        plat = PLATFORM_ZH.get(r["platform"] or "", r["platform"] or "")
        L.append(f"- {r['title']}（{plat or r['source'] or '?'}）")
    L.append("")
    L.append("## 本周挑 3 条")
    L.append("- 做：从「可行动」里选 1 条，本周做完")
    L.append("- 删：从「吃灰清单」里删 1 条永远用不到的")
    L.append("- 转：把 3 条相关的合成 1 张行动卡 / 1 段大纲 / 1 条内容")
    out = "\n".join(L) + "\n"
    if a.out:
        with open(a.out, "w", encoding="utf-8") as f:
            f.write(out)
        print(f"已写入 {a.out}")
    print(out)


def cmd_action(a):
    c = conn(a.db)
    st = a.status
    cur = c.execute("UPDATE items SET status=?, reviewed=? WHERE id=?", (st, today(), a.id))
    c.commit()
    if cur.rowcount:
        print(f"id={a.id} → {STATUS_ZH.get(st, st)}")
    else:
        print("找不到该 id")


def cmd_export(a):
    c = conn(a.db)
    rows = c.execute("SELECT * FROM items ORDER BY platform, status, id").fetchall()
    out = [f"# 收藏库导出 {today()}", ""]
    for r in rows:
        st = STATUS_ZH.get(r["status"], r["status"])
        plat = PLATFORM_ZH.get(r["platform"] or "", r["platform"] or "")
        fol = f" · 📁{r['folder']}" if r["folder"] else ""
        out.append(f"- [{st}] {r['title']}（{plat or r['source'] or '?'}{fol}）" + (f" — {r['note']}" if r["note"] else ""))
        if r["url"]:
            out.append(f"  - {r['url']}")
        if r["points"]:
            out.append(f"  - 可复用点：{r['points']}")
        if r["action"]:
            out.append(f"  - 行动：{r['action']}")
    text = "\n".join(out) + "\n"
    if a.out:
        with open(a.out, "w", encoding="utf-8") as f:
            f.write(text)
        print(f"已导出 {len(rows)} 条 → {a.out}")
    else:
        print(text)


def main():
    p = argparse.ArgumentParser(prog="vault.py", description="collection-db 收藏库（支持 小红书 / 抖音 / B站）")
    p.add_argument("--db", default=DEFAULT_DB)
    sub = p.add_subparsers(dest="cmd", required=True)

    sub.add_parser("init")

    sp = sub.add_parser("parse", help="解析分享文本/链接，识别平台与标题")
    sp.add_argument("text")
    sp.add_argument("--add", action="store_true", help="识别后直接入库")
    sp.add_argument("--title", default=""); sp.add_argument("--tags", default=""); sp.add_argument("--note", default="")
    sp.add_argument("--points", default=""); sp.add_argument("--action", default=""); sp.add_argument("--folder", default="")
    sp.add_argument("--type", default="other", choices=TYPES); sp.add_argument("--status", default="inbox", choices=STATUS)
    sp.add_argument("--author", default=""); sp.add_argument("--pid", default=""); sp.add_argument("--hook", default="")
    sp.add_argument("--published", default=""); sp.add_argument("--content_type", default="")

    sp = sub.add_parser("add")
    sp.add_argument("--title", required=True); sp.add_argument("--url", default="")
    sp.add_argument("--source", default=""); sp.add_argument("--type", default="other", choices=TYPES)
    sp.add_argument("--tags", default=""); sp.add_argument("--note", default="")
    sp.add_argument("--action", default=""); sp.add_argument("--status", default="inbox", choices=STATUS)
    sp.add_argument("--platform", default=""); sp.add_argument("--author", default=""); sp.add_argument("--folder", default="")
    sp.add_argument("--pid", default=""); sp.add_argument("--hook", default=""); sp.add_argument("--points", default="")
    sp.add_argument("--published", default=""); sp.add_argument("--content_type", default="")

    sp = sub.add_parser("import"); sp.add_argument("file")
    sp = sub.add_parser("search"); sp.add_argument("query")
    sp = sub.add_parser("list")
    sp.add_argument("--status", choices=STATUS); sp.add_argument("--tag"); sp.add_argument("--stale", type=int, default=None)
    sp.add_argument("--platform", default=""); sp.add_argument("--folder", default="")
    sub.add_parser("folders")
    sub.add_parser("stats")
    sp = sub.add_parser("digest"); sp.add_argument("--out", default=None); sp.add_argument("--stale-days", type=int, default=14)
    sp = sub.add_parser("action"); sp.add_argument("id", type=int); sp.add_argument("--status", default="actionable", choices=STATUS)
    sp = sub.add_parser("done"); sp.add_argument("id", type=int)
    sp = sub.add_parser("archive"); sp.add_argument("id", type=int)
    sp = sub.add_parser("export"); sp.add_argument("--out", default=None)

    a = p.parse_args()
    if a.cmd != "init" and not os.path.exists(a.db):
        init_db(a.db)
    if a.cmd == "init":
        init_db(a.db); print(f"已建库：{a.db}")
    elif a.cmd == "parse": cmd_parse(a)
    elif a.cmd == "add": cmd_add(a)
    elif a.cmd == "import": cmd_import(a)
    elif a.cmd == "search": cmd_search(a)
    elif a.cmd == "list": cmd_list(a)
    elif a.cmd == "folders": cmd_folders(a)
    elif a.cmd == "stats": cmd_stats(a)
    elif a.cmd == "digest": cmd_digest(a)
    elif a.cmd == "action": cmd_action(a)
    elif a.cmd == "done": a.status = "done"; cmd_action(a)
    elif a.cmd == "archive": a.status = "archive"; cmd_action(a)
    elif a.cmd == "export": cmd_export(a)


if __name__ == "__main__":
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass
    main()
