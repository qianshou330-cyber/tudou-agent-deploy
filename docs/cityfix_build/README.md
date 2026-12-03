# 城市榜「返回」点不动 — release_cityfix

线上基线：`release_animfw4e_titlefx2`（index.md5 `3f05d9cca10267349236b0c2c571cc22`）。
产物：`release_cityfix`（index.md5 `dca1ef22dcd8ff65b4d5a6cc18f08d12`）。未部署，未改任何已有 `release_*`。

## 根因

**原有逻辑 bug，不是这次或 titlefx / 跳过穿透 / 子弹美术引入的。**

`lbOpen()` 里 `card.onclick` 对「返回」的处理是：

```js
if (t.dataset.act === 'back') {
  if (view === 'consent' || view === 'confirm' || view === 'unavail') back();
  else go('near');
}
```

`back()` 才会 `lbOverlay.classList.remove('on')` 并 `lbPaintEntry()`。`go('near')` 只是再调一次 `lbOpen('near')`，重新拉 `/api/lb/board`、重绘同一块「城际对抗」面板。

用户路径是：大厅「城市榜」→ 同意 → 手动选择城市（北京）→「就是这里」→ 进入根视图 `view=near`（标题「城际对抗」，状态「北京 集结中」）。此时点左上角返回，命中的是 `else go('near')`，面板不关，看起来就像按钮点不动。

排除项（电脑 + 触屏都测过）：

- 返回按钮中心 `document.elementFromPoint` 命中的是按钮内的 `<img>`，`closest=button.lb-back`，`pointer-events=auto`，`inCard=true`，有效 z-index 来自 `#lbOverlay`（80）。**不是** titlefx intro/wave 遮罩、`#paTitleSoundBtn`、或跳过用的 document 捕获监听在挡点击。
- 点击确实进了 handler：修前每次点击都会再发 1 次 `/api/lb/board`（`boards_after_click=1`），JS 错误 0，handler 没有抛错。
- 与网络/城市榜接口失败无关：本地 `/api/lb` 健康，选城、拉榜都成功，只是返回走错分支。

### 最早出现的版本

在要求对比的、已经带城市榜的版本里，**从最早的 `release_tutlb`（预览别名 `before`，index `a2fbd3e3306cde28e10ff4b1384a5d20`）就能复现**。该版 handler 还没有 `unavail` 分支，但根视图同样是 `else go('near')`。

`release_lbsrv`（`after`，`a46b282b…`）起加上 `unavail`，逻辑与线上一致，bug 仍在。之后所有对比版本电脑/触屏各 2 次（titlefx2 各 5 次，另加 webdriver=false 各 3 次）全部失败：

| 预览别名 | 目录 | index md5 前 8 位 | 电脑 返回成功 | 触屏 返回成功 |
|---|---|---|---|---|
| before | release_tutlb | a2fbd3e3 | 0/2 | 0/2 |
| after | release_lbsrv | a46b282b | 0/2 | 0/2 |
| live | release_animfw3_live | 464a6ee2 | 0/2 | 0/2 |
| bossbase | release_bossanim_live（任务所称线上 live 85088e2b） | 85088e2b | 0/2 | 0/2 |
| a4d | release_animfw4d | 11790f7d | 0/2 | 0/2 |
| a4e | release_animfw4e | bb276bb7 | 0/2 | 0/2 |
| a4t | release_animfw4e_titlefx | 8e3f387f | 0/2 | 0/2 |
| a4t2 | release_animfw4e_titlefx2（线上 3f05d9cc） | 3f05d9cc | 0/5；rd 0/3 | 0/5；rd 0/3 |
| ba | release_bulletart | bc311264 | 0/2 | 0/2 |
| **cf（本修复）** | **release_cityfix** | **dca1ef22** | **5/5；rd 3/3** | **5/5；rd 3/3** |

第一轮矩阵跑到 bossbase 时 4258 wrangler 崩过（`ERR_EMPTY_RESPONSE`），用 `restart.sh` 恢复后重跑了 bossbase 及之后的站点（日志 `logs/pre_matrix2.log`）。`before` / `after` / `live` 的数据来自崩溃前的 `logs/pre_matrix.log`，当时预览是正常的。

## 复现步骤（修前 a4t2 / 修后 cf 相同）

环境：预览 `http://127.0.0.1:4257/{a4t2|cf}/?nosplash=1&tutorial=0`，先抢 `/tmp/potato_browser.lock`，Chrome `--no-sandbox --disable-dev-shm-usage --use-gl=swiftshader`。默认 `navigator.webdriver=true`（开场按规则不播）。`--rd` 时 init 脚本把 webdriver 设为 false，并等到开场结束再测。每次全新 context（新 playerId）。城市榜走本地 `lbsrv_build/_server` 的 `/api/lb`。

1. 点大厅入口 `#lbEntry`（文案「点这里加入本周城际对抗」），进入同意页。
2. 勾两个同意框，点「同意并加入城市榜」，进入「确认城市」。
3. 点「手动选择」，在名单里选「北京」，回到确认页后点「就是这里」。
4. 进入「城际对抗」`view=near`，状态「北京 集结中」，总分 0，本周剩余约 3 天，标签「附近/全球/同档」，下方有集结中列表。
5. 记录返回按钮中心的 `document.elementFromPoint`（tag/id/class/z-index/pointer-events）。
6. **电脑**：1280×800，鼠标在返回按钮中心 click。**触屏**：390×844 DPR2，CDP `Input.dispatchTouchEvent` 点同一中心。
7. 判定：`#lbOverlay` 去掉 `on` 且回到大厅（可见选角和 `#lbEntry`）为成功；仍停在 `view=near` 的城际对抗为失败。

脚本：`cityfix_build/tools/city_back_probe.py`。

## 修复

新目录 `release_cityfix`，从 `release_animfw4e_titlefx2` 完整复制。新补丁脚本：

```
cd /workspace/share/uploaded_game && python3 tools/apply_cityfix_on_titlefx2.py --base release_animfw4e_titlefx2 --out release_cityfix
```

- 脚本 md5：`849a2e90a8acc828b9099b887b860022`
- 基线白名单只认 `3f05d9cca10267349236b0c2c571cc22`；基线已有 `CITYFIX`、`--out` 已存在都拒绝；`--help` 不构建（已验证）。
- 锚点 C1 只命中 1 次：把根视图 `near` / `global` / `tier` / `prov` / `prog` 并入「关面板」分支。`people` / `history` / `settle` / `share` / `pick` 仍 `go('near')`。
- 只改这一处。不改 ANIMFW / TITLEFX、sfx/bgm/vfx_smoke/蛮牛、`window.onload`、REV。与 `release_animfw4e_titlefx2` 的完整 diff 只有这一行，见 `cityfix_build/logs/index.html.diff`。
- 重放到 `/tmp/cityfix_replay`（不覆盖已有 `release_cityfix`）：index md5 同为 `dca1ef22…`，与产物逐字节一致；再次 `--out /tmp/cityfix_replay` 拒绝覆盖；错误基线（4e / bulletart）拒绝且不写文件。

改后的判断：

```js
if (t.dataset.act === 'back') {
  if (view === 'consent' || view === 'confirm' || view === 'unavail'
      || view === 'near' || view === 'global' || view === 'tier'
      || view === 'prov' || view === 'prog') back();
  else go('near');
} // [CITYFIX] 根视图返回=回大厅
```

预览别名 `lbsrv_build/_server/site/cf` → `release_cityfix`。`site/after` 仍指向 `release_lbsrv`；4257 / 4258 的 `/after/` 仍是 `a46b282b`。

## 测试结果

### 修复前后对比（同一复现步骤）

| | 电脑（鼠标 1280×800） | 触屏（CDP，390×844 DPR2） | JS 错误 |
|---|---|---|---|
| 修前 a4t2 | **0/5** 成功（rd 再 0/3） | **0/5** 成功（rd 再 0/3） | 0 |
| 修后 cf | **5/5** 成功（rd 再 3/3） | **5/5** 成功（rd 再 3/3） | 0 |

修前点击后仍是「城际对抗 / 北京 集结中」，并补发 1 次 board 请求。修后 `#lbOverlay` 关闭，大厅入口重绘为「北京 · 本周 2026-W49」，不再请求 board。

### 面板其他按钮（电脑 + 触屏逐个测）

脚本：`tools/panel_buttons_probe.py`。有效数据见 `logs/post_matrix2.log`（之后一次补跑时 4258 已崩，作废）。完整走完选城+标签+返回的轮次：

**不受本 bug 影响、修前修后都可用：**

- 大厅「点这里加入本周城际对抗」：打开同意页。
- 同意页两个勾选、「同意并加入」、确认页「手动选择」、名单选城、「就是这里」进入近榜。
- 同意页 / 确认页的「返回」：本来就会关面板（这两类视图原本就走 `back()`），修前修后都成功。
- 标签「全球 / 同档 / 附近」以及同档内「小镇 / 城市 / 大都会」：可切换，修前修后都成功。

**同样受本 bug 影响、本次一并修掉：**

- 在「全球」「同档」根视图点返回：修前会 `go('near')` 跳回近榜、**不关面板**；修后与近榜一样关面板回大厅。电脑、触屏各至少 1 次完整对照（修前失败、修后成功）。

**有意保持的原行为：**

- 「选择城市」`view=pick` 上的返回仍是 `go('near')`（进入近榜，不直接关面板）。修前修后都如此。若已经选过城，再在近榜点一次返回才会回大厅。
- 城际对抗主面板上 **没有「重新选城市」按钮**。改城入口只在「确认城市」页的「手动选择」，该按钮本身可点（见上）。

另：`confirm` 页在 `suggest-city` 返回后会整块重绘，测试脚本若不等落定，会偶尔点空。这是测试竞态，不是产品按钮失效；正式探测里已加等待。

### 标题页跳过（确认未回退先前的穿透修复）

用 titlefx2 同一套 CDP 触屏脚本改跑 `cf`（对照 `a4t` 仍会穿透）：

| 检查 | 结果 |
|---|---|
| a4t（8e3f387f）点跳过弹出声音设置 | 3/3 弹出（对照有效） |
| cf（本修复）点跳过弹出声音设置 | **0/5** |
| 跳过后点声音按钮可打开/关掉设置、开始按钮可进对局 | 通过 |
| 自然播完淡出时点跳过位置、再点屏幕中心，不弹设置；之后点声音可弹 | 通过 |
| 波次横幅期间点横幅区域：命中 `#gameCanvas`，不弹设置、不暂停 | 通过 |
| pageerror | 0 |

日志：`logs/skip_touch_cityfix.txt`、`logs/skip_touch/probe.json`。截图：`shots/skip_touch/`。

### regress

按 `animfw4e_titlefx2_build/tools/regress_copy4t2.py` 的跑法（ROOT 改为 `http://127.0.0.1:4257/cf`，脚本 `cityfix_build/tools/regress_cityfix.py`）：

**fails=0**，96 项 OK（与 titlefx2 的 regress4t2 同一套；日志 `logs/regress_cityfix.txt` / `logs/regress4cf.txt`）。JS 错误检查项（`*_js_0`）全部通过。

第一次尝试跑到 77 OK 后，4258 wrangler 内存 abort（Mark-Compact / signal 6），在「新客机 + 老房主」等房间号处超时，日志留在 `logs/regress_cityfix.partial.txt`。等 `release_bulletart2` 释放 `/tmp/potato_browser.lock` 并用 `restart.sh` 恢复预览（`/after/` 仍为 a46b282b）后重跑通过。

## 截图

均在 `cityfix_build/shots/`。带 `elementFromPoint` 的是在同一次探测截图上叠加十字准星和中文字幕（坐标和 DOM 信息来自 `logs/probe_*.json`）：

- 修前触屏：`pre_a4t2_touch_1_before_click.png` / `pre_a4t2_touch_2_after_click.png`（点后仍停在城际对抗）
- 修前电脑：`pre_a4t2_mouse_1_before_click.png` / `pre_a4t2_mouse_2_after_click.png`
- 修后触屏：`post_cf_touch_1_before_click.png` / `post_cf_touch_2_after_click.png`（已回大厅，入口为「北京」）
- 修后电脑：`post_cf_mouse_1_before_click.png` / `post_cf_mouse_2_after_click.png`

未叠加字幕的原图：`pre_a4t2_*_{before,after}_click.png`、`post_cf_*_{before,after}_click.png`。各版本对照原图也在 `shots/pre_*.png`、`post_cf_*.png`。

典型 efp（修前修后、电脑触屏相同）：`tag=img`，id/class 为空，`closest=button.lb-back`，`z-index=auto`（祖先有效 80），`pointer-events=auto`，`inCard=true`。触屏中心 CSS (61,162)，电脑 (259,152)。

## 未核实 / 未完成

- **真机 / 微信内置浏览器未测**（自测是 headless Chrome + 鼠标或 CDP touch）。
- 未跑 40 局平衡，未跑 selftest 全套。
- 带 efp 字幕的截图是对同一次成功探测原图的后期标注，不是页面内 DOM 叠加；内容与 `elementFromPoint` 记录一致。

