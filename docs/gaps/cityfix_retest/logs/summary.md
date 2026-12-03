# cityfix 独立复测汇总（程序2，2026-12-03，北京时间）

## md5（开测前、收尾关进程后各核一次，均一致）
| 文件 | md5 |
|---|---|
| release_cityfix/index.html（被测） | dca1ef22dcd8ff65b4d5a6cc18f08d12 |
| release_animfw4e_titlefx2/index.html（基线=线上版） | 3f05d9cca10267349236b0c2c571cc22 |
| tools/apply_cityfix_on_titlefx2.py | 849a2e90a8acc828b9099b887b860022 |
- 在 /tmp/cf_replay 用补丁脚本对基线重放：产物 md5 = dca1ef22（一致），基线未被改动。`diff -rq` 两目录只有 index.html 不同，且只差 1 行（18890 行 back 分支）。

## 1. 复现（大厅 → 点这里加入本周城际对抗 → 勾两项 → 同意并加入 → 手动选择 北京 → 就是这里 → 「北京 集结中」点左上 返回）
每次新开浏览器上下文、走全流程；手法轮换 normal(按 90ms)/quick/long(900ms)/drag(按下后挪 4–6px 再抬起)。
| 组 | 次数 | 回到大厅 | 返回后 /board 请求 | 返回后 /profile 请求 |
|---|---|---|---|---|
| 基线 触屏 390×844 DPR2 | 10 | **0/10**（全部仍停在「北京 集结中」） | 每次 1（又重载了同一面板） | 0 |
| 修复 触屏 | 10 | **10/10**（含 long、drag） | 0 | 1（大厅入口刷新） |
| 基线 电脑鼠标 | 10 | **0/10** | normal/quick/long 每次 1；drag 0 | 0 |
| 修复 电脑鼠标 | 10 | **8/10**：只有 2 次 drag（t03、t07 两次（从 t00 编号））没反应 | 0 | 成功的每次 1 |
- 基线真的能复现：点到的就是返回按钮（elementFromPoint = .lb-back 里的 IMG），代码走 go('near')，所以画面重载同一页，看起来像「没反应」。
- 修复后：返回 → 关面板回大厅，大厅入口卡片显示「北京 本周 2026-W49」；随后点「开始战斗」能进对局（playing）。

### 发现的问题（旧问题，修复包不负责，但要知道）：电脑上「按住稍微拖一下再松开」点返回没反应
- 两个版本都一样（基线 drag 也是 0 请求）。原因已用 tools/drag_probe.py 查实：返回按钮里是一张 `<img>`，鼠标按住移动 ≥4px 浏览器开始拖图片（dragstart），click 被取消；1–3px 正常。
- 对照：在测试页内存里给这张图设 draggable=false 后，拖 6px、10px 都能正常返回（两版都验证）。可选修法：img 加 `draggable="false"` 或 CSS `-webkit-user-drag:none; user-select:none`（我没改任何 release）。
- 触屏不受影响（修复版触屏 10 次全成功，其中t03、t07 两次（从 t00 编号）是 drag 手法）。
- 截图：logs/sheets/04_desktop_drag_fail.png（_1280.jpg）；原图 logs/shots/repro_cf_desktop/t03_drag_*、t07_drag_*；探查数据 logs/drag_probe_cf.json、drag_probe_a4t2.json。

## 2. 面板内其它返回与标签（两版 × 触屏/电脑）
| 组 | 结果 |
|---|---|
| 基线 触屏 / 电脑 | 23/23 符合预期 |
| 修复 触屏 / 电脑 | 26/26 符合预期（多 3 项：快点后返回、关后入口文字含北京、关后开始战斗进对局） |
- 同意页返回、确认页返回：两版都关面板回大厅（各 1 次 /profile）。
- 同意并加入：1 次 POST /consent + 1 次 /suggest-city；确认页「手动选择」：1 次 /cities；选城页返回 → 附近（1 次 /board，两版相同；未选城时显示「未选城」附近榜，属原有行为）。
- 附近/全球/同档、小镇/城市/大都会：每点一下正好 1 次 /board，没有重复请求，没卡死。连续快点「全球」3 次 = 3 次 /board（每次点击 1 次，两版相同，无防抖，原有行为），之后返回正常。
- 根视图返回：基线 全球/同档/附近 点返回 → 回附近（1 次 /board，面板不关）；修复版 → 关面板（1 次 /profile），再进入是 1 次 /profile + 1 次 /board。
- people/history/settle/share/pick 等子视图的返回两版相同（回附近）。

## 3. 回归
- 片头跳过（触屏）不误开声音设置：修复 0/12、基线 0/12（tap/fast/long400/long1200/drag_small/drag_big 各 2 次），pageerror 0。截图 logs/sheets/07_skip_leak.png。
- rt4t（同方法、相邻时间，各 2 轮，webdriver=false）：
| 组 | 可点 s | 黑屏 ms | rigMain | bone_after | pageerror | 片头 |
|---|---|---|---|---|---|---|
| 修复 B_local_w600 r1/r2 | 6.48 / 6.46 | 59 / 62 | 0 | 0 | 0 | done |
| 基线 B_local_w600 r1/r2 | 6.47 / 6.47 | 59 / 66 | 0 | 0 | 0 | done |
| 修复 B_slow15_w300 r1/r2 | 25.84 / 25.85 | 30564 / 30541 | 0 | 0 | 0 | skip |
| 基线 B_slow15_w300 r1/r2 | 25.84 / 25.87 | 30651 / 30525 | 0 | 0 | 0 | skip |
（ranger_none；slow15 黑屏长是慢网资源加载，两版一致。完整表 logs/matrix_summary.md）

## 后端桩、网络、定位
- 桩=项目自带后端代码 lbsrv_build/server/lb_server.py 的副本（tools/lb_server_copy.py，原件 md5 fdd62acc），不是手写假数据：路径和返回格式就是页面实际调用的 /api/lb/profile、suggest-city、cities、consent、city、board 等。只听 127.0.0.1:4262，SQLite 放 /tmp/cf_lb，城市表用 lbsrv_build/server/cities.json（300 城，北京 = cn-bj-beijing），没配上游，LB_SECRET 是本次随机一次性值，没读 /home/box/secrets。
- 桩请求总数：/profile 202、/board 132、/cities 51、/suggest-city 51、POST /consent 51、POST /city 47。另有 /region 404 共 73 次（coop 用的接口，不在 lb 后端里，两版相同，console 里那条 404 就是它）。
- 浏览器拦截所有非 127.0.0.1 请求：拦下 0 次（页面没有尝试外连）。
- 定位：浏览器 permissions=[]（没给）；页面代码里没有 geolocation 调用，城市只靠手动选。

## 测不了 / 未核实
- 真机（iPhone/安卓）和微信内置浏览器：未核实。
- 线上真实后端（部署后的接口、真实数据、多人城市满 5 人）：未核实，只用了本地副本。
- 「能不能上线」不由我判断，要牵手本人定。
