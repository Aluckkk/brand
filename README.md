# SKYROKU 品牌视觉升级

陈勇运 · 品牌设计作品集

这个案例记录 SKYROKU 从如厕训练单品识别到跨品类品牌 VI 的升级。旧标语主要指向如厕训练。新版从训练器靠背的小熊造型提炼标志，把原稿品牌绿 **#54BFA1**、辅助图形和包装版式应用到保冷杯、摇铃等系列产品。

长图从升级背景、新旧标志对照和辅助图形讲到包装应用。品牌绿 **#54BFA1** 用于标语横幅，新包装浅绿 **#A3D0C8** 在色板中单独标示。现有包装展示采用模拟窗光的三维效果图，包括三款顶开盒、开盒近景和水龙头延伸器的新旧包装对照。

[高清 PDF](output/skyroku-brand-upgrade-longform.pdf) · [2400 像素宽无损 PNG](output/skyroku-brand-upgrade-longform.png)

[纸盒折边校样](assets/skyroku/soft-folds/edge-study.png)为三维近景。左侧是原直棱，右侧是修柔后的纸板折边。

[初稿 PDF](skyroku-brand-upgrade.pdf) · [初稿 PNG](skyroku-brand-upgrade.png)

[可编辑长图](index.html)使用 `styles.css`、原稿和 `assets/skyroku/top-open/` 中的三维效果图。[素材清单](assets/skyroku/manifest.json)记录原稿名称和文件校验值。

导出需要 Chromium、Noto Sans CJK SC 字体，以及 Python 的 Playwright、PyMuPDF 和 Pillow。修改源文件后运行 `python scripts/export_longform.py` 即可重建 PDF 和 PNG。

运行 `blender -b -t 4 --python scripts/build_photo_collection.py` 可重建系列主图和新旧对照。运行 `blender -b -t 4 --python scripts/top_tuck_carton.py` 可重建开盒近景。新版水龙头包装文件提供顶盖印刷面，插舌和防尘翼按顶开盒结构模拟。Blender 的 Python 环境需提供 Pillow 和 NumPy。

运行 `blender -b --python scripts/soft_fold_carton.py` 可重建折边校样。
