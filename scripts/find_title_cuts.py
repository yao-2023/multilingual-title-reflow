#!/usr/bin/env python3
"""Find clean vertical cut positions in a flat title PNG."""

import argparse
import json
from pathlib import Path

from PIL import Image


def parse_box(value):
    parts = [int(part.strip()) for part in value.split(",")]
    if len(parts) != 4:
        raise argparse.ArgumentTypeError("exclude box must be x,y,w,h")
    return parts


def find_gaps(image, excludes, threshold, min_gap, edge_margin):
    rgba = image.convert("RGBA")
    alpha = rgba.getchannel("A")
    for x, y, width, height in excludes:
        alpha.paste(0, (x, y, x + width, y + height))
    bbox = alpha.getbbox()
    if bbox is None:
        raise SystemExit("Image has no visible pixels after exclusions")
    x0, y0, x1, y1 = bbox
    pixels = alpha.load()
    gaps = []
    in_gap = False
    start = 0
    for x in range(x0, x1):
        has_ink = any(pixels[x, y] > threshold for y in range(y0, y1))
        if not has_ink and not in_gap:
            in_gap = True
            start = x
        elif has_ink and in_gap:
            in_gap = False
            if x - start >= min_gap:
                gaps.append((start, x - 1))
    if in_gap and x1 - start >= min_gap:
        gaps.append((start, x1 - 1))
    inner = []
    for start, end in gaps:
        if start > x0 + edge_margin and end < x1 - edge_margin:
            inner.append(
                {
                    "start": start,
                    "end": end,
                    "width": end - start + 1,
                    "center": int(round((start + end) / 2)),
                }
            )
    return {"alpha_bbox": list(bbox), "gaps": inner}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--image", required=True, help="Flat title PNG")
    parser.add_argument(
        "--exclude",
        action="append",
        default=[],
        type=parse_box,
        help="Decoration bbox to ignore, as x,y,w,h; repeatable",
    )
    parser.add_argument("--threshold", type=int, default=180, help="Alpha threshold")
    parser.add_argument("--min-gap", type=int, default=5, help="Minimum gap width")
    parser.add_argument("--edge-margin", type=int, default=20, help="Ignore edge gaps")
    parser.add_argument("--json", action="store_true", help="Print JSON")
    args = parser.parse_args()

    with Image.open(Path(args.image).expanduser()) as image:
        result = find_gaps(
            image, args.exclude, args.threshold, args.min_gap, args.edge_margin
        )
    if args.json:
        print(json.dumps(result, ensure_ascii=False, indent=2))
        return
    print(f"alpha_bbox={result['alpha_bbox']}")
    if not result["gaps"]:
        print("No clean vertical gaps")
        return
    for gap in result["gaps"]:
        print(
            f"gap {gap['start']}-{gap['end']} width={gap['width']} "
            f"center={gap['center']}"
        )


if __name__ == "__main__":
    main()
