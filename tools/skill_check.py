#!/usr/bin/env python3
"""skill_check.py — Doc-to-Skill 封裝前檢核（專案〈skill-creator 整合規則〉第五節）"""
import re, sys, zipfile
from pathlib import Path

ALLOWED_KEYS = {"name", "description", "license", "allowed-tools", "metadata", "compatibility"}
NAME_RE = re.compile(r"^[a-z0-9]+(-[a-z0-9]+)*$")
JUNK_NAMES = {".DS_Store", "Thumbs.db"}
JUNK_DIRS = {"__pycache__", "__MACOSX", "node_modules", ".git"}
GEMINI_BANNED_EXT = {".docx", ".xlsx", ".pptx", ".doc", ".xls", ".ppt", ".zip", ".rar", ".7z",
                     ".ts", ".r", ".sql", ".pyc"}
NET_HINTS = ("requests.", "urllib.request", "http.client", "socket.", "httpx", "aiohttp")


def parse_frontmatter(text):
    m = re.match(r"^---\r?\n(.*?)\r?\n---", text, re.DOTALL)
    if not m:
        return None
    fm, key = {}, None
    for line in m.group(1).splitlines():
        if not line.strip() or line.lstrip().startswith("#"):
            continue
        km = re.match(r"^([A-Za-z][\w-]*):\s*(.*)$", line)
        if km and not line.startswith((" ", "\t")):
            key, val = km.group(1), km.group(2).strip()
            if val in (">", "|", ">-", "|-"):
                val = ""
            fm[key] = val.strip("'\"")
        elif key:
            fm[key] = (fm[key] + " " + line.strip()).strip()
    return fm


def check(skill_dir: Path, gemini: bool):
    err, warn = [], []
    md = skill_dir / "SKILL.md"
    if not md.is_file():
        return ["根目錄缺 SKILL.md"], warn, None
    text = md.read_text(encoding="utf-8")
    fm = parse_frontmatter(text)
    if fm is None:
        return ["SKILL.md 開頭缺 YAML frontmatter（--- … ---）"], warn, None
    extra = set(fm) - ALLOWED_KEYS
    if extra:
        err.append(f"frontmatter 含不允許的鍵：{', '.join(sorted(extra))}")
    name, desc = fm.get("name", ""), fm.get("description", "")
    if not name:
        err.append("缺 name")
    elif not NAME_RE.match(name) or len(name) > 64:
        err.append(f"name「{name}」須為小寫英文／數字／單一連字號，且 ≤64 字元")
    if not desc:
        err.append("缺 description")
    else:
        if len(desc) > 1024:
            err.append(f"description {len(desc)} 字元，超過 1,024")
        if "<" in desc or ">" in desc:
            err.append("description 不得含角括號 < >（範本佔位符未替換？）")
        if not re.search(r"使用時機|Use when|use this skill", desc, re.I):
            warn.append("description 未見「使用時機」，觸發率可能偏低")
        if re.search(r"我可以|你可以", desc):
            warn.append("description 應為第三人稱能力敘述，避免「我可以／你可以」")
    body_lines = text.count("\n") + 1
    if body_lines > 500:
        warn.append(f"SKILL.md {body_lines} 行，超過 500 行建議值，應移出到 references/")
    if gemini and len(text) > 12000:
        warn.append(f"Gemini 版 SKILL.md {len(text)} 字元，應精簡為速查卡")
    for ref in sorted(set(re.findall(r"((?:references|scripts|assets)/[\w./-]+\.\w+)", text))):
        if "…" in ref or "XX" in ref:
            continue
        if not (skill_dir / ref).exists():
            err.append(f"SKILL.md 引用的 {ref} 不存在")
    files = [p for p in skill_dir.rglob("*") if p.is_file()]
    total = 0
    for p in files:
        rel = p.relative_to(skill_dir)
        total += p.stat().st_size
        if p.name in JUNK_NAMES or set(rel.parts) & JUNK_DIRS or p.suffix == ".pyc":
            err.append(f"含應清除之檔案：{rel}")
            continue
        if p.suffix == ".md" and p.name != "SKILL.md":
            n = p.read_text(encoding="utf-8", errors="ignore").count("\n")
            if n > 300 and not re.search(r"目錄|Contents|TOC", p.read_text(encoding="utf-8", errors="ignore")[:2000]):
                warn.append(f"{rel} 超過 300 行，建議開頭加目錄")
        if gemini:
            if p.suffix.lower() in GEMINI_BANNED_EXT:
                err.append(f"Gemini 不接受的檔案類型：{rel}")
            if re.search(r"[^\x00-\x7f]", str(rel)):
                err.append(f"檔名含非 ASCII 字元：{rel}")
            if p.suffix == ".py":
                src = p.read_text(encoding="utf-8", errors="ignore")
                if any(h in src for h in NET_HINTS):
                    err.append(f"{rel} 疑似含連網呼叫，Gemini 沙盒不支援")
    if gemini:
        refs = [p for p in files if p.relative_to(skill_dir).parts[0] == "references"]
        if len(refs) > 10:
            warn.append(f"references/ 有 {len(refs)} 個檔案，超過本專案上限 10")
        if name and skill_dir.name != name:
            err.append(f"資料夾名「{skill_dir.name}」須與 name「{name}」一致")
        if not re.search(r"缺漏資訊", text):
            err.append("Gemini 版缺「缺漏資訊處理」區塊")
        if not re.search(r"常見錯誤", text):
            err.append("Gemini 版缺「常見錯誤」區塊")
    if total > 100 * 1024 * 1024:
        err.append(f"總大小 {total/1048576:.1f} MB，超過 100 MB")
    return err, warn, name


def pack(skill_dir: Path, name: str, out: Path) -> Path:
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as z:
        for p in sorted(skill_dir.rglob("*")):
            rel = p.relative_to(skill_dir)
            if p.is_file() and rel.parts[0] != "evals":
                z.write(p, Path(name) / rel)
    with zipfile.ZipFile(out) as z:
        assert z.testzip() is None
    return out


if __name__ == "__main__":
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    d = Path(args[0]).resolve()
    gem = "--gemini" in sys.argv
    errors, warnings, nm = check(d, gem)
    for w in warnings:
        print("⚠", w)
    for e in errors:
        print("✗", e)
    if errors:
        print(f"未通過：{len(errors)} 項錯誤")
        sys.exit(1)
    print("✓ 檢核通過" + ("（Gemini）" if gem else ""))
    if "--zip" in sys.argv:
        out = Path(args[1]) if len(args) > 1 else d.parent / f"{nm}.zip"
        print("已打包：", pack(d, nm, out))
