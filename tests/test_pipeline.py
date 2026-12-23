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


if __name__ == "__main__":
    unittest.main()
