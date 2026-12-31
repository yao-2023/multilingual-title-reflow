import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from PIL import Image


SKILL_DIR = Path(__file__).resolve().parents[1]
SCRIPTS = SKILL_DIR / "scripts"


def run_script(name, *args):
    return subprocess.run(
        [sys.executable, str(SCRIPTS / name), *map(str, args)],
        text=True,
        capture_output=True,
    )


def write_png(path, size, boxes):
    image = Image.new("RGBA", size, (0, 0, 0, 0))
    for box in boxes:
        image.paste((255, 255, 255, 255), box)
    image.save(path)


class PipelineTests(unittest.TestCase):
    def test_compose_and_validate(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            raw = root / "raw"
            out = root / "out"
            raw.mkdir()
            write_png(raw / "es-title-raw.png", (120, 50), [(10, 10, 110, 40)])
            write_png(raw / "sub-es-raw.png", (140, 20), [(10, 5, 130, 15)])
            write_png(
                raw / "jp-title-raw.png",
                (200, 40),
                [(10, 5, 80, 35), (120, 5, 190, 35)],
            )
            write_png(raw / "sub-jp-raw.png", (140, 20), [(10, 5, 130, 15)])
            spec = {
                "schema_version": 1,
                "frame": {"width": 300, "height": 200},
                "layout": {
                    "title_max_width": 250,
                    "title_max_height": 100,
                    "subtitle_scale": 0.5,
                    "gap": 10,
                    "split_line_gap": 12,
                    "preview_background": "#182034",
                },
                "languages": [
                    {
                        "code": "es",
                        "title": {"source": "es-title-raw.png", "mode": "as_is"},
                        "subtitle": {"source": "sub-es-raw.png"},
                    },
                    {
                        "code": "jp",
                        "title": {
                            "source": "jp-title-raw.png",
                            "mode": "split_vertical",
                            "cut_x": 100,
                        },
                        "subtitle": {"source": "sub-jp-raw.png"},
                    },
                ],
            }
            spec_path = root / "compose.json"
            spec_path.write_text(json.dumps(spec), encoding="utf-8")

            result = run_script(
                "compose_frames.py", "--spec", spec_path, "--raw-dir", raw, "--out", out
            )
            self.assertEqual(result.returncode, 0, result.stderr + result.stdout)
            manifest = json.loads((out / "manifest.json").read_text(encoding="utf-8"))
            self.assertEqual(set(manifest["languages"]), {"es", "jp"})
            self.assertTrue((out / "contact-sheet.jpg").is_file())
            for code in ("es", "jp"):
                entry = manifest["languages"][code]
                with Image.open(out / entry["frame"]["file"]) as frame:
                    self.assertEqual(frame.size, (300, 200))
                    self.assertEqual(frame.mode, "RGBA")
                title = entry["title"]
                self.assertLessEqual(title["w"], 250)
                self.assertLessEqual(title["h"], 100)
                with Image.open(out / title["files"]["png_2x"]) as title_2x:
                    self.assertEqual(
                        title_2x.size, (title["w"] * 2, title["h"] * 2)
                    )

            validate = run_script(
                "validate_outputs.py", "--spec", spec_path, "--out", out
            )
            self.assertEqual(validate.returncode, 0, validate.stderr + validate.stdout)
            report = json.loads((out / "validation-report.json").read_text(encoding="utf-8"))
            self.assertTrue(report["ok"])

    def test_subset_requires_allow_subset_for_validation(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            raw = root / "raw"
            out = root / "out"
            raw.mkdir()
            for code in ("es", "jp"):
                write_png(raw / f"{code}-title-raw.png", (120, 50), [(10, 10, 110, 40)])
                write_png(raw / f"sub-{code}-raw.png", (140, 20), [(10, 5, 130, 15)])
            spec = {
                "schema_version": 1,
                "frame": {"width": 300, "height": 200},
                "layout": {
                    "title_max_width": 250,
                    "title_max_height": 100,
                    "subtitle_scale": 0.5,
                    "gap": 10,
                },
                "languages": [
                    {
                        "code": "es",
                        "title": {"source": "es-title-raw.png", "mode": "as_is"},
                        "subtitle": {"source": "sub-es-raw.png"},
                    },
                    {
                        "code": "jp",
                        "title": {"source": "jp-title-raw.png", "mode": "as_is"},
                        "subtitle": {"source": "sub-jp-raw.png"},
                    },
                ],
            }
            spec_path = root / "compose.json"
            spec_path.write_text(json.dumps(spec), encoding="utf-8")
            result = run_script(
                "compose_frames.py",
                "--spec",
                spec_path,
                "--raw-dir",
                raw,
                "--out",
                out,
                "--langs",
                "es",
            )
            self.assertEqual(result.returncode, 0, result.stderr + result.stdout)
            failed = run_script("validate_outputs.py", "--spec", spec_path, "--out", out)
            self.assertNotEqual(failed.returncode, 0)
            passed = run_script(
                "validate_outputs.py",
                "--spec",
                spec_path,
                "--out",
                out,
                "--allow-subset",
            )
            self.assertEqual(passed.returncode, 0, passed.stderr + passed.stdout)

    def test_render_plan_dry_run_resolves_paths_and_commands(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            info = {
                "width": 100,
                "height": 100,
                "layers": [
                    {
                        "id": 1,
                        "name": "ES",
                        "kind": "Group",
                        "children": [
                            {
                                "id": 2,
                                "name": "主标",
                                "kind": "Group",
                                "children": [
                                    {
                                        "id": 3,
                                        "name": "letter",
                                        "kind": "Smart Object",
                                        "bounds": [0, 0, 10, 10],
                                    }
                                ],
                            },
                            {
                                "id": 4,
                                "name": "副标",
                                "kind": "Group",
                                "children": [
                                    {
                                        "id": 5,
                                        "name": "text",
                                        "kind": "Type",
                                        "text": {"text": "old", "font": "X"},
                                    }
                                ],
                            },
                        ],
                    }
                ],
            }
            info_path = root / "psd_info.json"
            info_path.write_text(json.dumps(info), encoding="utf-8")
            plan = {
                "schema_version": 1,
                "languages": {
                    "es": {
                        "group": "ES",
                        "passes": [
                            {
                                "name": "title",
                                "output": "es-title-raw.png",
                                "show_path": ["ES/主标"],
                                "commands": [
                                    {
                                        "cmd": "layer.translate",
                                        "params": {"layer": "ES/主标/letter", "dx": 5, "dy": 7},
                                    }
                                ],
                            },
                            {
                                "name": "subtitle",
                                "output": "sub-es-raw.png",
                                "show_path": ["ES/副标"],
                                "isolate_children": {"ES/副标": ["ES/副标/text"]},
                                "commands": [
                                    {
                                        "cmd": "type.edit",
                                        "params": {"layer": 5, "text": "line1\nline2"},
                                    }
                                ],
                            },
                        ],
                    }
                },
            }
            plan_path = root / "plan.json"
            plan_path.write_text(json.dumps(plan), encoding="utf-8")
            result = run_script(
                "render_plan.py",
                "--plan",
                plan_path,
                "--info-json",
                info_path,
                "--raw-dir",
                root / "raw",
                "--dry-run",
                "--print-commands",
            )
            self.assertEqual(result.returncode, 0, result.stderr + result.stdout)
            self.assertIn("es/title -> es-title-raw.png", result.stdout)
            self.assertIn('"cmd": "layer.translate"', result.stdout)
            self.assertIn('"cmd": "type.edit"', result.stdout)

    def test_inspect_reuses_info_json(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            info = {
                "width": 100,
                "height": 100,
                "mode": "RGB",
                "layers": [
                    {
                        "id": 1,
                        "name": "ES",
                        "kind": "Group",
                        "children": [
                            {
                                "id": 5,
                                "name": "text",
                                "kind": "Type",
                                "text": {"text": "old", "font": "X"},
                            }
                        ],
                    }
                ],
            }
            info_path = root / "source.json"
            info_path.write_text(json.dumps(info), encoding="utf-8")
            out_path = root / "psd_info.json"
            result = run_script(
                "inspect_psd.py", "--info-json", info_path, "--out", out_path
            )
            self.assertEqual(result.returncode, 0, result.stderr + result.stdout)
            self.assertTrue(out_path.is_file())
            self.assertIn("Editable Type layers: 1", result.stdout)

    def test_find_title_cuts_ignores_excluded_decoration(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            title = root / "title.png"
            image = Image.new("RGBA", (300, 100), (0, 0, 0, 0))
            image.paste((255, 255, 255, 255), (20, 30, 100, 80))
            image.paste((255, 255, 255, 255), (150, 30, 260, 80))
            image.paste((255, 255, 255, 255), (90, 5, 190, 20))
            image.save(title)
            result = run_script(
                "find_title_cuts.py",
                "--image",
                title,
                "--exclude",
                "90,5,100,15",
                "--json",
            )
            self.assertEqual(result.returncode, 0, result.stderr + result.stdout)
            payload = json.loads(result.stdout)
            centers = [gap["center"] for gap in payload["gaps"]]
            self.assertTrue(any(120 <= center <= 130 for center in centers))

    def test_validate_layers_checks_underlay_integrity_and_subtitle_fit(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            out = root / "out-layers"
            out.mkdir()

            def solid(name, size, boxes=None):
                path = out / name
                if boxes is None:
                    image = Image.new("RGBA", size, (255, 255, 255, 255))
                else:
                    image = Image.new("RGBA", size, (0, 0, 0, 0))
                    for box in boxes:
                        image.paste((255, 255, 255, 255), box)
                image.save(path)

            main = Image.new("RGBA", (400, 200), (255, 255, 255, 255))
            # Hole exactly under the decoration (main is placed at 10,10; deco at 80,30).
            main.paste((255, 255, 255, 0), (140, 40, 240, 140))
            main.save(out / "xx-main@2x.png")
            main.resize((200, 100)).save(out / "xx-main.png")
            solid("xx-deco@2x.png", (100, 100))
            solid("xx-deco.png", (50, 50))
            solid("xx-sub@2x.png", (400, 160), [(0, 0, 400, 60), (0, 100, 400, 160)])
            solid("xx-sub.png", (200, 80), [(0, 0, 200, 30), (0, 50, 200, 80)])
            solid("xx-bg@2x.png", (420, 172))
            solid("xx-bg.png", (210, 86))

            manifest = {
                "schema_version": 2,
                "frame": {"width": 750, "height": 586},
                "languages": {
                    "xx": {
                        "subtitle_lines": 2,
                        "layers": [
                            {
                                "slug": "main-title",
                                "name": "主标题",
                                "x": 10,
                                "y": 10,
                                "w": 200,
                                "h": 100,
                                "file": "xx-main.png",
                                "file_2x": "xx-main@2x.png",
                            },
                            {
                                "slug": "title-deco",
                                "name": "标题装饰 / 星点 1",
                                "x": 80,
                                "y": 30,
                                "w": 50,
                                "h": 50,
                                "file": "xx-deco.png",
                                "file_2x": "xx-deco@2x.png",
                            },
                            {
                                "slug": "subtitle-text",
                                "name": "副标题 / 文字",
                                "x": 10,
                                "y": 130,
                                "w": 200,
                                "h": 80,
                                "file": "xx-sub.png",
                                "file_2x": "xx-sub@2x.png",
                            },
                            {
                                "slug": "subtitle-bg",
                                "name": "副标题 / 底",
                                "x": 5,
                                "y": 125,
                                "w": 210,
                                "h": 86,
                                "file": "xx-bg.png",
                                "file_2x": "xx-bg@2x.png",
                            },
                        ],
                    }
                },
            }
            manifest_path = out / "manifest.json"
            manifest_path.write_text(json.dumps(manifest), encoding="utf-8")
            report_path = out / "layers-validation-report.json"

            bad = run_script(
                "validate_layers.py",
                "--manifest",
                manifest_path,
                "--layers-dir",
                out,
                "--report",
                report_path,
            )
            self.assertNotEqual(bad.returncode, 0)
            errors = json.loads(report_path.read_text())["errors"]
            self.assertTrue(any("underlying main title" in error for error in errors), errors)
            self.assertTrue(any("height too tight" in error for error in errors), errors)

            solid("xx-main@2x.png", (400, 200))
            solid("xx-main.png", (200, 100))
            deformation = run_script(
                "validate_layers.py",
                "--manifest",
                manifest_path,
                "--layers-dir",
                out,
                "--report",
                report_path,
            )
            self.assertNotEqual(deformation.returncode, 0)
            errors = json.loads(report_path.read_text())["errors"]
            self.assertTrue(any("overlaps main title strokes" in error for error in errors), errors)

            manifest["languages"]["xx"]["layers"][1]["x"] = 600
            manifest["languages"]["xx"]["layers"][1]["y"] = 400
            solid("xx-bg@2x.png", (420, 220))
            solid("xx-bg.png", (210, 110))
            manifest["languages"]["xx"]["layers"][3]["h"] = 110
            manifest_path.write_text(json.dumps(manifest), encoding="utf-8")
            good = run_script(
                "validate_layers.py",
                "--manifest",
                manifest_path,
                "--layers-dir",
                out,
                "--report",
                report_path,
            )
            self.assertEqual(good.returncode, 0, good.stderr + good.stdout)


    def test_validate_layers_checks_tight_bbox_and_outer_glow(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            out = root / "out-layers"
            out.mkdir()
            for name, size in (
                ("main", (200, 100)),
                ("star", (50, 50)),
                ("sub", (100, 40)),
            ):
                write_png(out / f"xx-{name}@2x.png", size, [(0, 0, *size)])
                write_png(
                    out / f"xx-{name}.png",
                    (size[0] // 2, size[1] // 2),
                    [(0, 0, size[0] // 2, size[1] // 2)],
                )
            manifest = {
                "schema_version": 2,
                "frame": {"width": 750, "height": 586},
                "languages": {
                    "xx": {
                        "layers": [
                            {
                                "slug": "main-title",
                                "name": "主标题",
                                "x": 10,
                                "y": 10,
                                "w": 100,
                                "h": 50,
                                "file": "xx-main.png",
                                "file_2x": "xx-main@2x.png",
                            },
                            {
                                "slug": "title-star-1",
                                "name": "标题装饰 / 星点 1",
                                "x": 120,
                                "y": 10,
                                "w": 25,
                                "h": 25,
                                "file": "xx-star.png",
                                "file_2x": "xx-star@2x.png",
                            },
                            {
                                "slug": "subtitle-text",
                                "name": "副标题 / 文字",
                                "x": 10,
                                "y": 80,
                                "w": 50,
                                "h": 20,
                                "file": "xx-sub.png",
                                "file_2x": "xx-sub@2x.png",
                            },
                        ]
                    }
                },
            }
            manifest_path = out / "manifest.json"
            manifest_path.write_text(json.dumps(manifest), encoding="utf-8")

            ok = run_script(
                "validate_layers.py",
                "--manifest",
                manifest_path,
                "--layers-dir",
                out,
                "--report",
                out / "layers-validation-report.json",
            )
            self.assertEqual(ok.returncode, 0, ok.stderr + ok.stdout)
            self.assertTrue(
                json.loads((out / "layers-validation-report.json").read_text())["ok"]
            )

            glow = Image.new("RGBA", (200, 100), (61, 114, 203, 30))
            glow.paste((255, 255, 255, 255), (40, 20, 160, 80))
            glow.save(out / "xx-main@2x.png")
            failed = run_script(
                "validate_layers.py",
                "--manifest",
                manifest_path,
                "--layers-dir",
                out,
                "--report",
                out / "layers-validation-report.json",
            )
            self.assertNotEqual(failed.returncode, 0)
            report = json.loads(
                (out / "layers-validation-report.json").read_text()
            )
            self.assertTrue(
                any("outer glow" in error for error in report["errors"]),
                report["errors"],
            )

            write_png(out / "xx-main@2x.png", (200, 100), [(10, 10, 190, 90)])
            non_tight = run_script(
                "validate_layers.py",
                "--manifest",
                manifest_path,
                "--layers-dir",
                out,
                "--report",
                out / "layers-validation-report.json",
            )
            self.assertNotEqual(non_tight.returncode, 0)
            report = json.loads(
                (out / "layers-validation-report.json").read_text()
            )
            self.assertTrue(
                any("not tight" in error for error in report["errors"]),
                report["errors"],
            )

    def test_plan_title_style_keeps_visible_children_and_disables_glow(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            info = {
                "width": 100,
                "height": 100,
                "layers": [
                    {
                        "id": 1,
                        "name": "KR",
                        "kind": "Group",
                        "children": [
                            {
                                "id": 2,
                                "name": "主标",
                                "kind": "Group",
                                "children": [
                                    {
                                        "id": 3,
                                        "name": "底层",
                                        "kind": "Pixel",
                                        "visible": True,
                                        "effects": {
                                            "items": [
                                                {"kind": "Outer Glow", "enabled": True},
                                                {"kind": "Drop Shadow", "enabled": True},
                                            ]
                                        },
                                    },
                                    {
                                        "id": 4,
                                        "name": "纹理",
                                        "kind": "Pixel",
                                        "visible": True,
                                    },
                                    {
                                        "id": 5,
                                        "name": "Multiply",
                                        "kind": "Pixel",
                                        "visible": True,
                                    },
                                    {
                                        "id": 6,
                                        "name": "隐藏层",
                                        "kind": "Pixel",
                                        "visible": False,
                                    },
                                    {
                                        "id": 7,
                                        "name": "组 2",
                                        "kind": "Group",
                                        "children": [
                                            {
                                                "id": 8,
                                                "name": "Overlay",
                                                "kind": "Pixel",
                                                "visible": True,
                                            },
                                            {
                                                "id": 9,
                                                "name": "隐藏子层",
                                                "kind": "Pixel",
                                                "visible": False,
                                            },
                                        ],
                                    },
                                    {
                                        "id": 10,
                                        "name": "图标",
                                        "kind": "Pixel",
                                        "visible": True,
                                    },
                                ],
                            },
                            {
                                "id": 11,
                                "name": "色阶 1",
                                "kind": "Adjustment",
                                "visible": True,
                                "clipped": True,
                            },
                            {
                                "id": 12,
                                "name": "未剪贴",
                                "kind": "Pixel",
                                "visible": True,
                            },
                        ],
                    }
                ],
            }
            info_path = root / "psd_info.json"
            info_path.write_text(json.dumps(info), encoding="utf-8")
            plan_path = root / "kr-title-plan.json"
            result = run_script(
                "plan_title_style.py",
                "--info-json",
                info_path,
                "--language",
                "kr",
                "--group",
                "KR",
                "--title",
                "主标",
                "--exclude",
                "10",
                "--output",
                "kr-title-raw.png",
                "--plan-out",
                plan_path,
            )
            self.assertEqual(result.returncode, 0, result.stderr + result.stdout)
            summary = json.loads(result.stdout)
            self.assertEqual(summary["style_layer_ids"], [2, 3, 4, 5, 7, 8])
            self.assertEqual(summary["excluded_layers"], [10])
            self.assertEqual(summary["disabled_effects"], 1)
            self.assertEqual(summary["render_scale"], 2)

            plan = json.loads(plan_path.read_text(encoding="utf-8"))
            pass_spec = plan["languages"]["kr"]["passes"][0]
            self.assertEqual(pass_spec["role"], "title_style")
            self.assertEqual(pass_spec["render_scale"], 2)
            self.assertEqual(pass_spec["title_group"], 2)
            self.assertEqual(pass_spec["excluded_layers"], [10])
            self.assertEqual(pass_spec["isolate_children"]["1"], [2, 11])
            self.assertEqual(pass_spec["isolate_children"]["2"], [3, 4, 5, 7])
            self.assertEqual(pass_spec["isolate_children"]["7"], [8])
            self.assertEqual(
                pass_spec["commands"],
                [
                    {
                        "cmd": "layer.setEffectsVisible",
                        "params": {"layer": 3, "index": 0, "visible": False},
                    }
                ],
            )

            valid = run_script(
                "validate_title_plan.py",
                "--plan",
                plan_path,
                "--info-json",
                info_path,
                "--report",
                root / "title-plan-report.json",
            )
            self.assertEqual(valid.returncode, 0, valid.stderr + valid.stdout)
            self.assertTrue(
                json.loads((root / "title-plan-report.json").read_text())["ok"]
            )

    def test_validate_title_plan_rejects_missing_style_layers_and_glow(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            info = {
                "width": 100,
                "height": 100,
                "layers": [
                    {
                        "id": 1,
                        "name": "KR",
                        "kind": "Group",
                        "children": [
                            {
                                "id": 2,
                                "name": "主标",
                                "kind": "Group",
                                "children": [
                                    {
                                        "id": 3,
                                        "name": "底层",
                                        "kind": "Pixel",
                                        "visible": True,
                                        "effects": {
                                            "items": [
                                                {"kind": "Outer Glow", "enabled": True}
                                            ]
                                        },
                                    },
                                    {
                                        "id": 4,
                                        "name": "纹理",
                                        "kind": "Pixel",
                                        "visible": True,
                                    },
                                    {
                                        "id": 6,
                                        "name": "隐藏层",
                                        "kind": "Pixel",
                                        "visible": False,
                                    },
                                ],
                            },
                            {
                                "id": 5,
                                "name": "色阶 1",
                                "kind": "Adjustment",
                                "visible": True,
                                "clipped": True,
                            },
                        ],
                    }
                ],
            }
            info_path = root / "psd_info.json"
            info_path.write_text(json.dumps(info), encoding="utf-8")
            plan_path = root / "plan.json"
            result = run_script(
                "plan_title_style.py",
                "--info-json",
                info_path,
                "--language",
                "kr",
                "--group",
                "KR",
                "--title",
                "主标",
                "--output",
                "kr-title-raw.png",
                "--plan-out",
                plan_path,
            )
            self.assertEqual(result.returncode, 0, result.stderr + result.stdout)
            base_plan = json.loads(plan_path.read_text(encoding="utf-8"))

            def validate(plan):
                candidate = root / "candidate.json"
                candidate.write_text(json.dumps(plan), encoding="utf-8")
                report_path = root / "report.json"
                checked = run_script(
                    "validate_title_plan.py",
                    "--plan",
                    candidate,
                    "--info-json",
                    info_path,
                    "--report",
                    report_path,
                )
                return checked, json.loads(report_path.read_text(encoding="utf-8"))

            missing_child = json.loads(json.dumps(base_plan))
            missing_child["languages"]["kr"]["passes"][0]["isolate_children"]["2"] = [3]
            checked, report = validate(missing_child)
            self.assertNotEqual(checked.returncode, 0)
            self.assertTrue(
                any("omits visible style children" in error for error in report["errors"]),
                report["errors"],
            )

            missing_adjustment = json.loads(json.dumps(base_plan))
            missing_adjustment["languages"]["kr"]["passes"][0]["isolate_children"]["1"] = [2]
            checked, report = validate(missing_adjustment)
            self.assertNotEqual(checked.returncode, 0)
            self.assertTrue(
                any("clipped adjustment layer 5" in error for error in report["errors"]),
                report["errors"],
            )

            glow_enabled = json.loads(json.dumps(base_plan))
            glow_enabled["languages"]["kr"]["passes"][0]["commands"] = []
            checked, report = validate(glow_enabled)
            self.assertNotEqual(checked.returncode, 0)
            self.assertTrue(
                any("Outer Glow" in error for error in report["errors"]),
                report["errors"],
            )

            unexpected_child = json.loads(json.dumps(base_plan))
            unexpected_child["languages"]["kr"]["passes"][0]["isolate_children"]["2"] = [
                3,
                4,
                6,
            ]
            checked, report = validate(unexpected_child)
            self.assertNotEqual(checked.returncode, 0)
            self.assertTrue(
                any("keeps unexpected children" in error for error in report["errors"]),
                report["errors"],
            )

    def test_render_plan_render_scale_appends_image_size_last(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            info = {
                "width": 100,
                "height": 80,
                "layers": [
                    {
                        "id": 1,
                        "name": "ES",
                        "kind": "Group",
                        "children": [
                            {
                                "id": 2,
                                "name": "logo",
                                "kind": "Shape",
                                "bounds": [0, 0, 10, 10],
                            }
                        ],
                    }
                ],
            }
            info_path = root / "psd_info.json"
            info_path.write_text(json.dumps(info), encoding="utf-8")
            plan = {
                "schema_version": 1,
                "languages": {
                    "es": {
                        "group": "ES",
                        "passes": [
                            {
                                "name": "logo",
                                "output": "es-logo-raw.png",
                                "render_scale": 2,
                                "isolate_children": {"ES": ["ES/logo"]},
                                "commands": [
                                    {
                                        "cmd": "layer.translate",
                                        "params": {"layer": 2, "dx": 5, "dy": 7},
                                    }
                                ],
                            }
                        ],
                    }
                },
            }
            plan_path = root / "plan.json"
            plan_path.write_text(json.dumps(plan), encoding="utf-8")
            result = run_script(
                "render_plan.py",
                "--plan",
                plan_path,
                "--info-json",
                info_path,
                "--raw-dir",
                root / "raw",
                "--dry-run",
                "--print-commands",
            )
            self.assertEqual(result.returncode, 0, result.stderr + result.stdout)
            self.assertIn("render_scale=2", result.stdout)
            self.assertIn('"cmd": "image.imageSize"', result.stdout)
            self.assertIn('"width": 200', result.stdout)
            self.assertIn('"height": 160', result.stdout)
            commands_start = result.stdout.index("[")
            commands = json.loads(result.stdout[commands_start:])
            self.assertEqual(commands[-1]["cmd"], "image.imageSize")

    def test_validate_layers_requires_2x_psd_source(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            out = root / "out-layers"
            out.mkdir()
            write_png(out / "xx-main@2x.png", (200, 100), [(0, 0, 200, 100)])
            write_png(out / "xx-main.png", (100, 50), [(0, 0, 100, 50)])
            write_png(out / "xx-bg@2x.png", (200, 120), [(0, 0, 200, 120)])
            write_png(out / "xx-bg.png", (100, 60), [(0, 0, 100, 60)])
            write_png(out / "xx-sub@2x.png", (180, 100), [(0, 0, 180, 100)])
            write_png(out / "xx-sub.png", (90, 50), [(0, 0, 90, 50)])
            manifest = {
                "schema_version": 2,
                "frame": {"width": 750, "height": 586},
                "languages": {
                    "xx": {
                        "layers": [
                            {
                                "slug": "main-title",
                                "name": "主标题",
                                "x": 10,
                                "y": 10,
                                "w": 100,
                                "h": 50,
                                "file": "xx-main.png",
                                "file_2x": "xx-main@2x.png",
                                "source_kind": "psd",
                                "render_scale": 1,
                                "source_size": [200, 100],
                            },
                            {
                                "slug": "subtitle-text",
                                "name": "副标题 / 文字",
                                "x": 10,
                                "y": 80,
                                "w": 90,
                                "h": 50,
                                "file": "xx-sub.png",
                                "file_2x": "xx-sub@2x.png",
                            },
                            {
                                "slug": "subtitle-bg",
                                "name": "副标题 / 底",
                                "x": 5,
                                "y": 75,
                                "w": 100,
                                "h": 60,
                                "file": "xx-bg.png",
                                "file_2x": "xx-bg@2x.png",
                                "source_kind": "psd",
                                "render_scale": 2,
                                "source_size": [200, 120],
                            },
                        ]
                    }
                },
            }
            manifest_path = out / "manifest.json"
            report_path = out / "layers-validation-report.json"
            manifest_path.write_text(json.dumps(manifest), encoding="utf-8")

            failed = run_script(
                "validate_layers.py",
                "--manifest",
                manifest_path,
                "--layers-dir",
                out,
                "--report",
                report_path,
            )
            self.assertNotEqual(failed.returncode, 0)
            errors = json.loads(report_path.read_text())["errors"]
            self.assertTrue(
                any("render_scale=1" in error for error in errors), errors
            )

            manifest["languages"]["xx"]["layers"][0]["source_size"] = [100, 50]
            manifest["languages"]["xx"]["layers"][0]["render_2x_rejected"] = True
            manifest["languages"]["xx"]["layers"][0]["render_2x_note"] = "PhotoCraft vector mask bug"
            manifest_path.write_text(json.dumps(manifest), encoding="utf-8")
            rejected = run_script(
                "validate_layers.py",
                "--manifest",
                manifest_path,
                "--layers-dir",
                out,
                "--report",
                report_path,
            )
            self.assertEqual(rejected.returncode, 0, rejected.stderr + rejected.stdout)

            manifest["languages"]["xx"]["layers"][0].pop("render_2x_rejected")
            manifest["languages"]["xx"]["layers"][0].pop("render_2x_note")
            manifest["languages"]["xx"]["layers"][0]["source_size"] = [200, 100]
            manifest["languages"]["xx"]["layers"][0]["render_scale"] = 2
            manifest_path.write_text(json.dumps(manifest), encoding="utf-8")
            ok = run_script(
                "validate_layers.py",
                "--manifest",
                manifest_path,
                "--layers-dir",
                out,
                "--report",
                report_path,
            )
            self.assertEqual(ok.returncode, 0, ok.stderr + ok.stdout)

            manifest["languages"]["xx"]["layers"][0]["source_size"] = [150, 100]
            manifest_path.write_text(json.dumps(manifest), encoding="utf-8")
            upscaled = run_script(
                "validate_layers.py",
                "--manifest",
                manifest_path,
                "--layers-dir",
                out,
                "--report",
                report_path,
            )
            self.assertNotEqual(upscaled.returncode, 0)
            errors = json.loads(report_path.read_text())["errors"]
            self.assertTrue(
                any("would upscale" in error for error in errors), errors
            )

    def test_check_render_fidelity_flags_structural_regression(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            base = Image.new("RGBA", (100, 40), (81, 113, 73, 255))
            base.paste((225, 183, 121, 255), (0, 0, 100, 4))
            base.paste((225, 183, 121, 255), (0, 36, 100, 40))
            base_path = root / "base.png"
            base.save(base_path)
            scaled_path = root / "scaled.png"
            base.resize((200, 80), Image.Resampling.NEAREST).save(scaled_path)
            good = run_script(
                "check_render_fidelity.py",
                "--base",
                base_path,
                "--scaled",
                scaled_path,
            )
            self.assertEqual(good.returncode, 0, good.stderr + good.stdout)
            self.assertTrue(json.loads(good.stdout)["ok"])

            bad = base.resize((200, 80), Image.Resampling.NEAREST)
            bad.paste((255, 235, 184, 255), (0, 34, 200, 40))
            bad_path = root / "bad.png"
            bad.save(bad_path)
            failed = run_script(
                "check_render_fidelity.py",
                "--base",
                base_path,
                "--scaled",
                bad_path,
            )
            self.assertNotEqual(failed.returncode, 0)
            report = json.loads(failed.stdout)
            self.assertFalse(report["ok"])
            self.assertTrue(report["structural_rows"], report)

    def test_pitfall_log_stays_compact(self):
        pitfalls = SKILL_DIR / "references" / "pitfalls.md"
        self.assertTrue(pitfalls.is_file())
        content = pitfalls.read_text(encoding="utf-8")
        self.assertLessEqual(len(content.splitlines()), 80)
        self.assertLessEqual(len(content.encode("utf-8")), 4096)
        self.assertIn("维护规则", content)
        self.assertIn("pitfalls.md", (SKILL_DIR / "SKILL.md").read_text(encoding="utf-8"))

    def test_skill_description_contains_trigger_phrase(self):
        skill = (SKILL_DIR / "SKILL.md").read_text(encoding="utf-8")
        frontmatter = skill.split("---", 2)[1]
        description_line = next(
            line for line in frontmatter.splitlines() if line.startswith("description:")
        )
        self.assertIn("修改竖版标题字", description_line)
        self.assertIn("触发", description_line)


    def test_check_pc_parity_catches_stretch_and_small_component_loss(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            pc = Image.new("RGBA", (200, 100), (0, 0, 0, 0))
            pc.paste((255, 255, 255, 255), (10, 20, 110, 80))
            pc.paste((255, 255, 255, 255), (120, 20, 180, 60))
            pc.paste((255, 255, 255, 255), (185, 70, 195, 80))
            pc_path = root / "xx-title-raw.png"
            pc.save(pc_path)
            mobile = pc.resize((160, 80), Image.Resampling.LANCZOS)
            mobile_path = root / "xx-main-title.png"
            mobile.save(mobile_path)
            report_path = root / "pc-parity-report.json"

            good = run_script(
                "check_pc_parity.py",
                "--mobile", mobile_path,
                "--pc", pc_path,
                "--language", "xx",
                "--report", report_path,
            )
            self.assertEqual(good.returncode, 0, good.stderr + good.stdout)
            data = json.loads(report_path.read_text())
            self.assertEqual(set(data["languages"]), {"xx"})
            self.assertTrue(data["ok"])
            self.assertIn("sha256", data["languages"]["xx"]["mobile"])

            second = run_script(
                "check_pc_parity.py",
                "--mobile", mobile_path,
                "--pc", pc_path,
                "--language", "yy",
                "--report", report_path,
            )
            self.assertEqual(second.returncode, 0, second.stderr + second.stdout)
            data = json.loads(report_path.read_text())
            self.assertEqual(set(data["languages"]), {"xx", "yy"})

            stretched = mobile.resize((int(mobile.width * 1.10), mobile.height))
            stretched_path = root / "xx-stretched.png"
            stretched.save(stretched_path)
            bad = run_script(
                "check_pc_parity.py",
                "--mobile", stretched_path,
                "--pc", pc_path,
                "--language", "xx",
            )
            self.assertNotEqual(bad.returncode, 0)
            self.assertFalse(json.loads(bad.stdout)["pairs"][0]["aspect_ok"])

            no_dot = mobile.copy()
            px = no_dot.load()
            for y in range(50, 80):
                for x in range(146, 160):
                    px[x, y] = (0, 0, 0, 0)
            no_dot_path = root / "xx-no-dot.png"
            no_dot.save(no_dot_path)
            lost = run_script(
                "check_pc_parity.py",
                "--mobile", no_dot_path,
                "--pc", pc_path,
                "--language", "xx",
            )
            self.assertNotEqual(lost.returncode, 0)
            lost_entry = json.loads(lost.stdout)
            self.assertTrue(lost_entry["pairs"][0]["missing_components"])

    def test_check_pc_parity_cut_x_and_line_boxes(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            pc = Image.new("RGBA", (200, 100), (0, 0, 0, 0))
            pc.paste((255, 255, 255, 255), (10, 20, 90, 80))
            pc.paste((255, 255, 255, 255), (110, 20, 190, 80))
            pc_path = root / "xx-title-raw.png"
            pc.save(pc_path)

            mobile = Image.new("RGBA", (64, 120), (0, 0, 0, 0))
            mobile.paste((255, 255, 255, 255), (0, 0, 64, 48))
            mobile.paste((255, 255, 255, 255), (0, 60, 64, 108))
            mobile_path = root / "xx-main-title.png"
            mobile.save(mobile_path)

            ok = run_script(
                "check_pc_parity.py",
                "--mobile", mobile_path,
                "--pc", pc_path,
                "--cut-x", 100,
                "--language", "xx",
            )
            self.assertEqual(ok.returncode, 0, ok.stderr + ok.stdout)

            bad_cut = run_script(
                "check_pc_parity.py",
                "--mobile", mobile_path,
                "--pc", pc_path,
                "--cut-x", 500,
            )
            self.assertNotEqual(bad_cut.returncode, 0)

            both = run_script(
                "check_pc_parity.py",
                "--mobile", mobile_path,
                "--pc", pc_path,
                "--pc-lines", f"{pc_path},{pc_path}",
                "--cut-x", 100,
            )
            self.assertNotEqual(both.returncode, 0)

            boxes = run_script(
                "check_pc_parity.py",
                "--mobile", mobile_path,
                "--pc-lines", f"{pc_path},{pc_path}",
                "--line-boxes", "0:48,60:108",
                "--language", "xx",
            )
            # pc-lines here are whole images (aspect mismatch with the bands), so it should still fail the aspect check,
            # but parsing must not crash and bands must be taken from --line-boxes.
            payload = json.loads(boxes.stdout)
            self.assertEqual(len(payload["pairs"]), 2)
            self.assertEqual(payload["pairs"][0]["pair"], "line1")

    def test_plan_title_style_disable_effect_index(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            info = {
                "width": 100,
                "height": 100,
                "layers": [
                    {
                        "id": 1,
                        "name": "KR",
                        "kind": "Group",
                        "children": [
                            {
                                "id": 2,
                                "name": "主标",
                                "kind": "Group",
                                        "effects": {
                                            "items": [
                                                {"kind": "Outer Glow", "enabled": True},
                                                {"kind": "Drop Shadow", "enabled": True},
                                            ]
                                        },
                                "children": [
                                    {
                                        "id": 3,
                                        "name": "底层",
                                        "kind": "Pixel",
                                        "visible": True,
                                    }
                                ],
                            }
                        ],
                    }
                ],
            }
            info_path = root / "psd_info.json"
            info_path.write_text(json.dumps(info), encoding="utf-8")
            plan_path = root / "kr-plan.json"
            result = run_script(
                "plan_title_style.py",
                "--info-json", info_path,
                "--language", "kr",
                "--group", "KR",
                "--title", "主标",
                "--output", "kr-title-raw.png",
                "--plan-out", plan_path,
                "--disable-effect-index", "1",
            )
            self.assertEqual(result.returncode, 0, result.stderr + result.stdout)
            summary = json.loads(result.stdout)
            self.assertEqual(summary["disabled_effects"], 2)
            plan = json.loads(plan_path.read_text())
            commands = plan["languages"]["kr"]["passes"][0]["commands"]
            self.assertEqual(
                commands,
                [
                    {"cmd": "layer.setEffectsVisible", "params": {"layer": 2, "index": 0, "visible": False}},
                    {"cmd": "layer.setEffectsVisible", "params": {"layer": 2, "index": 1, "visible": False}},
                ],
            )
            valid = run_script(
                "validate_title_plan.py",
                "--plan", plan_path,
                "--info-json", info_path,
            )
            self.assertEqual(valid.returncode, 0, valid.stderr + valid.stdout)

            bad_plan = json.loads(plan_path.read_text())
            bad_plan["languages"]["kr"]["passes"][0]["commands"].append(
                {"cmd": "layer.setEffectsVisible", "params": {"layer": 2, "index": 9, "visible": False}}
            )
            bad_path = root / "kr-bad-plan.json"
            bad_path.write_text(json.dumps(bad_plan), encoding="utf-8")
            invalid = run_script(
                "validate_title_plan.py",
                "--plan", bad_path,
                "--info-json", info_path,
            )
            self.assertNotEqual(invalid.returncode, 0)


    def test_validate_layers_stroke_gap_and_allowlist(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            out = root / "out"
            out.mkdir()
            write_png(out / "xx-main@2x.png", (400, 200), [(0, 0, 400, 200)])
            write_png(out / "xx-main.png", (200, 100), [(0, 0, 200, 100)])
            write_png(out / "xx-sub@2x.png", (400, 40), [(0, 0, 400, 40)])
            write_png(out / "xx-sub.png", (200, 20), [(0, 0, 200, 20)])
            # 2x gap = 1px at 1x: main ends at x=420 (20+400); deco starts at 422
            write_png(out / "xx-deco@2x.png", (50, 50), [(0, 0, 50, 50)])
            write_png(out / "xx-deco.png", (25, 25), [(0, 0, 25, 25)])

            manifest = {
                "schema_version": 2,
                "frame": {"width": 750, "height": 586},
                "languages": {
                    "xx": {
                        "layers": [
                            {"slug": "main-title", "name": "主标题", "x": 10, "y": 10, "w": 200, "h": 100,
                             "file": "xx-main.png", "file_2x": "xx-main@2x.png"},
                            {"slug": "title-deco", "name": "标题装饰 / 蜡烛", "x": 211, "y": 10, "w": 25, "h": 25,
                             "file": "xx-deco.png", "file_2x": "xx-deco@2x.png"},
                            {"slug": "subtitle-text", "name": "副标题 / 文字", "kind": "text", "x": 10, "y": 120,
                             "w": 200, "h": 20, "text_content": "·", "figma_font_family": "Noto Sans",
                             "font_size": 20, "file": "xx-sub.png", "file_2x": "xx-sub@2x.png"},
                        ]
                    }
                },
            }
            manifest_path = out / "manifest.json"
            manifest_path.write_text(json.dumps(manifest), encoding="utf-8")
            report_path = out / "report.json"

            gap = run_script("validate_layers.py", "--manifest", manifest_path, "--layers-dir", out, "--report", report_path)
            self.assertNotEqual(gap.returncode, 0)
            errors = json.loads(report_path.read_text())["errors"]
            self.assertTrue(any("touches main title strokes" in e for e in errors), errors)

            manifest["languages"]["xx"]["layers"][1]["independent_decoration"] = True
            manifest_path.write_text(json.dumps(manifest), encoding="utf-8")
            allowed = run_script("validate_layers.py", "--manifest", manifest_path, "--layers-dir", out, "--report", report_path)
            self.assertEqual(allowed.returncode, 0, allowed.stderr + allowed.stdout)

    def test_validate_layers_large_hole_is_flagged(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            out = root / "out"
            out.mkdir()
            main = Image.new("RGBA", (800, 800), (255, 255, 255, 255))
            main.paste((255, 255, 255, 0), (200, 200, 600, 600))
            main.save(out / "xx-main@2x.png")
            main.resize((400, 400)).save(out / "xx-main.png")
            write_png(out / "xx-deco@2x.png", (400, 400), [(0, 0, 400, 400)])
            write_png(out / "xx-deco.png", (200, 200), [(0, 0, 200, 200)])
            write_png(out / "xx-sub@2x.png", (400, 40), [(0, 0, 400, 40)])
            write_png(out / "xx-sub.png", (200, 20), [(0, 0, 200, 20)])
            manifest = {
                "schema_version": 2,
                "frame": {"width": 750, "height": 586},
                "languages": {
                    "xx": {
                        "layers": [
                            {"slug": "main-title", "name": "主标题", "x": 10, "y": 10, "w": 400, "h": 400,
                             "file": "xx-main.png", "file_2x": "xx-main@2x.png"},
                            {"slug": "title-deco", "name": "标题装饰 / 大块", "x": 110, "y": 110, "w": 200, "h": 200,
                             "file": "xx-deco.png", "file_2x": "xx-deco@2x.png"},
                            {"slug": "subtitle-text", "name": "副标题 / 文字", "kind": "text", "x": 10, "y": 430,
                             "w": 200, "h": 20, "text_content": "·", "figma_font_family": "Noto Sans",
                             "font_size": 20, "file": "xx-sub.png", "file_2x": "xx-sub@2x.png"},
                        ]
                    }
                },
            }
            manifest_path = out / "manifest.json"
            manifest_path.write_text(json.dumps(manifest), encoding="utf-8")
            report_path = out / "report.json"
            res = run_script("validate_layers.py", "--manifest", manifest_path, "--layers-dir", out, "--report", report_path)
            self.assertNotEqual(res.returncode, 0)
            errors = json.loads(report_path.read_text())["errors"]
            self.assertTrue(any("underlying main title" in e for e in errors), errors)

    def test_check_pc_parity_partial_component_and_tiny_dot(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            pc = Image.new("RGBA", (200, 100), (0, 0, 0, 0))
            pc.paste((255, 255, 255, 255), (10, 20, 110, 80))
            pc.paste((255, 255, 255, 255), (185, 70, 195, 80))  # 10x10 dot block
            pc.paste((255, 255, 255, 255), (190, 10, 194, 14))  # 4x4 tiny dot
            pc_path = root / "xx-title-raw.png"
            pc.save(pc_path)
            mobile_path = root / "xx-main-title.png"
            pc.save(mobile_path)

            good = run_script("check_pc_parity.py", "--mobile", mobile_path, "--pc", pc_path)
            self.assertEqual(good.returncode, 0, good.stderr + good.stdout)

            partial = pc.copy()
            px = partial.load()
            for y in range(73, 80):
                for x in range(185, 195):
                    px[x, y] = (0, 0, 0, 0)
            partial_path = root / "xx-partial.png"
            partial.save(partial_path)
            res = run_script("check_pc_parity.py", "--mobile", partial_path, "--pc", pc_path)
            self.assertNotEqual(res.returncode, 0)
            payload = json.loads(res.stdout)
            self.assertTrue(payload["pairs"][0]["missing_components"], payload["pairs"][0])

            no_tiny = pc.copy()
            px2 = no_tiny.load()
            for y in range(10, 14):
                for x in range(190, 194):
                    px2[x, y] = (0, 0, 0, 0)
            no_tiny_path = root / "xx-no-tiny.png"
            no_tiny.save(no_tiny_path)
            res2 = run_script("check_pc_parity.py", "--mobile", no_tiny_path, "--pc", pc_path)
            self.assertNotEqual(res2.returncode, 0)

    def test_check_pc_parity_rejects_bad_line_boxes(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            pc = Image.new("RGBA", (200, 100), (0, 0, 0, 0))
            pc.paste((255, 255, 255, 255), (10, 20, 90, 80))
            pc.paste((255, 255, 255, 255), (110, 20, 190, 80))
            pc_path = root / "xx-title-raw.png"
            pc.save(pc_path)
            mobile = Image.new("RGBA", (64, 120), (0, 0, 0, 0))
            mobile.paste((255, 255, 255, 255), (0, 0, 64, 48))
            mobile.paste((255, 255, 255, 255), (0, 60, 64, 108))
            mobile_path = root / "xx-main-title.png"
            mobile.save(mobile_path)

            bad_boxes = run_script(
                "check_pc_parity.py", "--mobile", mobile_path, "--pc-lines", f"{pc_path},{pc_path}",
                "--line-boxes", "0:40,10:60",
            )
            self.assertNotEqual(bad_boxes.returncode, 0)
            self.assertIn("--line-boxes", bad_boxes.stderr + bad_boxes.stdout)

            boxes_without_lines = run_script(
                "check_pc_parity.py", "--mobile", mobile_path, "--pc", pc_path,
                "--line-boxes", "0:48,60:108",
            )
            self.assertNotEqual(boxes_without_lines.returncode, 0)


    def test_validate_title_plan_rejects_non_glow_effect_and_foreign_layer(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            info = {
                "width": 100,
                "height": 100,
                "layers": [
                    {
                        "id": 1,
                        "name": "KR",
                        "kind": "Group",
                        "children": [
                            {
                                "id": 2,
                                "name": "主标",
                                "kind": "Group",
                                "children": [
                                    {
                                        "id": 3,
                                        "name": "底层",
                                        "kind": "Pixel",
                                        "visible": True,
                                        "effects": {
                                            "items": [
                                                {"kind": "Outer Glow", "enabled": True},
                                                {"kind": "Bevel & Emboss", "enabled": True},
                                            ]
                                        },
                                    }
                                ],
                            },
                            {
                                "id": 5,
                                "name": "色阶 1",
                                "kind": "Adjustment",
                                "visible": True,
                                "clipped": True,
                            },
                        ],
                    }
                ],
            }
            info_path = root / "psd_info.json"
            info_path.write_text(json.dumps(info), encoding="utf-8")

            def make_plan(commands):
                return {
                    "schema_version": 1,
                    "languages": {
                        "kr": {
                            "group": 1,
                            "passes": [
                                {
                                    "name": "title-style-noglow",
                                    "role": "title_style",
                                    "output": "kr-title-raw.png",
                                    "render_scale": 2,
                                    "title_group": 2,
                                    "excluded_layers": [],
                                    "isolate_children": {"1": [2, 5], "2": [3]},
                                    "commands": commands,
                                }
                            ],
                        }
                    },
                }

            def run_validate(plan):
                path = root / "plan.json"
                path.write_text(json.dumps(plan), encoding="utf-8")
                return run_script("validate_title_plan.py", "--plan", path, "--info-json", info_path)

            base = make_plan([
                {"cmd": "layer.setEffectsVisible", "params": {"layer": 3, "index": 0, "visible": False}}
            ])
            self.assertEqual(run_validate(base).returncode, 0)

            bevel = make_plan([
                {"cmd": "layer.setEffectsVisible", "params": {"layer": 3, "index": 0, "visible": False}},
                {"cmd": "layer.setEffectsVisible", "params": {"layer": 3, "index": 1, "visible": False}},
            ])
            res = run_validate(bevel)
            self.assertNotEqual(res.returncode, 0)
            self.assertIn("may only disable Outer Glow / Drop Shadow", res.stdout)

            foreign = make_plan([
                {"cmd": "layer.setEffectsVisible", "params": {"layer": 3, "index": 0, "visible": False}},
                {"cmd": "layer.setEffectsVisible", "params": {"layer": 5, "index": 0, "visible": False}},
            ])
            res2 = run_validate(foreign)
            self.assertNotEqual(res2.returncode, 0)
            self.assertIn("outside the title subtree", res2.stdout)


    def test_plan_figma_glow_effects_converts_and_scales(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            info = {
                "layers": [
                    {
                        "id": 1,
                        "name": "KR",
                        "children": [
                            {
                                "id": 2,
                                "name": "主标题",
                                "effects": {
                                    "data": [
                                        {
                                            "DropShadow": {
                                                "angle": 115.0,
                                                "distance": 5.0,
                                                "size": 33.0,
                                                "spread": 0.04,
                                                "common": {"enabled": True, "opacity": 0.3},
                                                "color": {"c": [0.1677, 0.514, 0.9294, 0.0]},
                                            }
                                        },
                                        {
                                            "DropShadow": {
                                                "angle": 115.0,
                                                "distance": 5.0,
                                                "size": 3.0,
                                                "spread": 1.0,
                                                "common": {"enabled": True, "opacity": 0.8},
                                                "color": {"c": [0.1333, 0.1686, 0.3569, 0.0]},
                                            }
                                        },
                                        {
                                            "DropShadow": {
                                                "angle": 115.0,
                                                "distance": 5.0,
                                                "size": 123.0,
                                                "spread": 0.0,
                                                "common": {"enabled": False, "opacity": 0.8},
                                                "color": {"c": [0.7204, 0.3412, 0.8784, 0.0]},
                                            }
                                        },
                                        {"BevelEmboss": {"size": 6.0}},
                                    ]
                                },
                            }
                        ],
                    }
                ]
            }
            info_path = root / "detail.json"
            info_path.write_text(json.dumps(info), encoding="utf-8")
            manifest_path = root / "manifest.json"
            manifest_path.write_text(
                json.dumps({"languages": {"kr": {"title": {"scale": 0.5}}}}), encoding="utf-8"
            )
            out_path = root / "glow.json"

            res = run_script(
                "plan_figma_glow_effects.py",
                "--info-json", info_path,
                "--manifest", manifest_path,
                "--titles", "kr=2",
                "--output", out_path,
            )
            self.assertEqual(res.returncode, 0, res.stderr + res.stdout)
            data = json.loads(out_path.read_text())
            self.assertEqual(len(data["kr"]), 2)
            first = data["kr"][0]
            self.assertEqual(first["type"], "DROP_SHADOW")
            self.assertAlmostEqual(first["radius"], 16.5)
            self.assertAlmostEqual(first["offset"]["x"], 1.1)
            self.assertAlmostEqual(first["offset"]["y"], 2.3)
            self.assertAlmostEqual(first["spread"], 0.04)
            self.assertAlmostEqual(first["color"]["a"], 0.3)
            self.assertAlmostEqual(data["kr"][1]["radius"], 61.5)

            enabled_only = run_script(
                "plan_figma_glow_effects.py",
                "--info-json", info_path,
                "--manifest", manifest_path,
                "--titles", "kr=2",
                "--output", out_path,
                "--respect-enabled",
            )
            self.assertEqual(enabled_only.returncode, 0, enabled_only.stderr + enabled_only.stdout)
            self.assertEqual(len(json.loads(out_path.read_text())["kr"]), 1)

            bad = run_script(
                "plan_figma_glow_effects.py",
                "--info-json", info_path,
                "--manifest", manifest_path,
                "--titles", "kr=999",
                "--output", out_path,
            )
            self.assertNotEqual(bad.returncode, 0)

    def test_plan_figma_glow_effects_angle_offset_and_unscaled_style(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            shadows = [
                {"DropShadow": {"angle": 0.0, "distance": 4.0, "size": 2.0, "spread": 0.2,
                               "common": {"enabled": True, "opacity": 0.5},
                               "color": {"c": [0.25, 0.5, 0.75, 0.0]}}},
                {"DropShadow": {"angle": 0.0, "distance": 4.0, "size": 20.0, "spread": 0.2,
                               "common": {"enabled": True, "opacity": 0.5},
                               "color": {"c": [0.25, 0.5, 0.75, 0.0]}}},
                {"DropShadow": {"angle": 90.0, "distance": 4.0, "size": 10.0, "spread": 0.0,
                               "common": {"enabled": True, "opacity": 0.5},
                               "color": {"c": [0.25, 0.5, 0.75, 0.0]}}},
            ]
            info = {"layers": [{"id": 1, "name": "EN", "children": [
                {"id": 2, "name": "主标题", "effects": {"data": shadows}}]}]}
            info_path = root / "detail.json"
            info_path.write_text(json.dumps(info), encoding="utf-8")
            manifest_path = root / "manifest.json"
            manifest_path.write_text(
                json.dumps({"languages": {"en": {"title": {"scale": 0.5}}}}), encoding="utf-8"
            )
            out_path = root / "glow.json"

            res = run_script(
                "plan_figma_glow_effects.py",
                "--info-json", info_path,
                "--manifest", manifest_path,
                "--titles", "en=2",
                "--output", out_path,
            )
            self.assertEqual(res.returncode, 0, res.stderr + res.stdout)
            effects = json.loads(out_path.read_text())["en"]
            # size 2 <= default crisp threshold 5 is skipped
            self.assertEqual(len(effects), 2)
            left, down = effects
            self.assertAlmostEqual(left["radius"], 10.0)
            self.assertAlmostEqual(left["offset"]["x"], -2.0)
            self.assertAlmostEqual(left["offset"]["y"], 0.0)
            self.assertAlmostEqual(left["spread"], 0.2)
            self.assertAlmostEqual(left["color"]["r"], 0.25)
            self.assertAlmostEqual(left["color"]["g"], 0.5)
            self.assertAlmostEqual(left["color"]["b"], 0.75)
            self.assertAlmostEqual(left["color"]["a"], 0.5)
            self.assertEqual(left["visible"], True)
            self.assertEqual(left["blendMode"], "NORMAL")
            # angle 90 with y-down space points down (x ~ 0)
            self.assertAlmostEqual(down["radius"], 5.0)
            self.assertAlmostEqual(down["offset"]["x"], 0.0)
            self.assertAlmostEqual(down["offset"]["y"], 2.0)

            # Changing the title scale scales only radius/offset, never colour/opacity/spread.
            manifest_path.write_text(
                json.dumps({"languages": {"en": {"title": {"scale": 0.25}}}}), encoding="utf-8"
            )
            res2 = run_script(
                "plan_figma_glow_effects.py",
                "--info-json", info_path,
                "--manifest", manifest_path,
                "--titles", "en=2",
                "--output", out_path,
            )
            self.assertEqual(res2.returncode, 0, res2.stderr + res2.stdout)
            scaled = json.loads(out_path.read_text())["en"][0]
            self.assertAlmostEqual(scaled["radius"], 5.0)
            self.assertAlmostEqual(scaled["offset"]["x"], -1.0)
            self.assertAlmostEqual(scaled["spread"], 0.2)
            self.assertAlmostEqual(scaled["color"]["a"], 0.5)

            # Custom crisp threshold can keep the small shadow when requested.
            res3 = run_script(
                "plan_figma_glow_effects.py",
                "--info-json", info_path,
                "--manifest", manifest_path,
                "--titles", "en=2",
                "--crisp-max-size", 0,
                "--output", out_path,
            )
            self.assertEqual(res3.returncode, 0, res3.stderr + res3.stdout)
            self.assertEqual(len(json.loads(out_path.read_text())["en"]), 3)


    def test_check_line_break_review_enforces_punctuation_and_cut(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            manifest = {
                "languages": {
                    "pt": {"layers": [{"slug": "main-title", "mode": "split_vertical", "cut_x": 2494}]},
                    "fr": {"layers": [{"slug": "main-title", "mode": "split_vertical", "cut_x": 1848}]},
                    "en": {"layers": [{"slug": "main-title", "mode": "split_vertical", "cut_x": 1988}]},
                }
            }
            review = {
                "languages": {
                    "pt": {"title_copy": "Ao lado dos pôneis, brilhe em dobro", "lines": ["Ao lado dos pôneis,", "brilhe em dobro"], "break_kind": "punctuation", "cut_x": 2494, "rationale": "comma break", "ok": True},
                    "fr": {"title_copy": "Avec les poneys, brillons de concert", "lines": ["Avec les poneys,", "brillons de concert"], "break_kind": "punctuation", "cut_x": 1848, "rationale": "comma break", "ok": True},
                    "en": {"title_copy": "Join the Ponies on a Celestial Journey", "lines": ["Join the Ponies on a", "Celestial Journey"], "break_kind": "phrase", "cut_x": 1988, "rationale": "phrase break", "ok": True},
                }
            }
            manifest_path = root / "manifest.json"
            review_path = root / "review.json"
            manifest_path.write_text(json.dumps(manifest), encoding="utf-8")
            review_path.write_text(json.dumps(review, ensure_ascii=False), encoding="utf-8")
            ok = run_script("check_line_break_review.py", "--review", review_path, "--manifest", manifest_path)
            self.assertEqual(ok.returncode, 0, ok.stderr + ok.stdout)

            # Breaking after a comma but not AT the comma must fail.
            bad = json.loads(json.dumps(review))
            bad["languages"]["pt"]["lines"] = ["Ao lado dos pôneis, brilhe", "em dobro"]
            review_path.write_text(json.dumps(bad, ensure_ascii=False), encoding="utf-8")
            fail = run_script("check_line_break_review.py", "--review", review_path, "--manifest", manifest_path)
            self.assertNotEqual(fail.returncode, 0)
            report = json.loads(fail.stdout)
            self.assertTrue(any("punctuation" in e for e in report["errors"]), report["errors"])

            # Reviewed cut must match the shipped split cut.
            bad2 = json.loads(json.dumps(review))
            bad2["languages"]["fr"]["cut_x"] = 999
            review_path.write_text(json.dumps(bad2, ensure_ascii=False), encoding="utf-8")
            fail2 = run_script("check_line_break_review.py", "--review", review_path, "--manifest", manifest_path)
            self.assertNotEqual(fail2.returncode, 0)
            self.assertTrue(any("cut_x" in e for e in json.loads(fail2.stdout)["errors"]))

            # Missing review entry for a shipped language must fail.
            bad3 = json.loads(json.dumps(review))
            del bad3["languages"]["en"]
            review_path.write_text(json.dumps(bad3, ensure_ascii=False), encoding="utf-8")
            fail3 = run_script("check_line_break_review.py", "--review", review_path, "--manifest", manifest_path)
            self.assertNotEqual(fail3.returncode, 0)


if __name__ == "__main__":
    unittest.main()
