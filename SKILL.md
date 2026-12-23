---
name: multilingual-title-reflow
description: "当用户说“修改竖版标题字”时触发；将 PC 端多语言标题 PSD 重排为移动端固定框标题组件：处理主副标题换行、PhotoCraft 分层重排、固定尺寸输出、校验与 Figma 指定页面落版。不用于普通文案翻译、整页 UI 改版或未授权页面的设计修改。"
---

# Multilingual Title Reflow

把 PC 横版多语言标题 PSD 重排成移动端固定尺寸的主副标题组件。默认用 PhotoCraft 从源 PSD 分层重排，所有语言共用同一固定尺寸 frame；主标题必须保留可修改能力。遇到扁平栅格、缺字体、连笔无法安全拆分等主标题问题时，自动调用 Mivo 重新生成，默认模型使用 `banana3`，并对结果做人工验收。

## Explicit Trigger

当用户消息包含精确短语 `修改竖版标题字` 时，必须使用本 Skill。

- 该触发词表示进入多语言竖版/移动端标题重排流程。
- 触发词不授予 Figma 权限；仍只能操作当前任务中用户明确指定的 Figma 页面，其他页面保持只读。
- 如果用户只发触发词、没有提供 PSD 或目标页面，先收集源 PSD、语言列表、固定 frame 尺寸；没有明确页面链接时只做本地生成。

## Hard boundaries

- Figma 只允许修改当前任务中用户明确给出的页面。其他页面、组件母版、实例、历史/备份页全部只读；不得移动母版、替换实例或把历史页当草稿区。需要跨页修改时先停下询问。
- 不复用现成 Figma 设计稿当捷径；每个新需求都从给定源 PSD 走一遍生成流程。
- 源 PSD 永远不覆盖。中间文件、预览、输出写到独立任务目录。
- 主标题必须可改。PSD 是扁平位图/智能对象栅格、缺字体或连笔无法安全拆分时，不要宣称可编辑；标记 `requires_regeneration` 后自动调用 Mivo 重新生成，默认使用 `banana3` 模型，并对文案、换行、字体、光效做人工验收。Mivo 结果出现错字、漏字、改词或品牌名拼写错误时必须弃用并重跑，不能带病落版。
- 主标题和需要独立调整的副标题文字层不得把外发光/柔光烘焙进去：外发光会导致 Figma 中无法按预期调整行距。提取时按 alpha 分离文字硬边（含描边、立体侧面）与低 alpha 外发光，剥离外发光并保留约 1px 抗锯齿边；需要光效时单独成层或用 Figma 效果实现，不能留在文字层里。
- 移动端主标题默认必须换行；不能为了保留 PC 单行而把标题缩得很小。连笔/花体/栅格/缺字体导致无法安全拆分时，自动调用 Mivo 做两行重生成，而不是停留在单行。
- 分层要求：主标题、标题上的装饰性文字/图片（品牌 Logo、星点纹理、独立图标等）、副标题文字、副标题底必须各自独立成层；副标题必须拆成「副标题 / 文字」与「副标题 / 底」两层。所有层都放进同一个固定尺寸 frame。每个装饰层必须按自身 alpha bbox 独立裁切并按统一缩放后的相对位置落位，不得共用主标题或合并框的整块边界；否则 Figma 中虽有名层，设计师仍无法单独选中和移动装饰。
- 装饰判定：装饰是「拿掉后不影响主标题/副标题语义表述、仅为丰富视觉而存在的图片或文字」。执行时用移除测试判断：遮住或移除候选元素后，剩余标题文案是否仍完整表达原意；是则为装饰，必须从主/副标题拆出成独立层；否则属于主/副标题正文，不能拆走。典型装饰包括 Heartopia 手写品牌字、独立图标/贴纸、星点/闪光/纹理、品牌角标、副标题底板/饰条；典型正文包括主标题文案、副标题文案（即使正文含品牌名，也不因此把正文当装饰）。同一画面可以同时有正文里的品牌名和额外的手写装饰字：正文品牌名留在主标题，额外手写体单独成层。Mivo 生成图若把装饰烘焙进标题，必须拆出或重生成，不能留在主标题里。
- 所有授权页面和所有语言变体统一处理：用户一次给出多个页面、多个组件集或全部语言时，不能只拆测试页或只处理部分语言；所有授权变体都要按同一套装饰分层、命名和紧裁切规则落版。未授权页面、历史/备份页仍然只读。
- 用户说“测试”时只操作当前链接指定的页面；没给链接就只做本地生成，不写 Figma。

## Inputs

- 源 PSD 路径、本次需要的语言列表。
- 固定 frame 尺寸、标题安全区、主副标间距和副标缩放；未指定时先给出方案并让用户确认。
- 只有在用户明确给出 Figma 文件/页面链接并授权落版时，才读写 Figma。
- 可选：指定换行、改字需求、参考图。

## Workflow

1. **检查 PSD**：运行 `scripts/inspect_psd.py` 缓存 `psd_info.json`。先判断可行性：标题是 `Type` 文字、可移动字母/词组，还是扁平栅格；记录缺失字体和特殊叠加层。若整份 PSD 超过 PhotoCraft 内存上限，按语言拆工作副本后逐语言检查，源 PSD 不动。
2. **写语言计划**：按 `references/language-rules.md` 决定每种语言的主副标题换行；按 `references/authoring-plan.md` 写 `plan.json`，显式记录显隐、位移、改字命令。栅格主标题先用 `scripts/find_title_cuts.py` 找干净竖向空隙，再决定是否可拆两行。
3. **渲染原始层**：用 `scripts/render_plan.py` 通过 PhotoCraft 为每种语言导出 title/subtitle 透明 PNG；先 `--dry-run` 看命令。
4. **合成固定框**：用 `scripts/compose_frames.py`（或分层合成流程）将每种语言放进完全相同的 frame，输出 1x/2x、预览图、contact sheet 与 manifest；主标题、标题装饰、副标题文字、副标题底保持独立分层。
5. **本地验收**：用 `scripts/validate_outputs.py` 检查尺寸、透明底、越界、重复语言和文件完整性；用 `scripts/validate_layers.py` 检查分层 manifest、每层紧贴 alpha bbox、越界、空层，以及主标题是否已剥离外发光。逐语言看预览，尤其是变音符号、泰文/日文/韩文断行、字体回退，以及每层是否非空、是否对齐。
6. **落 Figma**：只有用户明确授权后才执行，严格按 `references/figma-handoff.md`，只写指定页面，新建同尺寸组件变体，并按 `主标题` / `标题装饰 / <类型>` / `副标题 / 底` / `副标题 / 文字` 分层；所有授权页面的所有语言变体统一处理，不碰其他页面与现有母版/实例。写后执行跨页 audit，校验结构、几何、填充、主标题无外发光、其他页面未变。

## Scripts

依赖：Python 3、Pillow；渲染阶段需要 PhotoCraft CLI（或使用 MCP 导出到同一 `raw/` 目录）。以下命令在 Skill 目录执行；若当前目录是任务目录，把 `scripts/...` 换成 `<skill-dir>/scripts/...`：

```bash
python3 scripts/inspect_psd.py --psd <source.psd> --out task/psd_info.json

python3 scripts/render_plan.py \
  --plan task/plan.json --info-json task/psd_info.json \
  --raw-dir task/raw --dry-run --print-commands

python3 scripts/compose_frames.py \
  --spec task/compose.json --raw-dir task/raw --out task/out

python3 scripts/validate_outputs.py \
  --spec task/compose.json --out task/out

python3 scripts/validate_layers.py \
  --manifest task/out-layers/manifest.json \
  --layers-dir task/out-layers \
  --report task/layers-validation-report.json

python3 scripts/find_title_cuts.py \
  --image task/raw/es-title-raw.png --exclude 1145,713,410,115
```

One-command runner:

```bash
python3 scripts/run_pipeline.py \
  --psd <source.psd> --plan task/plan.json --compose task/compose.json \
  --workdir task
```

Use `--cli PATH` or `PHOTOCRAFT_CLI` when `photocraft-cli` is not on `PATH`. `--dry-run` only inspects/compiles and never launches a PhotoCraft render.

## References

- `references/authoring-plan.md` — plan JSON schema, visibility order, layer references, render checks.
- `references/language-rules.md` — 12-language break guidance, known pitfalls, font warnings, Mivo escalation.
- `references/photocraft.md` — PhotoCraft CLI/MCP patterns, memory flags, coordinate semantics.
- `references/figma-handoff.md` — page authorization gate, component structure, stale-ID rule.
- `examples/xmas-2026/compose.json` — 750x586、12 语言固定框合成配置参考。

## Output expectations

- Every language has the same frame dimensions; main title, decorative text/images, subtitle text and subtitle background are separate layers.
- Main title and subtitle text layers are free of baked outer glow; decorations are separate tight-alpha layers with language-consistent names across every authorized variant/page.
- EN/ES/DE and other titles that cannot be safely split from the PSD are regenerated as two-line titles with Mivo (banana3) and copy-checked before placement.
- `manifest.json` records source files, raw alpha bounds, cut positions, scales, display coordinates, and output names.
- `validation-report.json` and `layers-validation-report.json` must pass before any Figma write; the post-write Figma audit must also pass across every authorized page and language variant.
- Keep the generated previews/contact sheet available for the user to inspect; do not claim success without visual review.
