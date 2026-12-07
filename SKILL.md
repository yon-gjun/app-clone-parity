---
name: app-clone-parity
description: "Clone any app 1:1: desktop, web, mobile, CLI parity."
version: 1.2.1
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
- **带独立 helper 的 App（本地端口 + 自己的 DB）**：helper 的 HTTP API 与 sqlite 是功能真值来源；先摸清 `prepare → create → start` 的报文形状，再决定“复用它下载”还是“只借它解析、自己队列下载”。见 `references/third-party-helper-integration.md`。
- **Electron**：`--remote-debugging-port` 抓渲染进程；别忘了 preload 暴露的 API 面也是「命令清单」，只对齐页面会漏主进程能力。
- **原生 Win32/Qt/WPF**：没有 DOM，用 UI Automation（`Inspect.exe`/`pywinauto`/`uiautomation`）取控件树与矩形；命令从二进制字符串、注册表、配置文件和日志里提取；像素 diff 只能整窗+局部裁剪，先对齐字体/DPI。
- **Web SPA**：Playwright 录 HAR 拿真实接口与请求头，接口契约（字段/错误码/分页）就是功能清单；样式以 computed style 为准，别从截图取色。
- **Android**：`apktool/jadx` 看资源与字符串，`uiautomator dump` 取控件树，Frida hook 验证命令是否真被调用；请求走 mitmproxy（用户 CA 限制、SSL Pinning 要单独标注）。**没有像素级可言**，用控件树 + 关键页面截图近似。
- **iOS**：同类，但需越狱/重签名，证书与签名是主要坑。
- **CLI**：`--help`/man 生成参数清单，逐参数构造 golden 用例（stdout、stderr、退出码、副作用文件）；交互式 TUI 用 expect/pty 录制。
- **游戏/图形程序**：状态在内存与资源包里，靠存档/回放/逐帧对比；先定义「可接受差异」（帧率、随机种子）。

**共性**：真值必须来自原版运行态或原版产物，不能来自你的想象；每个域仍按 ✅/⚠️/❌ 出证据；「不可达」要写原因与替代判据。

## 十条铁律（每条都对应一次真实事故）

**每条给的是「机制」，落地形态按栈换**——括号里只是例子，不是前提。

1. **只有一个运行时**：跑 App 的运行时 = 跑引擎/装依赖/做体检的那个。Python 把项目 `.venv` 放候选首位（`resolve_python()`）；Node 锁 `engines`/`.nvmrc`；.NET 锁 `TargetFramework`；Android 锁 `compileSdk`。否则「安装成功」只是装到了另一套环境。
2. **测试必须走用户入口**：用户真实怎么启动就怎么测——双击启动器、点桌面图标、`docker compose up`、`adb shell am start`。你在 shell 里 `python app.py` 或临时 `make_server(port)` 只能做单元级验证，**不能当交付证据**。
3. **`doctor` 必须暴露真实运行时**：不只报配置里的值，还要报实际生效的——`sys.executable` / `process.execPath` / `RuntimeInformation.FrameworkDescription` / `node -p process.versions` / `adb shell getprop ro.build.version.sdk`；清单断言「配置 == 实际」。
4. **构建号握手（前后端生命周期不同）**：前端/资源热更、后端/主进程不热更，是最常见的「改了没生效」。构建号只算**不热更的那部分**：Python 桌面 `app.py + backend/ + engines/*.py`（不算 `web/`）；Electron `main/ + preload/`（不算打包后的 renderer）；Tauri `src-tauri/src`；后端服务 `src/**` 排除静态资源。服务端返回 `stale = disk != boot`，UI 顶部固定横幅提示重启。
5. **命令清单从运行中的原版提取**，不许手写：WebView/Electron 抓 JS 里的 `invoke("name")`、preload 的 `contextBridge` 暴露面、`ipcMain.handle` 名；原生抓二进制字符串/导入表/RPC 名/注册表；Web/App 抓 HAR 与前端路由；CLI 抓 `--help`、子命令与补全脚本。落盘 `original_commands.json`，与注册表做差集，`missing` 非空直接判失败。
6. **UI 一样 ≠ 功能在**：每个功能要有四件套证据——命令/接口注册、参数被真实读取、真实产物（文件/DB 行/网络响应/DOM 状态）、UI 入口。缺一不算完成。
7. **参数必须有可观测断言**：fps→`r_frame_rate`、分钟→片段时长/自动停止、音量→dB 差值、分辨率→输出像素。注意后端 clamp（fps 下限常见 10，测 5 看着像被忽略）。
8. **视觉基准只能是原版真身**：有 DOM 抓 DOM/CSS（颜色/字号/间距）；有 UIA/Accessibility 抓控件树与矩形；都没有才用截图 diff，且先对齐 DPI/字体/主题。阈值 <1%，或明确写出替代判据；截图色偏不做标定就不能当样式值。
9. **破坏性操作隔离数据**：`APPDATA=<temp>`、`--user-data-dir=<temp>`、`XDG_DATA_HOME=<temp>`、容器独立卷——按栈选一种。设置弹窗的「保存」也是写库，测完必须逐字段还原并复查。
10. **测试工具自身要限作用域**：按标题关窗、按名字杀进程会误伤原版和用户正在用的窗口；先校验 `doctor.data_dir` 属于本次临时目录再动手。

## 回归优先：用户说「之前是好的」

听到这句话，先按**回归**处理，不要当成新需求、更不要另建一条平行链路：

1. **复现 + 定位改动点**：看最近修改的文件/时间（无 git 时用 mtime），对比「原本能用的入口」现在走到了哪一步。
2. **先恢复原入口，再谈增强**：原有路径（如原 app 内嵌的管理页）必须重新可用；新增按钮/新命令只能作为补充，不能用来掩盖回归。
3. **重复拼协议是高频回归**：后端已返回 `http://host:port/`，前端又写成 `src="http://${page}/"` → 主机变成 `http`，报「找不到 http 的服务器 IP 地址」。统一在一处补 scheme，另一处只做透传。
4. **改字段名要全局搜消费端**：SQL 把 `content_url` 改成 `COALESCE(url, content_url) AS url`，循环里仍读 `r["content_url"]` → `sqlite3.Row` 抛 `No item with that key`，接口静默返回空列表。改别名后 grep 旧键名。
5. **重写函数容易丢返回字段**：状态接口少返回 `dir`，界面就只剩 `-`。重写后逐个核对被 UI 读取的字段是否都还在。
6. **命令返回值有信封**：`get_settings` 之类返回 `{ok, settings}`；UI 若把整个包当数据用，字段永远空（输入框空白，用户以为“不能设置”）。按契约取内层对象，保存后再读回一次确认落库。
7. **错误不能被包装成成功**：命令层 `return {"ok": True, "settings": s}` 会吞掉内层 `{"ok": False, "error": ...}`，界面提示“已保存”而库没变。内层失败原样冒泡成 `ok:false`，前端只信 `ok === false`。

## 回归脚本：等待判据用状态，不用文案

任何 UI 回归（DOM、UIA 控件树、`adb dump`、TUI 屏幕）都会踩这个坑：`waitFor(() => text.includes('全'))` 这类**文案判据会因为上一轮的旧文案立刻为真**，后续点击全落在未加载完的界面上，一次跑出十几条假失败，还让人误判“功能坏了”。

- **判据只认结构性信号**：「按钮 `disabled` 由真变假」「列表节点数 > 0」「弹窗容器可见性/`display` 变化」「焦点落到目标控件」「端口/进程就绪」。文案只做断言，不做等待。
- **每轮先复位再开**：关弹窗、清列表、回初始页；把上一轮选中态带进下一轮是假失败的第二大来源。
- **两轮结构**（适用于任何有后端的 App）：
  1. **打桩轮**：只拦「动作类」命令（入队/提交/删除），查询类走真接口，否则测不到契约。覆盖：参数取值、标题/后缀、成功后的跳转、失败留在原地、连点去重、关闭不提交、返回后页码/滚动保持、改设置后立即生效。
  2. **真链路轮**：真后端跑一次最小场景（临时输出目录 + 最低质量/最短路径），跑完取消任务、删产物、逐字段还原设置。
- **真链路必须断言产物本身**：文件存在 + 字节数 + 媒体探测（codec/分辨率/时长）、DB 行、接口回读，而不是只看 `status=done`。工具自报成功属于自我陈述。
- 结果落盘成 JSON（每条 `id/pass/detail`），由脚本汇总 `N/N 通过`；先看失败详情再改代码。

## 设置类弹窗：一个窗口内切换，不跳页

用户对二级入口的容忍度很低：点「高级设置」切到整页设置页，会被判定为“像另一个窗口/另一个软件”。做法：

- 弹窗内加页签或折叠（基本 / 高级），切换时弹窗不关闭，最多加宽（如 560→660）并让内容区滚动。
- **搬节点，不复制 HTML**：把已有的 `#card-*` 区块 `appendChild` 进弹窗容器，ID 与事件绑定继续有效，避免两套逻辑漂移。
- 搬之前先 `el.closest('.pane').id` 查归属：设置页里常混住别的功能区块（录屏、云端 API），只搬“看着像设置”的会把功能一起隐藏。
- 表单双端校验：空路径/非法值前端先拦，后端再拒并返回可读错误；只做前端会出现“提示成功但没保存”。
- 失焦/重开要复位到基本页；页脚那个「高级设置」链接在高级页隐藏，别留重复入口。

## 动作按钮：异步收尾顺序（点了没反应 / 弹窗不关）

「加入队列」「开始下载」「提交」这类一次性动作，用户反馈“点了没反应、界面停在原页”时，先看处理器的收尾结构，不要怀疑后端。

正确写法（顺序不能换，每一步单独 try/catch）：

```js
busy = true; btn.disabled = true; btn.textContent = '正在加入…';
try { r = await invoke('add_task', {...}); ok = !!(r && r.ok); err = r && r.error; }
catch (e) { err = String(e); }
busy = false; btn.disabled = false; btn.textContent = '加入';
if (!ok) { hint.textContent = err || '加入失败'; return; }   // 失败必须落在用户看得见的位置
closeDialog();                                               // ① 关弹窗
try { switchTab('download'); location.hash = 'download'; } catch (_) {}   // ② 切页
toast('已加入');                                              // ③ 最后才提示
```

- **`busy` 只在成功分支末尾复位**：中间任何一步抛异常或后端返回非 `ok`，弹窗不关、按钮永久变灰，第二次点击被 `if (busy) return` 静默吞掉——用户看到的就是“按钮坏了”。用统一出口（`finally` 或先复位再分支）复位。
- **`toast()` 不能夹在“关弹窗”之前**：一条提示抛错（容器缺失、文案里的引号）就会打断后面真正要做的界面切换。提示永远放最后，且包 try/catch。
- **跳转与提示各自独立**：切页失败也要保证弹窗已关、按钮已恢复；已经入队的事实不能因为 UI 报错而丢失。
- **判据是 DOM，不是数据库**：`list_tasks` 里有新任务只证明后端成功，必须断言 `document.querySelector('.tab.active').innerText`、`#modal.style.display` 和提示文案。只看服务端会得出“功能正常、用户不会用”的错误结论。

## 异步 UI 的两个通用竞态（陈旧默认值 / 迟到响应）

这两条不分技术栈（DOM/WebView、WPF/WinForms、Qt、Android View、Electron 渲染进程），是「看着能用、一用就错」的高发点：

- **陈旧默认值**：可配置的默认项（默认清晰度/目录/编码/模板）在启动时读进内存，之后每个入口都读这份缓存 → 用户改完设置不重启就不生效。规则：**进入需要该值的界面时重读一次**（设置服务/DB/配置文件），保存后同步内存；不要「启动时 `let` 一份 + 到处引用」。
- **迟到响应**：打开详情/弹窗时发起的请求在用户关闭之后才回来，代码继续 `show()`/`display:flex` → 关掉又自己弹回来，还可能把新打开的弹窗覆盖成旧数据。规则：**每次打开递增请求序号（或持有 CancellationToken）**，关闭也递增；每个 `await`/回调返回后先 `if (seq !== current) return;`。原生栈同理：取消令牌 + 回包时校验当前 `requestId`。
- 测试侧副作用：顶层 `let`/模块内状态**不会**挂到 `window`（原生栈也没有全局可读对象），断言一律走接口返回/DOM/UIA，不读模块变量。
- 这两条只有写进回归脚本才会暴露：用例必须是「改设置后立刻打开」和「加载中点关闭，再开另一个」。

## 改界面前先出效果图（用户说“给个方案和效果图”）

用户常要求先看方案再动代码；这一步做对能省掉整轮返工：

- **先交 HTML 效果图，不交口头方案**：用 app 自己的主色/字体/卡片圆角写一个自包含页面，`chrome --headless=new --screenshot` 出图，并给 2–3 个可选项（不是同一方案的深浅变化）。
- **效果图里用真实数据尺寸**：真实的标题长度、真实集数/文件大小、真实的 7×3 网格；用占位短文会在确认后才发现排不下。
- **把待定参数一次问清**：一屏几部、分页显示规则、默认值取自哪里（例如默认清晰度读设置而不是写死 720p）。用户回答的每条都要变成验收判据，实现后逐条回测。
- **确认前不动代码**：先方案 + 效果图，等用户选完再落地；落地时守住“只增不减”，自研功能折叠而不是删除。

## 外部 helper 与系统代理

复刻的 App 常依赖一个独立的 helper exe（本地 HTTP 端口 + 自己的 sqlite）。要点：

- helper 只用来**解析/签名**，下载交给自己的队列，才有统一进度/重试/取消。集成配方见 `references/third-party-helper-integration.md`。
- **用户说「之前那个程序肯定能找到」时，先比 md5/版本再找替代**：把旧部署包里的 helper 与当前包对比（`md5sum` + Go build info/tags），十有八九是同一个二进制，问题出在启动条件（系统代理没开、CA 未信任、配置开关），而不是缺了另一个可执行文件。找不到第二个属正常，别继续在磁盘上扫。
- **helper 会改系统代理**（如 `127.0.0.1:2023`）：子进程下载走它必然 `CERTIFICATE_VERIFY_FAILED`（它是 MITM，CA 不在 Python 信任链里）。检测到代理指向本机 helper 端口时给下载命令加 `--proxy ""`；停止 helper 时还原/清除该代理并刷新 WinINET。
- 界面里嵌 helper 页面时，用 `Page.getFrameTree` + 截图确认真的加载了页面，而不是只看 `<iframe>` 元素存在。
- **嵌入第三方页面要给显式高度，别用 `flex:1`**：宿主容器常是 `display:block`，子元素 `flex:1` 静默失效，iframe 只剩 `min-height`；而第三方 SPA 的弹窗按视口算高度，iframe 一矮就把它自己的对话框截断（看着像“它坏了”，其实是容器给的高度不对）。用 `height: clamp(520px, calc(100vh - 300px), 900px)`、占位块 `height:100%`，再用 CDP 在两种分辨率下读 `getBoundingClientRect().height` 验证。

## 解析器/提取器失效兜底：借真实运行态取数

复刻里最常「昨天还能下、今天就全错」的一层是取数：官方接口加签名（`a_bogus`/`sign` 类）、第三方提取器整站失效（`No video formats found!`）、页面改成 JS 反爬（jsvmprt 挑战）。

**先定位失效层，再选兜底**（别一上来怀疑 Cookie/代理/UA）：

| 现象 | 判定 | 兜底 |
|---|---|---|
| `curl` 只有几百字节空壳、无标题 | 反爬挑战页 | 必须真渲染，或换公开接口 |
| 有内容但没有媒体/数据地址 | 数据在页面状态里 | 解析内嵌 JSON（`RENDER_DATA`/`__INITIAL_STATE__`/`__NEXT_DATA__`/`window.__NUXT__`） |
| 提取器报 `No formats found` | 提取器过期 | 自建解析：页面状态 → 直链 |
| 请求带 `X-Bogus`/`a_bogus`/`sign` | 算法不可得 | 让真实浏览器执行站点 JS 生成，或只做检索不做下载 |

**渲染器通用做法**：起本机 Chromium `--headless=new --remote-debugging-port=<free>` → CDP 新建标签页 → `Page.navigate` → **轮询目标节点/变量**（`#RENDER_DATA`、`window.__INITIAL_STATE__`），出现即取（2–3 秒），随后 terminate + 删 profile。

- **不要用 `chrome --dump-dom`**：页面里的长定时器让 load 永不触发，实测挂死 >240s，`--virtual-time-budget` 也救不回来；轮询 + 超时才是可控的。
- 各栈的等价「渲染器」：Electron/WebView2 → CDP；Android → `uiautomator dump` / Frida hook / 真机抓包；原生桌面 → UI Automation 树；CLI → 复跑原命令抓 stdout+退出码。**没有拿不到真值的 App，只有还没选对的观测点。**
- 内嵌状态里挑**成品**字段：muxed 直链优先；DASH 的 `dynamic_video_list` 只有视频轨，当成品会得到无声文件。
- 下载走已有 direct/generic 通道，带 `Referer: https://<域名>/` + 桌面 UA；别把解析逻辑塞进下载器。
- **入队前先洗链接**：`share_did/share_uid/timestamp/req_id_new/渠道` 等跟踪参数全丢，只留能解析的规范地址；库里存的也应是洗过的，重试才不重复踩坑。
- **默认值接进新链路**：链接没带清晰度/格式参数时按「设置」里的默认值补，否则用户设了 720p 反被下 1080p。
- CDP 依赖 `websocket-client`；找不到 Chrome/Edge 时给中文可读错误，不要抛栈。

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

**差集出来后先分类，再动手**（按名字猜语义会白写或误判）：

1. **真缺口**：原版 UI 有调用点（在 bundle 里 grep 命令名，看参数与后续处理）→ 必须实现，并回填列。
2. **死命令**：只在 API 映射里定义、整个 bundle 无调用点 → 仍补一个最小可用实现（对外契约完整），报告里标 ⚠️「原版 UI 未使用」。
3. **伪命令**：平台枚举/内部键 → 进 `NOT_COMMANDS`，不计入覆盖率，也不要为凑数实现。

最容易漏的是「结果落库」类命令（翻译/总结/导出结果挂回记录）：按钮在、结果只停在内存，看起来功能完整，实际关掉就没了。

## 运行时一致性：一条命令消灭三类假通过

写 `tools/runtime_manifest.py`：用**生产启动器**拉起应用（隔离数据目录），解析就绪信号，然后断言：

| 断言 | 判定 |
|---|---|
| 就绪 < 5s | 各栈就绪信号见下表；超时即失败 |
| build not stale | 不热更部分的 hash 与启动时不同 → 失败（改了后端/主进程没重启） |
| 运行时一致 | 配置里的运行时 == 实际运行时 |
| 必需依赖齐 | 模块/包/外部二进制（ffmpeg、helper）逐项存在 |
| 后端健康 | AI/引擎/DB/本地服务可应答 |

各栈的「就绪信号」与「探测方式」：

| 栈 | 就绪信号 | 探测 |
|---|---|---|
| WebView / Electron | 日志 `UI_READY`、窗口标题、调试端口 | CDP `GET /json/version` |
| 本地 HTTP 后端 | 端口监听 + 健康接口 200 | `POST /invoke/doctor` 或 `GET /healthz` |
| 原生 Win32/Qt/WPF | 主窗口句柄存在 + 控件树可读 | `FindWindow` / `uiautomation` |
| Web SPA | `networkidle` + 关键节点出现 | Playwright / `curl` |
| Android | `am start` 后控件树非空 | `adb shell uiautomator dump` |
| CLI | 首行 banner 或 `--version` 匹配 | stdout 正则 |

任一项失败 → 退出码非 0 → 禁止交付。清单里同时打印**实际生效设置**（输出目录/并发/模板/账号模式），因为「默认值 vs 实际值」是最隐蔽的偏差来源。

启动入口要点（别只写 Windows）：

- **Windows `.bat`**：文件必须 CRLF（LF 会让 cmd 误解析括号块，报 `'"' 不是内部命令`）；顺序 项目运行环境 → 本机解释器 → `py -3` → PATH；全找不到给中文提示并 `pause`。
- **macOS/Linux `.sh`**：`#!/usr/bin/env bash` + `set -euo pipefail`；优先项目内 `venv`/`node_modules`，再退回系统。
- **打包产物**：直接在目标机双击 exe/dmg/AppImage 验证，别用开发模式冒充。

## 功能覆盖：三道闸

1. **命令差集**（自动）：`missing = 原版 - 注册表`；`missing>0` 时报告里是 ❌，不许口头说完成。
2. **参数审计**：静态抓「UI 传的字段 vs handler 读的字段」，但要防两类假阳性——`_state.update(a)`/`**a` 会消费全部；JS 简写 `{area,title}` 会让正则漏键。最终靠运行时观测。
3. **假实现扫描**：`TODO`/`pass`/空返回/`except: pass`，以及「命令存在但参数全忽略」。

**DoD 四件套**写进每个功能的验收行；「按钮存在」永远不算证据。

## 视觉对齐：三条路线，按栈选一条

先判断「有没有结构化 UI 树」，再选路线。别拿 DOM 的方法套原生，也别在有 DOM 时用截图当验收基准。

**路线 A：有 DOM（WebView2 / Tauri / Electron / SPA）**

1. 原版开 `--remote-debugging-port`，固定视口与 DPR（如 1180×760 @1.5x），逐标签点击、重置滚动、等图片 `naturalWidth>0`。
2. 同一时刻截两边，出差异率 + 热力图；比较顺序：**几何**（顶栏/卡片/间距）→ 颜色 → 文字抗锯齿。
3. 差异率 <1%，关键元素 0px 偏移；达不到就标 ❌ 并写主因，不写「差不多」。
4. 样式值只从 `getComputedStyle` 取，不从截图取色。
5. 弹窗三件套：`max-height` 而非 `height:86vh`、`scrollbar-gutter: stable` 预留滚动条、逐行量 head/body/foot 高度与 y 坐标；加弹窗时查**重复 ID**。

**路线 B：有控件树、无 DOM（Win32/Qt/WPF、Android A11y、macOS AX）**

1. 用 `uiautomation`/`pywinauto`/`uiautomator dump`/Appium 取控件树：类型、文本、矩形、层级。
2. 断言几何（相对父容器的位置 + 尺寸，容差 ±2px）与层级顺序；截图只做辅助（字体抗锯齿差异大）。
3. 高 DPI：`BoundingRectangle` 是物理像素，截图按同 DPI 裁；暗色/高对比主题只改颜色不改几何。
4. Android 明确写「像素级不可达」，用控件树等价 + 行为等价替代。

**路线 C：都没有（游戏/画布/自绘 UI）**

1. 固定分辨率、DPI、主题、随机种子，逐帧/逐屏对比。
2. 先定义可接受差异（帧率、容差像素、允许的随机元素），再开始测。
3. 关键状态用存档/回放复现，别靠手点。

**三条路线共同的「假差异」**：

- **截图太早**：页面/画面还没加载完（DOM 等 `naturalWidth>0`，其他等各自就绪信号）——固定 `sleep` 是最差的写法。
- **数据状态不同**：原版「队列 3」vs 克隆「队列 0」，整块红但不是样式错；造同量数据再比。
- **旧后端/旧资源**：改了样式没重启，整页位移 ~30px，diff 全红；先查 `doctor.stale`。

## 失败注入：功能行的另一半

在隔离数据目录下至少跑五类，断言「产物残留 + 进程数 + 状态机」，**不看 toast**：

| 场景 | 通用期望 | 各栈检查点 |
|---|---|---|
| 断网/域名不存在 | 状态 → error，错误可读，队列继续 | 下载器清 `.part`；HTTP 客户端超时可配 |
| 用户取消 | → canceled，临时文件与子进程归零 | 子进程整棵 kill；移动端取消后台任务 |
| 输出目录只读/磁盘满 | 明确 `Permission denied` / `No space`，不留半成品 | 写前探测 + 失败回滚 |
| 进程被杀后重启 | 进行中任务回到 queued/可恢复，孤儿临时目录被清 | 启动时扫临时根；DB 状态机幂等 |
| 关窗口/退出 | 退出码 0，子进程 N→0，临时目录消失 | 见下方「关窗」 |

**关窗（原生宿主）**：WebView2/pywebview 的窗口可能不在宿主进程的窗口列表里，`CloseMainWindow()` 不可靠；用 `FindWindow(<精确标题>) + PostMessage(WM_CLOSE)`，并**先确认是本次拉起的实例**（校验数据目录）。macOS 用 `NSApplication.terminate`；Linux 发 `SIGTERM` 并等 graceful 超时。

## 长跑后的磁盘清理

长时间复刻/截图/打包会在临时目录留下大量垃圾，交付前清一次：

- 两个临时根都要看：`%TEMP%`（原生工具）与 MSYS `/tmp`（bash/git 工具），它们不是同一个目录。
- 典型残留：PyInstaller `_MEI*`（单个几百 MB）、`chrome_*/HeadlessChrome*` 截图配置、`EBWebView*`、旧克隆目录。
- **只删自己创建的模式**；证据目录、`.venv`、交付 zip、用户下载的安装包一律保留。
- 先算大小再删、逐项打印；`_MEI*` 被运行中的进程占用时删不掉，跳过即可，不要为清理强杀进程（先杀掉自建的 headless Chrome 再删 profile）。
- **包管理器缓存往往才是大头**：Hermes/uv/pnpm 这类缓存目录常到 GB 级（`cache/uv`、`cache/pnpm`、`cache/partials`），可整目录删，下次安装自动重建；删前先量，别只盯着 `%TEMP%`。
- 清理后复查空闲空间，把释放量写进交付消息。

## 应用图标与身份接入（换了图标只有标题栏变）

图标不是一个文件的事，是「五处接入 + 宿生身份」：标题栏、任务栏/程序坭、界面内 logo、浏览器标签、快捷方式/安装器。只改一处，用户看到的就是「没换」。

**Windows（pywebview/WebView2、WinForms、Tauri、py2exe 等一切宿生）**：
1. 进程最早期 `shell32.SetCurrentProcessExplicitAppUserModelID("com.vendor.app")` —— 任务栏分组与图标来源都看它，缺了它任务栏永远显示宿生运行时（`python.exe`/`node.exe`）的图标；
2. 窗口就绪后 `WM_SETICON`（ICON_BIG/ICON_SMALL 两档）**加** `SetClassLongPtrW(hwnd, -14/-34, hicon)`（GCLP_HICON/HICONSM，任务栏按钮读的是**类图标**）；
3. 窗口映射后 2 秒再刷一次 `WM_SETICON`（shell 可能重置）；
4. `.ico` 含 16/24/32/48/64/128/256 多尺寸；`.lnk` 的 `IconLocation` 指向包内路径，别指 `%TEMP%`。

**其他平台**：macOS 改 `Info.plist`/`CFBundleIconFile` + `.icns`（改完要重签）；Linux 改 `.desktop` 的 `Icon=` 与 `StartupWMClass`（要与窗口 `WM_CLASS` 一致，否则程序坭显示默认图标）；Electron 用 `app.setAppUserModelId()` + `BrowserWindow({icon})`；Tauri 用 `tauri.conf.json` 的 `bundle.icon` 数组。

**验收要截五处**：标题栏、任务栏/程序坭、窗口内 logo、浏览器标签、桌面快捷方式（安装器再加一处）。只截标题栏会把「任务栏还是老图标」漏给用户。窗口不在自己 PID 名下时，按标题 `EnumWindows` 取真实 PID 再 taskkill。

## 打包分发（带不带运行时）

先量真实数字，再选形态；别把 `.venv` 当成可搬运的运行时：

- **`.venv` 不能直接搬**：没有 `python3xx.dll` 和标准库，`pyvenv.cfg` 写死 `home=<绝对路径>`。带环境发布要用 **embeddable Python + 复制 site-packages + `python3xx._pth` 加 `import site`**，并让 `resolve_python()` 优先命中它。
- **外部二进制必须内置**：ffmpeg 这类若是从 PATH/Chocolatey 找的，目标机一定没有；放 `resources/ffmpeg/` 并优先本地路径。
- 量级参考（Windows，zip level 6）：依赖 533 MB → ~152 MB；ffmpeg 96 MB → ~35 MB；程序本体 ~35 MB → ~15 MB。离线包约 200–220 MB 压缩 / ~700 MB 安装后。
- 形态选择：EXE 离线安装器（双击、快捷方式、卸载）是正式交付首选；ZIP 完整绿色版同 payload、免安装；在线 EXE 只适合内测（首次装依赖 5–10 分钟）；MSI 仅在需要域部署/静默安装时做；PyInstaller 单文件不适合 mitmproxy/子进程引擎类应用。
- 卸载保留 `%APPDATA%\<vendor>\<app>` 用户数据；升级不删库。

**用户说“打个最少的包”时**：只收运行必需，先列清单再 zip，最后**解压到临时目录实跑一遍**才算数。

- 收：入口 `app.py`、`backend/`、`engines/`（`.py`/`.cjs`）、`web/`、`requirements.txt`、启动/装依赖脚本。
- 不收：`.venv`、`docs/`（截图证据常 10 MB+）、`dist/` 旧产物、`__pycache__`、测试工具、以及**代码里没被 import 的 wasm/资源目录**（`grep -rn wasm --include=*.py` 确认）。
- 外部 helper/ffmpeg 等二进制是唯一的大块（UPX 过的 exe 基本不再压缩）：单独出一个“含助手”包，别把 15 MB 塞进“最小包”；宿主代码里要有 `resources/<helper>/` 回退查找，否则包里带了也不会被用。
- 不要带 helper 自己的 `config.yaml`（含本机路径/token），让它首启自生成。
- **被启动脚本引用的文件必须一起进包**：先 `grep -R "%~dp0" *.bat`（ps1/sh 同理）列出每个引用目标，再用 `zipfile.namelist()` 逐条断言；「最小包」把 `tools/` 整个排除、而 bat 里写着 `tools\add_firewall.ps1`，用户在其他机器上一运行就报 `does not exist`。管理员/提权脚本还要自带 `netsh`/原生兜底，缺 ps1 也能落规则，别让交付物依赖一个可选目录。
- **同一个页面有多种返回形状时，渲染器要全都认**：目录接口给 `items`，搜索接口给 `results`，前端只写 `items||list||data` → `ok:true, count>0` 但界面永远空白，看起来像“搜索坏了”。凡新增一个后端返回形状，就在消费端加键并在真实界面里渲染一次验证。
- **本地 HTTP 服务的日志要留给真相**：SSE/长连接被浏览器关闭是常态，不处理就会在用户控制台刷满 `ConnectionAbortedError`/`BrokenPipe` Traceback，把真正的报错埋掉。在请求 handler 里捕获这三类异常并静默。
- 验证：`zipfile` 解压到 `%TEMP%/pkgtest`，用项目 venv 跑 `make_server`，`curl /` 得 200 + `/invoke/doctor` 得 `ok:true`；再 grep 包内无 `%USERPROFILE%`/`$HOME` 级路径与密钥。
- 报数：两个包各给压缩后大小、文件数、md5；最小包通常 <200 KB（源码级），含二进制包按二进制大小算。

## 交付格式：一张报告，三档状态

每次交付给一张表，禁止「已实现」口头结论：

| 阶段 | 域 | 状态 | 证据（文件/数值/DOM/DB） | 已知限制 / 原因与计划 |
|---|---|---|---|---|
| P0 | <主链路> | ✅ | 冒烟 11/11；失败注入 5/5；关窗 exit=0 | <未覆盖项> |
| P1 | <次页面> | ⚠️ | 视觉差异 10.99%，几何已对齐 | 文本抗锯齿，需逐区拆 |
| P2 | <交付物> | ❌ | 无 | 未打包，计划 … |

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
| 用户说「之前是好的」 | 回归：先 diff 最近改动；常见是前端重复拼协议、字段改名、丢返回字段 |
| 某站下载/解析突然全报 `No formats found` | 提取器过期或反爬升级 → 借真实运行态取数（CDP 渲染页面状态），别硬猜签名 |
| 任务栏/程序坭还是宿生默认图标，标题栏已换 | 缺 AppUserModelID 与类图标（Win）、`StartupWMClass`（Linux）、重签（macOS） |
| 改了设置里的默认值，功能仍用旧值 | 值在启动时读进内存；进入界面时重读，保存后同步 |
| 弹窗关掉又自己弹回 / 内容被旧响应覆盖 | 迟到响应；打开与关闭都递增请求序号，回包先校验 |
| 回归脚本报十几条失败，手工点都正常 | 等待判据用了文案（旧文案立即为真）→ 改判 `disabled`/节点数/可见性 |
| 页面/iframe 报「找不到 http 的服务器 IP 地址」 | URL 被拼成 `http://http://…`，主机名成了 `http` |
| 下载报 CERTIFICATE_VERIFY_FAILED，但浏览器能开同一链接 | 系统代理指向本机 MITM helper；下载子进程加 `--proxy ""` 绕过 |
| 捕获列表有数据但下载失败/为空 | 读错字段（如 `content_url` 恒空，真实地址在 `url`） |
| 嵌入的第三方页/弹窗看不全、被压扁 | iframe 用 `flex:1` 但父级不是 flex；改显式 `clamp()` 高度 |
| 内嵌页搜索/筛选只能命中当前一页 | 搜索是前端过滤（无 `/api` 请求）；改为读 helper DB 做 SQL `LIKE` 全量搜索 |
| 搜索接口 `ok:true,count>0` 但列表空白 | 前端只认 `items/list/data`，该接口返回 `results`；渲染器兼容所有形状 |
| 目标机一运行 bat 就报 `xxx.ps1 does not exist` | 打包排除了被 `%~dp0` 引用的目录；把引用文件收进包，并给脚本加原生兜底 |
| 控制台不停刷 `ConnectionAbortedError` | 浏览器断开 SSE，属正常；handler 捕获后静默，别让噪声盖住真错误 |
| bat 一启动就报引号错误 | 文件是 LF，改 CRLF |

## 工具清单（每个项目都值得先建）

| 工具 | 作用 | 各栈落点 |
|---|---|---|
| `runtime_manifest.py` | 真实启动器 + 隔离数据，输出并断言运行时清单 | 任何栈；就绪信号查上一节表 |
| `coverage_matrix.py` | 命令/接口差集 + 域矩阵 + 视觉表 → 生成报告 | 真值来源按「三插槽」 |
| `param_audit.py` | UI 传参 vs 处理端读参，列出被忽略项 | 静态正则 + 运行时观测兜底 |
| `capture_tabs.py` | 原版/克隆同条件逐标签截图 + diff | DOM 路线，或按控件矩形裁图 |
| `failure_tests.py` / `close_test.py` | 失败注入与关窗清理 | 上一节五类 |
| `smoke.py` | 一条命令跑主干链路 | 步骤按项目自定义 |

## 验收清单（交付前逐项打勾）

- [ ] `runtime_manifest` overall=true（python==exe、stale=false、模块齐、UI_READY<5s）
- [ ] 命令差集 `missing=0`，额外命令已登记为「不可回退」
- [ ] 参数审计 0 忽略；关键参数有运行时观测值
- [ ] 每个域 ✅/⚠️/❌ 有证据行，无空白
- [ ] 视觉表：所有页面数值 + 是否 <1%（或已写明替代判据）；未达标标 ❌
- [ ] 失败注入 5 类通过；隔离数据目录无残留
- [ ] 报告已生成（脚本可复算），临时文件/进程已清理
- [ ] 临时根已清扫（`_MEI*`/`chrome_*`/`EBWebView`），证据与交付物保留，释放量已报告
- [ ] 图标五处一致（标题栏 / 任务栏或程序坭 / 界面 logo / 浏览器标签 / 快捷方式），Windows 已设 AppUserModelID
- [ ] 取数链路失效时有兜底（渲染真实运行态），且断言产物而非 `status=done`
- [ ] 回归脚本的等待判据全部是结构性信号，无文案等待

## 反模式

- 用自己 shell 的 `python` 测，App 跑的是另一个解释器。
- 临时 `make_server(port)` 当「真实应用」。
- 改了后端不重启就截图对比。
- 手写命令清单（必漏），或用二进制字符串猜命令。
- 把 `except: pass` 留在子进程/JSON 解析外面。
- 拿函数级测试通过宣布用户侧问题已修。
- 用「看起来一样」当像素验收。
- 用 `chrome --dump-dom` / 固定 sleep 等反爬页与懒加载（前者挂死，后者跑得快就假失败）。
- 只改一处图标就宣布“图标换好了”。
- 把第三方提取器的报错当成“网络/代理问题”反复重试。
