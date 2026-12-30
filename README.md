# multilingual-title-reflow

多语言 PC 标题 PSD → 移动端固定框标题组件 Skill。用 PhotoCraft 从源 PSD 分层重排主副标题、独立拆分装饰、统一固定尺寸输出，并在明确授权时落到指定 Figma 页面。

## 唤醒词

**修改竖版标题字**

当消息包含该短语时触发本 Skill。示例：

- `修改竖版标题字，用这份 PSD 生成 10 种语言的移动端标题`
- `修改竖版标题字，目标 Figma 页面是 [页面链接]，固定 frame 750×586`

## 主要能力

- 主标题保留完整 PSD 样式层（纹理、Multiply/Overlay、剪贴形状、色阶调整），只用 PhotoCraft `layer.setEffectsVisible` 关闭 Outer Glow，不代码硬抠。
- 主副标题按语种规则换行；副标题文字保持 Figma 可编辑 TEXT，副标题底独立成层。
- 只有与笔画不相连、移除后语义与字形仍完整的独立元素（Heartopia Logo、独立图标、独立蜡烛等）才拆成装饰层；与文字笔画相连或构成字形/标点的（帽子、蝙蝠、骷髅星点、闪光、三角、横条、椭圆、笔画、逗号、撇号、i 的点、问号下的点）属于笔画变形，必须并回主标题，不能拆层。
- PSD 矢量装饰使用 PhotoCraft 2x 画布重渲染；每个 2x pass 通过 `check_render_fidelity.py` 与 1x raw 对比，发现结构异常时显式回退并记录原因。
- 所有语言共用同一固定尺寸 frame；写前本地校验，写后 Figma 审计；只允许修改用户明确指定的页面。

## 使用前准备

- 源 PSD 路径（保留图层；不要覆盖源文件；新项目不复用旧素材）。
- 目标语言列表、固定 frame 尺寸（例如 `750×586`）。
- 目标 Figma 文件/页面链接（只有明确给出才允许写入；未给出时只做本地生成）。
- PhotoCraft CLI（设置 `PHOTOCRAFT_CLI` 或在 `PATH` 中）。
- Python 3 + Pillow + numpy。
- 主标题无法安全拆分或改字时使用 Mivo 重新生成，默认模型 `banana3`。

完整材料清单见 `references/next-run-checklist.md`。

## 使用示例

### 1. 只做本地生成与预览

```text
修改竖版标题字
源 PSD：/path/to/title.psd
语言：cn, tc, en, jp, kr, th, fr, es, pt, de
frame：750×586
先只做本地预览，不写 Figma
```

### 2. 生成并落到指定 Figma 页面

```text
修改竖版标题字
源 PSD：/path/to/title.psd
Figma 页面：<页面链接>
固定 frame：750×586
语言：全部 10 种
```

Skill 只会修改该链接指定的页面；其他页面、组件母版、实例和历史/备份页保持只读。

### 3. 修改主标题关键词

```text
修改竖版标题字，把 EN 主标题改成 "Ring in the New Year"，
保持 PSD 原有字体风格，其他语言不变。
```

无法无损拆分的连笔/花体/扁平栅格标题会调用 Mivo（默认 `banana3`）重新生成两行版，并逐字验收文案、变音符号和换行。

## 目录结构

- `SKILL.md` — 唤醒词、触发条件、工作流与硬性边界。
- `references/authoring-plan.md` — PhotoCraft plan 结构与 `render_scale` 说明。
- `references/language-rules.md` — 多语言换行规则、Mivo 升级策略。
- `references/photocraft.md` — PhotoCraft CLI/MCP 用法、清晰度与保真检查。
- `references/figma-handoff.md` — Figma 授权门禁、组件结构、外发光换算校准与写后审计。
- `references/pitfalls.md` — 精简踩坑日志（按关键词查阅，不默认整份加载）。
- `references/scripts.md` — 全部脚本命令速查与一键流水线。
- `references/next-run-checklist.md` — 下一轮实战前需向用户收集的材料清单。
- `CHANGELOG.md` — 各轮改动记录（日期取自 git log）。
- `scripts/` — PSD 检查、plan 生成、渲染、合成、校验与保真检查脚本。
- `tests/` — 单元测试。

## 本地校验

```bash
python3 -m unittest discover -s tests
```

典型流水线命令（完整命令与参数见 `references/scripts.md`）：

```bash
python3 scripts/inspect_psd.py --psd <source.psd> --out task/psd_info.json
python3 scripts/plan_title_style.py --info-json task/psd_info.json \
  --language kr --group KR --title 主标题 \
  --output kr-title-raw.png --plan-out task/layer-plans/kr-title-noglow.json
python3 scripts/validate_title_plan.py --plan task/layer-plans/kr-title-noglow.json \
  --info-json task/psd_info.json --report task/title-plan-report.json
python3 scripts/render_plan.py --plan task/layer-plans/kr-title-noglow.json \
  --info-json task/psd_info.json --psd <source.psd> --raw-dir task/raw
python3 scripts/check_render_fidelity.py --base task/raw-1x/kr-title-raw.png \
  --scaled task/raw/kr-title-raw.png --report task/fidelity-report.json
python3 scripts/validate_outputs.py --spec task/compose.json --out task/out
python3 scripts/validate_layers.py --manifest task/out-layers/manifest.json \
  --layers-dir task/out-layers --report task/layers-validation-report.json
```

`validate_layers.py` 读取分层交付 manifest（`languages[code].layers`，每层带 `file` / `file_2x`），不是 `compose_frames.py` 写出的 `out/manifest.json`。

## 重要约束

- Figma 只允许修改当前任务中用户明确给出的页面，绝不触碰其他页面或历史记录。
- 外发光必须在 PhotoCraft 里关闭对应图层效果，不能用代码按 alpha 硬抠。
- 装饰拆开后，下方主标题/副标题必须完整，禁止挖洞。
- 2x 渲染出现结构异常时不得强行落版；按 `references/pitfalls.md` 记录并回退。
