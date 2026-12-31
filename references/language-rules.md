# Language and Line-Break Rules

These rules are starting points, not a substitute for looking at the rendered result. The breaks below were visually checked on the 2026 Christmas PSD at a 750x586 prototype frame; re-check them whenever copy, font, frame size, or language set changes.

## Required pipeline order

1. From the source PSD, export separate layers first: decorations, main title, subtitle text, subtitle background. Decorations are free-floating images/text that can be removed without changing the meaning or glyph completeness AND do not touch the letter strokes (Heartopia script logo, free-floating icons/candles). Stroke-connected pieces (hats, bats, skull sparkles, sparkles, triangles, bars, ellipses, stroke pieces, commas, apostrophes, the dot over i / under ?) are stroke deformations and stay inside the main title. For the main title, generate a `role: "title_style"` plan with `scripts/plan_title_style.py` that keeps every visible child of the title group (texture, Multiply/Overlay Pixels, clipped shapes, group children) and every visible clipped Adjustment sibling inside the language group; exclude independent decorations with `--exclude`. Set `render_scale: 2` on PSD passes so Shape/Smart Object layers re-rasterize on a 2x PhotoCraft canvas instead of being resized from a 1x raw, and run `scripts/check_render_fidelity.py` against a 1x reference; if 2x introduces structural changes (for example the subtitle background's `矩形 1230 拷贝 2` vector-mask bug adds inner strokes), keep 1x for that pass and record `render_2x_rejected: true` + note. Validate the title plan with `scripts/validate_title_plan.py`. Never erase/punch a decoration-shaped hole from the main or subtitle layer underneath; the underlying layer must stay complete.
2. Disable outer glow with PhotoCraft `layer.setEffectsVisible` on the title/subtitle layer effects (turn off Outer Glow); `plan_title_style.py` emits this command for every enabled Outer Glow on retained layers; a large colored Drop Shadow that acts as glow can be hidden with `--disable-effect-index`. Do not alpha-strip in code if the effect exists. Ask the user if the source has merged/flattened glow.
3. Reflow the main title by the language rules below; when a title is connected script/flat raster/missing font with no clean cut, regenerate a two-line main title with Mivo (`banana3`) using a reference rendered from the complete-style, glow-off 2x raw output, and validate copy and glyphs.
4. Decide whether the subtitle is too long for one line; if so, reflow it by the language rules (Thai word segmentation, no split words, no orphan single word). Keep subtitle text and subtitle background as separate layers.
5. Verify the subtitle background still fits the reflowed subtitle height with its original padding. If it does not fit, regenerate the subtitle background with Mivo (`banana3`) and re-check.
6. Compose into the same fixed-size frame per language and validate local outputs; run `scripts/check_pc_parity.py` for every language until `pc-parity-report.json` is `ok: true`.
7. Assemble in the authorized Figma page only (all authorized pages/languages, same layer naming); run the post-write cross-page audit.
8. Restore the glow as an editable Figma `DROP_SHADOW` on the `主标题` group using `scripts/plan_figma_glow_effects.py`; keep `clipsContent=false` and effects editable.
9. Recheck every variant against the PC appearance after placement (glow layers, editable effects, group/image structure, pixel audit) before delivery.

Full numbered workflow: see `SKILL.md` steps 1–10.

## Universal rules

- Main title first: split at a semantic phrase boundary, never inside a word, and keep diacritics attached to their base letter.
- Do not preserve a PC one-line break by shrinking text until it becomes tiny. Use the available frame and make the title readable.
- Mobile titles must be reflowed into multiple lines by default. If a Latin title is a connected script or flat raster with no clean cut, regenerate it as a two-line title with Mivo (banana3) instead of leaving it single-line.
- Keep main title (including any stroke deformations), independent decorations (brand logo, free-floating icons/candles), subtitle text and subtitle background as separate layers.
- Disable outer glow through PhotoCraft layer effects (`layer.setEffectsVisible`, turning off the `Outer Glow` item; or, when the visible glow is a large colored Drop Shadow, pass its indices to plan_title_style.py --disable-effect-index) before exporting the main title and subtitle text; do not alpha-strip in code when the effect exists as a separate layer style. Only when the source has the glow merged into pixels/smart object, stop and ask the user to decide. Keep the solid glyph edge/stroke/3D side and a 1px anti-aliased edge. If glow is wanted, make it a separate layer or Figma effect.
- Apply the same decoration split and naming to every authorized page and every language variant; do not stop at the test page or one language.
- Keep punctuation with the adjacent word. Avoid a one-word orphan line unless the design intentionally uses it.
- All languages must use the same fixed frame size. Never make a larger frame for one language.
- Keep main title and subtitle as separate layers inside the frame.
- For flat raster artwork, cut only at a visible gap between glyphs. A cut through a connected glyph or combining mark is a failure even if the code runs.
- For Thai, Japanese, Korean, and other scripts where naive slicing fails, verify at full resolution; when uncertain, keep one line.

## Line-break semantic review (mandatory gate)

- **Punctuation rule**: when the title copy contains punctuation (`,` `，` `:` `：` `;` `；` `!` `！` `?` `？` `.` `。` `、` `…`), the line break must fall **after that punctuation** — e.g. PT `Ao lado dos pôneis, / brilhe em dobro` (never `…pôneis, brilhe / em dobro`), FR `Avec les poneys, / brillons de concert`, ES `En compañía de las ponis: / Brillo compartido`.
- **No punctuation**: break at a sentence / phrase / word-group boundary; never split a word, a compound, or a phrase such as article/preposition + object (the documented EN exception: an article may end line 1, e.g. `Ring in the / New Year`).
- **Per-language semantic review**: after cutting, render the mobile title and look at each language's actual rendered lines; confirm the break sits at the reviewed boundary. Do not trust cut coordinates alone (a gap index can be one word off: `find_title_cuts.py` lists gaps left→right and the gap after a comma is not always the widest one).
- **Review record**: write `line-break-review.json` with one entry per language: `title_copy`, `lines` (the rendered lines), `break_kind` (`punctuation|sentence|phrase|word_group|single_line`), `cut_x` (same source-pixel space as the manifest `title.cut_x`), optional `cut_x_1x`, `rationale`, `ok: true`, optional `evidence` (reviewed preview image paths).
- **Gate**: `scripts/check_line_break_review.py --review task/line-break-review.json --manifest task/out-layers/manifest.json --report task/line-break-review-report.json` must be `ok: true` before composing into the frame / writing Figma. The script fails when the copy has mid punctuation but no line ends with punctuation, when `lines` do not join back to `title_copy`, when the reviewed `cut_x` differs from the shipped split cut, or when a language has no review entry.

## Verified break plan

| Language | Main title | Subtitle | Method / known pitfall |
| --- | --- | --- | --- |
| ES | `Campanas` / `de Año Nuevo.` | `·Celebra el Carnaval` / `de los deseos invernales en Heartopia·` | Letter/word groups reflowed in PhotoCraft; keep `de Año Nuevo` together. |
| EN | `Ring in the` / `New Year` | `·Celebrate Wintertide` / `Wishes in Heartopia·` | Keep `New Year` together; article may end line 1. |
| ID | `Sambut Tahun Baru` / `dengan Meriah.` | `·Rayakan Harapan` / `Musim Dingin di Heartopia·` | Keep `Tahun Baru` and `dengan Meriah` intact. |
| PT | `Celebre a Chegada` / `do Ano Novo!` | `·Viva a Magia dos Desejos` / `de Inverno em Heartopia!·` | Keep prepositional phrase with `Ano Novo`. |
| DE | `Neujahrs` / `geläut` | `·Feiere das Winterfestival` / `zusammen in Heartopia·` | Compound split is intentional for this artwork; if copy changes, reconsider hyphenation instead of blindly copying this split. |
| RU | `Новогодний` / `Звон` | `·Загадай зимнее желание` / `в Городке·` | Never split Cyrillic words; keep `в Городке` together. |
| CN | `钟声迎新岁` (single line) | `·在小镇 共赴冬愿嘉年华·` | Connected glyph artwork; do not slice characters. Changing the title requires regeneration. |
| TC | `鐘聲迎新歲` (single line) | `·在小鎮 共赴冬願嘉年華·` | Same connected-glyph constraint as CN. |
| JP | `鐘の音と` / `ともに新年へ` | `·ハートピアで冬の願い` / `カーニバルを楽しもう·` | Flat cut at x≈838. Do not cut at x≈939, which splits `ともに`. Inspect missing-font fallback. |
| KR | `새해를` / `알리는 종소리.` | `·두근두근타운과 함께하는` / `겨울의 소원 카니발·` | Flat cut at x≈770. Keep particles with the preceding word. |
| TH | `เสียงระฆังต้อนรับปีใหม่` (single line) | `· ร่วมฉลองคาร์นิวัลฤดูหนาว` / `ด้วยกันใน Heartopia ·` | Cuts at x≈731 or x≈1064 split `ต้อนรับ`; do not force two lines. Inspect missing-font fallback. |
| FR | `Célébrons` / `la nouvelle année` | `·Fêtons le Carnaval` / `des vœux d'hiver à Heartopia·` | Flat cut at x≈801. Original subtitle used an overlay shape for `œ`; retyping Unicode `œ` worked in the prototype but must be rechecked. |

## Script-specific notes

### Subtitle wrapping and background fit

- Check whether the subtitle fits on one line at the target frame width before wrapping. If it needs two lines, break at a semantic phrase boundary using that language's rules; never break inside a word or leave a one-word orphan line unless the design calls for it.
- The subtitle background is a separate layer. After wrapping, its height must still fully contain the subtitle text with the original padding. If the background is too short or too narrow, regenerate it with Mivo (`banana3`) instead of scaling/cramming the text into the old background.

### Thai

Thai does not use spaces between words. Do not split by character count. If a new Thai copy must wrap, segment words first (for example with a Thai word segmenter) and keep vowel/tone marks with their base cluster; otherwise keep one line and fit it proportionally.

### Japanese

Prefer phrase boundaries over equal-width splitting. Keep okurigana and particles attached to the word they belong to. On this PSD, `ともに` was split by a candidate cut at x≈939; x≈838 worked.

### Korean

Keep particles with the preceding word. Check that a flat cut does not pass through a syllable or decorative glow. `새해를 / 알리는 종소리.` is the checked break for this artwork. If the PSD has a standalone icon (for example `组2/4 图层 1105` in the boss PSD), treat it as a decoration: exclude it from the title style plan with `--exclude` and export it as its own `标题装饰 / 图标` layer.

### French

Keep `œ` as a single Unicode character when editing text, and verify the font renders it rather than dropping it. Do not rely on a separate overlay shape unless the source layer stack explicitly requires it.

### Chinese and Japanese connected artwork

If the main title is a flattened smart object or connected shape, a clean character split may be impossible. Keep it single-line when possible. If the user requires a keyword change, mark it as a regeneration task rather than pretending it is editable text.

### Connected script / swash titles

Stylized Latin, Cyrillic, and CJK titles may have long swashes connecting words. A visible space in the lower half is not proof of a clean vertical cut: tall letters, descenders, or a separate handwritten brand script can cross the cut line.

- Exclude separate decoration bboxes (for example a `Heartopia` script) from the alpha analysis.
- Render the Mivo reference from the complete-style title plan on a 2x canvas with Outer Glow disabled (plus any large colored Drop Shadow acting as glow hidden via `--disable-effect-index`); a base-only, 1x-resampled or flattened reference loses texture/gradient/edge detail and produces a mismatched regeneration.
- Check the full title alpha column at the proposed cut; require a contiguous empty column run wide enough for the split.
- An empty column is not automatically a word boundary; map the candidate cut back to the actual title copy before using it.
- If no clean gap exists, regenerate it with Mivo as a two-line title (banana3) and verify the copy. Do not slice through connected glyphs just to force two lines, and do not silently leave Latin titles single-line.
- Always separate a decorative brand logo/script from the title artwork and split subtitle text from its background.
- A title that is technically a `Type` layer is not safely editable if its font is missing and the fallback changes width or shape.

## Editable-title escalation with Mivo

Use Mivo when the main title cannot be safely produced from the PSD: flat raster, missing font, connected swashes without a clean split, or a copy change that cannot be done with PSD text or movable letter layers.

1. Mark the language as `requires_regeneration` in the plan notes.
2. Invoke Mivo automatically; do not stop to ask for permission solely because regeneration is needed. Default to the `banana3` model unless the user specifies another model.
3. Supply the source title image, exact copy and intended line break, target frame/safe area, and style references (colors, bevel/glow, stroke, decorations). Ask for a transparent title image.
4. Inspect the generated title at full size for spelling, diacritics, line breaks, glyph integrity, and effect consistency.
5. Only after manual acceptance compose it into the fixed frame. A Mivo result is a reviewed replacement, not deterministic source-layer editability.

## Font warnings

The prototype run reported missing `Rounded Mplus1c`, `Kanit`, and `Myriad Pro` fonts. A successful PNG export does not prove the intended font was used. Check the render and explicitly flag substitution risk, especially for JP and TH, until the required fonts are installed or the substitution is approved.
