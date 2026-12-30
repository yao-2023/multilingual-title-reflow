#!/usr/bin/env python3
"""Turn PSD DropShadow glow settings into Figma DROP_SHADOW effect parameters.

Reads the detailed PhotoCraft info (effects[].data) plus the compose manifest
(title.scale per language), and writes the {language: [effects]} JSON that the
Figma audit reads as out/figma-glow-effects.json.

Only the spatial values scale with the title: radius = size * scale,
offset = distance * scale * (-cos(angle), sin(angle)) in Figma's y-down space.
Colour, opacity, spread and angle are not scaled.
"""
import argparse
import json
import math
import os
import shutil
import subprocess
from pathlib import Path


def resolve_cli(value):
    if value:
        path = Path(value).expanduser()
        if path.is_file():
            return str(path)
        found = shutil.which(str(value))
        if found:
            return found
        raise SystemExit(f"PhotoCraft CLI not found: {value}")
    env_value = os.environ.get("PHOTOCRAFT_CLI")
    if env_value and Path(env_value).expanduser().is_file():
        return str(Path(env_value).expanduser())
    found = shutil.which("photocraft-cli")
    if found:
        return found
    raise SystemExit("PhotoCraft CLI not found; pass --cli PATH or set PHOTOCRAFT_CLI")


def load_detail(args):
    if args.info_json:
        return json.loads(Path(args.info_json).expanduser().read_text(encoding="utf-8"))
    if not args.psd:
        raise SystemExit("pass --info-json <detail info> or --psd <file.psd>")
    cli = resolve_cli(args.cli)
    proc = subprocess.run(
        [cli, "info", "--compact", "--detail", "--approve-high-memory", str(Path(args.psd).expanduser())],
        text=True,
        capture_output=True,
        timeout=args.timeout,
    )
    if proc.returncode != 0:
        raise SystemExit("photocraft-cli info failed: " + (proc.stderr or proc.stdout)[-1000:])
    return json.loads(proc.stdout)


def index_layers(info):
    nodes = {}

    def walk(seq):
        for node in seq or []:
            node_id = node.get("id")
            if node_id is not None:
                nodes[node_id] = node
            walk(node.get("children"))

    walk(info.get("layers"))
    return nodes


def parse_titles(text):
    mapping = {}
    for part in text.split(","):
        part = part.strip()
        if not part:
            continue
        try:
            code, raw_id = part.split("=", 1)
            mapping[code.strip()] = int(raw_id.strip())
        except ValueError:
            raise SystemExit(f"invalid --titles entry {part!r}; expected language=layerId")
    if not mapping:
        raise SystemExit("--titles is empty")
    return mapping


def drop_shadows(node):
    data = (node.get("effects") or {}).get("data") or []
    result = []
    for item in data:
        for kind, value in item.items():
            if str(kind).lower() == "dropshadow":
                result.append(value)
    return result


def figma_effects(node, scale, crisp_max_size=5.0, respect_enabled=False):
    effects = []
    for shadow in drop_shadows(node):
        size = float(shadow.get("size", 0) or 0)
        if size <= crisp_max_size:
            continue  # crisp dark edge shadow already baked into the rendered title
        common = shadow.get("common") or {}
        if respect_enabled and not common.get("enabled", True):
            continue
        angle = math.radians(float(shadow.get("angle", 0) or 0))
        distance = float(shadow.get("distance", 0) or 0) * scale
        rgb = (shadow.get("color") or {}).get("c") or [0.0, 0.0, 0.0]
        opacity = float(common.get("opacity", 1) or 0)
        effects.append(
            {
                "type": "DROP_SHADOW",
                "color": {
                    "r": round(float(rgb[0]), 4),
                    "g": round(float(rgb[1]), 4),
                    "b": round(float(rgb[2]), 4),
                    "a": round(opacity, 2),
                },
                "offset": {
                    "x": round(-distance * math.cos(angle), 1),
                    "y": round(distance * math.sin(angle), 1),
                },
                "radius": round(size * scale, 1),
                "spread": round(float(shadow.get("spread", 0) or 0), 3),
                "visible": True,
                "blendMode": "NORMAL",
            }
        )
    return effects


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--info-json", help="PhotoCraft detail info JSON (photocraft-cli info --detail)")
    parser.add_argument("--psd", help="Source PSD (alternative to --info-json; runs photocraft-cli info --detail)")
    parser.add_argument("--cli", help="PhotoCraft CLI path (optional)")
    parser.add_argument("--timeout", type=int, default=300)
    parser.add_argument("--manifest", required=True, help="Compose manifest JSON (reads languages[code].title.scale)")
    parser.add_argument("--titles", required=True, help="language=titleLayerId pairs, comma separated (e.g. cn=345,tc=310)")
    parser.add_argument("--output", required=True, help="Output JSON path (e.g. out/figma-glow-effects.json)")
    parser.add_argument(
        "--crisp-max-size",
        type=float,
        default=5.0,
        help="DropShadows with size <= this are the crisp edge shadow baked into the render (skipped)",
    )
    parser.add_argument(
        "--respect-enabled",
        action="store_true",
        help="Only include DropShadows enabled in the PSD (default: include all glow DropShadows, PC look as reference)",
    )
    args = parser.parse_args()

    info = load_detail(args)
    nodes = index_layers(info)
    manifest = json.loads(Path(args.manifest).expanduser().read_text(encoding="utf-8"))
    titles = parse_titles(args.titles)

    result = {}
    summary = {}
    for code, title_id in titles.items():
        node = nodes.get(title_id)
        if node is None:
            raise SystemExit(f"title layer {title_id} for language {code!r} not found in info JSON")
        lang_entry = (manifest.get("languages") or {}).get(code) or {}
        scale = (lang_entry.get("title") or {}).get("scale")
        if not scale:
            raise SystemExit(f"manifest has no title.scale for language {code!r}")
        effects = figma_effects(
            node, float(scale), args.crisp_max_size, args.respect_enabled
        )
        result[code] = effects
        summary[code] = {"scale": round(float(scale), 6), "effects": len(effects),
                         "radii": [e["radius"] for e in effects]}

    out_path = Path(args.output).expanduser()
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps({"ok": True, "output": str(out_path), "languages": summary}, ensure_ascii=False))


if __name__ == "__main__":
    main()

