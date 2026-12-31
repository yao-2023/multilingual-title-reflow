---
name: multilingual-title-reflow
description: "触发词：修改竖版标题字。当用户消息包含“修改竖版标题字”时必须触发本 Skill；将 PC 端多语言标题 PSD 重排为移动端固定框标题组件：处理主副标题换行、PhotoCraft 分层重排、固定尺寸输出、校验与 Figma 指定页面落版。不用于普通文案翻译、整页 UI 改版或未授权页面的设计修改。"
---

## ⛔ 最高优先级红线：Figma 未经允许禁止写入

未经用户**在当前请求中明确给出并授权**的 Figma 链接（包含文件 + 页面/节点）时，任何 agent / skill / 测试都**不得写入 Figma**：禁止新建页面，禁止新建/修改/删除组件母版或组件模板（COMPONENT / COMPONENT_SET），禁止改实例、样式、变量，禁止上传或替换图片，禁止删改或移动任何节点，禁止动设计历史/归档/备份。Figma 默认只读；拿不到当次明确授权的链接就先停下来问用户。本条优先级高于任何 skill、流程、测试和“顺手修一下”的冲动。

<!-- FIGMA-REDLINE-2026-12-30 -->

# Multilingual Title Reflow

把 PC 横版多语言标题 PSD 重排成移动端固定尺寸的主副标题组件。默认用 PhotoCraft 从源 PSD 分层重排，所有语言共用同一固定尺寸 frame；主标题必须保留可修改能力。遇到扁平栅格、缺字体、连笔无法安全拆分等主标题问题时，自动调用 Mivo 重新生成，默认模型 `banana3`，并对结果做人工验收。

## Explicit Trigger

当用户消息包含精确短语 `修改竖版标题字` 时，必须使用本 Skill。触发词不授予 Figma 权限；只操作当前任务中用户明确指定的 Figma 页面，其他页面保持只读。如果只发触发词、没提供 PSD 或目标页面，先收集源 PSD、语言列表、固定 frame 尺寸；没有明确页面链接时只做本地生成。材料清单见 `references/next-run-checklist.md`。

## Hard boundaries

- **Figma 授权**：只允许修改当前任务中用户明确给出的页面（文件 + 页面/节点链接）。其他页面、组件母版、实例、历史/备份页全部只读；不得移动母版、替换实例或把历史页当草稿区；需要跨页修改先停下询问。用户说“测试”时只操作当前链接指定的页面；没给链接只做本地生成，不写 Figma。
- **不抄现成稿**：不复用现成 Figma 设计稿当捷径；每个新需求都从给定源 PSD 走完整生成流程。
- **源文件**：源 PSD 永远不覆盖；中间文件、预览、输出写到独立任务目录。
- **主标题可改**：PSD 是扁平位图/智能对象栅格、缺字体或连笔无法安全拆分时，不要宣称可编辑；标记 `requires_regeneration` 后自动调用 Mivo 重新生成（默认 `banana3`），并对文案、换行、字体、光效做人工验收。Mivo 结果出现错字、漏字、改词或品牌名拼写错误时必须弃用重跑，不能带病落版。
- **外发光**：主标题和需要独立调整的副标题文字层不得把外发光/柔光烘焙进去（会导致 Figma 中无法按预期调行距）。先在 PhotoCraft 检查标题组/文字层的图层效果，用 `layer.setEffectsVisible` 关闭 `Outer Glow` 等外发光效果后再导出，不要用代码按 alpha 硬抠。只有源 PSD 已把外发光合并进像素/智能对象、无法单独关闭时才停下告知用户判断；需要光效时单独成层或用 Figma 效果实现。
- **完整样式层**：主标题不能只导出标题组最底层或拍平。标题组里被剪贴的纹理 Pixel、Multiply/Overlay Pixel、剪贴 Shape、`组 2` 子层，以及语言组内剪贴的 Adjustment（如 `色阶 1`）共同决定渐变、纹理、明暗和立体感，遗漏任何 visible 样式层都会失真。用 `scripts/plan_title_style.py` 生成 `role: "title_style"` plan，保留标题组下全部 visible 子层和语言组内 clipped adjustment；独立装饰（KR 图标、Heartopia Logo 等）用 `--exclude` 从标题主体排除并单独导出；渲染前必须通过 `scripts/validate_title_plan.py`。
- **清晰度**：所有 `@2x` 必须从 PSD/Mivo 原始分层按目标 2x 像素一次性直接重采样，禁止先生成 1x 再放大成 2x；源分辨率足够可输出 `@3x`。PSD 图层（主标题、副标题底、Heartopia Logo、KR 图标等）必须在 PhotoCraft 里以 2x 画布渲染（plan 设 `render_scale: 2`，由 `image.imageSize` 在导出前把画布放大到 2 倍），让 Shape/Smart Object 在 2x 重新栅格化；不能只导 1920×1080 1x raw 再缩放。每个 2x pass 渲染后用 `scripts/check_render_fidelity.py` 对比同 pass 1x raw：若出现新增线条、形状、位置变化等结构差异（已知 `image.imageSize` 对多路径矢量蒙版如 `矩形 1230 拷贝 2` 会多渲染内描边），该 pass 必须回退 1x raw 并在 manifest 记录 `render_2x_rejected: true` 与 `render_2x_note`，不得把错误 2x 图落版。manifest 记录 `source_kind`、`render_scale`、`source_size`；`validate_layers.py` 会拒绝未标记 `render_2x_rejected` 的 PSD `render_scale < 2` 或目标 2x 超过源像素的输出。副标题文字用 Figma 可编辑 TEXT，不做栅格化或 AI 重绘。只有当用户明确要求、且方案一仍无法满足清晰度时，才启动 AI 超分/重绘保底，并提前说明改字/风格漂移风险。
- **必须换行**：移动端主标题默认必须换行，不能为保留 PC 单行把标题缩得很小。连笔/花体/栅格/缺字体无法安全拆分时，自动用 Mivo 做两行重生成，而不是停在单行。
- **标点处断行 + 语义复核**：标题文案里出现标点（逗号、冒号、句号、问号、感叹号、分号、顿号等）时，断行必须断在该标点之后（例如 `Ao lado dos pôneis, / brilhe em dobro`，不能断成 `…pôneis, brilhe / em dobro`）；没有标点时断在句子、意群或完整词组边界，不得拆词、不得拆开冠词/介词与其宾语（除非该语言规则明确允许，如 EN 冠词可留行末）。断点必须逐语言做语义复核（不只看宽度/笔画），复核记录写入 `line-break-review.json`（每语言含 `title_copy`、`lines`、`break_kind`、`cut_x`、`rationale`、`ok`），并用 `scripts/check_line_break_review.py` 对 manifest 校验通过后才允许合成/落版；复核时要用实际渲染出的移动端标题图逐语言确认（不能只看切分坐标）。
- **分层**：主标题、标题上的装饰（品牌 Logo、独立图标等，须先过笔画连通检查）、副标题文字、副标题底必须各自独立成层；副标题必须拆成 `副标题 / 文字` 与 `副标题 / 底`；所有层放进同一个固定尺寸 frame。每个装饰层按自身 alpha bbox 独立裁切。主标题重排多行后装饰按「跟随文字变换」落位：未拆行语种按整幅标题的缩放/位移映射；拆行或竖向切分（`split_layers` / `split_cut`）语种按装饰原图所属行（原图 x 中心 vs 切分边界；`split_layers` 边界取两行原图 bbox 中点 `(b1.x2+b2.x1)/2`，`split_cut` 取 `cut_x`）的行变换（该行堆叠偏移 + 行缩放）映射，不得按整幅原标题 bbox 比例缩放。含装饰的整体内容超出安全框（默认 690，以 compose 配置为准）时整体等比缩到安全框内并居中。不得共用主标题或合并框的整块边界。
- **底层完整**：把装饰拆成独立层时，只能从源 PSD 单独导出装饰并与主标题/副标题并排放置，不得从主标题/副标题图层中擦除、挖洞或裁掉装饰覆盖区域；所有装饰覆盖处下方的主标题/副标题必须保持完整像素。
- **装饰判定**：装饰是「拿掉后不影响主标题/副标题语义与字形完整、仅为丰富视觉而存在，且与文字笔画不相连的独立图片或文字」。顺序：① 笔画连通检查——候选元素与文字层 alpha 相交或 1–2px 邻近（PSD 里常被拆成独立层的帽子、蝙蝠、骷髅星点、闪光、三角、横条、椭圆、笔画、句读点/撇号、i 上方的点、问号下的点）即属笔画变形，是字形的一部分；② 移除测试——遮住或移除后剩余文字是否仍语义完整、字形完整（去掉撇号 Let's→Lets、去掉 i 点变大写 I、去掉问号下的点就不成问号，都不算完整）。任一不通过就并回主标题（副标题）层：不排除、不拆分、不单独成层。只有与笔画完全不相连且移除后语义、字形都完整的独立悬浮元素（独立蜡烛、独立贴纸/图标、Heartopia 手写品牌字、品牌角标）才可拆成 `标题装饰 / …`，副标题底板/饰条仍是 `副标题 / 底`。正文文案（即使含品牌名）不是装饰；同一画面可同时有正文品牌名和额外手写装饰字：正文品牌名留主标题，额外手写体单独成层。Mivo 生成图把独立装饰烘焙进标题时必须拆出或重生成。笔画变形/标点并回主标题时必须用 PhotoCraft 按 PSD 原图层顺序整组重渲染（只排除真正独立装饰），不能把单独渲染的装饰 alpha 叠到主标题最上层（PSD 有些层在字形之下，会压出缺口）。
- **统一处理**：用户一次给出多个页面、多个组件集或全部语言时，所有授权页面和语言变体都要按同一套装饰分层、命名和紧裁切规则落版，不能只拆测试页或只处理部分语言。未授权页面、历史/备份页仍然只读。

## Inputs

- 源 PSD 路径、本次需要的语言列表。
- 固定 frame 尺寸、标题安全区、主副标间距和副标缩放；未指定时先给出方案并让用户确认。
- 只有在用户明确给出 Figma 文件 + 页面/节点链接并授权落版时，才读写 Figma。
- 可选：指定换行、改字需求、参考图。
- 下一轮实战前需向用户收集的材料见 `references/next-run-checklist.md`。

## Workflow

严格按以下顺序执行；前一步未完成时不要跳到 Figma 组装。细节分别见 `references/` 对应文档。

1. **从源 PSD 拆原始层并生成完整样式 plan**：`scripts/inspect_psd.py` 缓存 `psd_info.json`，判断标题类型、缺字体和特殊叠加层；按语言导出四类独立透明 PNG（装饰元素/主标题/副标题文字/副标题底）。主标题用 `scripts/plan_title_style.py`（`role: "title_style"`，默认 `render_scale: 2`）生成完整样式 plan，独立装饰 `--exclude` 排除并单独导出；渲染前过 `scripts/validate_title_plan.py`。2x 保真与回退、内存上限按 Hard boundaries 与 `references/authoring-plan.md`、`references/photocraft.md` 执行。
2. **关闭主标题外发光（PhotoCraft 效果开关）**：按 Hard boundaries 用 `layer.setEffectsVisible` 关闭 `Outer Glow`（`plan_title_style.py` 自动生成命令）；大彩色 Drop Shadow（如 index 0/2）用 `--disable-effect-index`；不得代码按 alpha 抠，合并图层无法关闭时停下问用户。
3. **主标题按语种换行**：按 `references/language-rules.md` 与源文案换行；能无损拆分的用 `scripts/find_title_cuts.py` + PhotoCraft 切分重排；无法安全拆分的自动调用 Mivo（默认 `banana3`）生成同风格两行主标题，逐字验收拼写、变音符号、行数、字形与光效；Mivo 参考图必须是完整样式层、仅关外发光的 raw，不得用只含底层旧图。移动端主标题默认必须换行。 切分前先做逐语言语义复核（标点处断、意群边界、不拆词），切分后用渲染出的移动端标题图确认断点落在复核位置，并写入 `line-break-review.json`（`scripts/check_line_break_review.py` 必须 ok）。
4. **判断副标题是否需要两行**：结合语种规则、语义断点和可用宽度；需要时按该语言规则换行（泰文先分词，日韩/拉丁避免拆词或孤立词），不需要时保持单行；文字与副标题底始终独立层。
5. **校验副标题底是否匹配换行后的高度**：副标题底必须完整包住换行后的文字并保留原有内边距/造型；不符时自动调用 Mivo（默认 `banana3`）重新生成匹配高度与宽度的底图再复验；不能把文字硬塞进不匹配的旧底图。
6. **合成固定框并本地验收**：分层合成进完全相同的固定尺寸 frame，输出 1x/2x（必要时 3x）、预览图、contact sheet 与 manifest；用 `scripts/check_render_fidelity.py` 校验每个 2x pass，再用 `scripts/validate_outputs.py` 和 `scripts/validate_layers.py` 检查尺寸、越界、空层、紧 bbox、外发光剥离、PSD `render_scale >= 2`（或显式 rejected）与 `source_size`、底层完整性、副标题底适配（与主标题笔画重叠/接触的装饰会被拦；源级确认独立并在 manifest 标 `independent_decoration: true` 可跳过该启发式）。逐语言看预览（变音符号、泰文分词、日韩断行、字体回退、底层完整）。
7. **断行语义复核门 + 与重排用的 PC raw 逐语言比对笔画（reflow parity，落版前硬门槛）**：每种语言的移动端主标题都要跟重排用的 PC raw 对齐叠图，笔画必须完全一致——不得缺笔、多笔、变形、错位或丢标点（连笔变形、i 的点、问号下的点、逗号/撇号）。用 `scripts/check_pc_parity.py`：同版式语种 `--pc` 直比；拆行语种 `--pc-lines` 传逐行原稿；竖切语种 `--cut-x`。逐语言写入 `pc-parity-report.json`（脚本按语言合并，全部 `ok: true`）；任何笔画出入先回退重做，不得进入 Figma。脚本按宽高比（防非等比拉伸）与连通组件级比对；另用 PSD composite 独立核对 raw 是否等于原稿，详见 `references/pc-parity.md`。
   - 同一步还要过断行语义复核门：`scripts/check_line_break_review.py --review task/line-break-review.json --manifest task/out-layers/manifest.json` 必须 `ok: true`（标点处断行、lines 与文案一致、复核 cut_x 与 manifest 一致、每语言有 rationale），报告写入 `line-break-review-report.json`。
8. **落 Figma 组装**：只有用户明确授权后才执行，严格按 `references/figma-handoff.md`：只写指定页面，所有语言放进同一尺寸的组件 frame，按 `主标题` / `标题装饰 / <类型>` / `副标题 / 底` / `副标题 / 文字` 独立层重新组装，不直接复制现成设计稿，不碰其他页面与现有母版/实例；所有授权页面和语言变体统一处理。写后先跑跨页 audit（结构、几何、填充、主标题图片无烘焙发光、副标题底适配、装饰拆分且底层完整、其他页面未变）；第 9 步完成 group+效果后，以第 10 步复核为最终 audit。
9. **把发光以 Figma 图层效果加回主标题（可编辑）**：把 `主标题` 图片包一层同名 group（内层 `主标题 / 图像`，group 置底；`主标题` 现在是 GROUP，图片本身不带发光），在 group 上加 `DROP_SHADOW`——Figma 对带图片填充的矩形做投影按矩形边界投，直接加在图片层会得到一块矩形光。用 `scripts/plan_figma_glow_effects.py` 从 PSD 的 `DropShadow` 自动算出每个语言的参数（写出 `figma-glow-effects.json`）；**只有空间量按标题 scale 缩放**：`radius = size × scale`、`offset = distance × scale × (-cos(angle), sin(angle))`（Figma y 向下；PS angle 115° → offset ≈ (0.423, 0.906) × distance × scale）；颜色、透明度、spread 不缩放，angle 只用来算 offset。以 PSD 实际 DropShadow 与 PC 外观为准（即使 PSD 里该语言 DropShadow 被关，只要 PC 端有发光也补上——本次 cn/en/kr 即如此；本次案例为蓝 33px 30% + 紫 123px 80% 两层，其他 PSD 按各自参数）；Figma radius 与 PS Size 的模糊核可能略差，需肉眼校准（`references/figma-handoff.md`「Glow conversion calibration」）；变体保持 `clipsContent=false` 避免 frame 边裁切发光；效果保持可编辑，不要拍平成图片。
10. **复核（落版后逐语言对照 PC 外观）**：对每个变体逐一截图/对照 PC：① 该语言该有的发光层都在（不能漏语言，尤其 PSD 关但 PC 有的）；② 效果是可编辑的 Figma 图层效果（主标题 group 上 DROP_SHADOW 的数量/颜色/大小对得上）；③ 结构（主标题 group → 主标题 / 图像）、几何正确，外发光没有烘焙进图片；④ 像素级 audit 全过。发现漏的/不对的回退修完再交付。

## Scripts

依赖：Python 3、Pillow；渲染阶段需要 PhotoCraft CLI（或使用 MCP 导出到同一 `raw/` 目录）。完整命令速查（inspect_psd / plan_title_style / validate_title_plan / check_render_fidelity / check_pc_parity / plan_figma_glow_effects / compose_frames / validate_outputs / validate_layers / find_title_cuts / run_pipeline）见 `references/scripts.md`。在 Skill 目录执行；若当前目录是任务目录，把 `scripts/...` 换成 `<skill-dir>/scripts/...`。`--cli PATH` 或 `PHOTOCRAFT_CLI` 指定 CLI；`--dry-run` 只检查/编译，不启动渲染。

## References

- `references/authoring-plan.md` — plan JSON schema, visibility order, layer references, render checks.
- `references/language-rules.md` — 12-language break guidance, known pitfalls, font warnings, Mivo escalation.
- `references/photocraft.md` — PhotoCraft CLI/MCP patterns, memory flags, coordinate semantics.
- `references/figma-handoff.md` — page authorization gate, component structure, glow conversion & calibration, audit gate, stale-ID rule.
- `references/pc-parity.md` — PC→移动端笔画比对步骤与判定阈值。
- `references/pitfalls.md` — 踩坑日志（按关键词搜索，不默认整份加载）。
- `references/scripts.md` — 全部脚本命令速查与一键流水线。
- `references/next-run-checklist.md` — 下一轮实战前需向用户收集的材料清单。
- `examples/xmas-2026/compose.json` — 750x586、12 语言固定框合成配置参考。
- `CHANGELOG.md` — 各轮改动记录（日期取自 git log）。

## Pitfall Log

- 每次修改或修复后，按 `references/pitfalls.md` 的维护规则查重并追加/更新坑点；只按关键词搜索该文件，不要整份载入上下文。
- 每条 2–4 行，已自动校验的标 `[已校验]`；日志控制在约 80 行内，超长先合并同主题条目或把稳定规则提升到校验脚本。

## Output expectations

- 所有语言同一 frame 尺寸；主标题、独立装饰、副标题文字、副标题底各自独立成层，装饰紧 alpha 且跨授权页面/语言命名一致。
- 主标题保留完整 PSD 样式层并关闭 Outer Glow（大彩色 Drop Shadow 用 `--disable-effect-index` 隐藏），独立装饰（如 KR 图标）从主标题排除并单独导出；主标题与副标题文字层无烘焙发光。
- 不能安全拆分的标题用 Mivo（`banana3`）生成两行版并逐字验收文案后落版。
- 清晰度、2x 保真回退（`render_2x_rejected: true` + `render_2x_note`）与 manifest 字段（`source_kind`/`render_scale`/`source_size` 等）按 Hard boundaries；`validation-report.json`、`layers-validation-report.json` 与全语言 `pc-parity-report.json` 必须在任何 Figma 写入前通过，写后跨页 audit 也必须通过。
- 保留预览图/contact sheet 供用户检查；未经肉眼确认不得声称成功。
