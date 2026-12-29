#!/usr/bin/env python3
"""Compare the re-flowed mobile title artwork with the PC source.

Strokes must match: no missing stroke, extra stroke, deformation or lost
punctuation. The comparison is aspect-aware: a non-uniform stretch (aspect
ratio change) fails, while the uniform scale of the re-flowed title is
normalized (height-matched) before the pixel check. Connected components are
matched one by one so losing a small dot/comma cannot hide inside a global
percentage threshold.
"""
import argparse
import hashlib
import json
from pathlib import Path

import numpy as np
from PIL import Image, ImageFilter

try:  # optional speed-up; a small pure-python fallback is provided below
    from scipy import ndimage as _ndimage
except Exception:  # pragma: no cover
    _ndimage = None


def file_sha256(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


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


def label_mask(mask):
    if _ndimage is not None:
        labels, count = _ndimage.label(mask)
        return labels, int(count)
    height, width = mask.shape
    labels = np.zeros((height, width), dtype=np.int32)
    count = 0
    for y0, x0 in zip(*np.nonzero(mask)):
        if labels[y0, x0]:
            continue
        count += 1
        stack = [(int(y0), int(x0))]
        labels[y0, x0] = count
        while stack:
            y, x = stack.pop()
            for dy, dx in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                ny, nx = y + dy, x + dx
                if 0 <= ny < height and 0 <= nx < width and mask[ny, nx] and not labels[ny, nx]:
                    labels[ny, nx] = count
                    stack.append((ny, nx))
    return labels, count


def dilate(mask, radius):
    if radius <= 0:
        return mask
    size = radius * 2 + 1
    return np.array(
        Image.fromarray(mask.astype(np.uint8) * 255).filter(ImageFilter.MaxFilter(size))
    ) > 0


def component_issues(src_mask, dst_dilated, min_area, min_recall):
    labels, count = label_mask(src_mask)
    issues = []
    for index in range(1, count + 1):
        comp = labels == index
        area = int(comp.sum())
        if area < min_area:
            continue
        covered = float((comp & dst_dilated).sum()) / area
        if covered < min_recall:
            ys, xs = np.where(comp)
            issues.append(
                {
                    "area": area,
                    "covered": round(covered, 3),
                    "bbox": [int(xs.min()), int(ys.min()), int(xs.max()) + 1, int(ys.max()) + 1],
                }
            )
    return issues


def compare_pair(pc_img, mobile_img, args):
    pc = alpha_bbox_crop(pc_img)
    mob = alpha_bbox_crop(mobile_img)
    pc_aspect = pc.width / max(1, pc.height)
    mob_aspect = mob.width / max(1, mob.height)
    aspect_diff = abs(pc_aspect / mob_aspect - 1.0) if mob_aspect else 1.0
    aspect_ok = aspect_diff <= args.max_aspect_diff

    scale = mob.height / max(1, pc.height)
    resized_w = max(1, int(round(pc.width * scale)))
    pc_scaled = pc.resize((resized_w, mob.height), Image.Resampling.LANCZOS)
    width = max(mob.width, resized_w)
    height = mob.height
    pc_canvas = Image.new("L", (width, height), 0)
    mob_canvas = Image.new("L", (width, height), 0)
    pc_canvas.paste(pc_scaled.getchannel("A"), ((width - resized_w) // 2, 0))
    mob_canvas.paste(mob.getchannel("A"), ((width - mob.width) // 2, 0))
    pc_mask = np.array(pc_canvas) > args.alpha_threshold
    mob_mask = np.array(mob_canvas) > args.alpha_threshold
    if not pc_mask.any() or not mob_mask.any():
        return {
            "ok": False,
            "error": "empty mask after cropping",
            "aspect_diff": round(aspect_diff, 4),
            "aspect_ok": bool(aspect_ok),
        }
    inter = int((pc_mask & mob_mask).sum())
    union = int((pc_mask | mob_mask).sum())
    iou = inter / union if union else 0.0
    pc_dilated = dilate(pc_mask, args.tolerance_px)
    mob_dilated = dilate(mob_mask, args.tolerance_px)
    missing = float((pc_mask & ~mob_dilated).sum()) / max(1, int(pc_mask.sum()))
    extra = float((mob_mask & ~pc_dilated).sum()) / max(1, int(mob_mask.sum()))
    missing_components = component_issues(
        pc_mask, mob_dilated, args.min_component_area, args.min_component_recall
    )
    extra_components = component_issues(
        mob_mask, pc_dilated, args.min_component_area, args.min_component_recall
    )
    ok = (
        aspect_ok
        and iou >= args.min_iou
        and missing <= args.max_missing
        and extra <= args.max_extra
        and not missing_components
        and not extra_components
    )
    return {
        "ok": bool(ok),
        "aspect_diff": round(float(aspect_diff), 4),
        "aspect_ok": bool(aspect_ok),
        "iou": round(float(iou), 4),
        "missing": round(float(missing), 4),
        "extra": round(float(extra), 4),
        "missing_components": missing_components,
        "extra_components": extra_components,
    }


def parse_line_boxes(value, height):
    boxes = []
    for chunk in value.split(","):
        chunk = chunk.strip()
        if not chunk:
            continue
        try:
            y0_text, y1_text = chunk.split(":")
            y0, y1 = int(y0_text), int(y1_text)
        except ValueError:
            raise SystemExit(f"invalid --line-boxes entry {chunk!r}; expected y0:y1")
        if not (0 <= y0 < y1 <= height):
            raise SystemExit(
                f"--line-boxes entry {chunk!r} out of range 0..{height} or not increasing"
            )
        boxes.append((y0, y1))
    if not boxes:
        raise SystemExit("--line-boxes parsed to no bands")
    for prev, cur in zip(boxes, boxes[1:]):
        if cur[0] < prev[1]:
            raise SystemExit("--line-boxes bands must be ordered top-to-bottom and not overlap")
    return boxes


def infer_language(mobile_path):
    stem = Path(mobile_path).stem
    head = stem.split("-")[0]
    return head if head.isalpha() and 2 <= len(head) <= 3 else "default"


def write_report(report_path, entry):
    path = Path(report_path).expanduser()
    data = {"schema_version": 2, "languages": {}}
    if path.is_file():
        try:
            loaded = json.loads(path.read_text(encoding="utf-8"))
        except Exception:
            loaded = None
        if isinstance(loaded, dict) and isinstance(loaded.get("languages"), dict):
            data["languages"] = loaded["languages"]
        elif isinstance(loaded, dict) and "ok" in loaded:
            data["languages"]["default"] = loaded
    data["languages"][entry["language"]] = entry
    data["ok"] = all(bool(item.get("ok")) for item in data["languages"].values())
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--mobile", required=True, help="mobile main-title PNG (stacked lines allowed)")
    ap.add_argument("--pc", help="PC title raw render (same layout as mobile for as-is titles)")
    ap.add_argument(
        "--pc-lines",
        help="comma separated PC line renders (top line first) for split_layers reflow",
    )
    ap.add_argument(
        "--cut-x",
        type=float,
        help="vertical cut x position in the same pixel coordinates as --pc "
        "(1x raw: pass the 1x value; if --pc is the 2x raw, double it)",
    )
    ap.add_argument("--language", help="language code for the report entry (default: infer from --mobile)")
    ap.add_argument("--min-iou", type=float, default=0.85)
    ap.add_argument("--max-missing", type=float, default=0.02)
    ap.add_argument("--max-extra", type=float, default=0.02)
    ap.add_argument("--tolerance-px", type=int, default=2, help="antialias tolerance in pixels")
    ap.add_argument("--alpha-threshold", type=int, default=64, help="alpha cutoff for the masks")
    ap.add_argument("--max-aspect-diff", type=float, default=0.03, help="max relative aspect ratio change (rounding of split-line scaling is ~2%)")
    ap.add_argument("--min-gap", type=int, default=6, help="min fully transparent row gap between stacked lines")
    ap.add_argument("--line-boxes", help="explicit mobile line bands y0:y1,y2:y3 (overrides --min-gap)")
    ap.add_argument("--min-component-area", type=int, default=8)
    ap.add_argument("--min-component-recall", type=float, default=0.85)
    ap.add_argument("--report", help="aggregated JSON report path (merged by language)")
    args = ap.parse_args()

    if args.pc_lines and args.cut_x is not None:
        raise SystemExit("--pc-lines and --cut-x are mutually exclusive")
    if args.cut_x is not None and not args.pc:
        raise SystemExit("--cut-x requires --pc")
    if args.line_boxes and not args.pc_lines:
        raise SystemExit("--line-boxes is only valid together with --pc-lines")
    if not (args.pc or args.pc_lines or args.cut_x is not None):
        raise SystemExit("provide --pc, --pc-lines, or --cut-x")

    mobile_path = Path(args.mobile).expanduser()
    mobile = Image.open(mobile_path).convert("RGBA")
    pairs = []
    baseline_paths = []

    def mobile_bands():
        if args.line_boxes:
            boxes = parse_line_boxes(args.line_boxes, mobile.height)
            return [mobile.crop((0, y0, mobile.width, y1)) for y0, y1 in boxes]
        return split_rows(mobile, min_gap=args.min_gap)

    if args.pc_lines:
        line_paths = [p.strip() for p in args.pc_lines.split(",") if p.strip()]
        baseline_paths = line_paths
        lines = [Image.open(p).convert("RGBA") for p in line_paths]
        bands = mobile_bands()
        if len(bands) != len(lines):
            raise SystemExit(
                f"mobile has {len(bands)} line bands but --pc-lines has {len(lines)}; "
                "adjust --min-gap or pass --line-boxes"
            )
        for index, (line_img, band) in enumerate(zip(lines, bands), 1):
            res = compare_pair(line_img, band, args)
            res["pair"] = f"line{index}"
            pairs.append(res)
        baseline_type = "pc-lines"
    elif args.cut_x is not None:
        baseline_paths = [args.pc]
        pc = Image.open(args.pc).convert("RGBA")
        bbox = pc.getchannel("A").getbbox()
        cut = args.cut_x
        if bbox is None or not (bbox[0] < cut < bbox[2]):
            raise SystemExit(
                f"--cut-x {cut} is outside the PC alpha bbox x range "
                f"{bbox[0] if bbox else None}..{bbox[2] if bbox else None} (1x raw coords; double for 2x)"
            )
        left = pc.crop((bbox[0], bbox[1], int(round(cut)), bbox[3]))
        right = pc.crop((int(round(cut)), bbox[1], bbox[2], bbox[3]))
        if left.getchannel("A").getbbox() is None or right.getchannel("A").getbbox() is None:
            raise SystemExit("--cut-x leaves an empty side")
        bands = mobile_bands()
        if len(bands) != 2:
            raise SystemExit(
                f"mobile has {len(bands)} line bands, expected 2 for cut-x; adjust --min-gap or pass --line-boxes"
            )
        for name, line_img, band in (("left", left, bands[0]), ("right", right, bands[1])):
            res = compare_pair(line_img, band, args)
            res["pair"] = name
            pairs.append(res)
        baseline_type = "cut-x"
    else:
        baseline_paths = [args.pc]
        pc = Image.open(args.pc).convert("RGBA")
        res = compare_pair(pc, mobile, args)
        res["pair"] = "whole"
        pairs.append(res)
        baseline_type = "pc"

    entry = {
        "schema_version": 2,
        "language": args.language or infer_language(args.mobile),
        "ok": all(p.get("ok") for p in pairs),
        "baseline": {
            "type": baseline_type,
            "inputs": [
                {"path": str(p), "sha256": file_sha256(p)} for p in baseline_paths
            ],
        },
        "mobile": {"path": str(mobile_path), "sha256": file_sha256(mobile_path)},
        "thresholds": {
            "min_iou": args.min_iou,
            "max_missing": args.max_missing,
            "max_extra": args.max_extra,
            "tolerance_px": args.tolerance_px,
            "alpha_threshold": args.alpha_threshold,
            "max_aspect_diff": args.max_aspect_diff,
            "min_component_area": args.min_component_area,
            "min_component_recall": args.min_component_recall,
        },
        "pairs": pairs,
    }
    if args.report:
        write_report(args.report, entry)
    print(json.dumps(entry, ensure_ascii=False, indent=2))
    raise SystemExit(0 if entry["ok"] else 1)


if __name__ == "__main__":
    main()

