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
5. The main title and subtitle remain separate layers inside each fixed frame.
6. No existing master, instance, or unrelated page needs to be moved or edited.

## Component structure

Decoration test before splitting: a decoration is an image or text element that can be removed without changing the meaning of the main title or subtitle; it exists only for visual richness. Cover or remove the candidate and check whether the remaining copy still expresses the same meaning. If yes, split it into its own layer. If removing it changes the wording or meaning, it is main/subtitle copy and must stay. The same artwork can contain both a brand name inside the title copy and an additional handwritten brand script: keep the copy, split the extra script. Mivo outputs that bake decorations into the title must be split or regenerated before handoff.

On the authorized page only:

- Create one component set for the language variants.
- Keep every variant at the same fixed frame size.
- Name variants by language code.
- Keep these child layers separate inside each 750×586 variant, bottom to top:
  - `主标题` — main title artwork only.
  - `标题装饰 / 星点纹理` — clipped sparkle/glow/texture overlay when it contributes visible pixels.
  - `标题装饰 / 图标` — separate icon/smart object inside the title (for example KR `图层 1105`).
  - `标题装饰 / Heartopia Logo` — decorative brand logo/script, separated from the title.
  - `副标题 / 底` — subtitle background plate/glow/decorations, no text.
  - `副标题 / 文字` — subtitle text only.
- Only create decoration layers that actually exist for that language; never leave an empty layer.
- Crop each decoration layer to its own tight alpha bbox and place it at its scaled offset inside the fixed frame. Never reuse the main-title or combined-title bounding box for a decoration layer; a full-frame transparent rectangle makes the decoration impossible to select or move independently in Figma.
- Keep all layer rectangles fully inside the fixed variant frame, with non-empty image fills, and verify each layer's geometry against the local manifest.
- Place new work where the user requested; do not rearrange unrelated existing designs.
- Record the created node IDs and verify the resulting page. If a write fails or looks wrong, stop and report; do not repair it by editing another page.

## Stale IDs after rollback

If the Figma file has been rolled back or restored from history, previously observed node IDs may be stale. Re-read the authorized page before any new write; never assume an ID still points to the same node.

## Mivo-regenerated titles

If a language required Mivo regeneration, keep the regenerated title clearly labeled in the local manifest and verify it visually before placing it into the component. Do not present it as an editable PSD text layer.

- Check every Mivo result character-by-character against the source copy (brand names, particles, endings, diacritics, CJK kana/kanji, Thai vowels/tones).
- Reject and re-run Mivo when the copy is wrong (for example JP `ハートビア` instead of `ハートピア`, or `になる` instead of `なろう`); keep the verified PSD version until a correct regeneration is accepted.
- When the Mivo output contains a separate Heartopia logo mark, split it into `标题装饰 / Heartopia Logo` instead of baking it into `主标题`.
