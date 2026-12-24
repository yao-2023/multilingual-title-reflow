#!/usr/bin/env python3
"""Compare a 2x PhotoCraft render with its 1x reference for structural regressions."""

import argparse
import json
from pathlib import Path

import numpy as np
from PIL import Image


def load_crop(path):
    image = Image.open(path).convert("RGBA")
    bbox = image.getchannel("A").getbbox()
    if bbox is None:
        raise SystemExit(f"Image has no visible pixels: {path}")
    return image.crop(bbox), list(bbox)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--base", required=True, help="1x raw render")
    parser.add_argument("--scaled", required=True, help="2x render of the same pass")
    parser.add_argument("--report", help="Optional JSON report path")
    parser.add_argument(
        "--diff-threshold",
        type=int,
        default=100,
        help="Per-pixel max-channel difference treated as a strong change",
    )
    parser.add_argument(
        "--row-threshold",
        type=float,
        default=0.5,
        help="Fraction of width/height on a row or column that flags a structural change",
    )
    args = parser.parse_args()

    base, base_bbox = load_crop(Path(args.base).expanduser())
    scaled, scaled_bbox = load_crop(Path(args.scaled).expanduser())
    scaled_down = scaled.resize(base.size, Image.Resampling.LANCZOS)
    a = np.array(base).astype(int)
    b = np.array(scaled_down).astype(int)
    diff = np.abs(a - b).max(axis=2)
    opaque = (a[..., 3] > 20) | (b[..., 3] > 20)
    strong = (diff > args.diff_threshold) & opaque
    rows = strong.sum(axis=1)
    cols = strong.sum(axis=0)
    structural_rows = [
        int(index)
        for index, count in enumerate(rows)
        if count > base.width * args.row_threshold
    ]
    structural_cols = [
        int(index)
        for index, count in enumerate(cols)
        if count > base.height * args.row_threshold
    ]
    report = {
        "ok": not structural_rows and not structural_cols,
        "base_size": list(base.size),
        "scaled_size": list(scaled.size),
        "base_bbox": base_bbox,
        "scaled_bbox": scaled_bbox,
        "mean_abs_diff": round(float(diff.mean()), 3),
        "diff_threshold": args.diff_threshold,
        "row_threshold": args.row_threshold,
        "structural_rows": structural_rows[:50],
        "structural_cols": structural_cols[:50],
    }
    if args.report:
        Path(args.report).expanduser().write_text(
            json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8"
        )
    print(json.dumps(report, ensure_ascii=False, indent=2))
    raise SystemExit(0 if report["ok"] else 1)


if __name__ == "__main__":
    main()
