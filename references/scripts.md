# Script Commands

依赖：Python 3、Pillow；渲染阶段需要 PhotoCraft CLI（或使用 MCP 导出到同一 `raw/` 目录）。以下命令在 Skill 目录执行；若当前目录是任务目录，把 `scripts/...` 换成 `<skill-dir>/scripts/...`。

## PSD 检查与完整样式 plan

```bash
python3 scripts/inspect_psd.py --psd <source.psd> --out task/psd_info.json

python3 scripts/plan_title_style.py \
  --info-json task/psd_info.json \
  --language kr --group KR --title 主标题 \
  --exclude <decoration-layer-id> \
  --output kr-title-raw.png \
  --plan-out task/layer-plans/kr-title-noglow.json

python3 scripts/validate_title_plan.py \
  --plan task/layer-plans/kr-title-noglow.json \
  --info-json task/psd_info.json \
  --report task/title-plan-report.json
```

## 渲染与 2x 保真

```bash
python3 scripts/render_plan.py \
  --plan task/plan.json --info-json task/psd_info.json \
  --raw-dir task/raw --dry-run --print-commands

python3 scripts/check_render_fidelity.py \
  --base task/raw-1x/en-title-logo-raw.png \
  --scaled task/raw-2x/en-title-logo-raw.png \
  --report task/fidelity-report.json

python3 scripts/find_title_cuts.py \
  --image task/raw/es-title-raw.png --exclude 1145,713,410,115
```

## PC → 移动端笔画比对（reflow parity）

```bash
python3 scripts/check_pc_parity.py \
  --mobile task/out/en-main-title.png \
  --pc task/raw/en-title-s1-raw.png \
  --language en \
  --report task/pc-parity-report.json

# split_layers: 逐行原稿（自上而下对应）；split_cut: --cut-x（与 --pc 同像素空间，2x raw 乘 2）
python3 scripts/check_pc_parity.py \
  --mobile task/out/cn-main-title.png \
  --pc-lines task/raw/cn-line1-title-s1-raw.png,task/raw/cn-line2-title-s1-raw.png \
  --language cn \
  --report task/pc-parity-report.json

python3 scripts/check_pc_parity.py \
  --mobile task/out/kr-main-title.png \
  --pc task/raw/kr-title-s1-raw.png --cut-x 1030 --language kr \
  --report task/pc-parity-report.json
```

## 断行语义复核门（落版前硬门槛）

```bash
python3 scripts/check_line_break_review.py \
  --review task/line-break-review.json \
  --manifest task/out-layers/manifest.json \
  --report task/line-break-review-report.json
```

- `line-break-review.json`：每语言 `title_copy` / `lines` / `break_kind` / `cut_x`（与 manifest 同一源图坐标）/ `rationale` / `ok`，可选 `evidence`。
- 有标点的文案必须在标点后断行；`lines` 拼回必须等于 `title_copy`；复核 `cut_x` 必须等于 manifest 的切分值；缺语言条目直接失败。

## 合成与校验

```bash
python3 scripts/compose_frames.py \
  --spec task/compose.json --raw-dir task/raw --out task/out

python3 scripts/validate_outputs.py \
  --spec task/compose.json --out task/out

python3 scripts/validate_layers.py \
  --manifest task/out-layers/manifest.json \
  --layers-dir task/out-layers \
  --report task/layers-validation-report.json
```

- 注意 `validate_layers.py` 读取的是分层交付 manifest（`languages[code].layers`，每层带 `file` / `file_2x`），不是 `compose_frames.py` 写出的 `out/manifest.json`（那是 `validate_outputs.py` 用的合成结果 manifest）。

## Figma 发光参数换算（只生成 JSON，不写 Figma）

```bash
python3 scripts/plan_figma_glow_effects.py \
  --psd <source.psd> --manifest task/out/manifest.json \
  --titles cn=345,tc=310,en=276 \
  --output task/out/figma-glow-effects.json
```

- `--titles` 每项必须是 `语言=主标题图层id`（来自本轮 PSD 的 detail info），用逗号分隔，不要保留占位省略号。
- 换算与校准规则见 `references/figma-handoff.md` 的「Glow conversion calibration」。
- 只有拿到用户当次明确授权的 Figma 链接才允许写入；脚本本身只读 PSD/manifest 并写本地 JSON。

## 一键流水线

```bash
python3 scripts/run_pipeline.py \
  --psd <source.psd> --plan task/plan.json --compose task/compose.json \
  --workdir task
```

Use `--cli PATH` or `PHOTOCRAFT_CLI` when `photocraft-cli` is not on `PATH`. `--dry-run` only inspects/compiles and never launches a PhotoCraft render.
