#!/usr/bin/env python3
"""Inspect a PSD with PhotoCraft and print a compact layer summary."""

import argparse
import json
import os
import shutil
import subprocess
from pathlib import Path


def resolve_cli(value):
    if value:
        path = Path(value).expanduser()
        if path.is_file():
            return path
        found = shutil.which(str(value))
        return Path(found) if found else None
    env_value = os.environ.get("PHOTOCRAFT_CLI")
    if env_value:
        path = Path(env_value).expanduser()
        if path.is_file():
            return path
    found = shutil.which("photocraft-cli")
    return Path(found) if found else None


def load_info(args):
    if args.info_json:
        with open(args.info_json, "r", encoding="utf-8") as handle:
            return json.load(handle)

    if not args.psd:
        raise SystemExit("--psd is required unless --info-json is provided")
    psd = Path(args.psd).expanduser()
    if not psd.is_file():
        raise SystemExit(f"PSD not found: {psd}")
    cli = resolve_cli(args.cli)
    if not cli:
        raise SystemExit(
            "PhotoCraft CLI not found. Pass --cli PATH or set PHOTOCRAFT_CLI."
        )
    proc = subprocess.run(
        [str(cli), "info", "--compact", "--approve-high-memory", str(psd)],
        text=True,
        capture_output=True,
    )
    if proc.returncode != 0:
        raise SystemExit(
            "PhotoCraft info failed:\n" + (proc.stderr or proc.stdout)[-2000:]
        )
    try:
        return json.loads(proc.stdout)
    except json.JSONDecodeError as exc:
        raise SystemExit(f"PhotoCraft returned invalid JSON: {exc}")


def effective_bounds(node):
    bounds = node.get("bounds")
    if bounds and len(bounds) == 4:
        return bounds
    child_bounds = [
        effective_bounds(child)
        for child in node.get("children", [])
        if child.get("visible", True)
    ]
    child_bounds = [item for item in child_bounds if item and any(item)]
    if not child_bounds:
        return None
    x0 = min(item[0] for item in child_bounds)
    y0 = min(item[1] for item in child_bounds)
    x1 = max(item[0] + item[2] for item in child_bounds)
    y1 = max(item[1] + item[3] for item in child_bounds)
    return [x0, y0, x1 - x0, y1 - y0]


def describe(node):
    parts = [f"[{node.get('id')}] {node.get('name', '<unnamed>')}"]
    if node.get("kind"):
        parts.append(node["kind"])
    if node.get("visible") is False:
        parts.append("hidden")
    bounds = effective_bounds(node)
    if bounds:
        parts.append("bounds=" + ",".join(str(round(value, 1)) for value in bounds))
    text = node.get("text") or {}
    if text.get("text"):
        snippet = str(text["text"]).replace("\n", "\\n")
        if len(snippet) > 48:
            snippet = snippet[:45] + "..."
        parts.append(f"text={snippet!r}")
    if text.get("font"):
        parts.append(f"font={text['font']}")
    effects = (node.get("effects") or {}).get("items") or []
    enabled_effects = [item.get("kind") for item in effects if item.get("enabled", True)]
    if enabled_effects:
        parts.append("effects=" + ",".join(enabled_effects))
    return "  ".join(parts)


def iter_nodes(layers, parent_path=()):
    for node in layers:
        path = parent_path + (node.get("name", "<unnamed>"),)
        yield node, path
        yield from iter_nodes(node.get("children", []), path)


def print_tree(layers, max_depth):
    def walk(nodes, depth, parent_path=()):
        for node in nodes:
            path = parent_path + (node.get("name", "<unnamed>"),)
            print("  " * depth + describe(node))
            if depth < max_depth:
                walk(node.get("children", []), depth + 1, path)

    walk(layers, 0)


def print_summary(info, info_path):
    layers = info.get("layers", [])
    all_nodes = list(iter_nodes(layers))
    type_nodes = [(node, path) for node, path in all_nodes if node.get("kind") == "Type"]
    print(f"PSD: {info.get('name') or info.get('file') or '<unknown>'}")
    if info_path:
        print(f"Info: {info_path}")
    print(f"Canvas: {info.get('width')}x{info.get('height')}  mode={info.get('mode')}")
    print(f"Top-level layers: {len(layers)}  total nodes: {len(all_nodes)}")
    for layer in layers:
        children = layer.get("children", [])
        print(f"  - [{layer.get('id')}] {layer.get('name')} ({len(children)} children)")
    print(f"Editable Type layers: {len(type_nodes)}")
    for node, path in type_nodes[:40]:
        font = (node.get("text") or {}).get("font")
        print(f"  - {'/'.join(path)}  font={font}")
    if len(type_nodes) > 40:
        print(f"  ... {len(type_nodes) - 40} more Type layers")
    warnings = info.get("warnings") or []
    if warnings:
        print("Warnings:")
        for warning in list(dict.fromkeys(warnings))[:20]:
            print(f"  - {warning}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--psd", help="Path to source PSD")
    parser.add_argument("--info-json", help="Reuse an existing PhotoCraft info JSON")
    parser.add_argument("--cli", help="Path to photocraft-cli")
    parser.add_argument("--out", help="Where to write psd_info.json")
    parser.add_argument("--print-tree", action="store_true", help="Print layer tree")
    parser.add_argument("--max-depth", type=int, default=5, help="Tree depth for --print-tree")
    parser.add_argument("--find", help="Case-insensitive layer name/path search")
    args = parser.parse_args()

    info = load_info(args)
    out_path = None
    if args.out:
        out_path = Path(args.out).expanduser()
        out_path.parent.mkdir(parents=True, exist_ok=True)
        with open(out_path, "w", encoding="utf-8") as handle:
            json.dump(info, handle, ensure_ascii=False, indent=2)
    elif not args.info_json:
        out_path = Path("psd_info.json")
        with open(out_path, "w", encoding="utf-8") as handle:
            json.dump(info, handle, ensure_ascii=False, indent=2)

    print_summary(info, out_path)

    if args.print_tree:
        print("\nLayer tree:")
        print_tree(info.get("layers", []), args.max_depth)

    if args.find:
        needle = args.find.lower()
        print(f"\nMatches for {args.find!r}:")
        matches = 0
        for node, path in iter_nodes(info.get("layers", [])):
            haystack = "/".join(path).lower()
            if needle in haystack:
                print("  " + "/".join(path) + " -> " + describe(node))
                matches += 1
        if not matches:
            print("  (none)")


if __name__ == "__main__":
    main()
