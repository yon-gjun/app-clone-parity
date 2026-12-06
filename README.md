# app-clone-parity

复刻任意应用（桌面 / Web / 移动 / CLI）的避坑指南：**运行时一致性、功能覆盖差集、像素级对照、交付门槛**。

遵循 [Agent Skills](https://agentskills.io) 的 `SKILL.md` 约定，可直接用于 Hermes、Claude Code 等支持该规范的 Agent。

## 它解决什么

- 界面复刻得一模一样，功能却没实现，用户一用才发现。
- 测试全绿，真实环境一跑就错：解释器不是同一个、旧后端没重启、默认值和实际值不一致。
- 说了“像素级”，结果差 10%，不知道该改哪、怎么验收。
- 每次交付靠口头“已实现”，没有可复查的证据。

技能给出可执行的机制：运行时清单、命令级差集、参数审计、像素对照方法、失败注入、✅/⚠️/❌ 覆盖率报告。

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
SKILL.md                     触发条件、十条铁律、方法、交付模板、验收清单
references/
  per-type-adapters.md       桌面/Electron/Web/Android/iOS/CLI/游戏 的适配配方
  tool-skeletons.md          运行时清单、命令提取、关窗、隔离测试骨架
scripts/
  export.py                  导出四种 Agent 形态
  validate_skills.py         命名/触发段/脱敏校验（CI 调用）
```

## 校验

```bash
python scripts/validate_skills.py
```

检查：frontmatter 的 `name` 与仓库名一致、正文含 `## When to Use`、不含密钥特征与个人绝对路径。

## 脱敏

本仓库只含方法与模板，不含真实项目数据、账号、路径或密钥，详见 [SECURITY.md](SECURITY.md)。

## 许可

[MIT](LICENSE) © 2026 yon-gjun
