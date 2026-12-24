#!/usr/bin/env python3
"""Compose raw title/subtitle PNGs into fixed-size mobile frames."""

import argparse
import json
import math
import re
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont


def parse_color(value):
    text = str(value or "#182034").strip().lstrip("#")
    if len(text) == 3:
        text = "".join(char * 2 for char in text)
    if not re.fullmatch(r"[0-9a-fA-F]{6}", text):
        raise SystemExit(f"Invalid preview_background color: {value!r}")
    return tuple(int(text[index : index + 2], 16) for index in (0, 2, 4))


def safe_child(base_dir, relative_name):
    path = Path(relative_name)
    if path.is_absolute() or ".." in path.parts:
        raise SystemExit(f"Path must stay inside raw-dir: {relative_name}")
    resolved_base = base_dir.resolve()
    resolved = (base_dir / path).resolve()
    if resolved_base != resolved and resolved_base not in resolved.parents:
        raise SystemExit(f"Path escapes raw-dir: {relative_name}")
    return base_dir / path


def load_spec(path, raw_dir):
    with open(path, "r", encoding="utf-8") as handle:
        spec = json.load(handle)
    if spec.get("schema_version") != 1:
        raise SystemExit("compose spec must set schema_version to 1")
    frame = spec.get("frame") or {}
    layout = spec.get("layout") or {}
    try:
        frame_w = int(frame["width"])
        frame_h = int(frame["height"])
        title_max_w = int(layout["title_max_width"])
        title_max_h = int(layout["title_max_height"])
        subtitle_scale = float(layout["subtitle_scale"])
        gap = int(layout["gap"])
    except (KeyError, TypeError, ValueError) as exc:
        raise SystemExit(f"Invalid frame/layout config: {exc}")
    if frame_w <= 0 or frame_h <= 0:
        raise SystemExit("frame dimensions must be positive")
    if not (0 < title_max_w <= frame_w and 0 < title_max_h <= frame_h):
        raise SystemExit("title limits must fit inside the frame")
    if subtitle_scale <= 0 or gap < 0:
        raise SystemExit("subtitle_scale must be positive and gap non-negative")

    split_line_gap = int(layout.get("split_line_gap", 24))
    preview_background = parse_color(layout.get("preview_background", "#182034"))
    languages = spec.get("languages")
    if not isinstance(languages, list) or not languages:
        raise SystemExit("compose spec must contain a non-empty languages list")

    seen = set()
    parsed = []
    for item in languages:
        if not isinstance(item, dict):
            raise SystemExit("Each language entry must be an object")
        code = item.get("code")
        if not isinstance(code, str) or not re.fullmatch(r"[a-zA-Z0-9_-]+", code):
            raise SystemExit(f"Invalid language code: {code!r}")
        if code in seen:
            raise SystemExit(f"Duplicate language code: {code}")
        seen.add(code)
        title = item.get("title") or {}
        subtitle = item.get("subtitle") or {}
        title_source = title.get("source")
        subtitle_source = subtitle.get("source")
        if not title_source or not subtitle_source:
            raise SystemExit(f"{code}: title.source and subtitle.source are required")
        safe_child(raw_dir, title_source)
        safe_child(raw_dir, subtitle_source)
        mode = title.get("mode", "as_is")
        if mode not in ("as_is", "split_vertical"):
            raise SystemExit(f"{code}: unsupported title mode {mode!r}")
        cut_x = title.get("cut_x")
        if mode == "split_vertical" and cut_x is None:
            raise SystemExit(f"{code}: split_vertical requires cut_x")
        line_gap = int(title.get("line_gap", split_line_gap))
        title_render_scale = title.get("render_scale")
        subtitle_render_scale = subtitle.get("render_scale")
        for label, value in (
            ("title", title_render_scale),
            ("subtitle", subtitle_render_scale),
        ):
            if value is not None and (
                isinstance(value, bool)
                or not isinstance(value, int)
                or not 1 <= value <= 4
            ):
                raise SystemExit(
                    f"{code}: {label}.render_scale must be an integer from 1 to 4"
                )
        parsed.append(
            {
                "code": code,
                "title_source": title_source,
                "title_mode": mode,
                "cut_x": cut_x,
                "line_gap": line_gap,
                "subtitle_source": subtitle_source,
                "title_render_scale": title_render_scale,
                "subtitle_render_scale": subtitle_render_scale,
            }
        )

    return {
        "frame_w": frame_w,
        "frame_h": frame_h,
        "title_max_w": title_max_w,
        "title_max_h": title_max_h,
        "subtitle_scale": subtitle_scale,
        "gap": gap,
        "preview_background": preview_background,
        "languages": parsed,
    }


def crop_alpha(image):
    rgba = image.convert("RGBA")
    bbox = rgba.getchannel("A").getbbox()
    if bbox is None:
        raise SystemExit("Image has no visible pixels")
    return rgba.crop(bbox), bbox


def split_vertical(image, cut_x, line_gap):
    rgba = image.convert("RGBA")
    bbox = rgba.getchannel("A").getbbox()
    if bbox is None:
        raise SystemExit("Title image has no visible pixels")
    x0, y0, x1, y1 = bbox
    cut = int(round(float(cut_x)))
    if not (x0 < cut < x1):
        raise SystemExit(
            f"cut_x {cut} must be inside title alpha bounds {list(bbox)}"
        )
    left = rgba.crop((x0, y0, cut, y1))
    right = rgba.crop((cut, y0, x1, y1))
    left_bbox = left.getchannel("A").getbbox()
    right_bbox = right.getchannel("A").getbbox()
    if left_bbox is None or right_bbox is None:
        raise SystemExit(f"cut_x {cut} leaves one side empty")
    left = left.crop(left_bbox)
    right = right.crop(right_bbox)
    width = max(left.width, right.width)
    height = left.height + line_gap + right.height
    canvas = Image.new("RGBA", (width, height), (0, 0, 0, 0))
    canvas.alpha_composite(left, ((width - left.width) // 2, 0))
    canvas.alpha_composite(
        right, ((width - right.width) // 2, left.height + line_gap)
    )
    trimmed, _ = crop_alpha(canvas)
    return trimmed, bbox


def resize_to_fit(image, max_w, max_h):
    scale = min(max_w / image.width, max_h / image.height)
    width = min(max_w, max(1, int(round(image.width * scale))))
    height = min(max_h, max(1, int(round(image.height * scale))))
    return (
        image.resize((width, height), Image.Resampling.LANCZOS),
        width,
        height,
        min(width / image.width, height / image.height),
    )


def make_preview(frame, background):
    preview = Image.new("RGB", frame.size, background)
    preview.paste(frame, (0, 0), frame)
    return preview


def build_contact_sheet(preview_paths, codes, frame_w, frame_h, out_path):
    count = len(preview_paths)
    if count == 0:
        return
    columns = min(4, count)
    rows = int(math.ceil(count / columns))
    thumb_w = 375
    thumb_h = max(1, int(round(thumb_w * frame_h / frame_w)))
    header_h = 24
    padding = 12
    sheet_w = columns * (thumb_w + padding) + padding
    sheet_h = rows * (thumb_h + header_h + padding) + padding
    sheet = Image.new("RGB", (sheet_w, sheet_h), (15, 23, 42))
    draw = ImageDraw.Draw(sheet)
    font = ImageFont.load_default()

    for index, (preview_path, code) in enumerate(zip(preview_paths, codes)):
        col = index % columns
        row = index // columns
        x = padding + col * (thumb_w + padding)
        y = padding + row * (thumb_h + header_h + padding)
        draw.text((x + 2, y + 5), code, fill=(226, 232, 240), font=font)
        with Image.open(preview_path) as preview:
            thumb = preview.convert("RGB").resize(
                (thumb_w, thumb_h), Image.Resampling.LANCZOS
            )
        sheet.paste(thumb, (x, y + header_h))
    sheet.save(out_path, quality=90)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--spec", required=True, help="Compose spec JSON")
    parser.add_argument("--raw-dir", required=True, help="Directory with raw PNGs")
    parser.add_argument("--out", required=True, help="Output directory")
    parser.add_argument("--langs", help="Comma-separated language subset")
    parser.add_argument("--no-contact-sheet", action="store_true")
    args = parser.parse_args()

    raw_dir = Path(args.raw_dir).expanduser()
    out_dir = Path(args.out).expanduser()
    out_dir.mkdir(parents=True, exist_ok=True)
    config = load_spec(args.spec, raw_dir)

    languages = config["languages"]
    if args.langs:
        selected = [item.strip() for item in args.langs.split(",") if item.strip()]
        known = {item["code"] for item in languages}
        missing = [item for item in selected if item not in known]
        if missing:
            raise SystemExit("Unknown language(s): " + ", ".join(missing))
        languages = [item for item in languages if item["code"] in selected]

    frame_w = config["frame_w"]
    frame_h = config["frame_h"]
    manifest = {
        "schema_version": 1,
        "frame": {"width": frame_w, "height": frame_h},
        "layout": {
            "title_max_width": config["title_max_w"],
            "title_max_height": config["title_max_h"],
            "subtitle_scale": config["subtitle_scale"],
            "gap": config["gap"],
        },
        "languages": {},
    }
    preview_paths = []
    preview_codes = []

    for item in languages:
        code = item["code"]
        title_path = raw_dir / item["title_source"]
        subtitle_path = raw_dir / item["subtitle_source"]
        if not title_path.is_file():
            raise SystemExit(f"{code}: title source not found: {title_path}")
        if not subtitle_path.is_file():
            raise SystemExit(f"{code}: subtitle source not found: {subtitle_path}")

        with Image.open(title_path) as title_image:
            if item["title_mode"] == "split_vertical":
                title, raw_bbox = split_vertical(
                    title_image, item["cut_x"], item["line_gap"]
                )
            else:
                title, raw_bbox = crop_alpha(title_image)
        with Image.open(subtitle_path) as subtitle_image:
            subtitle, subtitle_bbox = crop_alpha(subtitle_image)

        title_fit, title_w, title_h, title_scale = resize_to_fit(
            title, config["title_max_w"], config["title_max_h"]
        )
        subtitle_w = max(1, int(round(subtitle.width * config["subtitle_scale"])))
        subtitle_h = max(1, int(round(subtitle.height * config["subtitle_scale"])))
        if subtitle_w > frame_w:
            raise SystemExit(
                f"{code}: subtitle width {subtitle_w} exceeds frame width {frame_w}"
            )
        subtitle_fit = subtitle.resize(
            (subtitle_w, subtitle_h), Image.Resampling.LANCZOS
        )

        total_h = title_h + config["gap"] + subtitle_h
        if total_h > frame_h:
            raise SystemExit(
                f"{code}: content height {total_h} exceeds frame height {frame_h}; "
                "adjust title limits or subtitle scale"
            )
        top = (frame_h - total_h) // 2
        title_x = (frame_w - title_w) // 2
        subtitle_x = (frame_w - subtitle_w) // 2
        subtitle_y = top + title_h + config["gap"]

        frame = Image.new("RGBA", (frame_w, frame_h), (0, 0, 0, 0))
        frame.alpha_composite(title_fit, (title_x, top))
        frame.alpha_composite(subtitle_fit, (subtitle_x, subtitle_y))

        title_file = f"{code}-main-title.png"
        title_2x_file = f"{code}-main-title@2x.png"
        subtitle_file = f"{code}-subtitle.png"
        subtitle_2x_file = f"{code}-subtitle@2x.png"
        frame_file = f"{code}-frame-{frame_w}x{frame_h}.png"
        preview_file = f"{code}-frame-{frame_w}x{frame_h}-preview.jpg"

        title_fit.save(out_dir / title_file)
        title.resize((title_w * 2, title_h * 2), Image.Resampling.LANCZOS).save(
            out_dir / title_2x_file
        )
        subtitle_fit.save(out_dir / subtitle_file)
        subtitle.resize(
            (subtitle_w * 2, subtitle_h * 2), Image.Resampling.LANCZOS
        ).save(out_dir / subtitle_2x_file)
        frame.save(out_dir / frame_file)
        preview = make_preview(frame, config["preview_background"])
        preview.save(out_dir / preview_file, quality=90)
        preview_paths.append(out_dir / preview_file)
        preview_codes.append(code)

        manifest["languages"][code] = {
            "title": {
                "source": item["title_source"],
                "source_size": [title.width, title.height],
                "mode": item["title_mode"],
                "raw_bbox": list(raw_bbox),
                "split_cut": item["cut_x"] if item["title_mode"] == "split_vertical" else None,
                "scale": round(title_scale, 6),
                "x": title_x,
                "y": top,
                "w": title_w,
                "h": title_h,
                "files": {"png": title_file, "png_2x": title_2x_file},
            },
            "subtitle": {
                "source": item["subtitle_source"],
                "source_size": [subtitle.width, subtitle.height],
                "raw_bbox": list(subtitle_bbox),
                "scale": config["subtitle_scale"],
                "x": subtitle_x,
                "y": subtitle_y,
                "w": subtitle_w,
                "h": subtitle_h,
                "files": {"png": subtitle_file, "png_2x": subtitle_2x_file},
            },
            "frame": {
                "width": frame_w,
                "height": frame_h,
                "file": frame_file,
                "preview": preview_file,
            },
            "checks": {
                "within_frame": True,
                "title_within_limits": title_w <= config["title_max_w"]
                and title_h <= config["title_max_h"],
            },
        }
        if item["title_render_scale"] is not None:
            manifest["languages"][code]["title"].update(
                {
                    "source_kind": "psd",
                    "render_scale": item["title_render_scale"],
                }
            )
        if item["subtitle_render_scale"] is not None:
            manifest["languages"][code]["subtitle"].update(
                {
                    "source_kind": "psd",
                    "render_scale": item["subtitle_render_scale"],
                }
            )
        print(
            f"{code}: title {title_w}x{title_h}, subtitle {subtitle_w}x{subtitle_h}, "
            f"frame {frame_w}x{frame_h}"
        )

    if not args.no_contact_sheet and preview_paths:
        build_contact_sheet(
            preview_paths,
            preview_codes,
            frame_w,
            frame_h,
            out_dir / "contact-sheet.jpg",
        )
    manifest_path = out_dir / "manifest.json"
    with open(manifest_path, "w", encoding="utf-8") as handle:
        json.dump(manifest, handle, ensure_ascii=False, indent=2)
    print(f"Wrote {manifest_path}")


if __name__ == "__main__":
    main()
