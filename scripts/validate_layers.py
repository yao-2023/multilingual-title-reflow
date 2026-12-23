#!/usr/bin/env python3
"""Validate layered title outputs (schema_version 2) before Figma handoff."""
import argparse
import json
from pathlib import Path

import numpy as np
from PIL import Image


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
            x, y, w, h = [float(layer.get(key, 0)) for key in ("x", "y", "w", "h")]
            if x < -0.01 or y < -0.01 or x + w > frame_w + 0.01 or y + h > frame_h + 0.01:
                lang_errors.append(f"{slug}: out of frame ({x},{y},{w},{h})")
            if not str(name).startswith(("主标题", "标题装饰 /", "副标题 /")):
                lang_errors.append(f"{slug}: unexpected layer name {name!r}")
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
                if slug == "main-title":
                    nonzero = int((alpha > 0).sum())
                    low = float(((alpha > 0) & (alpha < 64)).sum()) / max(1, nonzero)
                    solid = float((alpha >= 190).sum()) / max(1, nonzero)
                    if low >= 0.08 or solid <= 0.80:
                        lang_errors.append(
                            f"main-title: outer glow not stripped (low={low:.3f}, solid={solid:.3f})"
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

