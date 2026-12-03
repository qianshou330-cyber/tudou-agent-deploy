#!/usr/bin/env node
// 语法检查：把 index.html 里每个内联 <script>（无 src、非 JSON / module 类型）用 new Function 编译一遍。
// 用法：node tools/syntax_check.mjs release_xxx/index.html [更多文件…]；有错误退出码 1。
import fs from 'node:fs';

let bad = 0;
for (const f of process.argv.slice(2)) {
  const html = fs.readFileSync(f, 'utf8');
  const re = /<script(\s[^>]*)?>([\s\S]*?)<\/script>/gi;
  let m, n = 0, errs = 0;
  while ((m = re.exec(html))) {
    const attrs = m[1] || '';
    if (/\ssrc\s*=/.test(attrs)) continue;
    const ty = (attrs.match(/type\s*=\s*["']?([^"'\s>]+)/i) || [])[1];
    if (ty && !/^(text|application)\/javascript$/i.test(ty)) continue;
    n++;
    try { new Function(m[2]); }
    catch (e) {
      errs++;
      const line = html.slice(0, m.index).split('\n').length;
      console.log(`${f}: 第 ${n} 个内联脚本（起始约 L${line}）语法错误：${e.message}`);
    }
  }
  console.log(`${f}: 内联脚本 ${n} 个，语法错误 ${errs} 个`);
  bad += errs;
}
process.exit(bad ? 1 : 0);
