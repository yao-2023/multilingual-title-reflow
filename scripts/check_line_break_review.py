#!/usr/bin/env python3
"""Gate: every language needs a recorded semantic line-break review.

Checks a line-break review JSON against the composed manifest:
- each language has a review entry with `lines`, `break_kind`, `rationale`, `ok: true`
- `lines` joined equals `title_copy`
- when the copy has punctuation in the middle (e.g. comma/colon), a line must end
  with that punctuation (break at punctuation)
- the reviewed `cut_x` must match the split cut actually shipped in the manifest
- optional `evidence` paths (reviewed preview images) must exist
"""
import argparse
import json
import re
from pathlib import Path

PUNCT = set(",.:;!?，。：；！？、…")
ALLOWED_KINDS = {"punctuation", "sentence", "phrase", "word_group", "single_line"}


def normalize(text):
    return re.sub(r"\s+", "", str(text or ""))


def manifest_codes(manifest):
    out = {}
    for code, entry in (manifest.get("languages") or {}).items():
        if isinstance(entry, dict) and isinstance(entry.get("layers"), list):
            title = next(
                (l for l in entry["layers"] if l.get("slug") == "main-title"), None
            )
            if title is None:
                continue
            out[code] = {"cut_x": title.get("cut_x"), "mode": title.get("mode")}
        else:
            title = entry.get("title") if isinstance(entry, dict) else None
            if not isinstance(title, dict):
                continue
            out[code] = {
                "cut_x": title.get("split_cut", title.get("cut_x")),
                "mode": title.get("mode"),
            }
    return out


def check_entry(code, review, shipped, base_dir):
    errors = []
    if not isinstance(review, dict):
        return [f"{code}: review entry missing"]
    if review.get("ok") is not True:
        errors.append(f"{code}: review not marked ok")
    kind = review.get("break_kind")
    if kind not in ALLOWED_KINDS:
        errors.append(f"{code}: invalid break_kind {kind!r}")
    if not str(review.get("rationale") or "").strip():
        errors.append(f"{code}: missing rationale (semantic review note)")
    lines = review.get("lines")
    if not isinstance(lines, list) or not lines or not all(str(l).strip() for l in lines):
        errors.append(f"{code}: lines must be a non-empty list of strings")
        lines = []
    copy = review.get("title_copy")
    if not str(copy or "").strip():
        errors.append(f"{code}: missing title_copy")
    elif lines and normalize("".join(lines)) != normalize(copy):
        errors.append(f"{code}: lines do not join back to title_copy")
    # punctuation rule: punctuation inside the copy must be a break point
    if str(copy or "").strip():
        stripped = copy.rstrip()
        mid = [
            i
            for i, ch in enumerate(stripped)
            if ch in PUNCT and i < len(stripped) - 1
        ]
        if mid and len(lines) >= 2:
            if not any(str(l).rstrip()[-1:] in PUNCT for l in lines[:-1]):
                errors.append(
                    f"{code}: copy has punctuation but no line break at punctuation"
                )
        elif mid and len(lines) < 2 and kind != "single_line":
            errors.append(f"{code}: copy has punctuation but only one line")
    # cut_x must match the shipped split
    shipped_cut = shipped.get("cut_x") if shipped else None
    review_cut = review.get("cut_x")
    if shipped_cut is not None:
        if review_cut is None:
            errors.append(f"{code}: manifest splits at cut_x={shipped_cut} but review has no cut_x")
        elif int(review_cut) != int(shipped_cut):
            errors.append(
                f"{code}: review cut_x={review_cut} != manifest cut_x={shipped_cut}"
            )
        if len(lines) < 2:
            errors.append(f"{code}: split title needs at least 2 reviewed lines")
    elif review_cut is not None and shipped is not None:
        errors.append(f"{code}: review cut_x={review_cut} but manifest title is not split")
    # optional evidence files
    evidence = review.get("evidence") or []
    if isinstance(evidence, str):
        evidence = [evidence]
    for rel in evidence:
        path = Path(rel)
        if not path.is_absolute():
            path = base_dir / path
        if not path.is_file():
            errors.append(f"{code}: evidence file not found: {rel}")
    return errors


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--review", required=True, help="line-break review JSON")
    parser.add_argument("--manifest", required=True, help="out-layers manifest or compose manifest")
    parser.add_argument("--report", help="Optional report JSON path")
    args = parser.parse_args()

    review_path = Path(args.review).expanduser()
    review = json.loads(review_path.read_text(encoding="utf-8"))
    manifest = json.loads(Path(args.manifest).expanduser().read_text(encoding="utf-8"))
    entries = review.get("languages") or {}
    shipped = manifest_codes(manifest)
    base_dir = review_path.parent

    codes = sorted(set(shipped) | set(entries))
    errors = []
    per_lang = {}
    for code in codes:
        lang_errors = check_entry(code, entries.get(code), shipped.get(code), base_dir)
        per_lang[code] = {"ok": not lang_errors, "errors": lang_errors}
        errors.extend(lang_errors)
    report = {"schema_version": 1, "ok": not errors, "languages": per_lang, "errors": errors}
    if args.report:
        Path(args.report).expanduser().write_text(
            json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8"
        )
    print(json.dumps({"ok": report["ok"], "languages": len(codes), "errors": errors}, ensure_ascii=False, indent=1))
    raise SystemExit(0 if report["ok"] else 1)


if __name__ == "__main__":
    main()
