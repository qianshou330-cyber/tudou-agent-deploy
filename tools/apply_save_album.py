#!/usr/bin/env python3
"""[SAVE_ALBUM] 战绩晒图卡「保存到相册」。

来源：沿用程序的半成品 feel1_build/feel1b/save/HANDOVER_save_to_album_patch.py（[FEEL1B-SAVE]，只读参考），
经审查后修正/补齐，改由本脚本维护。差异见 gaps/save_album/README.md。

用法：
  python3 tools/apply_save_album.py [--src release_feel1] [--out release_save_album]
- 读 --src（只读），整目录复制到 --out，再对 --out/index.html 做精确匹配替换；
  每个锚点必须恰好命中 1 次，否则报错退出（不静默跳过），--out 不留半成品。
- 合并顺序 feel1b → chars_b1 → roomcap → save_album：--src 指向前一步的结果即可。
- 锚点只在晒图卡相关 JS/HTML 上（按钮文案、lastShareCardUrl、shareCardWrap 隐藏行、原下载处理函数），不用任何 CSS 锚点，
  不碰疾冲按钮、HUD 右下角、角色代码、联机协议，也不碰 roomcap 改过的结算页按钮区（restartBtn/backRoomBtn/backTitleBtn）。
"""
import argparse, pathlib, shutil, sys, tempfile

G = pathlib.Path('/workspace/share/uploaded_game')
ap = argparse.ArgumentParser()
ap.add_argument('--src', default='release_feel1')
ap.add_argument('--out', default='release_save_album')
a = ap.parse_args()
src = (G / a.src) if not a.src.startswith('/') else pathlib.Path(a.src)
out = (G / a.out) if not a.out.startswith('/') else pathlib.Path(a.out)
if src.resolve() == out.resolve(): sys.exit('输出目录不能等于输入目录')
PROTECT = {'release_feel1', 'release_feel1b', 'release_chars_b1', 'release_roomcap'}
if out.resolve().parent == G.resolve() and out.name in PROTECT: sys.exit(f'不允许写到受保护目录 {out.name}')

html = (src / 'index.html').read_text()
if '[SAVE_ALBUM]' in html: sys.exit('输入里已经有 [SAVE_ALBUM] 标记，不重复打补丁')
if '[FEEL1B-SAVE]' in html: sys.exit('输入里有半成品 [FEEL1B-SAVE]，请先撤掉再叠加')
st = {'s': html}
def rep(old, new, n=1):
    c = st['s'].count(old)
    if c != n: sys.exit(f'[index.html] 锚点命中 {c} 次（期望 {n}）：{old[:100]!r}')
    st['s'] = st['s'].replace(old, new)

# 1) 样式不再用 CSS 锚点：由 SaveAlbum 模块在运行时插入 <style id="saveAlbumCss">（避开 panelfit 可能改动的结算弹窗容器 CSS）
SAVE_CSS = r"""  /* [SAVE_ALBUM] 战绩图长按保存预览层 */
  #saveImgLayer { position: fixed; inset: 0; z-index: 9000; background: rgba(10, 8, 7, 0.94); display: none; flex-direction: column; align-items: center; justify-content: center;
    padding: max(14px, env(safe-area-inset-top)) max(14px, env(safe-area-inset-right)) max(14px, env(safe-area-inset-bottom)) max(14px, env(safe-area-inset-left)); gap: 10px; }
  #saveImgLayer.on { display: flex; }
  #saveImgLayer img { max-width: 100%; max-height: calc(100% - 130px); object-fit: contain; border-radius: 12px; border: 2.5px solid var(--gold);
    -webkit-touch-callout: default; -webkit-user-select: auto; user-select: auto; pointer-events: auto; }
  #saveImgLayer .sil-tip { color: #fde68a; font-size: 17px; font-weight: 900; text-shadow: 0 2px 0 #0e0b0a; text-align: center; }
  #saveImgLayer .sil-sub { color: #b5a392; font-size: 12px; text-align: center; margin-top: -6px; }
  #saveImgLayer .sil-close { min-height: 44px; min-width: 120px; padding: 0 28px; border-radius: 12px; border: 3px solid #0e0907; background: #3a2c21; color: #f7efe2; font-size: 15px; font-weight: 900; }
"""

# 2) 按钮文案
rep('type="button">保存战绩图 PNG（发微信群晒图）</button>', 'type="button">保存到相册</button>')

# 3) SaveAlbum 模块，放在 lastShareCardUrl 声明前
SAVE_JS = r"""  // [SAVE_ALBUM] 保存到相册：微信 → 长按预览；桌面 → 原下载；手机支持文件分享 → 系统分享面板（「存储图像」）；取消静默；其余/失败 → 长按预览
  const SaveAlbum = (function () {
    const UA = navigator.userAgent || '';
    const isWeChat = /MicroMessenger/i.test(UA);
    const isIOS = /iPhone|iPad|iPod/i.test(UA) || (/Macintosh/i.test(UA) && (navigator.maxTouchPoints || 0) > 0)   // iPadOS 默认桌面版 UA；Mac 没有触屏，maxTouchPoints 为 0;
    const touch = ('ontouchstart' in window) || (navigator.maxTouchPoints || 0) > 0;
    const mobileUA = isIOS || /Android|Mobile|HarmonyOS|OpenHarmony/i.test(UA);
    const isDesktop = !(touch && mobileUA);            // 只有「有触屏 且 手机/平板 UA」才算手机，其余一律按桌面下载
    const log = window.__saveImgLog = [];
    let layer = null, busy = false;
    const cache = { url: '', file: null };
    (function injectCss() {
      if (document.getElementById('saveAlbumCss')) return;
      const st = document.createElement('style'); st.id = 'saveAlbumCss';
      st.textContent = __SAVE_CSS__;
      document.head.appendChild(st);
    })();
    function dataUrlToBlob(u) {
      const i = u.indexOf(','), bin = atob(u.slice(i + 1)), n = bin.length, arr = new Uint8Array(n);
      for (let k = 0; k < n; k++) arr[k] = bin.charCodeAt(k);
      return new Blob([arr], { type: 'image/png' });
    }
    function makeFile(dataUrl, wave) {
      const blob = dataUrlToBlob(dataUrl);
      try { return new File([blob], `ALLIN_potato_wave${wave}.png`, { type: 'image/png', lastModified: Date.now() }); }
      catch (e) { try { blob.name = `ALLIN_potato_wave${wave}.png`; } catch (e2) {} return blob; }
    }
    // 生成晒图卡时（不是点保存时）就把 PNG 转成 File 存好：点「保存到相册」时同步拿到文件直接 share，手势内没有 await
    function prepare(dataUrl, wave) {
      if (isDesktop || isWeChat) { cache.url = dataUrl; cache.file = null; return; }
      const t0 = performance.now();
      cache.url = dataUrl; cache.file = makeFile(dataUrl, wave);
      log.push({ ev: 'prepare', size: cache.file.size, ms: Math.round(performance.now() - t0) });
    }
    function close() {
      if (!layer || !layer.classList.contains('on')) return;
      layer.classList.remove('on');
      layer.querySelector('img').removeAttribute('src');
      log.push({ ev: 'close' });
    }
    function preview(dataUrl, why) {
      if (!layer) {
        layer = document.createElement('div'); layer.id = 'saveImgLayer';
        layer.setAttribute('role', 'dialog'); layer.setAttribute('aria-label', '保存战绩图');
        layer.innerHTML = '<img alt="ALLIN 土豆特工 战绩图"><div class="sil-tip">长按图片保存到相册</div><div class="sil-sub">点空白处或「关闭」返回</div><button type="button" class="sil-close">关闭</button>';
        ['pointerdown', 'touchstart', 'touchmove', 'touchend', 'mousedown', 'wheel', 'click'].forEach(t => layer.addEventListener(t, e => e.stopPropagation(), { passive: true }));
        layer.querySelector('.sil-close').addEventListener('click', close);
        layer.addEventListener('click', e => { if (e.target === layer) close(); });
        window.addEventListener('keydown', e => { if (e.key === 'Escape' && layer.classList.contains('on')) { e.stopPropagation(); close(); } }, true);
        document.body.appendChild(layer);
      }
      layer.querySelector('img').src = dataUrl;        // 一律用 dataURL：微信长按识别图片要能拿到图片本身，blob: 只在本页有效（理由见 README）
      layer.classList.add('on');
      log.push({ ev: 'preview', why, src: 'dataurl' });
    }
    function download(dataUrl, name) {
      const a = document.createElement('a');
      a.href = dataUrl; a.download = name;
      document.body.appendChild(a); a.click(); document.body.removeChild(a);
      log.push({ ev: 'download', name });
      showToast('战绩图已保存，快去发群里晒图吧！');
    }
    function save(dataUrl, wave) {
      const name = `ALLIN_土豆特工_第${wave}波战绩.png`;
      if (isWeChat) { preview(dataUrl, 'wechat'); return; }
      if (isDesktop) { download(dataUrl, name); return; }
      if (busy) { log.push({ ev: 'busy' }); return; }          // 分享面板还开着时再点：不重复调用（否则会抛 InvalidStateError）
      if (cache.url !== dataUrl || !cache.file) prepare(dataUrl, wave);   // 兜底：正常流程不会走到
      const file = cache.file;
      let ok = false;
      try { ok = !!(file && navigator.canShare && navigator.share && navigator.canShare({ files: [file] })); } catch (e) { ok = false; }
      if (!ok) { preview(dataUrl, 'no_file_share'); return; }
      log.push({ ev: 'share', name: file.name, type: file.type, size: file.size });
      busy = true;
      let p;
      try { p = navigator.share({ files: [file] }); } catch (e) { p = Promise.reject(e); }   // 只传 files，不带 text/title（见 README）
      Promise.resolve(p).then(() => { busy = false; log.push({ ev: 'share_done' }); showToast('已完成系统分享（选「存储图像」即存进相册）'); })
        .catch(err => {
          busy = false;
          if (err && err.name === 'AbortError') { log.push({ ev: 'share_cancel' }); return; }   // 用户取消：静默
          log.push({ ev: 'share_fail', name: (err && err.name) || String(err) }); preview(dataUrl, 'share_fail');
        });
    }
    return { save, prepare, close, isWeChat, isDesktop, log };
  })();
  window.__saveImg = SaveAlbum;
  let lastShareCardUrl = '';"""
import json
SAVE_JS = SAVE_JS.replace("__SAVE_CSS__", json.dumps(SAVE_CSS, ensure_ascii=False))
rep("  let lastShareCardUrl = '';", SAVE_JS)

# 4) 生成晒图卡后立刻预备 PNG 文件
rep("    lastShareCardUrl = c.toDataURL('image/png');\n",
    "    lastShareCardUrl = c.toDataURL('image/png');\n    try { SaveAlbum.prepare(lastShareCardUrl, game.wave); } catch (e) {} // [SAVE_ALBUM]\n")

# 5) 结算页重新出现时关掉可能残留的预览层
rep("    document.getElementById('shareCardWrap').style.display = 'none';\n",
    "    document.getElementById('shareCardWrap').style.display = 'none';\n    SaveAlbum.close(); // [SAVE_ALBUM]\n")

# 6) 整段替换原下载处理函数（半成品留了 if(false) 死代码，这里直接换掉）
rep("""  document.getElementById('downloadCardBtn').addEventListener('click', () => {
    if (!lastShareCardUrl) buildShareCardPoster();
    const a = document.createElement('a');
    a.href = lastShareCardUrl;
    a.download = `ALLIN_土豆特工_第${game.wave}波战绩.png`;
    document.body.appendChild(a);
    a.click();
    document.body.removeChild(a);
    showToast('战绩图已保存，快去发群里晒图吧！');
  });
""", """  document.getElementById('downloadCardBtn').addEventListener('click', () => { // [SAVE_ALBUM]
    if (!lastShareCardUrl) buildShareCardPoster();
    SaveAlbum.save(lastShareCardUrl, game.wave);
  });
""")

tmp = pathlib.Path(tempfile.mkdtemp(prefix='save_album_', dir=str(out.parent)))
try:
    shutil.copytree(src, tmp / 'site', symlinks=True)
    (tmp / 'site' / 'index.html').write_text(st['s'])
    if out.exists(): shutil.rmtree(out)
    shutil.move(str(tmp / 'site'), str(out))
finally:
    shutil.rmtree(tmp, ignore_errors=True)
print(f'index.html → {out}/index.html')
