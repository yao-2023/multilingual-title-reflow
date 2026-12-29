# PC → 移动端笔画比对（硬门槛）

重排目的是改版式，不是改字形。移动端主标题的笔画必须与 PC 原稿完全一致：不得缺笔、多笔、变形、错位或丢标点。连笔变形、i 的点、问号下的点、逗号、撇号都属于笔画/字形，丢了同样算不通过。

## 流程

1. 取 PC 原稿：关掉外发光、并把笔画变形并入主标题后的 raw 渲染（即真正用于重排的那张）。
2. 取移动端主标题：`out/<code>-main-title.png`（只比主标题，不带独立装饰层）。
3. 按重排方式跑 `scripts/check_pc_parity.py`：
   - 同版式（as_is）：`--pc <pc-title.png> --mobile <out/{code}-main-title.png>`
   - 拆行（split_layers）：`--pc-lines <line1.png>,<line2.png> --mobile <out/{code}-main-title.png>`
   - 竖切（split_cut）：`--pc <title.png> --cut-x <cut_x> --mobile <out/{code}-main-title.png>`
4. 判定（脚本默认值）：
   - `iou >= 0.85`
   - `missing <= 0.02`（PC 有、移动端没有的笔画）
   - `extra <= 0.02`（移动端多出来的）
   - `--tolerance-px 2` 容忍抗锯齿边缘
5. 全部语言 `ok: true` 才能进入 Figma；不通过先看差异（缺/多/变形/错位），回退重做（修切分、修合并、修缩放），不得带病落版。

## 手工复看

- 把 PC 与移动端主标题同色或换色叠图，确认笔画轮廓一致。
- 重点看：连笔变形（帽子、蝙蝠、星火等）、标点（逗号、撇号）、i 的点、问号下的点、变音符号。
- 有独立装饰层时，装饰不进主标题比对；它本身就是漂浮物。

## 产物

- `pc-parity-report.json`：每个语言一份，或合并成列表。
- 结果写入 TEST_REPORT；未通过时不要改动 Figma。

## 常见误判（比对前先排除）

- 不要拿同一份重渲染 raw 当 `--pc` 基准（自己比自己会假通过）；基准必须是 PSD 重渲染 raw，或 PSD 当前活动语言 composite 的像素级核对。
- 旧 PC 组件截图（如 2833:374 系列）相对 PSD 有 3–7% 宽高比拉伸、带 glow 且含独立蜡烛层；按 bbox 直接缩放后 IoU 只有 0.5–0.79。要按行拆分、阈值 ≥200 去 glow、排除蜡烛，再用 2–3px 容差，`miss≈0` 才算缺笔。
- 蜡烛这类独立装饰在 PC 截图里可见、在 raw 里被排除，比对时的整块 missing 属预期，不是缺笔。
