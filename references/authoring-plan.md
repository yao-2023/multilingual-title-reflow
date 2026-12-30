# Authoring a PhotoCraft Plan

`render_plan.py` executes explicit PhotoCraft commands from a JSON plan. Keep the plan in the task directory next to `psd_info.json` so the exact layer visibility, translations, and copy edits are reproducible.

## Schema

```json
{
  "schema_version": 1,
  "languages": {
    "es": {
      "group": "ES",
      "passes": [
        {
          "name": "title",
          "output": "es-title-raw.png",
          "render_scale": 2,
          "show_path": ["ES/主标"],
          "isolate_children": {
            "ES/主标/组 6 拷贝": ["ES/主标/组 6 拷贝/组 4"]
          },
          "hide": ["ES/主标/组 6"],
          "show": ["ES/鹿"],
          "set_visible": [],
          "commands": [
            {
              "cmd": "layer.translate",
              "params": {"layer": 601, "dx": -40, "dy": 12}
            }
          ]
        },
        {
          "name": "subtitle",
          "output": "sub-es-raw.png",
          "show_path": ["ES/副标"],
          "isolate_children": {"ES/副标": ["ES/副标/·Celebra el Carnaval de los deseos invernales en Heartopia·"]},
          "commands": [
            {
              "cmd": "type.edit",
              "params": {
                "layer": 505,
                "text": "·Celebra el Carnaval\nde los deseos invernales en Heartopia·"
              }
            },
            {"cmd": "type.setStyle", "params": {"layer": 505, "align": "center"}}
          ]
        }
      ]
    }
  }
}
```

`group` must be a top-level language group. Every pass runs against the original PSD in isolation, so one pass cannot leak visibility changes into another.

When a large PSD is split into per-language working copies because of PhotoCraft memory limits, run one plan per working copy and pass that copy's matching `info-json`. Layer IDs are only valid for the copy they came from.

The layer names above illustrate the schema only; inspect the actual PSD tree before copying any visibility list.

## Visibility order

For each pass, commands are generated in this order:

1. Hide every top-level layer except `group`.
2. Follow `show_path`: each entry must be a child of the previous layer. All siblings at that level are hidden and the entry is shown. The first entry must be a child of `group`.
3. Apply `isolate_children`: for each parent, show only the listed child IDs and hide its other children.
4. Apply `hide`, then `show`, then `set_visible` overrides.
5. Apply raw `commands` in order.
6. If `render_scale` > 1, append `image.imageSize` (`width × scale`, `height × scale`, `resample: "lanczos"`) last, after all visibility, transform and text commands.

Layer references can be an integer ID, a numeric string, a unique layer name, or a full slash path such as `ES/主标/组 6 拷贝/组 4`. Prefer IDs in a saved plan after resolving paths once. Layer IDs belong to a specific PSD; regenerate them when the source PSD changes.

`render_scale` defaults to 1 only for backward compatibility. PSD passes that feed a `@2x` layer (main title, Heartopia Logo, KR icon and other vector decorations) should set `render_scale: 2` and pass `scripts/check_render_fidelity.py` against a 1x reference. The final `image.imageSize` command makes PhotoCraft re-rasterize vector Shape/Smart Object layers on a 2x canvas; doing it last keeps `layer.translate`, `type.edit` and `cut_x` coordinates in the original 1x design space. `render-manifest.json` (written inside `--raw-dir`) records `render_scale` for each pass. If 2x rendering introduces structural changes (for example PhotoCraft `image.imageSize` mis-rendering a multi-path vector mask), keep the 1x raw for that pass and record `render_2x_rejected: true` plus a `render_2x_note`; do not ship the broken 2x output.

## Pass recipes

### Complete-style title pass (`role: "title_style"`)

Generate the main-title pass with `scripts/plan_title_style.py` rather than hand-writing `show_path` and `isolate_children`. The PSD title group is a style stack: base glyphs, clipped texture Pixel, Multiply/Overlay Pixels, clipped Shape layers, group children, and a clipped Adjustment sibling inside the language group (for example `色阶 1`). Exporting only the bottom layer loses gradient, texture, contrast and bevel and makes the output look different from the PSD.

The generated pass records:

- `role: "title_style"` and `title_group` so `validate_title_plan.py` can verify the pass.
- `isolate_children` that keeps every visible child of the title group and every visible clipped sibling of the title group inside the language group; hidden layers stay hidden.
- `excluded_layers` for independent decorations (for example the KR icon or a Heartopia script logo) that must be exported as their own layers and not duplicated in the title.
- `commands` with `layer.setEffectsVisible` (`visible: false`) for every enabled Outer Glow on retained layers; a large colored Drop Shadow that acts as glow (often index 0/2) is hidden via `--disable-effect-index`; other effects such as stroke, inner shadow, bevel and the small dark drop shadow stay untouched.
- `render_scale: 2` by default (use `--render-scale 1` only when the PSD cannot fit 2x memory, and report that source limit).

```json
{
  "name": "title-style-noglow",
  "role": "title_style",
  "output": "kr-title-raw.png",
  "title_group": 12,
  "excluded_layers": [145],
  "isolate_children": {
    "11": [12, 130],
    "12": [13, 14, 15, 20],
    "20": [21]
  },
  "commands": [
    {
      "cmd": "layer.setEffectsVisible",
      "params": {"layer": 13, "index": 0, "visible": false}
    }
  ]
}
```

Run `scripts/validate_title_plan.py` before rendering. It fails when a visible style child is omitted, a clipped adjustment sibling is dropped, an excluded decoration leaks into the title, or an Outer Glow is still enabled.

### Editable subtitle or text title

- Confirm `kind == "Type"` in `psd_info.json` before using `type.edit`.
- Use `show_path` to reach the subtitle group, then `isolate_children` to keep the text layer and any required overlay shapes.
- Send the complete copy with an explicit newline (`\n`) to `type.edit`, then center with `type.setStyle`.
- Inspect the rendered PNG; do not trust a command exit code alone.

### Letter or word-group title

- `kind: Group` or `Smart Object` letter/word units can be moved with `layer.translate` while preserving source effects.
- Read current bounds from `psd_info.json`, calculate per-layer `dx`/`dy`, and record every translation in `commands`.
- Keep decorative layers (wand, star, deer, etc.) only when they belong in the mobile title; position them explicitly.
- Hide large backdrop/glow alternates if they are not part of the intended final title.

### Flat raster title

- If the title is a flattened Pixel/Smart Object interior, it is not editable text. Export it as-is or split it at a visible gap in `compose_frames.py` using `split_vertical`.
- If the user requires a copy change, stop and follow the Mivo escalation rules in `language-rules.md`; never claim the raster title is editable.

## Checks before rendering

在 Skill 目录执行以下命令，或把 `scripts/...` 换成 `<skill-dir>/scripts/...`：

```bash
python3 scripts/render_plan.py \
  --plan task/plan.json \
  --info-json task/psd_info.json \
  --raw-dir task/raw \
  --dry-run --print-commands
```

Verify that output filenames are unique, every path follows the PSD tree, each pass exports only its intended title or subtitle, and no pass writes outside `--raw-dir`. Then run the real render. Never overwrite the source PSD.
