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

On the authorized page only:

- Create one component set for the language variants.
- Keep every variant at the same fixed frame size.
- Name variants by language code and keep main title/subtitle as distinct child layers.
- Place new work where the user requested; do not rearrange unrelated existing designs.
- Record the created node IDs and verify the resulting page. If a write fails or looks wrong, stop and report; do not repair it by editing another page.

## Stale IDs after rollback

If the Figma file has been rolled back or restored from history, previously observed node IDs may be stale. Re-read the authorized page before any new write; never assume an ID still points to the same node.

## Mivo-regenerated titles

If a language required Mivo regeneration, keep the regenerated title clearly labeled in the local manifest and verify it visually before placing it into the component. Do not present it as an editable PSD text layer.
