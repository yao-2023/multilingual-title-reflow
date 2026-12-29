# PhotoCraft Operational Notes

Use PhotoCraft as the default extraction and layer-reflow engine. Do not substitute a Photoshop automation that was not requested.

## CLI discovery

The scripts find `photocraft-cli` in this order:

1. `--cli PATH`
2. `PHOTOCRAFT_CLI` environment variable
3. `photocraft-cli` on `PATH`

Set `PHOTOCRAFT_CLI` in the task shell rather than hardcoding a machine-specific path in a plan or script.

## Read the PSD once

```bash
photocraft-cli info --compact --approve-high-memory /path/to/source.psd
```

Cache the JSON as `psd_info.json` and reuse it for planning and validation. The 971 MB reference PSD reported roughly 1.52 GB required memory against a 16 GB machine, so avoid unnecessary repeated opens.

### When the full PSD exceeds the hard memory budget

PhotoCraft rejects imports above its hard pixel-memory budget (observed around 1.86 GB). A 1920x1080 PSD can still exceed this if it contains many large layers. In that case:

1. Do not modify the source PSD. Create a per-language working copy containing only that top-level language group (for example with `psd-tools`) under the task directory.
2. Inspect each working copy with PhotoCraft and save its own `{code}-info.json`.
3. Run the plan per language with the matching working PSD and info JSON. Layer IDs belong to that working copy; do not reuse IDs across copies.
4. Keep the per-language raw outputs in one `raw/` directory and merge the manifest or use separate plan files.

This memory split is a transport workaround only; the layer operations still run through PhotoCraft.

Useful fields in the tree:

- `id`, `name`, `kind`, `visible`, `bounds`
- `kind: "Type"` with `text.font` and `text.text` for editable text
- `kind: "Group"` for letter/word groups and subtitles
- `kind: "Smart Object"` or `"Pixel"` for possibly flattened artwork
- `effects.items` for drop shadow, outer glow, bevel, etc.
- `smartContents` for smart-object references

`bounds` may be missing on groups; compute the union of visible descendants when needed.

## Render passes

The plan runner uses:

```bash
photocraft-cli run source.psd \
  --approve-high-memory --no-gpu --format png --out out.png \
  --cmd layer.setProps --params '{"layer":577,"visible":true}' \
  --cmd layer.translate --params '{"layer":601,"dx":-40,"dy":12}'
```

Commands used by the workflow:

| Command | Purpose |
| --- | --- |
| `layer.setProps` | Show/hide layers (`{"layer": id, "visible": bool}`) |
| `layer.setEffectsVisible` | Toggle a layer effect, e.g. disable Outer Glow (`{"layer": id, "index": 0, "visible": false}`) |
| `layer.translate` | Move a layer or group by `dx`/`dy` |
| `type.edit` | Replace a Type layer's copy; include `\n` for line breaks |
| `type.setStyle` | Center-align an edited text layer |

Each pass starts from the original PSD and exports the full transparent canvas. Do not save over the source PSD.

## Preserve the complete title style stack

The main-title group in the PSD is usually a stack, not a single layer: base glyphs, clipped texture Pixel, Multiply/Overlay Pixels, clipped Shape layers, group children, and sometimes a clipped Adjustment sibling inside the language group (for example `色阶 1`). Rendering only the bottom layer or flattening the stack drops the gradient, texture, contrast and bevel, and the exported lettering looks noticeably different from the PSD.

- Build the title pass with `scripts/plan_title_style.py` (`role: "title_style"`). It keeps every visible child of the title group and every visible clipped sibling in the language group.
- Exclude independent decorations (for example the KR icon or a Heartopia script logo) with `--exclude`; export them as separate layers and never punch holes in the title.
- The generator emits `layer.setEffectsVisible` (`visible: false`) for enabled Outer Glow effects plus any `--disable-effect-index` indices (used when a large colored Drop Shadow acts as glow). Keep stroke, inner shadow, bevel and the small dark drop shadow intact.
- Validate the plan with `scripts/validate_title_plan.py` before rendering. Missing visible style children, missing clipped adjustments, leaked excluded layers or still-enabled Outer Glow all fail the check.
- Any Mivo reference image for regenerating a two-line title must be rendered from this complete-style, glow-off raw output, never from a base-only or glowed export.

## MCP versus CLI

- If using PhotoCraft MCP, its allowed roots may reject files in `Downloads` or symlinks outside the workspace. Copy the PSD into the task workspace first, then open it with high-memory approval.
- Keep heavy operations on the CLI path when possible; the CLI is deterministic and easier to record in a plan.
- If the MCP is used, export raw layers into the same `raw/` directory and keep the same `compose_frames.py` pipeline.

## Resolution output

- Render `@2x` layer assets directly from the highest-resolution source layer (PSD 2x raw render, Mivo 2K output) to the target 2x pixel size with a single resampling pass. Never downscale to 1x and then upscale the 1x PNG to 2x—this destroys detail and makes titles/logos look soft.
- PSD layers that need crisp vector edges must be rendered on a 2x PhotoCraft canvas, not merely resized after a 1920×1080 export. Set `render_scale: 2` on PSD passes (main title, Heartopia Logo, KR icon and other decorations) and verify them with the fidelity check below; `render_plan.py` appends `image.imageSize` with `width/height × 2` after visibility/commands. This makes Shape/Smart Object layers (for example `Hearto pia 拷贝`, `图层 1105`) re-rasterize at 2x; a 1x raw export resampled to 2x leaves vector decorations soft even though the file dimensions look like @2x.
- Verify every 2x pass against its 1x reference with `scripts/check_render_fidelity.py --base <1x> --scaled <2x>`. PhotoCraft `image.imageSize` can mis-render multi-path vector masks: on the boss PSD, `矩形 1230 拷贝 2` in the subtitle background gains extra inner strokes at 2x even though the 1x render matches the PSD preview. If the check fails (structural rows/cols), reject 2x for that pass: keep the 1x raw, record `render_2x_rejected: true` and `render_2x_note` in the layer manifest, and let `validate_layers.py` accept the documented exception. Never ship a structurally different 2x render just to satisfy `render_scale >= 2`.
- Record `source_kind`, `render_scale` and `source_size` in the layer manifest. `validate_layers.py` fails PSD layers with `render_scale < 2` unless they carry `render_2x_rejected: true` plus a `render_2x_note`; it also fails any accepted layer whose target @2x size exceeds its source crop.
- If the source is high enough (for example 2K Mivo output), `@3x` is allowed, but keep all languages and layers consistent in the manifest. 
- PhotoCraft cannot invent missing raster detail; if the source layer is low-resolution, record the source limit instead of claiming extra sharpness. AI super-resolution/redraw is a user-approved fallback only.

## Coordinates and output

- Raw renders are full-canvas transparent PNGs (for example 1920x1080), not cropped title images.
- `compose_frames.py` crops by the alpha bounding box.
- `split_vertical.cut_x` is an absolute X coordinate on the full raw canvas, not a coordinate inside the cropped title. Validate it against the alpha bounds.
- Before using a cut, exclude separate decoration layers (for example a handwritten brand script) from the alpha analysis and verify there is a clean empty column at the cut. A gap in only the lower band can still slice tall letters or swashes.
- Check that a flat cut does not slice through a glyph or glow; crop-trimming will not fix a bad cut.

## Warnings and failure checks

- Capture stderr/stdout and surface font or fallback warnings. Missing fonts were reported for `Rounded Mplus1c`, `Kanit`, and `Myriad Pro` in the reference run.
- A zero exit code is not enough: verify the output PNG exists, has visible alpha pixels, and looks correct.
- Do not include hidden checkerboard/glow alternates merely because they exist in the PSD. Inspect visibility and the final preview.
