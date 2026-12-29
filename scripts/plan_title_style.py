#!/usr/bin/env python3
"""Build a PhotoCraft plan that keeps every visible title style layer."""

import argparse
import json
from pathlib import Path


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
        raise SystemExit(f"Layer name {ref!r} is ambiguous; use an id or path")
    raise SystemExit(f"Unsupported layer reference: {ref!r}")


def is_excluded(node_id, excluded, parents):
    current = node_id
    while current is not None:
        if current in excluded:
            return True
        current = parents.get(current)
    return False


def visible_children(node, excluded, parents):
    result = []
    for child in node.get("children", []):
        child_id = child.get("id")
        if child.get("visible", True) and not is_excluded(child_id, excluded, parents):
            result.append(child_id)
    return result


def outer_glow_commands(node, nodes, parents, excluded):
    commands = []
    seen = set()

    def walk(node_id):
        if node_id in seen or is_excluded(node_id, excluded, parents):
            return
        seen.add(node_id)
        current = nodes[node_id]
        effects = (current.get("effects") or {}).get("items") or []
        for index, effect in enumerate(effects):
            kind = str(effect.get("kind", "")).replace(" ", "").lower()
            if effect.get("enabled", True) and kind in {"outerglow", "outergloweffect"}:
                commands.append(
                    {
                        "cmd": "layer.setEffectsVisible",
                        "params": {"layer": node_id, "index": index, "visible": False},
                    }
                )
        for child in current.get("children", []):
            walk(child.get("id"))

    walk(node.get("id"))
    return commands


def build_plan(
    info,
    language,
    group_ref,
    title_ref,
    exclude_refs,
    output,
    render_scale=2,
    disable_effect_indices=None,
):
    nodes, parents, paths = index_info(info)
    group_id = resolve_ref(group_ref, nodes, paths)
    title_id = resolve_ref(title_ref, nodes, paths)
    excluded = {resolve_ref(ref, nodes, paths) for ref in exclude_refs}
    if parents.get(group_id) is not None:
        raise SystemExit(f"Language group {group_id} must be a top-level layer")
    if parents.get(title_id) != group_id:
        raise SystemExit(f"Title layer {title_id} is not a direct child of group {group_id}")

    isolate = {}
    top_keep = [title_id]
    for sibling in nodes[group_id].get("children", []):
        sibling_id = sibling.get("id")
        if sibling_id != title_id and sibling.get("visible", True) and sibling.get("clipped"):
            top_keep.append(sibling_id)
    isolate[str(group_id)] = top_keep

    retained = []

    def collect(node_id):
        if is_excluded(node_id, excluded, parents):
            return
        retained.append(node_id)
        node = nodes[node_id]
        children = node.get("children") or []
        if children:
            keep = visible_children(node, excluded, parents)
            isolate[str(node_id)] = keep
            for child_id in keep:
                collect(child_id)

    collect(title_id)
    commands = outer_glow_commands(nodes[title_id], nodes, parents, excluded)
    seen = {(c["params"]["layer"], c["params"]["index"]) for c in commands}
    for index in disable_effect_indices or []:
        key = (title_id, int(index))
        if key in seen:
            continue
        commands.append(
            {
                "cmd": "layer.setEffectsVisible",
                "params": {"layer": title_id, "index": int(index), "visible": False},
            }
        )
        seen.add(key)
    pass_spec = {
        "name": "title-style-noglow",
        "role": "title_style",
        "output": output,
        "render_scale": render_scale,
        "title_group": title_id,
        "excluded_layers": sorted(excluded),
        "isolate_children": isolate,
        "commands": commands,
    }
    return {
        "schema_version": 1,
        "languages": {
            language: {
                "group": group_id,
                "passes": [pass_spec],
            }
        },
    }, {
        "language": language,
        "group": group_id,
        "title_group": title_id,
        "style_layer_ids": retained,
        "style_layer_count": len(retained),
        "excluded_layers": sorted(excluded),
        "disabled_effects": len(commands),
        "render_scale": render_scale,
        "output": output,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--info-json", required=True, help="PhotoCraft psd_info.json")
    parser.add_argument("--language", required=True, help="Language code in the plan")
    parser.add_argument("--group", required=True, help="Top-level language group id or path")
    parser.add_argument("--title", required=True, help="Title group id or path")
    parser.add_argument("--exclude", action="append", default=[], help="Decoration layer id/path to exclude")
    parser.add_argument(
        "--disable-effect-index",
        action="append",
        type=int,
        default=[],
        help="Extra title-layer effect index to hide (e.g. a large colored Drop Shadow acting as glow); repeatable",
    )
    parser.add_argument("--output", required=True, help="Raw PNG output filename")
    parser.add_argument("--plan-out", required=True, help="Plan JSON output path")
    parser.add_argument(
        "--render-scale",
        type=int,
        default=2,
        choices=(1, 2, 3, 4),
        help="Render the PhotoCraft canvas at this scale so vector layers re-rasterize",
    )
    args = parser.parse_args()

    info_path = Path(args.info_json).expanduser()
    info = json.loads(info_path.read_text(encoding="utf-8"))
    plan, summary = build_plan(
        info,
        args.language,
        args.group,
        args.title,
        args.exclude,
        args.output,
        render_scale=args.render_scale,
        disable_effect_indices=args.disable_effect_index,
    )
    plan_path = Path(args.plan_out).expanduser()
    plan_path.parent.mkdir(parents=True, exist_ok=True)
    plan_path.write_text(json.dumps(plan, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(summary, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
