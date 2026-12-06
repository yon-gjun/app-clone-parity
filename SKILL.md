---
name: app-clone-parity
description: "Clone any app 1:1: desktop, web, mobile, CLI parity."
version: 1.0.0
author: Hermes Agent
license: MIT
metadata:
  hermes:
    tags: [cloning, parity, desktop, testing, reverse-engineering, coverage]
    related_skills: [real-environment-verification, reverse-engineering-desktop-apps, software-development-workflows]
---

# 复刻类项目的避坑指南（功能 + 像素 + 交付门槛）

## When to Use / 何时用

- 要在别人的桌面 App / WebView 应用上做「1:1 复刻」，或做兼容重写。
- 用户抱怨：「界面一样，功能没实现」「你测过了但我一用就报错」「说了像素级，结果差不多」。
- 多解释器、多仓库、多环境变量，测一次要很久、Token 烧得快。

**触发关键词**（用于检索/匹配，中英混排都算）：

- 动作：复刻、1:1 还原、重写、移植、兼容实现、clone、replica、reimplement、port、parity
- 质量：像素级、一模一样、界面一致、功能对齐、覆盖率、差集、ground truth、pixel-perfect
- 症状：界面一样但功能没实现、测试过了用户还是错、装好了但引擎报未安装、旧后端没重启、默认值和实际值不一致
- 栈：Tauri、Electron、WebView2、pywebview、Win32/Qt/WPF、Android/iOS、CLI、SPA、游戏
- 交付：覆盖率报告、✅⚠️❌、验收清单、交付前检查、冒烟、冷启动

目标：把「反复猜 → 反复改」变成**一次取真身、一次建门槛、每次可复算**。

## 通用骨架：只换三个插槽

这套方法不绑定技术栈。无论复刻桌面、Web、移动、CLI 还是游戏，都是同一张骨架，只替换三处：

| 插槽 | 作用 | 桌面 WebView | 原生 Win32/Qt | Electron | Web SPA | Android/iOS | CLI |
|---|---|---|---|---|---|---|---|
| **① 真值来源** | 命令/接口清单从哪来 | 页面 JS 里的 `invoke("name")` | 二进制字符串、导入表、RPC 名 | 主进程/渲染进程 IPC、preload 暴露面 | 网络 HAR + 前端路由 | 抓包 API + Frida hook | `--help`、argv、退出码 |
| **② 测试入口** | 用户真实怎么启动 | 双击启动器 + 真实窗口 | 原 exe + 自动化点击 | 打包后的 app | 生产域名/构建产物 | 真机/模拟器 + adb | 真实命令行 |
| **③ 断言方式** | 什么算“一样” | DOM 几何 + 像素 diff | 截图 + UIA 树几何 | 截图 + IPC 契约 | 截图 + API 响应体 | UIA 树 + 截图 + API | stdout/stderr/退出码 golden |

**判断类型看一条**：能不能拿到结构化 UI 树（DOM/UIA/Accessibility）？能 → 几何断言优先；不能 → 截图 + 控件树近似，并明确写「像素级不可达，改用几何/行为等价」。

### 各类型的针对性要点

- **Tauri/WinForms/pywebview**：开 `--remote-debugging-port` 抓 DOM/CSS；窗口可能不在 python PID 名下（按标题关窗）；前端文件热更、后端不热更 → 必须构建号握手。
- **Electron**：`--remote-debugging-port` 抓渲染进程；别忘了 preload 暴露的 API 面也是「命令清单」，只对齐页面会漏主进程能力。
- **原生 Win32/Qt/WPF**：没有 DOM，用 UI Automation（`Inspect.exe`/`pywinauto`/`uiautomation`）取控件树与矩形；命令从二进制字符串、注册表、配置文件和日志里提取；像素 diff 只能整窗+局部裁剪，先对齐字体/DPI。
- **Web SPA**：Playwright 录 HAR 拿真实接口与请求头，接口契约（字段/错误码/分页）就是功能清单；样式以 computed style 为准，别从截图取色。
- **Android**：`apktool/jadx` 看资源与字符串，`uiautomator dump` 取控件树，Frida hook 验证命令是否真被调用；请求走 mitmproxy（用户 CA 限制、SSL Pinning 要单独标注）。**没有像素级可言**，用控件树 + 关键页面截图近似。
- **iOS**：同类，但需越狱/重签名，证书与签名是主要坑。
- **CLI**：`--help`/man 生成参数清单，逐参数构造 golden 用例（stdout、stderr、退出码、副作用文件）；交互式 TUI 用 expect/pty 录制。
- **游戏/图形程序**：状态在内存与资源包里，靠存档/回放/逐帧对比；先定义「可接受差异」（帧率、随机种子）。

**共性**：真值必须来自原版运行态或原版产物，不能来自你的想象；每个域仍按 ✅/⚠️/❌ 出证据；「不可达」要写原因与替代判据。

## 十条铁律（每条都对应一次真实事故）

1. **只有一个运行时**：跑 App 的解释器 = 跑引擎/装依赖/体检的解释器。安装器默认写项目 `.venv`，`resolve_python()` 的候选列表把 `.venv` 放第一。否则「安装成功」只是装到了另一个 Python。
2. **测试必须走用户入口**：`启动.bat` / 双击启动器 + 真实窗口，而不是你 shell 里 `python app.py` 或临时 `make_server()`。
3. **doctor 必须暴露 `sys.executable`**，不能只报 `config.PYTHON`；清单要断言 `python == exe`。
4. **旧后端必须显形**：构建号只算 `app.py + backend/ + engines/*.py`（**不要算 `web/`**，前端会热更），`doctor` 返回 `stale = disk != boot`，UI 顶部固定横幅提示重启。
5. **命令清单从运行中的原版提取**，不许手写：WebView 抓 JS 里的 `invoke("name")`；原生程序抓二进制字符串/RPC 名；Web/App 抓 HAR 接口；CLI 抓 `--help`。落盘成 `original_commands.json`，再与注册表做差集；`missing` 非空直接判失败。
6. **UI 一样 ≠ 功能在**：每个功能要有四件套证据——命令注册、参数被真实读取、真实产物（文件/DB 行/DOM）、UI 入口。缺一不算完成。
7. **参数必须有可观测断言**：fps→`r_frame_rate`、分钟→片段时长/自动停止、音量→dB 差值；注意后端 clamp（fps 常见下限 10，测 5 看着像被忽略）。
8. **视觉基准只能是原版真身**：有 DOM 就抓 DOM/CSS（颜色/字号/间距）；没有就用 UIA 控件树 + 同 DPI/同尺寸截图 diff。阈值 <1%（或明确写出替代判据）；截图色偏不做标定就不能当样式值。
9. **破坏性操作隔离数据**：测试一律 `APPDATA=<temp>` 或覆盖 `DATA_DIR/DB_PATH`；设置弹窗的「保存」也是写库，测完必须逐字段还原并复查。
10. **测试工具自身要限作用域**：按标题关窗会误关原版/用户窗口；先校验 `doctor.data_dir` 属于本次临时 APPDATA 再关。

## 第一步：把「真身」抓全（半天，省后面几天）

按优先级取四类真值：

| 真值 | 取法 | 用途 |
|---|---|---|
| 命令清单 | CDP 抓原版 JS 里的 `invoke("name")`；或二进制字符串 | 功能覆盖差集 |
| DOM/CSS | CDP `Runtime.evaluate` 取 `outerHTML` + 所有 `getComputedStyle` 关键项 | 像素还原的唯一权威 |
| DB schema | 复制 `*.db` 到临时目录后 `PRAGMA table_info` | 字段兼容、迁移、隐藏能力 |
| 引擎/子进程 | 抓 `subprocess` 命令行、端口、临时目录 | 依赖与失败路径 |

取命令的骨架（原版必须已开调试端口，如 `--remote-debugging-port=9222`）：

```python
# 在页面里执行：拉所有 JS，提取 invoke 的命令名
expr = r"""(async()=>{
 const srcs=[...document.scripts].map(s=>s.src).filter(Boolean);
 const txt=(await Promise.all(srcs.map(u=>fetch(u).then(r=>r.text()).catch(()=>'')))).join('\n');
 return JSON.stringify([...new Set([...txt.matchAll(/invoke\(\s*["']([A-Za-z0-9_-]+)["']/g)].map(m=>m[1]))]);
})()"""
```

拿到的字符串里会混入平台枚举/内部键（例：`wechat_channels` 是平台名不是命令），人工确认后写进 `NOT_COMMANDS`，**不要**为了凑数把它当成已实现。

## 运行时一致性：一条命令消灭三类假通过

写 `tools/runtime_manifest.py`：用生产启动器拉起应用（隔离 APPDATA），解析 `UI_READY` 与端口，然后断言：

```
ui_ready < 5s | build not stale | python == exe | 必需模块全 True | AI/引擎后端可用
```

任一项失败 → 退出码非 0 → 禁止交付。清单里同时打印**实际生效设置**（输出目录/并发/Cookie 模式/模板），因为「默认值 vs 实际值」是最隐蔽的偏差来源。

启动器要点：

```bat
rem 顺序：项目 .venv → 本机 Python311 → py -3 → python；全找不到给中文提示并 pause
rem 文件必须 CRLF！LF 会让 cmd 误解析括号块（报 '"' 不是内部命令），Python 根本没启动
```

## 功能覆盖：三道闸

1. **命令差集**（自动）：`missing = 原版 - 注册表`；`missing>0` 时报告里是 ❌，不许口头说完成。
2. **参数审计**：静态抓「UI 传的字段 vs handler 读的字段」，但要防两类假阳性——`_state.update(a)`/`**a` 会消费全部；JS 简写 `{area,title}` 会让正则漏键。最终靠运行时观测。
3. **假实现扫描**：`TODO`/`pass`/空返回/`except: pass`，以及「命令存在但参数全忽略」。

**DoD 四件套**写进每个功能的验收行；「按钮存在」永远不算证据。

## 像素级：方法比耐心重要

1. 原版开 CDP，固定视口与 DPR（如 1180×760 @1.5x），逐标签点击、重置滚动、等图片 `naturalWidth>0`。
2. 同一时刻截两边，`imagediff` 出差异率 + 热力图；先看**几何**（顶栏/卡片/间距），再看颜色，最后才看文字抗锯齿。
3. 差异率阈值 <1%，关键元素 0px 偏移；达不到就在报告里标 ❌ 并写主因，不写「差不多」。
4. 已知会骗人的三类差异：
   - **截图太早**：海报/列表还没加载（等到 `naturalWidth>0` 或固定 5s）。
   - **数据状态不同**：原版内存态「队列 3」vs 克隆库「队列 0」，整块红但不是样式错。造同数量数据再比。
   - **旧后端横幅**：改 CSS 没重启服务，整页下移 ~30px，所有 diff 全红。先 `doctor.stale`。
5. 弹窗对齐三件套：原版常被视口卡死（`height:86vh` 而非 `max-height`）、`modal-body` 预留 15px 滚动条（`scrollbar-gutter:stable`）、逐行量 head/body/foot 高度与 y 坐标。
6. 加弹窗时查**重复 ID**：页面已有同名内联区块时，脚本会误改旧区。

## 失败注入：功能行的另一半

在隔离 APPDATA 下至少跑五类，断言「临时目录内容 + 子进程数」，不看 toast：

| 场景 | 期望 |
|---|---|
| 断网/域名不存在 | 任务 `error`，错误可读，队列继续 |
| 取消 | `canceled`，`.part`/临时目录清空，子进程归零 |
| 输出目录只读 | 明确 `Permission denied`，不留半成品 |
| 进程被杀后重启 | 下载中任务回到 `queued`，孤儿临时目录被清 |
| 关窗口 | 退出码 0，子进程 N→0，临时目录消失 |

Windows 关窗坑：pywebview 6 的 WebView2 窗口**不在 python 进程的窗口列表里**，`CloseMainWindow()` 不可靠；用 `FindWindow("<精确标题>") + PostMessage(WM_CLOSE)`，并且先确认这是自己拉起的实例。

## 交付格式：一张报告，三档状态

每次交付给一张表，禁止「已实现」口头结论：

| 阶段 | 域 | 状态 | 证据（文件/数值/DOM/DB） | 已知限制 / 原因与计划 |
|---|---|---|---|---|
| P0 | 下载队列 | ✅ | 冒烟 11/11；失败注入 4/4；关窗 exit=0 | 种子/BT 未覆盖 |
| P1 | 某页面 | ⚠️ | 像素 10.99%，已对齐几何 | 文本抗锯齿，需逐区拆 |
| P2 | 离线包 | ❌ | 无 | 未打包，计划下周 |

规则：✅ 必须附可复查证据；⚠️ 写清限制；❌ 写原因 + 计划。报告用脚本生成，数值可复算。

## 症状 → 根因 速查

| 症状 | 先查 |
|---|---|
| 「已安装」但引擎报未安装 | 安装器写到了全局 Python，resolver 却优先/忽略 `.venv` |
| 你的测试过、用户一用就错 | 旧后端进程；前端热更掩盖了后端未重启 |
| HTTP 正常、窗口里失败 | 原生对话框焦点、WebView2 差异、权限弹窗 |
| 功能在但参数无效 | handler 读了没传下去，或后端 clamp；用可观测值验证 |
| 事件发了但不渲染 | `{type:"x", **ev}` 覆盖了 `type`，或缺少 dispatch 分支 |
| 整页 diff 全红 | 旧后端横幅/视口尺寸/DPR/数据状态不一致 |
| 关窗不退出 | 窗口不在 python PID 下；改用按标题 WM_CLOSE |
| bat 一启动就报引号错误 | 文件是 LF，改 CRLF |

## 工具清单（每个项目都值得先建）

| 工具 | 作用 |
|---|---|
| `runtime_manifest.py` | 真实启动器 + 隔离 APPDATA，输出/断言运行时清单 |
| `coverage_matrix.py` | 命令差集 + 域矩阵 + 像素表 → 生成报告 |
| `param_audit.py` | UI 字段 vs handler 参数，列出被忽略项 |
| `capture_tabs.py` | 原版/克隆逐标签同条件截图 + diff |
| `failure_tests.py` / `close_test.py` | 失败注入与关窗清理 |
| `smoke.py` | 一条命令跑 P0 主链路（doctor/引擎/转录/音频） |

## 验收清单（交付前逐项打勾）

- [ ] `runtime_manifest` overall=true（python==exe、stale=false、模块齐、UI_READY<5s）
- [ ] 命令差集 `missing=0`，额外命令已登记为「不可回退」
- [ ] 参数审计 0 忽略；关键参数有运行时观测值
- [ ] 每个域 ✅/⚠️/❌ 有证据行，无空白
- [ ] 像素表：所有页面数值 + 是否 <1%；未达标标 ❌
- [ ] 失败注入 5 类通过；隔离数据目录无残留
- [ ] 报告已生成（脚本可复算），临时文件/进程已清理

## 反模式

- 用自己 shell 的 `python` 测，App 跑的是另一个解释器。
- 临时 `make_server(port)` 当「真实应用」。
- 改了后端不重启就截图对比。
- 手写命令清单（必漏），或用二进制字符串猜命令。
- 把 `except: pass` 留在子进程/JSON 解析外面。
- 拿函数级测试通过宣布用户侧问题已修。
- 用「看起来一样」当像素验收。
