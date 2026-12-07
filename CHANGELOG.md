# Changelog

## 1.2.1 — 2026-12-08

- `validate_skills.py`：新增「正文引用的 references/*.md、scripts/*.py 必须存在」检查——本次就是靠人工发现 third-party-helper-integration.md 悬空，现在会直接判失败。
- CI 增加导出自测步骤：export.py 产出必须 >=9 个文件、不含 .git/ 与 .pyc。
- 文档占位符通用化：本机用户目录示例改为 `%USERPROFILE%`、`$HOME`；骨架里的 `启动.bat` 改为 `<启动器>.bat`。

## 1.2.0 — 2026-12-08

**通用性重写**（此前正文默认 Python/Windows 桌面栈，Electron、原生、移动、CLI 照抄会有一半规则落不了地）

- 十条铁律改为「机制 + 各栈落点」：运行时锁（`.venv`/`engines`/`TargetFramework`/`compileSdk`）、用户入口（启动器/桌面图标/`docker compose`/`adb`）、真实运行时探测、构建号只算不热更部分（给出 4 类栈的文件集合）。
- 「像素级」拆成三条路线：有 DOM（CDP）／有控件树（UIA/A11y）／都没有（截图逐帧），各自步骤、阈值与坑；明确 Android「像素级不可达」。
- 运行时一致性给出各栈就绪信号与探测方式表；启动入口补充 `.sh` 与打包产物。
- 失败注入改为通用故障表 + 各栈检查点；工具清单、交付示例去掉项目专有名。
- 新增实战章节：回归优先（用户说「之前是好的」）、回归脚本判据、设置弹窗、动作按钮收尾顺序、异步 UI 竞态、解析器失效兜底（CDP 渲染取页面状态）、应用图标与身份接入、打包分发、长跑清理。

**修复**

- `scripts/export.py`：改为白名单收集（`SKILL.md` + `references/` + `scripts/` + 仓库说明文件）。此前用 `os.walk` 全收，58 个文件里有 46 个是 `.git/`（`config`、`FETCH_HEAD` 等），且 `--out` 在仓库内时会递归打包自己。
- `references/tool-skeletons.md` 参数化：依赖清单、启动入口、构建号文件集合、隔离数据环境变量改成占位符 + 各栈对照表，不再是单一项目的硬编码。
- `.gitignore` 增加导出目录；README 补充「通用性：只换三个插槽」与导出自测。

## 1.0.0 — 2026-12-06

- 新增 `app-clone-parity` 技能：复刻类项目的运行时一致性、功能覆盖门槛、像素对照方法与交付模板。
- 支持按软件类型适配：桌面 WebView、原生 Win32/Qt、Electron、Web SPA、Android/iOS、CLI、游戏。
- 附带 `references/tool-skeletons.md`（运行时清单、命令提取、关窗、隔离测试骨架）与 `references/per-type-adapters.md`。
- 附带 `scripts/export.py`：导出为 zip、Claude Code、Cursor、AGENTS.md 四种形态。
