# PC → 移动端笔画比对（硬门槛）

重排目的是改版式，不是改字形。移动端主标题的笔画必须与 PC 原稿完全一致：不得缺笔、多笔、变形、错位或丢标点。连笔变形、i 的点、问号下的点、逗号、撇号都属于笔画/字形，丢了同样算不通过。

## 基准

- 基准 = 源 PSD 直接渲染的 PC 原稿（重排前、关掉外发光、笔画变形已并入主标题的 raw）。
- 这条 gate 防的是重排环节（切分、缩放、堆叠、合并）出错；它不能替代对 raw 本身的核对 —— raw 是否等于 PSD 原稿要用独立来源核对（PSD composite 或 PSD 整组渲染）。
- 报告记录每个输入的路径与 sha256（`baseline.inputs` / `mobile`），便于证明基准不是 compose 的同一份产出。

## 流程

1. 取 PC 原稿（`raw-ordered/...-s1-raw.png` 这类 1x 重渲染 raw）。
2. 取移动端主标题：`out/<code>-main-title.png`（只比主标题，不带独立装饰层）。
3. 按重排方式跑 `scripts/check_pc_parity.py`，统一用 `--language <code> --report <聚合文件>`（多次调用按语言合并为 `{ok, languages: {code: entry}}`）：
   - 同版式（as_is）：`--pc <pc-title.png>`
   - 拆行（split_layers）：`--pc-lines <line1.png>,<line2.png>`（自上而下对应，line1 在前）
   - 竖切（split_cut）：`--pc <title.png> --cut-x <x>`，x 与 `--pc` 同一像素空间（1x raw 用 1x 值；2x raw 要 ×2）
4. 判定（默认值）：
   - `--max-aspect-diff 0.03`：宽高比不得变（防非等比拉伸；行缩放取整约 1–2%）
   - `--min-iou 0.85`、`--max-missing 0.02`、`--max-extra 0.02`（2px 抗锯齿容差内）
   - 连通组件级：每个 ≥ `--min-component-area 20` 的组件须在对方有 ≥60% 覆盖，小点/逗号不能靠全局比例蒙混
5. 全部语言 `ok: true` 才能进 Figma；失败看 `pairs[].missing_components` / `extra_components` / `aspect_diff` 定位，回退重做。

## 其他参数

- `--min-gap 6`：拆行 band 的最小空行间隔；行距小会合并、i 点/变音可能多拆 → 改用 `--line-boxes y0:y1,y2:y3` 显式给行带。
- `--alpha-threshold 64`：掩膜 alpha 阈值。
- `--cut-x` 必须在 PC alpha bbox 的 x 范围内且左右都有内容；`--pc-lines` 与 `--cut-x` 互斥。

## 手工复看

- 把 PC 与移动端主标题同色或换色叠图，确认笔画轮廓一致。
- 重点看：连笔变形（帽子、蝙蝠、星火等）、标点（逗号、撇号）、i 的点、问号下的点、变音符号。
- 有独立装饰层时，装饰不进主标题比对；它本身就是漂浮物。

## 常见误判（比对前先排除）

- 不要把同一份重渲染 raw 当 `--pc` 基准（自己比会假通过）；先核对 raw 与 PSD 一致。
- 旧 PC 组件截图相对 PSD 有 3–7% 宽高比拉伸、带 glow 且含独立蜡烛层；按 bbox 直接缩放后 IoU 只有 0.5–0.79。要按行拆分、阈值 ≥200 去 glow、排除蜡烛，再用 2–3px 容差，`miss≈0` 才算缺笔。
- 蜡烛这类独立装饰在 PC 截图里可见、在 raw 里被排除，比对时的整块 missing 属预期，不是缺笔。

## 产物

- `pc-parity-report.json`：`{schema_version: 2, ok, languages: {code: entry}}`，由 `--report` 自动合并；每项含 inputs 路径与 sha256、阈值、pairs。
- 结果写入 TEST_REPORT；未通过时不要改动 Figma。
