# release_hotfix1 构建与验证记录

- **产出目录**：`release_hotfix1/`
- **基线**：`release_bugfix1`（md5 `6faa2bd2bcd12c646c6485d6816299a2`）
- **产物**：`release_hotfix1/index.html`（md5 `ccff99557e92e2fccd1f1438c3deaf03`）
- **构建脚本**：`tools/apply_hotfix1.py`（支持 `--help`、`--out` 存在即拒绝、md5 白名单）
- **核心改动**：
  1. 老旧移动端 WebView / 微信内核缺少 `CanvasRenderingContext2D.prototype.roundRect` 的兼容补丁（polyfill），避免开局与商店绘制白屏；
  2. 主渲染循环 `render()` 增设异常保护（`[HOTFIX1]`），防止单帧绘制异常导致整局黑屏或卡死；支持 `?nohotfix1=1` 一键关闭。
  3. 同步为线上 nginx 增补 `/__perf`（返回 `204`、日志不记 IP）。
- **本机复测**：
  - `tools/m7test/test_compat.py`（删除原生 `roundRect` 模拟老内核）：8/8 PASS
  - `tools/m1test/regress_m1.py`：52/52 PASS
  - `tools/m1test/coop_matrix.py`（新/新、新/老、老/新）：20/20 PASS
- **线上角色**：2026-12-04 先行上线并作为 `release_v2_s3` 的 `previous` 一键回滚点保留（`/srv/potato/releases/20261204-074727`）。
