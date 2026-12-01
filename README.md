# SKYROKU 品牌视觉升级

陈勇运 · 品牌设计作品集

这个案例记录 SKYROKU 从如厕训练单品识别到跨品类品牌 VI 的升级。旧标语主要指向如厕训练。新版从训练器靠背的小熊造型提炼标志，把原稿品牌绿 **#54BFA1**、辅助图形和包装版式应用到保冷杯、摇铃等系列产品。

长图先用新版小熊标志和留白建立识别，再展开升级背景、新旧标志对照与辅助图形。品牌绿 **#54BFA1** 用于标语横幅，新包装浅绿 **#A3D0C8** 在色板中单独标示。包装应用以三款新品的合景开场，接着对照同款升级前后的盒面，并展示折边与纸面。

[高清 PDF](output/skyroku-brand-upgrade-longform.pdf) · [2400 像素宽无损 PNG](output/skyroku-brand-upgrade-longform.png)

[初稿 PDF](skyroku-brand-upgrade.pdf) · [初稿 PNG](skyroku-brand-upgrade.png)

[可编辑长图](index.html)使用 `styles.css`、原稿和 `assets/skyroku/studio/` 中的三维效果图。[素材清单](assets/skyroku/manifest.json)记录原稿名称和文件校验值。

导出需要 Chromium、Noto Sans CJK SC 字体，以及 Python 的 Playwright、PyMuPDF 和 Pillow。修改源文件后运行 `python scripts/export_longform.py` 即可重建 PDF 和 PNG。

运行 `blender -b -t 4 --python scripts/build_studio_packaging.py` 可重新渲染新旧对照和折边特写。运行 `blender -b -t 4 --python scripts/build_collection_scene.py` 可重建三款包装合景。两份脚本均使用原刀模印刷面与纸板材质模拟成品。Blender 的 Python 环境需提供 Pillow 和 NumPy。
