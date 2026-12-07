#!/usr/bin/env python3
"""校验 SKILL.md：命名、触发段、脱敏。支持「仓库根即技能」与 skills/*/ 两种布局。"""
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

SECRET_PATTERNS = [
    r"sk-[A-Za-z0-9]{16,}",
    r"gh[pousr]_[A-Za-z0-9]{20,}",
    r"AKIA[0-9A-Z]{16}",
    r"-----BEGIN [A-Z ]*PRIVATE KEY-----",
    r"(?i)(api[_-]?key|token|password|secret)\s*[:=]\s*['\"][^'\"]{8,}['\"]",
]
REF_RE = re.compile(r"(references/[A-Za-z0-9_./-]+\.md|scripts/[A-Za-z0-9_./-]+\.(?:py|sh))")
PERSONAL_PATTERNS = [
    r"[A-Za-z]:\\Users\\[^\\\s]+",
    r"/home/[^/\s]+",
    r"/Users/[^/\s]+",
]


def parse_frontmatter(text):
    m = re.match(r"^---\n(.*?)\n---\n", text, re.S)
    if not m:
        return None, text
    meta = {}
    for line in m.group(1).splitlines():
        if ":" in line and not line.startswith(" "):
            k, v = line.split(":", 1)
            meta[k.strip()] = v.strip().strip('"').strip("'")
    return meta, text[m.end():]


def check(path, expect_name=None):
    errors = []
    text = open(path, encoding="utf-8").read()
    meta, body = parse_frontmatter(text)
    if meta is None:
        return ["缺少 YAML frontmatter"]
    name = meta.get("name", "")
    if not name:
        errors.append("frontmatter 缺少 name")
    elif expect_name and name != expect_name:
        errors.append("name(%s) 与目录/仓库名(%s)不一致" % (name, expect_name))
    if not meta.get("description"):
        errors.append("frontmatter 缺少 description")
    if "## When to Use" not in body:
        errors.append("正文缺少 '## When to Use' 段")
    for pat in SECRET_PATTERNS:
        if re.search(pat, text):
            errors.append("疑似密钥：/%s/" % pat)
    for rel in sorted(set(REF_RE.findall(text))):
        if not os.path.isfile(os.path.join(ROOT, rel)):
            errors.append("引用的文件不存在：%s" % rel)
    for pat in PERSONAL_PATTERNS:
        mint = re.search(pat, text)
        if mint:
            errors.append("疑似个人绝对路径：%s" % mint.group(0))
    return errors


def repo_name():
    """期望名优先取 git remote 的仓库名，其次目录名。

    直接 clone 到任意目录（如 clone … verify_clone）时，目录名不等于仓库名，
    不应该判失败——否则「换个目录跑校验」就成了假警报。
    """
    try:
        import subprocess
        out = subprocess.run(["git", "-C", ROOT, "remote", "get-url", "origin"],
                             capture_output=True, text=True, timeout=10).stdout.strip()
        if out:
            base = out.rstrip("/").rsplit("/", 1)[-1].rsplit(":", 1)[-1]
            if base.endswith(".git"):
                base = base[:-4]
            if base:
                return base
    except Exception:
        pass
    return os.path.basename(ROOT)


def targets():
    out = []
    root_skill = os.path.join(ROOT, "SKILL.md")
    if os.path.isfile(root_skill):
        out.append((root_skill, repo_name()))
    skills_dir = os.path.join(ROOT, "skills")
    if os.path.isdir(skills_dir):
        for entry in sorted(os.listdir(skills_dir)):
            p = os.path.join(skills_dir, entry, "SKILL.md")
            if os.path.isfile(p):
                out.append((p, entry))
    return out


def main():
    items = targets()
    if not items:
        print("no SKILL.md found")
        return 1
    failed = 0
    for path, expect in items:
        errs = check(path, expect)
        if errs:
            failed += 1
            print("FAIL", os.path.relpath(path, ROOT))
            for e in errs:
                print("  -", e)
        else:
            print("OK  ", os.path.relpath(path, ROOT))
    print("\n%d checked, %d failed" % (len(items), failed))
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
