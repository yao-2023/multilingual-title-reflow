# Figma Handoff and Permission Gate

This skill deliberately does not include an automatic Figma write script. Figma placement is a separate, explicitly authorized action after local generation and review.

## Authorization rule

- Read the exact Figma file and page from the current user message. Authorization does not carry over from an earlier task or from a previous link.
- Only the page explicitly named for this task may be modified. Every other page is read-only, including other homepage pages, component masters, instances, historical versions, design history files, archives, and backup pages. Never edit or delete Figma history/version records.
- Never move an existing component master into another page, swap instances on an unauthorized page, or use a history/backup page as scratch space.
- If the requested result seems to require a change outside the authorized page, stop and ask before doing anything. Do not “fix” it elsewhere and report afterward.
- When the user says “test” or “测试”, operate only inside the page they linked for that test.

## Do not copy the finished Figma design

Generate the mobile title from the supplied source PSD every time. Do not copy an existing component master, instance, or historical frame as a shortcut; future requests will not have a ready-made design to copy.

## Pre-write gate

Before touching Figma, confirm all of the following:

1. The local `compose_frames.py` outputs and `validate_outputs.py` report pass for every requested language.
2. The user has seen the local previews or contact sheet and approved placement.
3. The exact target page link/node is present in the current request.
4. The planned frame dimensions are identical for every language.
5. The main title and subtitle remain separate layers inside each fixed frame; main title/subtitle text has no baked outer glow; every decoration is a tight-alpha independent layer. Decorations were exported separately and never cut out of the main title; the main title/subtitle layers underneath the decoration stay complete (no transparent holes). The main title keeps the complete PSD style stack (texture, Multiply/Overlay, clipped shapes, language-group clipped adjustment), verified by `validate_title_plan.py`; independent decorations were excluded from the title plan. Any Mivo regeneration used a reference rendered from the complete-style, glow-off 2x raw output. The subtitle background contains the reflowed subtitle text with enough height for every line; if it did not fit, it was regenerated with Mivo (banana3) and re-validated. All PSD-derived `@2x` image layers must come from a fidelity-checked PhotoCraft 2x canvas pass (`render_scale: 2`, `source_kind: "psd"`) with `validate_layers.py` confirming `render_scale >= 2` and source pixels >= target 2x; any pass whose 2x render fails `check_render_fidelity.py` must be kept at 1x with `render_2x_rejected: true` and a `render_2x_note` (for example the subtitle background with the `矩形 1230 拷贝 2` vector-mask bug). Never silently resize a 1x raw to `@2x` or ship a structurally different 2x render.
6. `pc-parity-report.json` is `ok: true` for every language (`SKILL.md` step 7): the re-flowed mobile strokes match the PC source, the aspect ratio is unchanged and connected components match.
7. No existing master, instance, or unrelated page needs to be moved or edited.

## Component structure

Decoration test before splitting (two gates): first the stroke-connectivity check — a candidate whose alpha touches/overlaps the letter strokes or completes glyph/punctuation (hats, bats, skull sparkles, sparkles, triangles, bars, ellipses, stroke pieces, commas, apostrophes, the dot over i or under ?) is a stroke deformation and must stay inside `主标题` / `副标题 / 文字`; then the removal test — cover or remove the candidate and check whether the remaining copy still expresses the same meaning and keeps its glyphs complete. Only candidates that pass both gates (free-floating elements such as a standalone candle, a standalone icon/sticker, the Heartopia script logo) may become `标题装饰 / …` layers. The same artwork can contain both a brand name inside the title copy and an additional handwritten brand script: keep the copy, split the extra script. Mivo outputs that bake decorations into the title: independent decorations must be split out or regenerated; stroke deformations must stay with (or be regenerated into) the main title.

On the authorized page only:

- Process every authorized page and every language variant with the same rules. When the user authorizes multiple pages or all languages, do not stop after splitting only the test page or one language.
- Create one component set for the language variants.
- Keep every variant at the same fixed frame size.
- Name variants by language code.
- Keep these child layers separate inside each 750×586 variant, bottom to top:
  - `主标题` — group wrapper (required once the glow is restored, see Glow section); child `主标题 / 图像` — the main title image only, with outer glow stripped (the glow itself stays an editable Figma effect on the group, not baked in).
  - `标题装饰 / <类型>` — one independent layer per decoration, named consistently across language variants: for example `标题装饰 / 鹿`, `标题装饰 / 圣诞棒`, `标题装饰 / 蜡烛 1`, `标题装饰 / Heartopia Logo`, `标题装饰 / 图标`. Use the actual decoration names present in that language.
  - `副标题 / 底` — subtitle background plate/glow/decorations, no text (only when the source actually has a subtitle background; never invent one).
  - `副标题 / 文字` — subtitle text only, with outer glow stripped.
- Only create decoration layers that actually exist for that language; never leave an empty layer.
- Crop each decoration layer to its own tight alpha bbox and place it at its scaled offset inside the fixed frame. Never reuse the main-title or combined-title bounding box for a decoration layer; a full-frame transparent rectangle makes the decoration impossible to select or move independently in Figma.
- When the title was split and re-flowed into stacked lines (split_layers / split_cut), map each decoration with the transform of the line it originally sat on: assign by source alpha x-center against the split boundary, then apply that line's stack offset and the line scale. Scaling by the whole original-title bbox shrinks decorations and drops them onto the glyphs. If the title + decoration union is wider than the `title_max_width` safety box (default 690; read it from the compose config), scale the whole composition down to fit and center it.
- Never split out a candidate that touches/overlaps the letter strokes or completes the glyph/punctuation (hat, bat, skull sparkle, triangle, bar, ellipse, stroke piece, comma, apostrophe, the dot over i or under ?). Those are stroke deformations of the title: keep them inside `主标题` / `副标题 / 文字`. Only free-floating elements that do not touch strokes and whose removal leaves the text intact may become separate `标题装饰 / …` layers.
- Keep all layer rectangles fully inside the fixed variant frame, with non-empty image fills, and verify each layer's geometry against the local manifest.
- Preserve existing variant component IDs, variant names/properties, and the component set position/size when rebuilding children.
- Place new work where the user requested; do not rearrange unrelated existing designs.
- Record the created node IDs and verify the resulting page. If a write fails or looks wrong, stop and report; do not repair it by editing another page.

## Main title outer glow

The main title layer must not bake in the soft outer glow from the PC artwork. A baked glow moves with the raster layer and makes line spacing / line adjustments impossible in Figma.

- First check the PSD layer effects in PhotoCraft. When `Outer Glow` is a separate layer effect (for example on the title group), disable it with `layer.setEffectsVisible` (`index` of the Outer Glow item, `visible:false`) and export; do not alpha-strip in code. If the effect is merged into pixels/smart object and cannot be toggled, stop and ask the user for a decision. Real purple/blue glow is often a large colored `Drop Shadow` (for example index 0/2) rather than `Outer Glow`: disable those indices with `plan_title_style.py --disable-effect-index` while keeping the small dark drop shadow and the bevel.
- Do not use distance-based broad masks that erase glyph edges; check that the main title's bbox matches the solid lettering and that no letter, diacritic, or connected stroke is missing.
- Apply the same cleanup to the subtitle text layer so it stays movable. If the design needs a glow, create it as a separate layer or a Figma effect; never leave it baked into the text raster.
- Audit the resulting layer: validate_layers.py rejects main titles with low-alpha (<64) share >= 25% or solid (>=190) share <= 70%; keep low-alpha well under that and visually inspect every language at full resolution.

## Audit gate

Run a read-only audit after writing and before reporting success. The audit must cover every authorized page and every language variant, not just the test page:

- Re-read all pages; confirm only the authorized page/component set changed, and historical/backup/other pages keep their names and child counts.
- Confirm variant count, IDs, names/properties, and component-set geometry are unchanged; every variant is the same fixed size (for example 750×586).
- Confirm each variant's top-level layer count, names, order, and geometry match the local manifest; every leaf image layer is a non-empty IMAGE fill, tight to its own alpha bbox, and fully inside the frame. `主标题` is a group wrapper (not itself a manifest image layer): its single child `主标题 / 图像` matches the manifest main-title geometry and holds the image fill.
- Confirm main title and subtitle text have no baked outer glow, and every independent decoration (brand logos/scripts, stickers/icons, free-floating candles — not stroke deformations) is an independent layer with language-consistent naming; no `标题装饰 /` layer overlaps or touches the main title ink (validate_layers.py).
- Confirm `pc-parity-report.json` is `ok: true` for every language.
- Confirm every variant has the expected editable DROP_SHADOW glow effects on its `主标题` group — count and all properties (visible, colour, offset, radius, spread, blendMode) match the expected values, and clipsContent is false so the glow is not clipped — including languages where the PSD had the glow disabled but the PC component shows it; no language is missing its glow; keep a post-glow screenshot as evidence.
- Confirm the main title was rendered from a validated `role: "title_style"` plan that retains every visible style layer and clipped adjustment, and that the rendered title matches the PSD texture/gradient/contrast instead of a flattened bottom-layer export.
- Confirm every PSD-derived `@2x` layer was either rendered from a fidelity-checked 2x PhotoCraft canvas (`render_scale >= 2`) or carries an explicit `render_2x_rejected: true` + `render_2x_note` fallback; check the manifest `source_kind`/`render_scale`/`source_size` and the passing layer validation report. Confirm decorative Shape/Smart Object layers such as Heartopia Logo and KR icon passed `check_render_fidelity.py`, and that the subtitle background does not contain extra inner strokes introduced by 2x `image.imageSize`.
- Confirm Mivo-regenerated titles used reference images rendered from the complete-style, glow-off raw output (not base-only or glowed references).
- Confirm decoration layers were independently exported: the main title layer underneath each overlapping decoration remains complete with no punched-out hole, and the subtitle background fully contains the reflowed subtitle text (including two-line subtitles, regenerated with Mivo when the old background height did not fit).
- Confirm the local layer validation report passes the underlay-integrity and subtitle-fit checks before and after handoff; fail the audit if any of these checks fail.
- Confirm every `@2x` asset was generated directly from its source layer at 2x resolution (no 1x→2x upscale). If any layer is still soft because of source limits, flag it; do not silently run AI redraw/upscale without explicit user approval.
- Confirm test pages that were not written in this run are still intact; if a pre-existing manual position differs from an older manifest, record it as a known manual drift instead of silently “fixing” it.
- Save the audit JSON and a post-write screenshot next to the task outputs; fail the handoff if any check fails.

## Stale IDs after rollback

If the Figma file has been rolled back or restored from history, previously observed node IDs may be stale. Re-read the authorized page before any new write; never assume an ID still points to the same node.

## Mivo-regenerated titles

If a language required Mivo regeneration, keep the regenerated title clearly labeled in the local manifest and verify it visually before placing it into the component. Do not present it as an editable PSD text layer.

- Check every Mivo result character-by-character against the source copy (brand names, particles, endings, diacritics, CJK kana/kanji, Thai vowels/tones).
- Reject and re-run Mivo when the copy is wrong (for example JP `ハートビア` instead of `ハートピア`, or `になる` instead of `なろう`); keep the verified PSD version until a correct regeneration is accepted.
- When the Mivo output contains a separate Heartopia logo mark, split it into `标题装饰 / Heartopia Logo` instead of baking it into `主标题`.
- If Mivo bakes an outer glow into the title, strip it from the text layer (or regenerate) before placement; never leave it baked into `主标题`.

## Glow as editable Figma effect

When the PSD glow was turned off for reflow, add it back as an editable Figma effect instead of baking it:

- A Drop Shadow on an image-filled rectangle follows the rectangle bounds, not the image alpha — wrap the main-title image in a group named `主标题` (child `主标题 / 图像`, group at bottom of the variant) and put the `DROP_SHADOW` effect on the group. Keep clipsContent = false on the variant so the glow is not clipped at the frame edge (with clipsContent=false a large glow can extend beyond the 750×586 frame — make sure the spill does not collide with neighbouring variants or surrounding UI).
- Read the PSD `DropShadow` effects (skip the dark crisp shadow already baked into the render). Scale only the spatial values by the title scale: `radius = size * scale`, `offset = distance * scale * (-cos(angle), sin(angle))` with Figma y pointing down (PS angle 115° → offset ≈ (0.423, 0.906) * distance * scale). Colour, opacity, spread and angle are NOT scaled. Follow the PC look: if the PSD has a language glow disabled but the PC component shows it (cn/en/kr in this run), add it anyway; the values and layer count follow the actual PSD DropShadows (this case: a small blue glow + a large purple glow). Figma radius vs Photoshop Size can differ slightly — eyeball the result and adjust.
- Run `scripts/plan_figma_glow_effects.py` (inputs: `--info-json <detail>` or `--psd <file>`, `--manifest <out/manifest.json>`, `--titles lang=layerId`, `--output out/figma-glow-effects.json`) to compute the values, and keep the effects editable (do not flatten); write the expected effect parameters to `out/figma-glow-effects.json` as `{languageCode: [ {type, color, offset, radius, spread, visible, blendMode} ]}` (the path the audit reads), then re-run the audit (group structure, full effect properties incl. showShadowBehindNode default true, clipsContent, post-glow screenshot).

## Glow conversion calibration

Conversion rules (implemented by `scripts/plan_figma_glow_effects.py`):

- `radius = size × scale` (PS DropShadow Size → Figma DROP_SHADOW radius).
- `offset = distance × scale × (-cos(angle), sin(angle))` with Figma y pointing down. PS angle 115° → `(-cos 115°, sin 115°) ≈ (0.423, 0.906)`; angle 0° → `(-1, 0)` (left), angle 90° → `(0, 1)` (down).
- Colour, opacity, spread and angle are **not** scaled. Angle is only used to compute the offset.
- `DropShadow` with `size <= 5` (default `--crisp-max-size`) is the crisp dark edge shadow already baked into the rendered title and is skipped.
- `--respect-enabled` only keeps DropShadows enabled in the PSD; by default all glow DropShadows are emitted because the PC component may show a glow the PSD has switched off (cn/en/kr in the reference case).

### Measured reference values

| Case | PSD source | Title scale | Formula result | Notes |
| --- | --- | --- | --- | --- |
| This skill's reference PSD (small blue glow) | DropShadow size 33, distance 5, angle 115°, spread 0.04, opacity 30% | 0.5 | radius 16.5, offset (1.1, 2.3) | spread 0.04 kept unscaled |
| Same PSD (large purple halo) | DropShadow size 123, distance 5, angle 115°, spread 0, opacity 80% (disabled in PSD, visible in PC) | 0.5 | radius 61.5, offset (1.1, 2.3) | still added because PC shows it |
| Same PSD (crisp dark edge) | DropShadow size 3 | 0.5 | skipped | ≤5px, already baked into the render |
| Sibling annual-review-2026 case (Outer Glow) | OuterGlow size 9, choke 6%, opacity 79%, #FEFDD9 | 0.3867 (592/1531) | radius 3.5 | eyeball-calibrated to Figma radius **2.5** (≈0.7× formula), spread 0, showShadowBehindNode true |

### Typical size ranges (start here, then eyeball)

Derived from the measured cases above; always re-run the formula for a new PSD and calibrate visually.

- Crisp dark edge shadow: PS size ≤5px → skip (baked in).
- Small coloured glow: PS size 20–40px → Figma radius ≈ 8–20px at title scale 0.4–0.6.
- Large coloured halo: PS size 90–140px → Figma radius ≈ 40–70px at title scale 0.5; check the spill beyond the 750×586 frame does not hit neighbouring variants.
- Outer Glow converted to Drop Shadow: Figma radius often needs ~0.7–1.0× the raw formula value (measured 3.5 → 2.5); never transfer PS choke into Figma spread (use spread 0) and keep `showShadowBehindNode: true` to avoid aliasing/mosaic.

### Calibration method

1. Run `plan_figma_glow_effects.py` to get the initial radii/offsets and write `out/figma-glow-effects.json`.
2. Compare the PC component screenshot and the Figma variant screenshot at the same frame size: check the halo reach (how far the colour extends from the glyph edge), softness and opacity.
3. If the Figma halo looks wider/softer than PC, reduce radius toward ~0.7–1.0× the formula value; if it looks too tight, go back up toward the formula value. Keep colour, opacity and spread at their PSD values.
4. If a glow renders as a rectangular band around the bounding box, set `spread` to 0 (spread on an image-filled rectangle follows the rectangle bounds).
5. Record the final calibrated values in `figma-glow-effects.json` and re-run the audit; keep the effect editable and leave a post-glow screenshot as evidence.

Figma writes still require the user's currently authorized page link; calibration never authorizes a write.
