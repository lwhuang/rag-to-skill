#!/usr/bin/env python3
"""rag-to-skill 階段 0 的候選探測：列出「基底目錄」候選，並依 agent 解析出 skills 目錄。

只用任何人 clone 下來都成立的線索（不依賴任何一台電腦的固定路徑、不記住上次的選擇）：
  1. 目前工作目錄（永遠第一個，標明是否為 git 專案、附近有沒有 skill 庫）
  2. JSONL 所在專案（JSONL 所在目錄的 git 根；不在 git 內則為 JSONL 所在目錄）
  3. 附近已有同前綴 skill 的目錄（工作目錄的祖先與一層子目錄、JSONL 所在目錄的祖先）
  4. 家目錄（全域）

用法：
  python3 discover_roots.py <JSONL 路徑> [--prefix ebook-] [--json]
  python3 discover_roots.py --resolve <基底目錄> <agents|claude|antigravity>
  python3 discover_roots.py <JSONL 路徑> --find <skill 名稱>   # 跨候選找同名 skill，並比對 JSONL 覆蓋率
"""
import argparse
import json
import os
import re
import sys

# 基底目錄之下，各 agent 的 skills 子路徑
AGENT_SUBDIRS = {
    "agents": os.path.join(".agents", "skills"),
    "claude": os.path.join(".claude", "skills"),
    "antigravity": os.path.join(".agent", "skills"),  # 專案層：單數 .agent（依慣例推定，未全面驗證）
}
# 基底為家目錄（全域）時的對應位置；antigravity 全域不是 ~/.agent/skills
HOME_SKILLS = {
    "agents": os.path.join(".agents", "skills"),
    "claude": os.path.join(".claude", "skills"),
    "antigravity": os.path.join(".gemini", "config", "skills"),  # 依本機觀察，別台電腦不一定相同
}
SKIP_DIRS = {"node_modules", ".git", "__pycache__", ".venv", "venv"}
MAX_CHILDREN = 300


def key(path):
    return os.path.normcase(os.path.realpath(path))


def git_root(path):
    cur = os.path.abspath(path)
    while True:
        if os.path.exists(os.path.join(cur, ".git")):
            return cur
        parent = os.path.dirname(cur)
        if parent == cur:
            return None
        cur = parent


def ancestors(path, stop):
    """由近到遠列出 path 與其祖先，到 stop（含）或檔案系統根為止，最多 8 層。"""
    out, cur = [], os.path.abspath(path)
    for _ in range(8):
        out.append(cur)
        if key(cur) == key(stop):
            break
        parent = os.path.dirname(cur)
        if parent == cur:
            break
        cur = parent
    return out


def count_skills(base, prefix):
    """計算 base 底下各 agent skills 目錄中、以 prefix 開頭且含 skill.md/SKILL.md 的 skill 數。
    不同 agent 目錄若是連結到同一處（例如 .claude → .agents），只算一次。"""
    seen, total = set(), 0
    for sub in AGENT_SUBDIRS.values():
        d = os.path.join(base, sub)
        if not os.path.isdir(d) or key(d) in seen:
            continue
        seen.add(key(d))
        try:
            for e in os.scandir(d):
                if e.is_dir() and e.name.startswith(prefix) and (
                        os.path.exists(os.path.join(e.path, "skill.md"))
                        or os.path.exists(os.path.join(e.path, "SKILL.md"))):
                    total += 1
        except OSError:
            pass
    return total


def discover(jsonl, prefix):
    home = os.path.expanduser("~")
    cwd = os.getcwd()
    cands = {}  # key -> dict，保留插入順序

    def add(path, tag):
        k = key(path)
        if k not in cands:
            cands[k] = {"path": os.path.abspath(path), "tags": []}
        if tag not in cands[k]["tags"]:
            cands[k]["tags"].append(tag)

    add(cwd, "目前工作目錄")
    jdir = os.path.dirname(os.path.abspath(jsonl)) if jsonl else None
    if jdir:
        add(git_root(jdir) or jdir, "JSONL 所在專案")

    nearby = []
    for a in ancestors(cwd, home):
        nearby.append(a)
    try:
        kids = sorted(e.path for e in os.scandir(cwd)
                      if e.is_dir() and not e.name.startswith(".") and e.name not in SKIP_DIRS)[:MAX_CHILDREN]
        nearby += kids
    except OSError:
        pass
    if jdir:
        nearby += ancestors(jdir, home)
    for n in nearby:
        if count_skills(n, prefix) > 0:
            add(n, "附近已有同類 skill")

    add(home, "家目錄（全域）")

    out = []
    for c in cands.values():
        p = c["path"]
        c["git"] = git_root(p) is not None and key(git_root(p)) == key(p)
        c["skills"] = count_skills(p, prefix)
        c["is_cwd"] = key(p) == key(cwd)
        c["warnings"] = []
        if c["is_cwd"] and c["skills"] == 0:
            c["warnings"].append("此處沒有同類 skill 庫")
        out.append(c)

    # 排序：工作目錄固定第一；其餘依 JSONL 專案、附近已有 skill（多的在前）、家目錄
    def order(c):
        if c["is_cwd"]:
            return (0, 0)
        if "JSONL 所在專案" in c["tags"]:
            return (1, 0)
        if "家目錄（全域）" in c["tags"]:
            return (3, 0)
        return (2, -c["skills"])
    out.sort(key=order)

    # 只在有證據（附近已有同類 skill）時標建議，且只標最多的那一個
    with_skills = [c for c in out if c["skills"] > 0]
    for c in out:
        c["recommended"] = False
    if with_skills:
        best = max(with_skills, key=lambda c: c["skills"])
        best["recommended"] = True
    return out


def resolve(base, agent):
    if agent not in AGENT_SUBDIRS:
        raise SystemExit(f"未知的 agent：{agent}（可用：{', '.join(AGENT_SUBDIRS)}）")
    home = os.path.expanduser("~")
    sub = HOME_SKILLS[agent] if key(base) == key(home) else AGENT_SUBDIRS[agent]
    return os.path.join(os.path.abspath(base), sub)


def jsonl_count(path):
    n = 0
    with open(path, encoding="utf-8") as f:
        for line in f:
            if line.strip():
                n += 1
    return n


def covered_items(skill_dir):
    """讀 skill 的 references/*.md，收集錨點 item_index=N 的 N（章號＝JSONL 第 N 筆，從 1 起）。"""
    got, ref = set(), os.path.join(skill_dir, "references")
    if not os.path.isdir(ref):
        return got
    for name in os.listdir(ref):
        if name.endswith(".md"):
            with open(os.path.join(ref, name), encoding="utf-8") as f:
                got.update(int(m) for m in re.findall(r"item_index=(\d+)", f.read()))
    return got


def find_skill(jsonl, prefix, name):
    """在所有候選基底的各 agent skills 目錄找同名 skill；以 realpath 去重（.claude→.agents 只算一次）。"""
    home = os.path.expanduser("~")
    bases = [c["path"] for c in discover(jsonl, prefix)]
    hits, seen = [], set()
    for b in bases:
        subs = list(AGENT_SUBDIRS.values())
        if key(b) == key(home):
            subs += list(HOME_SKILLS.values())
        for sub in subs:
            d = os.path.join(b, sub, name)
            if os.path.isdir(d) and key(d) not in seen:
                seen.add(key(d))
                hits.append(d)
    return hits


def report_find(jsonl, prefix, name):
    hits = find_skill(jsonl, prefix, name)
    if not hits:
        print(f"同名 skill「{name}」：未找到（走情境 A 從零建立）")
        return
    total = jsonl_count(jsonl) if jsonl and os.path.isfile(jsonl) else None
    for d in hits:
        has_md = any(os.path.exists(os.path.join(d, n)) for n in ("skill.md", "SKILL.md"))
        got = covered_items(d)
        print(f"已存在：{d}（skill.md：{'有' if has_md else '無'}）")
        if total is None:
            print("  未提供 JSONL，無法比對覆蓋率")
            continue
        missing = [i for i in range(1, total + 1) if i not in got]
        extra = sorted(i for i in got if i > total)
        print(f"  錨點覆蓋：{total - len(missing)}/{total} 筆（缺 {len(missing)} 筆）"
              + (f"；超出 JSONL 範圍的章號 {len(extra)} 個" if extra else ""))
        if not missing and not extra:
            print("  結論：JSONL 已全部收錄，無需更新（不要進階段 1，回報使用者即可）")
        elif missing:
            head = ", ".join(map(str, missing[:10])) + (" …" if len(missing) > 10 else "")
            print(f"  結論：需增量補入缺漏章號：{head}")
        else:
            print("  結論：有超出範圍章號，疑似 JSONL 被截短或換版，需人工確認")


def main():
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser()
    ap.add_argument("jsonl", nargs="?", help="來源 JSONL 路徑")
    ap.add_argument("--prefix", default="ebook-", help="要統計的 skill 名稱前綴（預設 ebook-）")
    ap.add_argument("--json", action="store_true", help="以 JSON 輸出")
    ap.add_argument("--find", metavar="NAME", help="跨候選基底搜尋同名 skill，並比對 JSONL 覆蓋率")
    ap.add_argument("--resolve", nargs=2, metavar=("BASE", "AGENT"), help="由基底目錄與 agent 解析 skills 目錄")
    a = ap.parse_args()

    if a.resolve:
        print(resolve(*a.resolve))
        return
    if a.find:
        report_find(a.jsonl, a.prefix, a.find)
        return
    cands = discover(a.jsonl, a.prefix)
    if a.json:
        print(json.dumps(cands, ensure_ascii=False, indent=2))
        return
    for i, c in enumerate(cands, 1):
        notes = list(c["tags"])
        if c["git"]:
            notes.append("git 專案")
        else:
            notes.append("⚠ 非 git 專案" if c["is_cwd"] else "非 git 專案")
        if c["skills"]:
            notes.append(f"已有 {c['skills']} 個 {a.prefix}* skill")
        notes += [f"⚠ {w}" for w in c["warnings"]]
        star = "（建議）" if c["recommended"] else ""
        print(f"{i}. {c['path']}{star}\n   {'；'.join(notes)}")


if __name__ == "__main__":
    main()
