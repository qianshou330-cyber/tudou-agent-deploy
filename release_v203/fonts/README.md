# 字体说明（土豆特工 · UIPOLISH）

本目录两款字体都是 **SIL Open Font License 1.1** 授权，可免费商用、可随游戏分发；授权全文见同目录 OFL-*.txt。
按 OFL 要求：字体不单独售卖；这里是子集（修改版），未使用保留字体名（Noto Sans SC 的保留名为 “Source”）。

| 文件 | 字体 | 用途 | 来源 | 授权 |
|---|---|---|---|---|
| uip-head.woff2 | Noto Sans SC（思源黑体同源），字重 Black 900 | 标题、数字、徽章（描边粗体字，与游戏原有 PotatoSans 同一字形） | Google Fonts：https://github.com/google/fonts/tree/main/ofl/notosanssc （可变字体 NotoSansSC[wght].ttf，取 wght=900 实例）；Copyright 2014-2021 Adobe | SIL OFL 1.1，见 OFL-NotoSansSC.txt |
| uip-body.woff2 | 站酷快乐体 ZCOOL KuaiLe Regular | 任务描述、说明等正文 | Google Fonts：https://github.com/google/fonts/tree/main/ofl/zcoolkuaile ；Copyright 2018 The ZCOOL KuaiLe Project Authors (https://github.com/googlefonts/zcool-kuaile) | SIL OFL 1.1，见 OFL-ZCOOLKuaiLe.txt |

子集字表：游戏 index.html 里出现的全部中文、全角字符和标点 + ASCII 可见字符 + GB2312 一级汉字 3755 字。
重新生成：`uipolish_build/.venv-fonts/bin/python uipolish_build/tools/make_fonts.py`（需要 fontTools、brotli）。

| ta-num.woff2 | Lilita One（数字与符号子集，6.5KB） | 商店价格、材料数、波次倒计时、画布伤害飘字 | Google Fonts: https://github.com/google/fonts/tree/main/ofl/lilitaone | SIL OFL 1.1，见 OFL-LilitaOne.txt |
