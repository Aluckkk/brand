# SKYROKU 品牌视觉升级

陈勇运 · 品牌设计作品集

这个案例记录 SKYROKU 从如厕训练单品到母婴产品系列的视觉识别升级。长图按目标人群、品牌定位、LOGO 设计、VI 标准、包装应用的顺序展开，并说明不同照护任务的选购需求如何落到标志与盒面信息上。

标志展示采用白底品牌绿实心版和绿底白色线稿版。形状取自品牌原稿。VI 页标注安全留白与数字端最小尺寸建议。展示色 **#7BBDA9** 根据提供的配色参考图近似匹配，包装保留刀模原有印刷颜色。

包装用斜向主视觉和正向俯拍展示保冷杯、水龙头延伸器和小鹿摇铃纸盒。三维模拟按同为 300 DPI 的原刀模统一比例，保冷杯为最大盒型。水龙头延伸器的插舌及防尘翼按顶开盒结构模拟。

[高清 PDF](output/skyroku-brand-upgrade-longform.pdf) · [2400 像素宽无损 PNG](output/skyroku-brand-upgrade-longform.png)

[可编辑长图](index.html)使用 `styles.css`、原稿、`assets/skyroku/identity/` 中的透明图形，以及 `assets/skyroku/packshots/` 中的包装图。[素材清单](assets/skyroku/manifest.json)记录原稿名称和校验值。

## 重建

图形提取需要 Pillow 和 NumPy，三维包装图使用 Blender。长图导出需要 Chromium、Noto Sans CJK SC 字体、Playwright、PyMuPDF 和 Pillow。

```sh
python scripts/build_identity_assets.py
blender -b --python scripts/build_packshot_hero.py
blender -b --python scripts/build_packshot_detail.py
blender -b --python scripts/build_packshot_pair.py
python scripts/export_longform.py
```

[纸盒折边校样](assets/skyroku/soft-folds/edge-study.png)可运行 `blender -b --python scripts/soft_fold_carton.py` 重建。

[初稿 PDF](skyroku-brand-upgrade.pdf) · [初稿 PNG](skyroku-brand-upgrade.png)
