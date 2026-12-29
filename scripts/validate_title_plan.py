#!/usr/bin/env python3
"""Validate that a title plan keeps every visible style layer and disables glow."""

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


def enabled_outer_glows(node, nodes, parents, excluded):
    found = []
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
                found.append((node_id, index))
        for child in current.get("children", []):
            walk(child.get("id"))

    walk(node.get("id"))
    return found


def validate_language(code, language, info, nodes, parents, paths):
    errors = []
    group_id = resolve_ref(language.get("group"), nodes, paths)
    title_passes = [
        item
        for item in language.get("passes", [])
        if item.get("role") == "title_style"
    ]
    if not title_passes:
        return [f"{code}: no pass with role=title_style"]
    for pass_spec in title_passes:
        name = pass_spec.get("name", "title")
        title_ref = pass_spec.get("title_group")
        if title_ref is None:
            errors.append(f"{code}/{name}: missing title_group metadata")
            continue
        title_id = resolve_ref(title_ref, nodes, paths)
        if parents.get(title_id) != group_id:
            errors.append(f"{code}/{name}: title group {title_id} is not a child of {group_id}")
        excluded = {
            resolve_ref(ref, nodes, paths)
            for ref in pass_spec.get("excluded_layers", [])
        }
        isolate = pass_spec.get("isolate_children") or {}
        top_keep = {
            resolve_ref(ref, nodes, paths)
            for ref in isolate.get(str(group_id), [])
        }
        if title_id not in top_keep:
            errors.append(f"{code}/{name}: language group does not keep title group {title_id}")
        for sibling in nodes[group_id].get("children", []):
            sibling_id = sibling.get("id")
            if sibling_id != title_id and sibling.get("visible", True) and sibling.get("clipped"):
                if sibling_id not in top_keep:
                    errors.append(
                        f"{code}/{name}: clipped adjustment layer {sibling_id} is not kept"
                    )

        def check_node(node_id):
            if is_excluded(node_id, excluded, parents):
                return
            node = nodes[node_id]
            children = node.get("children") or []
            if not children:
                return
            actual = {
                resolve_ref(ref, nodes, paths)
                for ref in isolate.get(str(node_id), [])
            }
            expected = {
                child.get("id")
                for child in children
                if child.get("visible", True)
                and not is_excluded(child.get("id"), excluded, parents)
            }
            missing = sorted(expected - actual)
            extra = sorted(actual - expected)
            if missing:
                errors.append(
                    f"{code}/{name}: layer {node_id} omits visible style children {missing}"
                )
            if extra:
                errors.append(
                    f"{code}/{name}: layer {node_id} keeps unexpected children {extra}"
                )
            for child_id in expected:
                check_node(child_id)

        check_node(title_id)

        def subtree(node_id):
            out = {node_id}
            for child in nodes.get(node_id, {}).get("children") or []:
                out |= subtree(child.get("id"))
            return out

        title_subtree = subtree(title_id)
        allowed_kinds = {"outerglow", "outergloweffect", "dropshadow", "dropshadoweffect"}
        disabled = set()
        for command in pass_spec.get("commands", []):
            if command.get("cmd") != "layer.setEffectsVisible":
                continue
            params = command.get("params") or {}
            layer_id = params.get("layer")
            index = params.get("index")
            if not isinstance(layer_id, int):
                try:
                    layer_id = resolve_ref(layer_id, nodes, paths)
                except SystemExit:
                    layer_id = None
            node = nodes.get(layer_id)
            if node is None:
                errors.append(
                    f"{code}/{name}: setEffectsVisible references unknown layer {layer_id}"
                )
                continue
            if layer_id not in title_subtree:
                errors.append(
                    f"{code}/{name}: setEffectsVisible layer {layer_id} is outside the title subtree"
                )
                continue
            items = (node.get("effects") or {}).get("items") or []
            if not isinstance(index, int) or index < 0 or index >= len(items):
                errors.append(
                    f"{code}/{name}: setEffectsVisible index {index} out of range for layer {layer_id} ({len(items)} effects)"
                )
                continue
            if params.get("visible") is False:
                kind = str(items[index].get("kind", "")).replace(" ", "").lower()
                if kind not in allowed_kinds:
                    errors.append(
                        f"{code}/{name}: setEffectsVisible may only disable Outer Glow / Drop Shadow, got {items[index].get('kind')!r} on layer {layer_id} index {index}"
                    )
                    continue
                disabled.add((layer_id, index))
        for layer_id, index in enabled_outer_glows(nodes[title_id], nodes, parents, excluded):
            if (layer_id, index) not in disabled:
                errors.append(
                    f"{code}/{name}: Outer Glow on layer {layer_id} index {index} is still enabled"
                )
    return errors


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--plan", required=True, help="PhotoCraft plan JSON")
    parser.add_argument("--info-json", required=True, help="PhotoCraft psd_info.json")
    parser.add_argument("--report", help="Optional JSON report path")
    args = parser.parse_args()

    plan = json.loads(Path(args.plan).expanduser().read_text(encoding="utf-8"))
    info = json.loads(Path(args.info_json).expanduser().read_text(encoding="utf-8"))
    nodes, parents, paths = index_info(info)
    errors = []
    for code, language in (plan.get("languages") or {}).items():
        errors.extend(validate_language(code, language, info, nodes, parents, paths))
    report = {"ok": not errors, "errors": errors}
    if args.report:
        Path(args.report).expanduser().write_text(
            json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8"
        )
    print(json.dumps(report, ensure_ascii=False, indent=2))
    raise SystemExit(0 if report["ok"] else 1)


if __name__ == "__main__":
    main()
