#!/usr/bin/env python3
"""Compile a layer plan and render transparent PNG passes with PhotoCraft."""

import argparse
import json
import os
import re
import shutil
import subprocess
import time
from pathlib import Path

from PIL import Image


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


def index_info(info):
    nodes = {}
    parents = {}
    paths = {}

    def walk(node, parent_id, parent_path):
        node_id = node.get("id")
        if node_id is None:
            raise SystemExit(f"Layer missing id: {node.get('name')!r}")
        path = parent_path + (node.get("name", "<unnamed>"),)
        nodes[node_id] = node
        parents[node_id] = parent_id
        paths.setdefault(path, []).append(node_id)
        for child in node.get("children", []):
            walk(child, node_id, path)

    for layer in info.get("layers", []):
        walk(layer, None, ())
    return nodes, parents, paths


def resolve_ref(ref, nodes, paths):
    if isinstance(ref, bool):
        raise SystemExit(f"Invalid layer reference: {ref!r}")
    if isinstance(ref, int):
        if ref not in nodes:
            raise SystemExit(f"Layer id not found: {ref}")
        return ref
    if isinstance(ref, str):
        if ref.isdigit():
            return resolve_ref(int(ref), nodes, paths)
        if "/" in ref:
            parts = tuple(part for part in ref.split("/") if part)
            matches = paths.get(parts, [])
            if len(matches) == 1:
                return matches[0]
            if not matches:
                raise SystemExit(f"Layer path not found: {ref}")
            raise SystemExit(f"Layer path is ambiguous: {ref}")
        matches = [node_id for node_id, node in nodes.items() if node.get("name") == ref]
        if len(matches) == 1:
            return matches[0]
        if not matches:
            raise SystemExit(f"Layer name not found: {ref}")
        raise SystemExit(
            f"Layer name {ref!r} is ambiguous; use an id or full slash path"
        )
    if isinstance(ref, dict) and "path" in ref:
        path = ref["path"]
        if isinstance(path, list):
            return resolve_ref("/".join(str(part) for part in path), nodes, paths)
        return resolve_ref(path, nodes, paths)
    raise SystemExit(f"Unsupported layer reference: {ref!r}")


def add_command(commands, cmd, params):
    commands.append((cmd, params))


def compile_pass(language_code, group_id, pass_spec, info, nodes, parents, paths):
    if not isinstance(pass_spec, dict):
        raise SystemExit(f"{language_code}: pass must be an object")
    name = pass_spec.get("name") or "pass"
    output = pass_spec.get("output")
    if not output or not isinstance(output, str):
        raise SystemExit(f"{language_code}/{name}: output filename is required")

    commands = []
    for layer in info.get("layers", []):
        layer_id = layer.get("id")
        add_command(
            commands,
            "layer.setProps",
            {"layer": layer_id, "visible": layer_id == group_id},
        )

    current_parent = group_id
    for ref in pass_spec.get("show_path", []):
        node_id = resolve_ref(ref, nodes, paths)
        if parents.get(node_id) != current_parent:
            raise SystemExit(
                f"{language_code}/{name}: layer {node_id} is not a child of "
                f"{current_parent}; show_path must follow the layer tree"
            )
        for child in nodes[current_parent].get("children", []):
            child_id = child.get("id")
            add_command(
                commands,
                "layer.setProps",
                {"layer": child_id, "visible": child_id == node_id},
            )
        current_parent = node_id

    isolate_children = pass_spec.get("isolate_children", {})
    if not isinstance(isolate_children, dict):
        raise SystemExit(f"{language_code}/{name}: isolate_children must be an object")
    for parent_ref, keep_refs in isolate_children.items():
        parent_id = resolve_ref(parent_ref, nodes, paths)
        if not isinstance(keep_refs, list):
            raise SystemExit(
                f"{language_code}/{name}: isolate_children[{parent_ref}] must be a list"
            )
        keep_ids = {resolve_ref(ref, nodes, paths) for ref in keep_refs}
        for keep_id in keep_ids:
            if parents.get(keep_id) != parent_id:
                raise SystemExit(
                    f"{language_code}/{name}: layer {keep_id} is not a child of {parent_id}"
                )
        for child in nodes[parent_id].get("children", []):
            child_id = child.get("id")
            add_command(
                commands,
                "layer.setProps",
                {"layer": child_id, "visible": child_id in keep_ids},
            )

    for ref in pass_spec.get("hide", []):
        add_command(
            commands,
            "layer.setProps",
            {"layer": resolve_ref(ref, nodes, paths), "visible": False},
        )
    for ref in pass_spec.get("show", []):
        add_command(
            commands,
            "layer.setProps",
            {"layer": resolve_ref(ref, nodes, paths), "visible": True},
        )
    for item in pass_spec.get("set_visible", []):
        if not isinstance(item, dict) or "layer" not in item or "visible" not in item:
            raise SystemExit(
                f"{language_code}/{name}: set_visible items need layer and visible"
            )
        add_command(
            commands,
            "layer.setProps",
            {
                "layer": resolve_ref(item["layer"], nodes, paths),
                "visible": bool(item["visible"]),
            },
        )

    for item in pass_spec.get("commands", []):
        if isinstance(item, dict):
            cmd = item.get("cmd")
            params = item.get("params", {})
        elif isinstance(item, (list, tuple)) and len(item) == 2:
            cmd, params = item
        else:
            raise SystemExit(
                f"{language_code}/{name}: commands must be objects or [cmd, params]"
            )
        if not isinstance(cmd, str) or not cmd:
            raise SystemExit(f"{language_code}/{name}: command name is required")
        if not isinstance(params, dict):
            raise SystemExit(f"{language_code}/{name}: params must be an object")
        add_command(commands, cmd, params)

    render_scale = pass_spec.get("render_scale", 1)
    if isinstance(render_scale, bool) or not isinstance(render_scale, (int, float)):
        raise SystemExit(f"{language_code}/{name}: render_scale must be an integer")
    if int(render_scale) != render_scale or not 1 <= int(render_scale) <= 4:
        raise SystemExit(f"{language_code}/{name}: render_scale must be 1, 2, 3 or 4")
    render_scale = int(render_scale)
    if render_scale > 1:
        width = info.get("width")
        height = info.get("height")
        if not width or not height:
            raise SystemExit(
                f"{language_code}/{name}: info JSON needs width/height for render_scale"
            )
        add_command(
            commands,
            "image.imageSize",
            {
                "width": int(width) * render_scale,
                "height": int(height) * render_scale,
                "resample": "lanczos",
            },
        )

    return {
        "name": name,
        "output": output,
        "render_scale": render_scale,
        "commands": commands,
    }


def compile_plan(plan, info):
    if plan.get("schema_version") != 1:
        raise SystemExit("plan.json must set schema_version to 1")
    languages = plan.get("languages")
    if not isinstance(languages, dict) or not languages:
        raise SystemExit("plan.json must contain a non-empty languages object")
    nodes, parents, paths = index_info(info)
    compiled = {}
    seen_outputs = {}

    for code, language in languages.items():
        if not re.fullmatch(r"[a-zA-Z0-9_-]+", code):
            raise SystemExit(f"Invalid language code: {code!r}")
        if not isinstance(language, dict):
            raise SystemExit(f"{code}: language entry must be an object")
        group_id = resolve_ref(language.get("group"), nodes, paths)
        if parents.get(group_id) is not None:
            raise SystemExit(
                f"{code}: group {group_id} must be a top-level layer for isolation"
            )
        passes = language.get("passes")
        if not isinstance(passes, list) or not passes:
            raise SystemExit(f"{code}: passes must be a non-empty list")
        compiled_passes = []
        for pass_spec in passes:
            compiled_pass = compile_pass(
                code, group_id, pass_spec, info, nodes, parents, paths
            )
            output = compiled_pass["output"]
            if Path(output).is_absolute() or ".." in Path(output).parts:
                raise SystemExit(f"{code}: output must stay inside raw-dir: {output}")
            if output in seen_outputs:
                raise SystemExit(
                    f"{code}: duplicate output {output!r} also used by {seen_outputs[output]}"
                )
            seen_outputs[output] = f"{code}/{compiled_pass['name']}"
            compiled_passes.append(compiled_pass)
        compiled[code] = compiled_passes
    return compiled


def extract_warnings(output):
    warning_pattern = re.compile(
        r"\bwarning\b|missing font|not installed|fallback|unsupported",
        re.IGNORECASE,
    )
    warnings = []
    seen = set()
    for line in output.splitlines():
        clean = line.strip()
        if clean and warning_pattern.search(clean) and clean not in seen:
            seen.add(clean)
            warnings.append(clean)
    return warnings[:30]


def run_pass(cli, psd, output_path, commands, timeout):
    args = [
        str(cli),
        "run",
        str(psd),
        "--approve-high-memory",
        "--no-gpu",
        "--format",
        "png",
        "--out",
        str(output_path),
    ]
    for cmd, params in commands:
        args.extend(
            [
                "--cmd",
                cmd,
                "--params",
                json.dumps(params, ensure_ascii=False, separators=(",", ":")),
            ]
        )

    output_path.parent.mkdir(parents=True, exist_ok=True)
    started = time.time()
    proc = subprocess.run(
        args,
        text=True,
        capture_output=True,
        timeout=timeout,
    )
    elapsed = round(time.time() - started, 2)
    combined = "\n".join(part for part in (proc.stdout, proc.stderr) if part)
    if proc.returncode != 0:
        raise RuntimeError(
            f"PhotoCraft run failed for {output_path.name} (exit {proc.returncode}):\n"
            + combined[-4000:]
        )
    if not output_path.is_file():
        raise RuntimeError(f"PhotoCraft reported success but did not write {output_path}")

    with Image.open(output_path) as image:
        rgba = image.convert("RGBA")
        bbox = rgba.getchannel("A").getbbox()
        if bbox is None:
            raise RuntimeError(f"Rendered output is fully transparent: {output_path}")
        size = list(rgba.size)
    return {
        "size": size,
        "alpha_bbox": list(bbox),
        "elapsed_sec": elapsed,
        "warnings": extract_warnings(combined),
    }


def parse_languages(value, available):
    if not value:
        return list(available)
    selected = [item.strip() for item in value.split(",") if item.strip()]
    missing = [item for item in selected if item not in available]
    if missing:
        raise SystemExit("Unknown language(s): " + ", ".join(missing))
    return selected


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--plan", required=True, help="Plan JSON path")
    parser.add_argument("--info-json", required=True, help="PhotoCraft psd_info.json")
    parser.add_argument("--psd", help="Source PSD path (required unless --dry-run)")
    parser.add_argument("--cli", help="Path to photocraft-cli")
    parser.add_argument("--raw-dir", required=True, help="Output directory for raw PNGs")
    parser.add_argument("--langs", help="Comma-separated language subset")
    parser.add_argument("--dry-run", action="store_true", help="Compile and print without running")
    parser.add_argument("--print-commands", action="store_true", help="Print compiled commands")
    parser.add_argument("--timeout", type=int, default=1800, help="Per-pass timeout in seconds")
    args = parser.parse_args()

    with open(args.plan, "r", encoding="utf-8") as handle:
        plan = json.load(handle)
    with open(args.info_json, "r", encoding="utf-8") as handle:
        info = json.load(handle)

    compiled = compile_plan(plan, info)
    selected = parse_languages(args.langs, compiled.keys())

    if args.dry_run:
        for code in selected:
            for pass_spec in compiled[code]:
                print(
                    f"{code}/{pass_spec['name']} -> {pass_spec['output']} "
                    f"({len(pass_spec['commands'])} commands, "
                    f"render_scale={pass_spec['render_scale']})"
                )
                if args.print_commands:
                    print(
                        json.dumps(
                            [
                                {"cmd": cmd, "params": params}
                                for cmd, params in pass_spec["commands"]
                            ],
                            ensure_ascii=False,
                            indent=2,
                        )
                    )
        return

    if not args.psd:
        raise SystemExit("--psd is required unless --dry-run is set")
    psd = Path(args.psd).expanduser()
    if not psd.is_file():
        raise SystemExit(f"PSD not found: {psd}")
    cli = resolve_cli(args.cli)
    if not cli:
        raise SystemExit("PhotoCraft CLI not found. Pass --cli PATH or set PHOTOCRAFT_CLI.")

    raw_dir = Path(args.raw_dir).expanduser()
    raw_dir.mkdir(parents=True, exist_ok=True)
    manifest_path = raw_dir / "render-manifest.json"
    manifest = {
        "schema_version": 1,
        "psd": str(psd),
        "plan": str(Path(args.plan)),
        "passes": [],
    }
    if manifest_path.is_file():
        try:
            with open(manifest_path, "r", encoding="utf-8") as handle:
                existing = json.load(handle)
            if isinstance(existing, dict) and isinstance(existing.get("passes"), list):
                manifest = existing
                manifest["psd"] = str(psd)
                manifest["plan"] = str(Path(args.plan))
        except (OSError, json.JSONDecodeError):
            pass

    new_passes = []

    for code in selected:
        for pass_spec in compiled[code]:
            output_path = raw_dir / pass_spec["output"]
            print(
                f"Rendering {code}/{pass_spec['name']} -> {output_path.name} "
                f"({len(pass_spec['commands'])} commands)",
                flush=True,
            )
            result = run_pass(
                cli, psd, output_path, pass_spec["commands"], args.timeout
            )
            new_passes.append(
                {
                    "language": code,
                    "name": pass_spec["name"],
                    "output": pass_spec["output"],
                    "psd": str(psd),
                    "plan": str(Path(args.plan)),
                    "command_count": len(pass_spec["commands"]),
                    "render_scale": pass_spec["render_scale"],
                    **result,
                }
            )
            for warning in result["warnings"]:
                print(f"  warning: {warning}")

    merged = {}
    for item in manifest.get("passes", []):
        merged[(item.get("language"), item.get("name"))] = item
    for item in new_passes:
        merged[(item.get("language"), item.get("name"))] = item
    manifest["passes"] = list(merged.values())
    with open(manifest_path, "w", encoding="utf-8") as handle:
        json.dump(manifest, handle, ensure_ascii=False, indent=2)
    print(f"Wrote {manifest_path}")


if __name__ == "__main__":
    main()
