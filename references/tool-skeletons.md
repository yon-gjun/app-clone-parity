# 可复制骨架：运行时清单 / 命令提取 / 关窗 / 构建号 / 隔离数据

按栈填空，路径与名字替换即可。原则：断言输出 JSON、失败非零退出、只操作本次拉起的实例。

占位符约定：`<LAUNCHER>` 生产启动入口；`<HEALTH_CMD>` 健康检查命令；`<BUILD_FILES>` 不热更的源码集合；`<DATA_ENV>` 隔离用的环境变量。

## 1. runtime_manifest.py（生产启动器 + 隔离数据 + 断言）

```python
import json, os, queue, shutil, subprocess, threading, time, urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
REQUIRED = ["<pkg1>", "<pkg2>"]          # 本项目必需依赖：模块名 / 包名 / 外部二进制
LAUNCHER = ["<LAUNCHER>"]                # Windows: ["cmd","/c","<启动器>.bat"]；Linux/mac: ["./start.sh"]
HEALTH_CMD = "<HEALTH_CMD>"              # 如 "doctor" / "healthz"；无本地服务时置 None

def call(port, cmd, args=None):
    req = urllib.request.Request("http://127.0.0.1:%d/invoke/%s" % (port, cmd),
                                 data=json.dumps(args or {}).encode(),
                                 headers={"Content-Type": "application/json"}, method="POST")
    return json.loads(urllib.request.urlopen(req, timeout=60).read().decode())

data_root = os.path.join(os.environ["TEMP"], "app_manifest")
shutil.rmtree(data_root, ignore_errors=True)
data_dir = os.path.join(data_root, "appdata"); os.makedirs(data_dir, exist_ok=True)
env = os.environ.copy(); env["APPDATA"] = data_dir   # Linux 用 XDG_DATA_HOME；Electron 用 --user-data-dir

p = subprocess.Popen(LAUNCHER, cwd=ROOT, env=env, stdout=subprocess.PIPE,
                     stderr=subprocess.STDOUT, text=True, encoding="utf-8", errors="replace", bufsize=1)
q = queue.Queue(); threading.Thread(target=lambda: [q.put(l) for l in p.stdout], daemon=True).start()

port = ready = None; end = time.time() + 90
while time.time() < end:
    try: line = q.get(timeout=1)
    except queue.Empty: continue
    if line is None: break
    if "127.0.0.1:" in line and not port:                    # 端口以日志为准，别写死
        port = int(line.split("127.0.0.1:")[-1].split("/")[0].strip())
    if "UI_READY" in line:
        ready = float(line.split()[1]); break

checks = [("ready < 5s", ready is not None and ready < 5, ready)]
if HEALTH_CMD:
    d = call(port, HEALTH_CMD)
    checks += [
        ("build not stale", d.get("stale") is False, d.get("stale")),
        ("runtime == exe", os.path.normcase(str(d.get("runtime"))) == os.path.normcase(str(d.get("exe"))),
         (d.get("runtime"), d.get("exe"))),
        ("required deps", all(d.get("deps", {}).get(m) for m in REQUIRED), d.get("deps")),
        ("data_dir isolated", data_dir in str(d.get("data_dir")), d.get("data_dir")),
    ]
print(json.dumps({"port": port, "checks": checks, "overall": all(c[1] for c in checks)},
                 ensure_ascii=False, indent=1))
raise SystemExit(0 if all(c[1] for c in checks) else 1)
```

要点：

- 就绪信号随栈换：桌面看窗口标题/日志；本地服务看端口 + 健康接口；SPA 看 `networkidle`；Android 看 `uiautomator dump` 非空。
- **只关自己拉起的实例**：`data_dir in doctor.data_dir` 通过后再关窗，否则会误关用户正在用的原版。
- 同时打印 `settings_in_effect`（输出目录/并发/模板/账号模式），「默认值 vs 实际值」是最隐蔽的偏差来源。

## 2. 命令清单提取（三栈）

**有 DOM / WebView / Electron（CDP）**

```python
import json, urllib.request, websocket   # pip install websocket-client
t = [x for x in json.load(urllib.request.urlopen("http://127.0.0.1:9222/json"))
     if x.get("type") == "page"][0]
ws = websocket.create_connection(t["webSocketDebuggerUrl"], timeout=30, suppress_origin=True)
expr = r"""(async()=>{
 const srcs=[...document.scripts].map(s=>s.src).filter(Boolean);
 const txt=(await Promise.all(srcs.map(u=>fetch(u).then(r=>r.text()).catch(()=>'')))).join('\n');
 return JSON.stringify([...new Set([...txt.matchAll(/invoke\(\s*["']([A-Za-z0-9_-]+)["']/g)].map(m=>m[1]))]);
})()"""
ws.send(json.dumps({"id": 1, "method": "Runtime.evaluate",
                    "params": {"expression": expr, "awaitPromise": True, "returnByValue": True}}))
while True:
    r = json.loads(ws.recv())
    if r.get("id") == 1:
        names = json.loads(r["result"]["result"]["value"]); break
```

Electron 另加主进程面：解包 `app.asar` 后 grep `ipcMain.handle('name')`、`contextBridge.exposeInMainWorld`。

**原生（UIA 控件树 + 二进制字符串）**

```python
import uiautomation as auto
root = auto.ControlFromHandle(handle)          # 或 auto.WindowsControl(searchDepth=2, Name='<窗口标题>')
for c in root.GetChildren():
    print(c.ControlTypeName, repr(c.Name), c.BoundingRectangle)
```

命令名从 `strings` / `rabin2 -zz` 过滤 `snake_case` / `Verb+Noun`，再用 UIA 点击验证「真的被调用」。

**Web SPA（HAR）**

```python
ctx = browser.new_context(record_har_path="orig.har")
page.goto(url); page.click("<主要动作>"); ctx.close()
```

HAR 里取 URL/方法/请求头/分页参数，与自己的路由表做差集；CLI 用 `--help` + 子命令补全生成清单。

三栈通用：产出 `original_commands.json` → 与注册表做差集 → `missing` 非空 `sys.exit(2)`。

## 3. 关窗（原生宿主）

```powershell
Add-Type @"
using System;using System.Runtime.InteropServices;
public class WF {
 [DllImport("user32.dll",CharSet=CharSet.Unicode)] public static extern IntPtr FindWindow(string c,string t);
 [DllImport("user32.dll")] public static extern bool PostMessage(IntPtr h,uint m,IntPtr w,IntPtr l);
 public static string Hit(string t){var h=FindWindow(null,t);if(h==IntPtr.Zero)return "0";PostMessage(h,0x10,IntPtr.Zero,IntPtr.Zero);return h.ToString();}
}
"@
[WF]::Hit('<应用精确标题>')
```

- WebView2 / pywebview：窗口可能不在宿主进程的窗口列表里，`CloseMainWindow()` 不可靠 → 按标题 `PostMessage(WM_CLOSE)`。
- macOS：`osascript -e 'tell application "<App>" to quit'`，或 `NSApplication.terminate`。
- Linux：`SIGTERM` → 等 graceful 超时 → `SIGKILL`，并断言子进程归零。

## 4. doctor 最小字段（含构建号握手）

```python
def doctor():
    disk = build_id()
    return {"ok": True,
            "runtime": config.RUNTIME,        # 配置里的解释器/运行时
            "exe": sys.executable,            # 实际运行的（Node 用 process.execPath）
            "build_boot": _BUILD_BOOT, "build_disk": disk,
            "stale": disk != _BUILD_BOOT,
            "data_dir": config.DATA_DIR,
            "deps": {m: has_module(m) for m in MODULES}}

def build_id():
    # 只 hash「不热更」的部分；把热更的前端算进来会让 stale 永远 False
    files = ["app.py", *glob("backend/**/*.py", recursive=True), *glob("engines/*.py")]
    h = hashlib.sha1()
    for f in sorted(files):
        h.update(open(f, "rb").read())
    return h.hexdigest()[:12]
```

各栈的 `<BUILD_FILES>`：

| 栈 | 算进构建号 | 故意不算 |
|---|---|---|
| Python 桌面（内嵌 WebView 前端） | `app.py`、`backend/`、`engines/` | `web/`（热更） |
| Electron | `main/`、`preload/` | `dist/renderer`、资源 ASAR（热更） |
| Tauri | `src-tauri/src`、`Cargo.toml` | `dist/`、`public/` |
| 后端服务 + SPA | `src/**`（排除静态） | `static/`、`public/` |

## 5. 隔离数据启动（测试用）

```bash
# Linux / macOS
XDG_DATA_HOME="$TMP/app_iso" ./<launcher>
# Windows（git-bash）
APPDATA="$TEMP/app_iso/appdata" cmd //c "<launcher>"
# Electron
./app --user-data-dir="$TMP/app_iso"
# 容器
docker run --rm -v "$TMP/app_iso:/data" <image>
```

破坏性命令（clear / delete / set_settings / kill）只允许跑在这个实例上；测完删临时目录，并复查用户原数据未被改。
