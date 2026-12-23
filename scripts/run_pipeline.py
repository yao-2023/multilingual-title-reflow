#!/usr/bin/env python3
"""Run inspect, render, compose, and validate steps in one command."""

import argparse
import subprocess
import sys
from pathlib import Path


def run_step(command):
    print("\n$ " + " ".join(str(part) for part in command), flush=True)
    result = subprocess.run([str(part) for part in command])
    if result.returncode != 0:
        raise SystemExit(result.returncode)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--psd", required=True, help="Source PSD path")
    parser.add_argument("--plan", required=True, help="PhotoCraft plan JSON")
    parser.add_argument("--compose", required=True, help="Compose spec JSON")
    parser.add_argument("--workdir", default="title-reflow-task", help="Task working directory")
    parser.add_argument("--cli", help="Path to photocraft-cli")
    parser.add_argument("--info-json", help="Reuse a specific psd_info.json")
    parser.add_argument("--raw-dir", help="Raw render directory (default: <workdir>/raw)")
    parser.add_argument("--out", help="Composed output directory (default: <workdir>/out)")
    parser.add_argument("--langs", help="Comma-separated language subset")
    parser.add_argument("--dry-run", action="store_true", help="Inspect if needed, then dry-run render")
    parser.add_argument("--print-commands", action="store_true", help="Print commands in dry-run")
    parser.add_argument("--force-inspect", action="store_true", help="Re-run PhotoCraft info")
    parser.add_argument("--skip-render", action="store_true", help="Reuse existing raw PNGs")
    parser.add_argument("--skip-validate", action="store_true", help="Skip output validation")
    parser.add_argument("--no-contact-sheet", action="store_true", help="Skip contact sheet")
    args = parser.parse_args()

    script_dir = Path(__file__).resolve().parent
    workdir = Path(args.workdir).expanduser()
    workdir.mkdir(parents=True, exist_ok=True)
    raw_dir = Path(args.raw_dir).expanduser() if args.raw_dir else workdir / "raw"
    out_dir = Path(args.out).expanduser() if args.out else workdir / "out"
    info_path = (
        Path(args.info_json).expanduser() if args.info_json else workdir / "psd_info.json"
    )

    if not info_path.is_file() or args.force_inspect:
        inspect_cmd = [
            sys.executable,
            script_dir / "inspect_psd.py",
            "--psd",
            args.psd,
            "--out",
            info_path,
        ]
        if args.cli:
            inspect_cmd.extend(["--cli", args.cli])
        run_step(inspect_cmd)

    render_cmd = [
        sys.executable,
        script_dir / "render_plan.py",
        "--plan",
        args.plan,
        "--info-json",
        info_path,
        "--raw-dir",
        raw_dir,
    ]
    if args.langs:
        render_cmd.extend(["--langs", args.langs])
    if args.dry_run:
        render_cmd.append("--dry-run")
        if args.print_commands:
            render_cmd.append("--print-commands")
        run_step(render_cmd)
        return

    if not args.skip_render:
        render_cmd.extend(["--psd", args.psd])
        if args.cli:
            render_cmd.extend(["--cli", args.cli])
        run_step(render_cmd)

    compose_cmd = [
        sys.executable,
        script_dir / "compose_frames.py",
        "--spec",
        args.compose,
        "--raw-dir",
        raw_dir,
        "--out",
        out_dir,
    ]
    if args.langs:
        compose_cmd.extend(["--langs", args.langs])
    if args.no_contact_sheet:
        compose_cmd.append("--no-contact-sheet")
    run_step(compose_cmd)

    if not args.skip_validate:
        validate_cmd = [
            sys.executable,
            script_dir / "validate_outputs.py",
            "--spec",
            args.compose,
            "--out",
            out_dir,
        ]
        if args.langs:
            validate_cmd.append("--allow-subset")
        run_step(validate_cmd)

    print(f"\nDone. Outputs: {out_dir}")


if __name__ == "__main__":
    main()
