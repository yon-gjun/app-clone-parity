# 可复制骨架：运行时清单 / 覆盖矩阵 / 关窗 / 命令提取

按项目改路径即可。原则：断言输出为 JSON，失败非零退出。

## 1. runtime_manifest.py（真实启动器 + 隔离 APPDATA）

```python
import json, os, queue, shutil, subprocess, threading, time, urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
REQUIRED = ["yt_dlp", "faster_whisper", "mitmproxy", "soundcard", "windows_capture", "cv2"]

def invoke(port, cmd, args=None):
    req = urllib.request.Request(
        "http://127.0.0.1:%d/invoke/%s" % (port, cmd),
        data=json.dumps(args or {}).encode(),
        headers={"Content-Type": "application/json"}, method="POST")
    return json.loads(urllib.request.urlopen(req, timeout=60).read().decode())

appdata = os.path.join(os.environ["TEMP"], "app_manifest", "appdata")
shutil.rmtree(os.path.dirname(appdata), ignore_errors=True)
os.makedirs(appdata, exist_ok=True)
env = os.environ.copy(); env["APPDATA"] = appdata
p = subprocess.Popen(["cmd", "/c", "启动.bat"], cwd=ROOT, env=env,
                     stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True,
                     encoding="utf-8", errors="replace", bufsize=1)
q = queue.Queue(); threading.Thread(target=lambda: [q.put(l) for l in p.stdout], daemon=True).start()

port = ready = None; end = time.time() + 90
while time.time() < end:
    try: line = q.get(timeout=1)
    except queue.Empty: continue
    if line is None: break
    if "UI     :" in line and not port:
        port = int(line.strip().split(":")[-1].rstrip("/"))
    if line.startswith("UI_READY"):
        ready = float(line.split()[1]); break

d = invoke(port, "doctor")
checks = [
    ("ui_ready < 5s", ready is not None and ready < 5, ready),
    ("build not stale", d.get("stale") is False, d.get("stale")),
    ("python == exe", os.path.normcase(d["python"]) == os.path.normcase(d["exe"]), (d["python"], d["exe"])),
    ("modules", all(d.get("modules", {}).get(m) for m in REQUIRED), d.get("modules")),
]
print(json.dumps({"port": port, "checks": checks,
                  "overall": all(c[1] for c in checks)}, ensure_ascii=False, indent=1))
raise SystemExit(0 if all(c[1] for c in checks) else 1)
```

要点：
- 只关自己拉起的实例：`appdata in doctor.data_dir` 再关窗（否则会误关原版）。
- 同时打印 `settings_in_effect`（outputDir/maxConcurrent/cookieMode/template）。

## 2. 命令提取（CDP）

```python
import json, urllib.request, websocket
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

过滤平台枚举（如 `wechat_channels`）后，与注册表做差集；`missing` 非空 → `sys.exit(2)`。

## 3. 关窗（pywebview 6）

```powershell
Add-Type @"
using System;using System.Runtime.InteropServices;
public class WF {
 [DllImport("user32.dll",CharSet=CharSet.Unicode)] public static extern IntPtr FindWindow(string c,string t);
 [DllImport("user32.dll")] public static extern bool PostMessage(IntPtr h,uint m,IntPtr w,IntPtr l);
 public static string Hit(string t){var h=FindWindow(null,t);if(h==IntPtr.Zero)return "0";PostMessage(h,0x10,IntPtr.Zero,IntPtr.Zero);return h.ToString();}
}
"@
[WF]::Hit('应用精确标题')
```

`CloseMainWindow()` 对 WebView2 窗口不可靠；窗口也可能不在 python PID 的窗口列表里。

## 4. doctor 最小字段

```python
return {"ok": True, "python": config.PYTHON, "exe": sys.executable,
        "build_boot": _BUILD_BOOT, "build_disk": _build_id(),
        "stale": _build_id() != _BUILD_BOOT,
        "ffmpeg": FFMPEG, "data_dir": config.DATA_DIR,
        "models_dir": config.MODELS_DIR, "cwd": os.getcwd(),
        "modules": {m: _py_has(config.PYTHON, [m]) for m in MODULES}}
```

`_build_id()` 只 hash `app.py + backend/ + engines/*.py`，不要算 `web/`。

## 5. 隔离数据启动（测试用）

```bash
APPDATA="$TEMP/app_iso/appdata" .venv/Scripts/python.exe -c \
  "import sys;sys.path.insert(0,'.');from backend import db,server;db.init_db();h=server.make_server('127.0.0.1',8899);h.serve_forever()"
```

破坏性命令（clear/delete/set_settings）只允许跑在这个实例上；测完删临时目录。
