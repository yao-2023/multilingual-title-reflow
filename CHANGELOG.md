# Changelog

本 Skill 的变更记录。日期取自仓库 git log，格式 YYYY-MM-DD，从新到旧排列。

## 2026-12-31

### 新增

- `scripts/check_line_break_review.py`：断行语义复核门——每语言 `line-break-review.json` 必须齐备；有标点的文案必须在标点后断行；`lines` 拼回等于 `title_copy`；复核 `cut_x` 与 manifest 一致；缺语言条目直接失败（含单测）。
- `SKILL.md` / `references/language-rules.md` / `references/scripts.md`：新增「标点处断行 + 逐语言语义复核 + 复核记录」规范与检查门；`references/pitfalls.md` 新增第 11 条（断行没断在标点/意群边界）。
- pony-kv 实战：修正葡语断行（`Ao lado dos pôneis, / brilhe em dobro`，切分 2494），9 语言逐语言语义复核并留存 `line-break-review.json`，更新 Figma 授权页面 2789:2 组件集并复核。

## 2026-12-30

### 新增

- `scripts/plan_figma_glow_effects.py`：读取 PSD `DropShadow` 效果与 manifest 中各语言主标题 `scale`，自动换算 Figma `DROP_SHADOW` 参数并写出 `figma-glow-effects.json`（只缩放 radius 与 offset，颜色/透明度/spread 不缩放；默认跳过 ≤5px 的清晰暗边投影；`--respect-enabled` 只保留 PSD 已开启的投影）。
- Figma 写入最高优先级红线（`SKILL.md` 顶部）：没有用户当次明确给出并授权的 Figma 链接时，任何 agent/skill/测试都不得写入 Figma，默认只读。
- `CHANGELOG.md`（本文件）、`references/scripts.md`（脚本命令速查）、`references/next-run-checklist.md`（下一轮实战材料清单）。

### 文档与校准

- `references/figma-handoff.md` 补充「外发光换算校准」小节：换算公式、本次实测数值、常见尺寸推荐范围、肉眼校准方法与注意事项。
- `SKILL.md` 瘦身：命令示例与长段细节下沉到 `references/`，保留全部硬性规则、红线与 1–10 步流程编号。
- 修正评审项：Figma 链接措辞（文件 + 页面/节点）、audit 门槛（低 alpha <64 占比 ≥25% 或实心 ≥190 占比 ≤70% 即拒绝）、glow JSON 路径与字段（`out/figma-glow-effects.json`）、clipsContent=false 时大发光溢出提醒、`showShadowBehindNode` 默认 true 说明。

### 测试

- 补充 `plan_figma_glow_effects.py` 单测：angle 0°/90° 的 offset 方向与 y 向下约定、颜色/透明度/spread 不随 scale 变化、清晰小投影跳过阈值、`--respect-enabled` 行为。

## 2026-12-29

### 新增

- 外发光还原为 Figma 可编辑效果：`主标题` 图片外包同名 group（子层 `主标题 / 图像`），在 group 上加 `DROP_SHADOW`；按 PC 端实际外观补发光（cn/en/kr 的 PSD 投影被关但 PC 有发光时同样补上），本次案例为蓝色 33px 30% + 紫色 123px 80% 两层。
- 流程第 9 步（发光还原）与第 10 步（落版后逐语言对照 PC 外观复核）。
- 第 7 步 PC→移动端笔画比对（reflow parity）与 `scripts/check_pc_parity.py`，逐语言写 `pc-parity-report.json`，全语言 `ok: true` 才能进 Figma。
- 笔画连通/移除双门禁：与笔画相交或 1–2px 邻近的帽子、蝙蝠、星点、三角、横条、椭圆、笔画、标点属于笔画变形，并回主标题，不得拆成装饰。
- 拆行语种装饰按所属行的行变换映射（`split_layers` / `split_cut`），不再按整幅标题 bbox 缩放。
- 副标题底与文字分层、底层完整性校验、独立装饰 allowlist（`independent_decoration: true`）。

### 修复

- 笔画变形并回主标题时按 PSD 原图层顺序整组重渲染（修正 z-order，避免深色缺口/牙痕）。
- 记录「旧 PC 组件截图不能直接当笔画基准」的误报坑点（`references/pitfalls.md` 第 10 条）。
- 第二轮评审修正：更严格的 parity 几何/组件阈值、效果类型校验、装饰 allowlist、文档清理。

## 2026-12-25

- 新增 `README.md`（唤醒词「修改竖版标题字」、用法示例、目录结构）。

## 2026-12-24

- 触发词放到 frontmatter description 开头。
- 新增精简踩坑日志 `references/pitfalls.md`（含维护规则与 80 行 / 4 KB 上限）。
- 2x 渲染保真：`scripts/check_render_fidelity.py` 对比同 pass 的 1x raw；2x 出现结构差异时回退 1x 并记录 `render_2x_rejected` + `render_2x_note`（已知 `矩形 1230 拷贝 2` 矢量蒙版在 2x 多出内描边）。
- PSD pass 用 PhotoCraft 2x 画布渲染（`render_scale: 2`，`image.imageSize` 最后追加），矢量 Shape/Smart Object 在 2x 重新栅格化。
- 保留完整标题样式层（纹理、Multiply/Overlay、剪贴 Shape、子层、语言组内 clipped Adjustment），`plan_title_style.py` + `validate_title_plan.py`。
- 2x 图层直接从源分层渲染；AI 超分/重绘仅作用户明确批准的保底。

## 2026-12-23

- 初始化 `multilingual-title-reflow` Skill（触发词、流程、脚本、单测）。
- 大 PSD 按语言拆工作副本处理内存上限；安全标题切分 `find_title_cuts.py`。
- 主标题问题自动调用 Mivo（默认 `banana3`）重新生成并人工验收。
- 主标题默认换行，装饰/副标题/副标题底独立成层；装饰按自身 alpha bbox 紧裁切。
- 装饰判定改为语义移除测试；源优先分层流程；副标题底适配校验。
- 外发光改用 PhotoCraft `layer.setEffectsVisible` 关闭图层效果，不再代码按 alpha 硬抠；支持可编辑 TEXT 校验与放宽重采样发光阈值。
- 多页面 layer audit 要求；Figma 只允许修改用户当次明确指定的页面。
