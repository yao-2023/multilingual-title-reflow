# PC → 移动端笔画比对（硬门槛）

重排目的是改版式，不是改字形。移动端主标题的笔画必须与 PC 原稿完全一致：不得缺笔、多笔、变形、错位或丢标点。连笔变形、i 的点、问号下的点、逗号、撇号都属于笔画/字形，丢了同样算不通过。

## 两层校验（不要混为一谈）

1. **reflow parity（`check_pc_parity.py`）**：mobile 主标题 vs **重排用的 PC raw**。防的是重排环节（切分、缩放、堆叠、合并）出错；报告记录 baseline.inputs 的路径与 sha256。
2. **原稿核对**：重排用 raw 是否等于 PSD 原稿——用独立来源（PSD 活动语言 composite 或 PSD 整组渲染）逐像素核对，并把来源/哈希/结论写进 TEST_REPORT。`check_pc_parity` 不能证明这一层。

## 流程

1. 取 PC raw（`raw-ordered/...-s1-raw.png` 这类 1x 重渲染 raw）。
2. 取移动端主标题：`out/<code>-main-title.png`（只比主标题，不带独立装饰层）。
3. 按重排方式跑 `scripts/check_pc_parity.py`，统一用 `--language <code> --report <聚合文件>`（多次调用按语言合并为 `{schema_version: 2, ok, languages: {code: entry}}`）：
   - 同版式（as_is）：`--pc <pc-title.png>`
   - 拆行（split_layers）：`--pc-lines <line1.png>,<line2.png>`（自上而下对应，line1 在前）
   - 竖切（split_cut）：`--pc <title.png> --cut-x <x>`，x 与 `--pc` 同一像素空间（1x raw 用 1x 值；2x raw 要 ×2）
4. 判定（默认值）：
   - `--max-aspect-diff 0.03`：宽高比不得变（防非等比拉伸；行缩放取整约 1–2%，换更小 frame 若因取整误报可放宽）
   - `--min-iou 0.85`、`--max-missing 0.02`、`--max-extra 0.02`（2px 抗锯齿容差内）
   - 连通组件级：≥ `--min-component-area 8` 的每个组件须在对方有 ≥ `--min-component-recall 0.85` 覆盖（小点/逗号不能靠全局比例蒙混）
5. 全部语言 `ok: true` 才能进 Figma；失败看 `pairs[].missing_components` / `extra_components` / `aspect_diff` 定位，回退重做。

## 其他参数

- `--min-gap 6`：拆行 band 的最小空行间隔；行距小会合并、i 点/变音可能多拆 → 改用 `--line-boxes y0:y1,y2:y3` 显式给行带（需与 `--pc-lines` 同用，y 在 mobile 图内且递增不重叠）。
- `--alpha-threshold 64`：掩膜 alpha 阈值。
- `--cut-x` 必须在 PC alpha bbox 的 x 范围内且左右都有内容；`--pc-lines` 与 `--cut-x` 互斥。

## 手工复看

- 把 PC 与移动端主标题同色或换色叠图，确认笔画轮廓一致。
- 重点看：连笔变形（帽子、蝙蝠、星火等）、标点（逗号、撇号）、i 的点、问号下的点、变音符号。
- 有独立装饰层时，装饰不进主标题比对；它本身就是漂浮物。

## 手工比对旧 PC 组件截图（不是脚本默认口径）

旧 PC 组件截图相对 PSD 有 3–7% 宽高比拉伸、带 glow 且含独立蜡烛层——它不是 `check_pc_parity.py` 的直接输入。要用它做人工对照：先按行拆、亮度阈值 ≥200 去 glow、排除蜡烛，再按 2–3px 容差比对（`miss≈0` 才算缺笔）；截图的 3–7% 拉伸会被默认 `--max-aspect-diff 0.03` 拒绝，属预期（以 PSD 渲染 raw 为准）。蜡烛在截图里可见、在 raw 里被排除，整块 missing 属预期，不是缺笔。

## 产物

- `pc-parity-report.json`：`{schema_version: 2, ok, languages: {code: entry}}`，由 `--report` 自动合并；每项含 inputs 路径与 sha256、阈值、pairs。
- 结果写入 TEST_REPORT；未通过时不要改动 Figma。
