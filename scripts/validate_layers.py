#!/usr/bin/env python3
"""Validate layered title outputs (schema_version 2) before Figma handoff."""
import argparse
import json
from pathlib import Path

import numpy as np
from PIL import Image, ImageFilter


def load_alpha(layer, layers_dir):
    path = layers_dir / str(layer.get("file_2x", ""))
    if not path.is_file():
        return None
    return np.array(Image.open(path).convert("RGBA"))[..., 3]


def frame_alpha_canvas(layer, layers_dir, frame_w, frame_h):
    alpha = load_alpha(layer, layers_dir)
    if alpha is None:
        return None
    canvas = np.zeros((frame_h * 2, frame_w * 2), dtype=np.uint8)
    x = int(round(float(layer.get("x", 0)) * 2))
    y = int(round(float(layer.get("y", 0)) * 2))
    target_w = max(1, int(round(float(layer.get("w", 0)) * 2)))
    target_h = max(1, int(round(float(layer.get("h", 0)) * 2)))
    image = Image.fromarray(alpha)
    if image.size != (target_w, target_h):
        image = image.resize((target_w, target_h))
    arr = np.array(image)
    x0, y0 = max(0, x), max(0, y)
    x1, y1 = min(canvas.shape[1], x + arr.shape[1]), min(canvas.shape[0], y + arr.shape[0])
    if x1 > x0 and y1 > y0:
        canvas[y0:y1, x0:x1] = arr[y0 - y:y1 - y, x0 - x:x1 - x]
    return canvas


def _dilate(mask, radius):
    if radius <= 0:
        return mask
    size = radius * 2 + 1
    return np.array(
        Image.fromarray(mask.astype(np.uint8) * 255).filter(ImageFilter.MaxFilter(size))
    ) > 0


def decoration_stroke_errors(main_layer, deco_layer, layers_dir, frame_w, frame_h):
    """Flag split-out decorations that touch/overlap main title ink.

    Per the decoration rule, anything that touches the letter strokes or fills a
    gap inside them is a stroke deformation and must stay inside 主标题. The
    canvas is 2x, so a 2px adjacency tolerance at 1x becomes a 4px radius here.
    Layers marked independent_decoration (source-level alpha check passed) are
    trusted and skipped.
    """
    if deco_layer.get("independent_decoration"):
        return []
    main_canvas = frame_alpha_canvas(main_layer, layers_dir, frame_w, frame_h)
    deco_canvas = frame_alpha_canvas(deco_layer, layers_dir, frame_w, frame_h)
    if main_canvas is None or deco_canvas is None:
        return []
    deco_mask = deco_canvas > 50
    total = int(deco_mask.sum())
    if total == 0:
        return []
    main_mask = main_canvas > 20
    overlap = float((deco_mask & main_mask).sum()) / total
    near = float((deco_mask & _dilate(main_mask, 4)).sum()) / total
    name = deco_layer.get("name", "decoration")
    if overlap >= 0.005:
        return [
            f"{name}: overlaps main title strokes ({overlap:.0%}) - stroke deformation belongs inside 主标题, do not split as a decoration layer"
        ]
    if near >= 0.02:
        return [
            f"{name}: touches main title strokes ({near:.0%}) - if it is a stroke deformation merge it into 主标题; otherwise the underlying main title is incomplete (punched out) and must be restored"
        ]
    return []


def subtitle_fit_errors(text_layer, bg_layer, info, layers_dir):
    errors = []
    if bg_layer is not None and bg_layer.get("name") != "副标题 / 底":
        errors.append(f"{bg_layer.get('slug', 'subtitle-bg')}: subtitle background must be named '副标题 / 底'")
    if text_layer is None or bg_layer is None:
        return errors
    tx, ty, tw, th = [float(text_layer.get(k, 0)) for k in ("x", "y", "w", "h")]
    bx, by, bw, bh = [float(bg_layer.get(k, 0)) for k in ("x", "y", "w", "h")]
    if bx > tx + 0.5 or by > ty + 0.5 or bx + bw < tx + tw - 0.5 or by + bh < ty + th - 0.5:
        errors.append("subtitle background does not contain subtitle text")
    if bg_layer.get("requires_regeneration") or info.get("subtitle_background_requires_regeneration"):
        errors.append("subtitle background requires regeneration with Mivo")
    alpha = load_alpha(text_layer, layers_dir)
    detected_lines = 0
    if alpha is not None:
        rows = (alpha > 40).any(axis=1)
        run = 0
        for value in rows:
            if value:
                run += 1
            else:
                if run >= 8:
                    detected_lines += 1
                run = 0
        if run >= 8:
            detected_lines += 1
    declared_lines = int(info.get("subtitle_lines", 0) or 0)
    lines = max(detected_lines, declared_lines)
    if lines >= 2 and bh < th * 1.15:
        errors.append(
            f"subtitle background height too tight for {lines}-line subtitle (bg={bh:g}, text={th:g}); regenerate with Mivo"
        )
    return errors


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--manifest", required=True, help="Layered manifest JSON")
    parser.add_argument("--layers-dir", help="Directory containing layer PNGs (default: manifest directory)")
    parser.add_argument("--report", help="Report JSON path (default: <manifest dir>/layers-validation-report.json)")
    args = parser.parse_args()

    manifest_path = Path(args.manifest).expanduser()
    manifest = json.loads(manifest_path.read_text())
    layers_dir = Path(args.layers_dir).expanduser() if args.layers_dir else manifest_path.parent
    report_path = Path(args.report).expanduser() if args.report else manifest_path.parent / "layers-validation-report.json"

    frame = manifest.get("frame") or {}
    frame_w, frame_h = int(frame.get("width", 0)), int(frame.get("height", 0))
    errors = []
    if frame_w <= 0 or frame_h <= 0:
        errors.append("manifest frame size is missing or invalid")
    languages = manifest.get("languages") or {}
    if not languages:
        errors.append("manifest contains no languages")

    language_reports = {}
    for code, info in languages.items():
        lang_errors = []
        layers = info.get("layers") or []
        if not layers:
            lang_errors.append("no layers")
        names = [layer.get("name") for layer in layers]
        if len(names) != len(set(names)):
            lang_errors.append("duplicate layer names")
        if "主标题" not in names:
            lang_errors.append("missing 主标题")
        if "副标题 / 文字" not in names:
            lang_errors.append("missing 副标题 / 文字")
        for layer in layers:
            slug = layer.get("slug", "?")
            name = layer.get("name", "?")
            is_text = layer.get("kind") == "text"
            x, y, w, h = [float(layer.get(key, 0)) for key in ("x", "y", "w", "h")]
            if x < -0.01 or y < -0.01 or x + w > frame_w + 0.01 or y + h > frame_h + 0.01:
                lang_errors.append(f"{slug}: out of frame ({x},{y},{w},{h})")
            if not str(name).startswith(("主标题", "标题装饰 /", "副标题 /")):
                lang_errors.append(f"{slug}: unexpected layer name {name!r}")
            if is_text:
                if not layer.get("text_content"):
                    lang_errors.append(f"{slug}: text layer missing text_content")
                if not layer.get("figma_font_family"):
                    lang_errors.append(f"{slug}: text layer missing figma_font_family")
                if float(layer.get("font_size", 0) or 0) <= 0:
                    lang_errors.append(f"{slug}: text layer missing font_size")
                continue
            for key in ("file", "file_2x"):
                path = layers_dir / str(layer.get(key, ""))
                if not path.is_file():
                    lang_errors.append(f"{slug}: missing {key} {path.name}")
            path_2x = layers_dir / str(layer.get("file_2x", ""))
            if path_2x.is_file():
                arr = np.array(Image.open(path_2x).convert("RGBA"))
                alpha = arr[..., 3]
                if alpha.max() == 0:
                    lang_errors.append(f"{slug}: empty layer")
                bbox = Image.fromarray(alpha).getbbox()
                if bbox != (0, 0, arr.shape[1], arr.shape[0]):
                    lang_errors.append(f"{slug}: not tight to alpha bbox {bbox}")
                if abs(arr.shape[1] - round(w * 2)) > 2 or abs(arr.shape[0] - round(h * 2)) > 2:
                    lang_errors.append(
                        f"{slug}: @2x size {arr.shape[1]}x{arr.shape[0]} != {round(w * 2)}x{round(h * 2)}"
                    )
                source_kind = layer.get("source_kind")
                render_scale = layer.get("render_scale")
                rejected = bool(layer.get("render_2x_rejected")) and bool(
                    layer.get("render_2x_note")
                )
                if source_kind == "psd":
                    if (render_scale is None or float(render_scale) < 2) and not rejected:
                        lang_errors.append(
                            f"{slug}: PSD layer render_scale={render_scale!r} is below 2; render a 2x PhotoCraft canvas instead of resampling 1x (or record render_2x_rejected + note)"
                        )
                source_size = layer.get("source_size")
                if source_size is not None and not rejected:
                    try:
                        sw, sh = float(source_size[0]), float(source_size[1])
                    except (TypeError, ValueError, IndexError):
                        lang_errors.append(f"{slug}: source_size must be [width, height]")
                    else:
                        if sw + 2 < round(w * 2) or sh + 2 < round(h * 2):
                            lang_errors.append(
                                f"{slug}: @2x target {round(w * 2)}x{round(h * 2)} exceeds source {sw:g}x{sh:g}; would upscale"
                            )
                if slug == "main-title":
                    nonzero = int((alpha > 0).sum())
                    low = float(((alpha > 0) & (alpha < 64)).sum()) / max(1, nonzero)
                    solid = float((alpha >= 190).sum()) / max(1, nonzero)
                    if low >= 0.25 or solid <= 0.70:
                        lang_errors.append(
                            f"main-title: outer glow not stripped (low={low:.3f}, solid={solid:.3f})"
                        )
        layers_by_name = {layer.get("name"): layer for layer in layers}
        main_layer = layers_by_name.get("主标题")
        if main_layer is not None:
            for layer in layers:
                if str(layer.get("name", "")).startswith("标题装饰 /"):
                    lang_errors.extend(
                        decoration_stroke_errors(main_layer, layer, layers_dir, frame_w, frame_h)
                    )
        subtitle_bg = layers_by_name.get("副标题 / 底")
        if subtitle_bg is None:
            subtitle_bg = layers_by_name.get("副标题底")
        lang_errors.extend(
            subtitle_fit_errors(layers_by_name.get("副标题 / 文字"), subtitle_bg, info, layers_dir)
        )
        language_reports[code] = {
            "ok": not lang_errors,
            "layer_count": len(layers),
            "errors": lang_errors,
        }
        errors.extend(f"{code}: {error}" for error in lang_errors)

    report = {
        "schema_version": 1,
        "manifest": str(manifest_path),
        "frame": frame,
        "language_count": len(languages),
        "ok": not errors,
        "errors": errors,
        "languages": language_reports,
    }
    report_path.write_text(json.dumps(report, ensure_ascii=False, indent=2))
    print(json.dumps({"ok": report["ok"], "languages": len(languages), "errors": errors}, ensure_ascii=False, indent=1))
    raise SystemExit(0 if report["ok"] else 1)


if __name__ == "__main__":
    main()

