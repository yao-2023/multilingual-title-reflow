#!/usr/bin/env python3
"""Validate composed frames, dimensions, transparency, and manifest integrity."""

import argparse
import json
from pathlib import Path

from PIL import Image


def image_info(path):
    if not path.is_file():
        return None, f"missing file: {path.name}"
    try:
        with Image.open(path) as image:
            return {
                "size": list(image.size),
                "mode": image.mode,
                "has_alpha": "A" in image.getbands(),
            }, None
    except Exception as exc:
        return None, f"cannot open {path.name}: {exc}"


def check_transparent_frame(path, frame_w, frame_h):
    errors = []
    with Image.open(path) as image:
        rgba = image.convert("RGBA")
        if list(rgba.size) != [frame_w, frame_h]:
            errors.append(
                f"frame size {list(rgba.size)} != expected {[frame_w, frame_h]}"
            )
        alpha = rgba.getchannel("A")
        if alpha.getextrema()[0] != 0:
            errors.append("frame has no fully transparent pixels")
        corners = [
            alpha.getpixel((0, 0)),
            alpha.getpixel((frame_w - 1, 0)),
            alpha.getpixel((0, frame_h - 1)),
            alpha.getpixel((frame_w - 1, frame_h - 1)),
        ]
        if any(value != 0 for value in corners):
            errors.append(f"frame corners are not transparent: {corners}")
    return errors


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--spec", required=True, help="Compose spec JSON")
    parser.add_argument("--out", required=True, help="Composed output directory")
    parser.add_argument("--allow-subset", action="store_true", help="Allow a subset of spec languages")
    parser.add_argument("--report", help="Report JSON path (default: <out>/validation-report.json)")
    args = parser.parse_args()

    spec_path = Path(args.spec).expanduser()
    out_dir = Path(args.out).expanduser()
    report_path = (
        Path(args.report).expanduser()
        if args.report
        else out_dir / "validation-report.json"
    )
    with open(spec_path, "r", encoding="utf-8") as handle:
        spec = json.load(handle)
    manifest_path = out_dir / "manifest.json"
    errors = []
    warnings = []

    if not manifest_path.is_file():
        raise SystemExit(f"manifest.json not found in {out_dir}")
    with open(manifest_path, "r", encoding="utf-8") as handle:
        manifest = json.load(handle)

    frame_w = int((spec.get("frame") or {}).get("width", 0))
    frame_h = int((spec.get("frame") or {}).get("height", 0))
    layout = spec.get("layout") or {}
    title_max_w = int(layout.get("title_max_width", 0))
    title_max_h = int(layout.get("title_max_height", 0))
    spec_codes = [item.get("code") for item in spec.get("languages", [])]
    manifest_codes = list((manifest.get("languages") or {}).keys())

    if manifest.get("schema_version") != 1:
        errors.append("manifest schema_version is not 1")
    manifest_frame = manifest.get("frame") or {}
    if [manifest_frame.get("width"), manifest_frame.get("height")] != [frame_w, frame_h]:
        errors.append(
            f"manifest frame {manifest_frame} != spec frame {frame_w}x{frame_h}"
        )
    if not args.allow_subset:
        missing_codes = [code for code in spec_codes if code not in manifest_codes]
        extra_codes = [code for code in manifest_codes if code not in spec_codes]
        if missing_codes:
            errors.append("missing languages: " + ", ".join(map(str, missing_codes)))
        if extra_codes:
            errors.append("unexpected languages: " + ", ".join(map(str, extra_codes)))
    if not manifest_codes:
        errors.append("manifest contains no languages")

    actual_frame_sizes = {}
    language_reports = {}
    for code in manifest_codes:
        entry = manifest["languages"][code]
        lang_errors = []
        title = entry.get("title") or {}
        subtitle = entry.get("subtitle") or {}
        frame = entry.get("frame") or {}

        if [frame.get("width"), frame.get("height")] != [frame_w, frame_h]:
            lang_errors.append("frame metadata size mismatch")
        frame_path = out_dir / str(frame.get("file", ""))
        preview_path = out_dir / str(frame.get("preview", ""))
        frame_info, frame_error = image_info(frame_path)
        if frame_error:
            lang_errors.append(frame_error)
        else:
            actual_frame_sizes[code] = frame_info["size"]
            lang_errors.extend(check_transparent_frame(frame_path, frame_w, frame_h))
        _, preview_error = image_info(preview_path)
        if preview_error:
            lang_errors.append(preview_error)

        for part_name, part, max_w, max_h in (
            ("title", title, title_max_w, title_max_h),
            ("subtitle", subtitle, frame_w, frame_h),
        ):
            if not part:
                lang_errors.append(f"missing {part_name} metadata")
                continue
            x = int(part.get("x", -1))
            y = int(part.get("y", -1))
            width = int(part.get("w", 0))
            height = int(part.get("h", 0))
            if x < 0 or y < 0 or x + width > frame_w or y + height > frame_h:
                lang_errors.append(
                    f"{part_name} bounds out of frame: ({x},{y},{width},{height})"
                )
            if max_w and width > max_w:
                lang_errors.append(f"{part_name} width {width} exceeds limit {max_w}")
            if max_h and height > max_h:
                lang_errors.append(f"{part_name} height {height} exceeds limit {max_h}")
            files = part.get("files") or {}
            png_info, png_error = image_info(out_dir / str(files.get("png", "")))
            if png_error:
                lang_errors.append(f"{part_name}: {png_error}")
            else:
                if not png_info["has_alpha"]:
                    lang_errors.append(f"{part_name} PNG lacks alpha channel")
                if png_info["size"] != [width, height]:
                    lang_errors.append(
                        f"{part_name} PNG size {png_info['size']} != metadata {[width, height]}"
                    )
            png_2x_info, png_2x_error = image_info(
                out_dir / str(files.get("png_2x", ""))
            )
            if png_2x_error:
                lang_errors.append(f"{part_name} @2x: {png_2x_error}")
            else:
                if not png_2x_info["has_alpha"]:
                    lang_errors.append(f"{part_name} @2x PNG lacks alpha channel")
                if png_2x_info["size"] != [width * 2, height * 2]:
                    lang_errors.append(
                        f"{part_name} @2x size {png_2x_info['size']} != {[width * 2, height * 2]}"
                    )
            render_scale = part.get("render_scale")
            if part.get("source_kind") == "psd" and (
                render_scale is None or float(render_scale) < 2
            ):
                lang_errors.append(
                    f"{part_name} PSD render_scale={render_scale!r} is below 2; render a 2x PhotoCraft canvas"
                )
            source_size = part.get("source_size")
            if render_scale is not None and source_size:
                if source_size[0] + 2 < width * 2 or source_size[1] + 2 < height * 2:
                    lang_errors.append(
                        f"{part_name} @2x target {width * 2}x{height * 2} exceeds source {source_size[0]}x{source_size[1]}"
                    )

        title_bottom = int(title.get("y", 0)) + int(title.get("h", 0))
        subtitle_top = int(subtitle.get("y", 0))
        if title_bottom > subtitle_top:
            lang_errors.append(
                f"title bottom {title_bottom} overlaps subtitle top {subtitle_top}"
            )

        language_reports[code] = {"ok": not lang_errors, "errors": lang_errors}
        errors.extend(f"{code}: {item}" for item in lang_errors)

    unique_sizes = {tuple(size) for size in actual_frame_sizes.values()}
    if len(unique_sizes) > 1:
        errors.append(f"frames have inconsistent sizes: {sorted(unique_sizes)}")
    if actual_frame_sizes and any(size != [frame_w, frame_h] for size in actual_frame_sizes.values()):
        errors.append("one or more frames differ from the spec size")

    report = {
        "schema_version": 1,
        "ok": not errors,
        "frame": {"width": frame_w, "height": frame_h},
        "language_count": len(manifest_codes),
        "languages": language_reports,
        "errors": errors,
        "warnings": warnings,
    }
    report_path.parent.mkdir(parents=True, exist_ok=True)
    with open(report_path, "w", encoding="utf-8") as handle:
        json.dump(report, handle, ensure_ascii=False, indent=2)

    if errors:
        print(f"Validation failed with {len(errors)} error(s):")
        for error in errors:
            print(f"  - {error}")
        print(f"Report: {report_path}")
        raise SystemExit(1)
    print(
        f"Validation OK: {len(manifest_codes)} language(s), frame {frame_w}x{frame_h}"
    )
    print(f"Report: {report_path}")


if __name__ == "__main__":
    main()
