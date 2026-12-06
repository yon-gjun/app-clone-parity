#!/usr/bin/env python3
"""把本技能导出成多种 Agent 可直接用的形态。

用法：python scripts/export.py [--out DIR]
输出：
  <out>/app-clone-parity-skill.zip          通用包（SKILL.md + references + scripts）
  <out>/hermes/install-hermes.ps1           装到指定 Hermes profile（或全部）
  <out>/claude-code/.claude/skills/<name>/  Claude Code 技能目录（格式兼容，直接拷贝）
  <out>/cursor/<name>.mdc                   Cursor 规则（frontmatter description/globs）
  <out>/agents-md/<name>.md                 AGENTS.md / 通用提示库片段
  <out>/README.md                           四种接入方式说明
"""
import argparse
import os
import re
import shutil
import zipfile

HERE = os.path.dirname(os.path.abspath(__file__))
SKILL_DIR = os.path.dirname(HERE)

def read_frontmatter(text):
    m = re.match(r"^---\n(.*?)\n---\n", text, re.S)
    meta = {}
    if m:
        for line in m.group(1).splitlines():
            if ":" in line and not line.startswith(" "):
                k, v = line.split(":", 1)
                meta[k.strip()] = v.strip().strip('"').strip("'")
        body = text[m.end():]
    else:
        body = text
    return meta, body

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=os.path.join(os.environ.get("TEMP", "."), "skill_export"))
    args = ap.parse_args()
    out = os.path.abspath(args.out)
    shutil.rmtree(out, ignore_errors=True)
    os.makedirs(out, exist_ok=True)

    text = open(os.path.join(SKILL_DIR, "SKILL.md"), encoding="utf-8").read()
    meta, body = read_frontmatter(text)
    name = meta.get("name", "app-clone-parity")
    desc = meta.get("description", "")

    files = ["SKILL.md"]
    for root, dirs, fs in os.walk(SKILL_DIR):
        dirs[:] = [d for d in dirs if d != "__pycache__"]
        for f in fs:
            rel = os.path.relpath(os.path.join(root, f), SKILL_DIR)
            if rel != "SKILL.md" and not rel.endswith(".pyc"):
                files.append(rel)

    # 1) 通用 zip
    zip_path = os.path.join(out, "%s-skill.zip" % name)
    with zipfile.ZipFile(zip_path, "w", zipfile.ZIP_DEFLATED) as z:
        for rel in files:
            z.write(os.path.join(SKILL_DIR, rel), os.path.join(name, rel))

    # 2) Claude Code（同一套 SKILL.md 规范，目录放进 .claude/skills/）
    cc = os.path.join(out, "claude-code", ".claude", "skills", name)
    os.makedirs(cc, exist_ok=True)
    for rel in files:
        dst = os.path.join(cc, rel)
        os.makedirs(os.path.dirname(dst), exist_ok=True)
        shutil.copy2(os.path.join(SKILL_DIR, rel), dst)

    # 3) Cursor .mdc
    cur = os.path.join(out, "cursor")
    os.makedirs(cur, exist_ok=True)
    open(os.path.join(cur, "%s.mdc" % name), "w", encoding="utf-8").write(
        "---\ndescription: %s\nglobs: [\"**/*\"]\nalwaysApply: false\n---\n\n%s" % (desc, body))

    # 4) AGENTS.md 片段
    ad = os.path.join(out, "agents-md")
    os.makedirs(ad, exist_ok=True)
    open(os.path.join(ad, "%s.md" % name), "w", encoding="utf-8").write(
        "# Skill: %s\n\n> %s\n\n%s" % (name, desc, body))

    # 5) Hermes 安装脚本
    hm = os.path.join(out, "hermes")
    os.makedirs(hm, exist_ok=True)
    ps = r'''param([string]$Profile = "", [switch]$AllProfiles)
$ErrorActionPreference = "Stop"
$src = Join-Path $PSScriptRoot "..\__ZIP__"
$tmp = Join-Path $env:TEMP ("skill_" + [guid]::NewGuid().ToString("N"))
Expand-Archive -Path $src -DestinationPath $tmp -Force
$root = Join-Path $tmp "__NAME__"
$base = Join-Path $env:LOCALAPPDATA "hermes"
$targets = @()
if ($AllProfiles) {
  $targets += Join-Path $base "skills"
  $pdir = Join-Path $base "profiles"
  if (Test-Path $pdir) { Get-ChildItem $pdir -Directory | ForEach-Object { $targets += (Join-Path $_.FullName "skills") } }
} elseif ($Profile) {
  $targets += (Join-Path $base ("profiles\" + $Profile + "\skills"))
} else {
  $targets += Join-Path $base "skills"
}
foreach ($t in $targets) {
  $dst = Join-Path $t "software-development\__NAME__"
  New-Item -ItemType Directory -Force -Path $dst | Out-Null
  Copy-Item -Recurse -Force (Join-Path $root "*") $dst
  Write-Host "installed -> $dst"
}
Remove-Item -Recurse -Force $tmp
'''.replace("__NAME__", name).replace("__ZIP__", os.path.basename(zip_path))
    open(os.path.join(hm, "install-hermes.ps1"), "w", encoding="utf-8-sig").write(ps)

    # 6) README
    open(os.path.join(out, "README.md"), "w", encoding="utf-8").write(
        "# %s 分发说明\n\n" % name
        + "## Hermes（同机其它 profile）\n"
        + "```powershell\n.\\hermes\\install-hermes.ps1 -Profile <profile>   # 只装一个；-AllProfiles 装全部\n```\n\n"
        + "## Hermes（其它机器 / 通过 URL）\n"
        + "单文件方式：把 SKILL.md 放到任意 HTTPS 地址，然后\n"
        + "```bash\nhermes skills install https://example.com/SKILL.md --name %s --category software-development\n```\n" % name
        + "注意：URL 方式只拿 SKILL.md，`references/` 不会跟过去；要带附件请用本 zip 或 Git 仓库。\n\n"
        + "## 发布到 registry（其它 Agent 可搜索安装）\n"
        + "```bash\nhermes skills publish --to github --repo <owner>/skills %s\nhermes skills tap add <owner>/skills\n```\n" % SKILL_DIR
        + "\n## Claude Code\n把 `claude-code/.claude/skills/%s` 复制到目标仓库的 `.claude/skills/` 下。\n\n" % name
        + "## Codex / 通用 AGENTS.md\n把 `agents-md/%s.md` 内容追加到仓库的 `AGENTS.md`。\n\n" % name
        + "## Cursor\n把 `cursor/%s.mdc` 复制到 `.cursor/rules/`。\n\n" % name
        + "## Gemini CLI / 其它\n把 `agents-md/%s.md` 作为 GEMINI.md 或系统提示的一部分加载。\n" % name)

    print("exported to", out)
    print("zip:", zip_path, "files:", len(files))

if __name__ == "__main__":
    main()
