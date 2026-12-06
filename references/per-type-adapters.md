# 按软件类型的适配配方

三插槽（真值来源 / 测试入口 / 断言方式）的具体做法。所有片段按项目改路径。

## 1. Windows 原生（Win32 / Qt / WPF / WinForms）

**真值**

```python
# 控件树 + 矩形（pip install uiautomation）
import uiautomation as auto
root = auto.ControlFromHandle(handle)   # 或 auto.WindowsControl(searchDepth=2, Name='标题')
for c in root.GetChildren():
    print(c.ControlTypeName, repr(c.Name), c.BoundingRectangle)
```

- 命令名：`strings`/`rabin2 -zz` 拉二进制字符串，过滤 `snake_case` 或 `Verb+Noun`；再结合注册表 `HKCU\Software\<vendor>` 与日志文件确认被真正调用。
- 资源：图标/字体/布局常量可从 PE 资源、`.qrc`、XAML 里取。

**入口**：直接跑原 exe（不要用作者的重打包），自动化点击用 `uiautomation` 或 `pywinauto`。

**断言**：控件矩形与层级（几何）优先；截图 diff 仅作补充（字体抗锯齿差异大）。

**特有坑**：高 DPI 下 `BoundingRectangle` 是物理像素，截图也要按物理像素裁；主题（暗色/高对比）会改颜色不影响几何。

## 2. Electron

**真值**：`--remote-debugging-port=9222` 后 CDP 拿渲染进程 DOM；主进程能力看 `preload.js` 暴露的 `contextBridge.exposeInMainWorld` 与 `ipcMain.handle('name')`。

```bash
asar extract app.asar app_src   # 看真实前端与 IPC 名
```

**断言**：DOM 几何 + 截图；IPC 契约（参数/返回）单独列一张表，别只测页面。

**特有坑**：`nodeIntegration` 关闭时页面里没有 Node API，必须走 preload；更新器/托盘/全局快捷键不在页面里。

## 3. Web SPA

**真值**：Playwright 录 HAR。

```python
ctx = browser.new_context(record_har_path='orig.har')
page.goto(url); page.click('...')
ctx.close()   # HAR 里含真实接口、请求头、分页参数
```

- 路由清单：从 JS bundle 里提 `path:`/`component:`，或抓导航事件。
- 样式：`getComputedStyle` 取字号/行高/间距/圆角，不从截图取色。

**断言**：接口响应体 schema + 页面截图；状态矩阵（空/加载/错误/禁用/悬停）逐状态截。

**特有坑**：登录态、A/B 实验、CDN 版本差异会让同一页面结构不同；固定账号与构建号再比。

## 4. Android

**真值**

```bash
adb shell uiautomator dump /sdcard/ui.xml && adb pull /sdcard/ui.xml
apktool d app.apk -o apk_src        # 资源/字符串/布局
jadx -d jadx_out app.apk            # 反编译 Java/Kotlin
```

- 接口：mitmproxy 抓（注意 Android 7+ 用户 CA 不被 App 信任、SSL Pinning）。
- 命令是否真被调用：Frida hook 目标方法，打印参数。

**断言**：控件树（文本/ID/层级）+ 关键页截图；**明确写「像素级不可达」**，用控件树等价 + 行为等价代替。

**特有坑**：模拟器与真机字体/密度不同；系统权限弹窗、通知、后台限制会改变行为。

## 5. iOS

同类，但需越狱设备或重签名 IPA；证书/描述文件/签名是主要成本。断言用 Accessibility 树（`xcrun simctl` 或 Appium）。

## 6. CLI

**真值**：`--help`、man page、子命令补全脚本。

```python
def golden(argv, expect_rc, expect_out=None, files=None):
    r = subprocess.run(argv, capture_output=True, text=True)
    assert r.returncode == expect_rc
    if expect_out is not None:
        assert expect_out in r.stdout + r.stderr
```

**断言**：stdout/stderr（规范化路径与时间戳）、退出码、产生的文件（大小/哈希/行数）。

**特有坑**：TTY 与非 TTY 行为不同（颜色、进度条、交互）；测试一律显式 `--no-color`/`--non-interactive`，TUI 用 pty 录屏。

## 7. 游戏 / 图形程序

- 真值：资源包（`.pak/.assets`）、存档格式、内存结构（Frida/CE）。
- 断言：固定种子/固定输入的回放逐帧对比；允许差异要量化（帧率、容差像素）。
- 特有坑：随机数、物理引擎、GPU 驱动差异；先定义可接受差异再测。

## 8. 通用适配器接口（写工具时用）

```python
class Adapter:
    name: str
    def command_inventory(self) -> set[str]: ...      # 原版真值
    def launch(self): ...                              # 生产入口
    def ui_snapshot(self) -> dict: ...                 # DOM/UIA/截图
    def assert_parity(self, orig, clone) -> dict: ...  # 返回 {ok, diffs, evidence}
```

新类型 = 新 Adapter，门槛逻辑（差集、证据、报告、失败注入）全部复用。

## 选择判据（一句话）

有结构化 UI 树（DOM/UIA/A11y）→ 几何断言；没有 → 截图 + 控件树近似，并在报告里把「像素级」改成「几何/行为等价」并写明原因。
