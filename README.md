# SKYROKU 品牌视觉升级

陈勇运 · 品牌设计作品集

这个案例记录 SKYROKU 从如厕训练单品识别到跨品类品牌 VI 的升级。旧标语主要指向如厕训练。新版从训练器靠背的小熊造型提炼标志，把原稿品牌绿 **#54BFA1**、辅助图形和包装版式应用到保冷杯、摇铃等系列产品。

长图以浅底和新版主标志开篇，说明升级背景、识别与信息层级的变化、系列延展方式。包装部分使用原刀模各印刷面制作折叠效果图，并排比较同款水龙头延伸器的旧版、新版，再展示保冷杯和小鹿摇铃的盒型。展示图为折叠效果模拟。

[高清 PDF](output/skyroku-brand-upgrade-longform.pdf) · [2400 像素宽无损 PNG](output/skyroku-brand-upgrade-longform.png)

[初稿 PDF](skyroku-brand-upgrade.pdf) · [初稿 PNG](skyroku-brand-upgrade.png)

[可编辑长图](index.html)使用 `styles.css` 与 `assets/skyroku/` 中的源图和折叠效果图。[素材清单](assets/skyroku/manifest.json)记录原稿标题和文件校验值。

导出需要 Chromium、Noto Sans CJK SC 字体，以及 Python 的 Playwright、PyMuPDF 和 Pillow。修改源文件后运行 `python scripts/export_longform.py` 即可重建 PDF 和 PNG。

使用 Pillow 和 NumPy 运行 `python scripts/build_folded_packaging.py`，可从仓库中保存的刀模原稿重建四张盒型效果图。
