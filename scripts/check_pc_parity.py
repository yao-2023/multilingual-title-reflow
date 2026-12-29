#!/usr/bin/env python3
"""Compare the re-flowed mobile title artwork with the PC source.

Strokes must match: no missing stroke, extra stroke, deformation or lost
punctuation. Compares alpha silhouettes after aligning scale, so it catches
split-line losses and misplaced/missing stroke pieces that style renders hide.
"""
import argparse
import json
from pathlib import Path

import numpy as np
from PIL import Image, ImageFilter


def alpha_bbox_crop(img):
    bbox = img.getchannel("A").getbbox()
    if bbox is None:
        raise SystemExit("image has no visible pixels")
    return img.crop(bbox)


def split_rows(img, min_gap=6, alpha_thr=20):
    """Split a stacked mobile title into horizontal line bands."""
    alpha = np.array(img)[..., 3] > alpha_thr
    rows = alpha.any(axis=1)
    idx = np.where(rows)[0]
    if len(idx) == 0:
        return []
    runs = []
    start = prev = int(idx[0])
    for i in idx[1:]:
        i = int(i)
        if i == prev + 1:
            prev = i
        else:
            runs.append([start, prev + 1])
            start = prev = i
    runs.append([start, prev + 1])
    merged = [runs[0]]
    for r in runs[1:]:
        if r[0] - merged[-1][1] < min_gap:
            merged[-1][1] = r[1]
        else:
            merged.append(r)
    return [img.crop((0, y0, img.width, y1)) for y0, y1 in merged]


def compare_pair(pc_img, mobile_img, min_iou, max_missing, max_extra, tol):
    pc = alpha_bbox_crop(pc_img)
    mob = alpha_bbox_crop(mobile_img)
    pc = pc.resize(mob.size, Image.Resampling.LANCZOS)
    pc_mask = np.array(pc)[..., 3] > 64
    mob_mask = np.array(mob)[..., 3] > 64
    inter = int((pc_mask & mob_mask).sum())
    union = int((pc_mask | mob_mask).sum())
    iou = inter / union if union else 0.0
    size = max(1, int(tol) * 2 + 1)
    pc_d = np.array(Image.fromarray(pc_mask.astype(np.uint8) * 255).filter(ImageFilter.MaxFilter(size))) > 0
    mob_d = np.array(Image.fromarray(mob_mask.astype(np.uint8) * 255).filter(ImageFilter.MaxFilter(size))) > 0
    missing = float((pc_mask & ~mob_d).sum()) / max(1, int(pc_mask.sum()))
    extra = float((mob_mask & ~pc_d).sum()) / max(1, int(mob_mask.sum()))
    ok = iou >= min_iou and missing <= max_missing and extra <= max_extra
    return {
        "ok": bool(ok),
        "iou": round(float(iou), 4),
        "missing": round(missing, 4),
        "extra": round(extra, 4),
    }


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--mobile", required=True, help="mobile main-title PNG (stacked lines allowed)")
    ap.add_argument("--pc", help="PC title raw render (same layout as mobile for as-is titles)")
    ap.add_argument("--pc-lines", help="comma separated PC line renders for split_layers reflow")
    ap.add_argument("--cut-x", type=float, help="vertical cut position in the PC image (split_cut reflow)")
    ap.add_argument("--min-iou", type=float, default=0.85)
    ap.add_argument("--max-missing", type=float, default=0.02)
    ap.add_argument("--max-extra", type=float, default=0.02)
    ap.add_argument("--tolerance-px", type=int, default=2, help="antialias tolerance in pixels")
    ap.add_argument("--report", help="JSON report path")
    args = ap.parse_args()

    mobile = Image.open(args.mobile).convert("RGBA")
    pairs = []
    if args.pc_lines:
        lines = [Image.open(p.strip()).convert("RGBA") for p in args.pc_lines.split(",") if p.strip()]
        bands = split_rows(mobile)
        if len(bands) != len(lines):
            raise SystemExit(f"mobile has {len(bands)} line bands but --pc-lines has {len(lines)}")
        for i, (line_img, band) in enumerate(zip(lines, bands), 1):
            res = compare_pair(line_img, band, args.min_iou, args.max_missing, args.max_extra, args.tolerance_px)
            res["pair"] = f"line{i}"
            pairs.append(res)
    elif args.cut_x is not None:
        pc = Image.open(args.pc).convert("RGBA")
        bands = split_rows(mobile)
        if len(bands) != 2:
            raise SystemExit(f"mobile has {len(bands)} line bands, expected 2 for cut-x comparison")
        bbox = pc.getchannel("A").getbbox()
        left = pc.crop((bbox[0], bbox[1], int(args.cut_x), bbox[3]))
        right = pc.crop((int(args.cut_x), bbox[1], bbox[2], bbox[3]))
        for name, line_img, band in (("left", left, bands[0]), ("right", right, bands[1])):
            res = compare_pair(line_img, band, args.min_iou, args.max_missing, args.max_extra, args.tolerance_px)
            res["pair"] = name
            pairs.append(res)
    else:
        if not args.pc:
            raise SystemExit("provide --pc, --pc-lines, or --cut-x")
        pc = Image.open(args.pc).convert("RGBA")
        res = compare_pair(pc, mobile, args.min_iou, args.max_missing, args.max_extra, args.tolerance_px)
        res["pair"] = "whole"
        pairs.append(res)

    report = {
        "ok": all(p["ok"] for p in pairs),
        "min_iou": args.min_iou,
        "max_missing": args.max_missing,
        "max_extra": args.max_extra,
        "pairs": pairs,
    }
    if args.report:
        Path(args.report).expanduser().write_text(json.dumps(report, ensure_ascii=False, indent=2))
    print(json.dumps(report, ensure_ascii=False, indent=2))
    raise SystemExit(0 if report["ok"] else 1)


if __name__ == "__main__":
    main()

