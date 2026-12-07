# app-clone-parity

复刻任意应用（桌面 / Web / 移动 / CLI / 游戏）的避坑指南：**运行时一致性、功能覆盖差集、视觉对照、交付门槛**。

当前版本 **1.2.1**。

遵循 [Agent Skills](https://agentskills.io) 的 `SKILL.md` 约定，可直接用于 Hermes、Claude Code 等支持该规范的 Agent。

## 它解决什么

- 界面复刻得一模一样，功能却没实现，用户一用才发现。
- 测试全绿，真实环境一跑就错：解释器不是同一个、旧后端没重启、默认值和实际值不一致。
- 说了“像素级”，结果差 10%，不知道该改哪、怎么验收。
- 每次交付靠口头“已实现”，没有可复查的证据。

技能给出可执行的机制：运行时清单、命令级差集、参数审计、视觉对照（DOM / 控件树 / 截图三条路线）、失败注入、✅/⚠️/❌ 覆盖率报告。

## 通用性：只换三个插槽

技能不绑定技术栈。任何复刻目标都归到三处，其余方法（差集、证据、报告、失败注入）全部复用：

| 插槽 | 桌面 WebView | 原生 Win32/Qt | Electron | Web SPA | Android/iOS | CLI |
|---|---|---|---|---|---|---|
| **真值来源** | 页面 JS 里的 `invoke("name")` | 二进制字符串、RPC 名 | IPC、preload 暴露面 | HAR + 前端路由 | 抓包 + Frida | `--help`、退出码 |
| **测试入口** | 双击启动器 + 真实窗口 | 原 exe + 自动化点击 | 打包后的 app | 生产域名/构建产物 | 真机 + adb | 真实命令行 |
| **断言方式** | DOM 几何 + 像素 diff | UIA 树几何 | 截图 + IPC 契约 | 截图 + API 响应体 | UIA 树 + 截图 | stdout/stderr golden |

正文里每条规则都写成「机制 + 各栈落点」，Python / Windows 只作例子，不是前提。按类型的可复制配方见 `references/per-type-adapters.md`。

## 安装

### Hermes

```bash
# 仅 SKILL.md（轻量，不含 references/）
hermes skills install https://raw.githubusercontent.com/yon-gjun/app-clone-parity/main/SKILL.md \
  --name app-clone-parity --category software-development

# 完整版（含 references/ 与 scripts/）
git clone git@github.com:yon-gjun/app-clone-parity.git
cp -r app-clone-parity "$LOCALAPPDATA/hermes/skills/software-development/"
```

### Claude Code

```bash
git clone git@github.com:yon-gjun/app-clone-parity.git
cp -r app-clone-parity <your-repo>/.claude/skills/
```

### Cursor / Codex / 其它

```bash
python scripts/export.py --out ./export
# 生成：zip、claude-code/、cursor/*.mdc、agents-md/*.md、hermes/install-hermes.ps1
```

## 内容结构

```
SKILL.md                     触发条件、十条铁律、各栈方法、交付模板、验收清单
references/
  per-type-adapters.md       桌面/Electron/Web/Android/iOS/CLI/游戏 的适配配方
  tool-skeletons.md          运行时清单、命令提取、关窗、构建号握手、隔离数据骨架
  third-party-helper-integration.md  对接随附 helper（本地 HTTP + sqlite + 系统代理）
scripts/
  export.py                  导出四种 Agent 形态（只打包技能本体，不含 .git）
  validate_skills.py         命名/触发段/脱敏校验（CI 调用）
```

## 校验

```bash
python scripts/validate_skills.py
python scripts/export.py --out ./export     # 顺带自测导出：包里不应出现 .git/
```

检查：frontmatter 的 `name` 与仓库名一致、正文含 `## When to Use`、不含密钥特征与个人绝对路径、正文引用的 references/ 与 scripts/ 文件真实存在；导出包只含 `SKILL.md`、`references/`、`scripts/` 与仓库说明文件。CI 会同时跑校验与导出自测。

## 脱敏

本仓库只含方法与模板，不含真实项目数据、账号、路径或密钥，详见 [SECURITY.md](SECURITY.md)。

## 许可

[MIT](LICENSE) © 2026 yon-gjun
