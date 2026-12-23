#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""collection-db · 收藏库命令行工具（仅标准库）

用法：
  python vault.py init
  python vault.py add --title "..." --url "..." --source 小红书 --type article --tags "配色,作品集" --note "..." --action "动词开头"
  python vault.py import items.jsonl
  python vault.py search "配色"
  python vault.py list --status actionable
  python vault.py list --stale 14
  python vault.py stats
  python vault.py digest --out weekly.md
  python vault.py action <id>          把某条标为 actionable（可行动）
  python vault.py done <id>            标为已用
  python vault.py archive <id>         归档
  python vault.py export --out vault.md

默认数据库：当前目录 vault.db；用 --db 指定。
"""
import argparse
import json
import os
import sqlite3
import sys
from datetime import date, datetime, timedelta

TYPES = ["article", "tool", "book", "video", "prompt", "case", "course", "other"]
STATUS = ["inbox", "read", "actionable", "done", "archive"]
STATUS_ZH = {"inbox": "未看", "read": "看过", "actionable": "可行动", "done": "已用", "archive": "归档"}
DEFAULT_DB = os.environ.get("VAULT_DB") or os.path.join(os.getcwd(), "vault.db")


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
    CREATE INDEX IF NOT EXISTS idx_items_status ON items(status);
    CREATE INDEX IF NOT EXISTS idx_items_url ON items(url);
    """)
    c.commit()
    c.close()


def today():
    return date.today().isoformat()


def add_item(c, title, url="", source="", typ="other", tags="", note="", action="", status="inbox", quiet=False):
    url = (url or "").strip()
    title = (title or "").strip()
    if not title:
        return None, "空标题"
    if typ not in TYPES:
        typ = "other"
    if status not in STATUS:
        status = "inbox"
    # 去重：同 url 优先；无 url 时同标题
    if url:
        row = c.execute("SELECT id FROM items WHERE url=?", (url,)).fetchone()
    else:
        row = c.execute("SELECT id FROM items WHERE title=?", (title,)).fetchone()
    if row:
        # 只补空字段
        old = c.execute("SELECT * FROM items WHERE id=?", (row["id"],)).fetchone()
        sets, vals = [], []
        for k, v in (("source", source), ("type", typ if typ != "other" else None), ("tags", tags), ("note", note), ("action", action)):
            if v and not (old[k] or "").strip():
                sets.append(k + "=?"); vals.append(v)
        if sets:
            vals.append(row["id"])
            c.execute("UPDATE items SET " + ", ".join(sets) + " WHERE id=?", vals)
        return row["id"], "已存在，补全空字段"
    cur = c.execute(
        "INSERT INTO items(title,url,source,type,tags,note,action,status,added) VALUES(?,?,?,?,?,?,?,?,?)",
        (title, url or None, source, typ, tags, note, action, status, today()))
    return cur.lastrowid, "新增"


def cmd_add(a):
    c = conn(a.db)
    rid, msg = add_item(c, a.title, a.url, a.source, a.type, a.tags, a.note, a.action, a.status)
    c.commit()
    print(f"[{msg}] id={rid}  {a.title}")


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
                                o.get("action", ""), o.get("status", "inbox"))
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
    tags = f" #{r['tags'].replace(',', ' #')}" if r["tags"] else ""
    act = f"\n      → 行动：{r['action']}" if r["action"] else ""
    url = f"\n      {r['url']}" if r["url"] else ""
    return f"  [{st}] {r['title']}  ({r['source'] or '?'}){tags}{extra}{act}{url}"


def cmd_search(a):
    c = conn(a.db)
    q = "%" + a.query + "%"
    rows = c.execute(
        "SELECT * FROM items WHERE title LIKE ? OR note LIKE ? OR tags LIKE ? OR action LIKE ? ORDER BY status, id DESC",
        (q, q, q, q)).fetchall()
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


def cmd_stats(a):
    c = conn(a.db)
    total = c.execute("SELECT COUNT(*) FROM items").fetchone()[0]
    print(f"总条目：{total}")
    print("按状态：")
    for r in c.execute("SELECT status, COUNT(*) n FROM items GROUP BY status ORDER BY n DESC"):
        print(f"  {STATUS_ZH.get(r['status'], r['status']):<4} {r['n']:>3}  ({r['status']})")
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
        act = r["action"] or "[待确认：可执行点]"
        L.append(f"{i}. **{r['title']}**（{r['source'] or '?'}，{d} 天）— {r['note'] or '[待确认：一句话]'}")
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
        L.append(f"- {r['title']}（{r['source'] or '?'}）")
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
    rows = c.execute("SELECT * FROM items ORDER BY status, id").fetchall()
    out = [f"# 收藏库导出 {today()}", ""]
    for r in rows:
        st = STATUS_ZH.get(r["status"], r["status"])
        out.append(f"- [{st}] {r['title']}" + (f" — {r['note']}" if r["note"] else ""))
        if r["url"]:
            out.append(f"  - {r['url']}")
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
    p = argparse.ArgumentParser(prog="vault.py", description="collection-db 收藏库")
    p.add_argument("--db", default=DEFAULT_DB)
    sub = p.add_subparsers(dest="cmd", required=True)

    sub.add_parser("init")
    sp = sub.add_parser("add")
    sp.add_argument("--title", required=True); sp.add_argument("--url", default="")
    sp.add_argument("--source", default=""); sp.add_argument("--type", default="other", choices=TYPES)
    sp.add_argument("--tags", default=""); sp.add_argument("--note", default="")
    sp.add_argument("--action", default=""); sp.add_argument("--status", default="inbox", choices=STATUS)
    sp = sub.add_parser("import"); sp.add_argument("file")
    sp = sub.add_parser("search"); sp.add_argument("query")
    sp = sub.add_parser("list"); sp.add_argument("--status", choices=STATUS); sp.add_argument("--tag"); sp.add_argument("--stale", type=int, default=None)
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
    elif a.cmd == "add": cmd_add(a)
    elif a.cmd == "import": cmd_import(a)
    elif a.cmd == "search": cmd_search(a)
    elif a.cmd == "list": cmd_list(a)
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
