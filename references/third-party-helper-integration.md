# 集成第三方 helper（独立 exe + 本地 HTTP + 自己的 DB）

适用：复刻/对接一个随附于目标 App 的辅助进程（下载助手、抓包器、注入器）。它们通常：监听 `127.0.0.1:<port>`、有自己的 sqlite、会改系统代理、有内部 HTTP API。

## 1. 先摸清三件事

| 要摸清的 | 方法 |
|---|---|
| API 路径 | `GET /` 拿 HTML → 找 `<script src>` → 拉 `public/*.js`、`src/*.js`，`grep -oE '/api/[a-zA-Z0-9_/-]+'` |
| 报文形状 | 页面是动态渲染时，CDP 打开页面并劫持 `fetch`/`XMLHttpRequest` 记录 url+body，再点目标按钮 |
| 数据在哪 | helper 的 `data.db`：`sqlite3` 只读打开，`PRAGMA table_info(<表>)` 看列，实际值以行数据为准 |

劫持记录（在页面里执行）：

```js
window.__reqs=[]; const of=window.fetch;
window.fetch=function(u,o){try{window.__reqs.push({u:String(u),b:(o&&o.body)||''})}catch(e){};return of.apply(this,arguments)};
```

点击后在 `window.__reqs` 读取真实报文，比猜字段快得多。

## 2. 下载怎么接

- 常见流程：`prepare` / `prepare_by_url` 返回 `previews[0].data.resources[0].endpoints[0].url`（已签名直链）→ 再 `create`/`start` 建任务。
- `prepare_by_url` 通常接受 `{objects:[{platform, url}]}`；`create` 往往还要求 `content` 是**对象**而不是字符串，报文不对会返回 `cannot unmarshal string into ...` / `unexpected end of JSON input`——按错误信息逐字段补。
- **别猜 HTTP 动词**：同一个 helper 里列表接口 GET/POST 混用（实测 `POST /api/browse_history/list`，而 `GET /api/account/list?page=`）。用 CDP `Network.requestWillBeSent` 监听点击标签，拿到完整 method+url+body 再复现；用另一种方法探测到 404 不代表路由不存在。
- 页面内 `fetch` 劫持会漏掉事件（被 CDP 吞掉的响应、WebSocket、图片请求）；以 `Network.enable` 的事件流为准，JS 劫持只用来抓 body。
- **搜索可能是纯前端**：点搜索完全不产生 `/api` 请求、只是当前页过滤，就是客户端实现。想要全量搜索必须自己读 `data.db` 做 SQL `LIKE`（跨页、跨未加载记录）。
- **推荐分工**：helper 只做解析/签名（直链会过期，每次下载前重新 prepare），下载进自己的队列（统一进度、重试、取消、文件名）。直链通常无需 Referer/UA。

## 3. 系统代理是最大坑

helper 启动后会把 `HKCU\Software\Microsoft\Windows\CurrentVersion\Internet Settings` 的 `ProxyServer` 改成 `127.0.0.1:<port>`（MITM）。此时：

- 浏览器能打开链接，但子进程下载报 `CERTIFICATE_VERIFY_FAILED: unable to get local issuer certificate`。
- 修复不是关证书校验，而是**绕过代理**：给 yt-dlp/curl 之类加 `--proxy ""`（yt-dlp 也接受 `--no-check-certificate`，但那是掩盖问题）。
- 检测：读注册表，判断 `ProxyEnable=1` 且 `ProxyServer` 含 helper 端口。
- 停止 helper 时：有启动前备份就还原；没有备份且当前代理正是 helper 端口，就禁用代理并清空 `ProxyServer`，再 `InternetSetOptionW(0,39/37)` 刷新 WinINET。别动用户自己的其它代理。

## 4. 界面集成

- 内嵌 helper 管理页时：后端只返回一份完整 URL（`http://host:port/`），前端统一归一化后再给 `iframe.src`，绝不在两处都拼 `http://`。
- 验证是真的加载：`Page.getFrameTree` 看子帧 URL + 截图；元素存在不等于页面加载成功。
- helper 页面是跨源的，别指望从父页面读它的 DOM；需要自动化就单独连它的 target。

## 5. 数据与命名

- 读 helper DB 时用 `COALESCE(url, content_url)` 之类兼容多列；**改别名后全局搜旧键名**，否则 `sqlite3.Row` 抛 `No item with that key`，接口静默返回空。
- 签名直链没有元数据，下载文件名会变成 `stodownload.mp4`；用捕获记录里的标题做模板（清理 `\/:*?"<>|`，截断 120 字符）。
- helper 的保存目录在它自己的 `config.yaml`（如 `download.dir`），状态接口要解析并返回给 UI，否则界面只能显示 `-`。
- **“浏览/历史”类记录本身就是可下载资源**：每行带签名直链（`url`）与源站页（`source_url`）。源站按钮通常只是打开网页，不等于下载；复刻时要自己补下载入口。
- 同一条记录的 id 可能只存在于历史表、不在内容表；按 id 取直链要**两表都查**（先内容表，miss 再查历史表），或直接使用列表行里的 `url`。
- 关联计数用相关子查询（`content_account` / `browse_history_account`），不要在 Python 里循环 N 次查库。

## 6. 验收（缺一不算完成）

1. 状态接口：`running/page/dir` 都有值。
2. 捕获列表：每条有非空直链，UI 有下载入口。
3. 端到端：点下载 → 任务 `done` → 文件按标题落盘且大小合理。
4. 界面：iframe 截图里是 helper 页面，不是错误页。
5. 清理：测试产生的重复文件、临时目录都删掉；不残留代理。
