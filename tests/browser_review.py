"""End-to-end test for the installed CLI. Run separately with Playwright."""
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from playwright.sync_api import sync_playwright


class BrowserReview(unittest.TestCase):
    def test_verification_summary_offline(self):
        import runpy
        from rea3d.verification import verify
        example = Path(__file__).resolve().parents[1]/"examples/vision-synthetic/verify.py"
        with tempfile.TemporaryDirectory() as folder, sync_playwright() as playwright:
            root = Path(folder)
            runpy.run_path(str(example))["generate"](root)
            verify(root/"photos", root/"out", root/"regions.json", labels=root/"pairs.json")
            browser = playwright.chromium.launch(executable_path=os.environ.get("REA_CHROME"))
            for width in (390,1280):
                page = browser.new_page(viewport={"width":width,"height":850}, offline=True)
                page.set_default_timeout(5000)
                page.goto((root/"out/verification.html").as_uri())
                self.assertEqual(page.locator("nav a").count(), 3)
                page.click("summary")
                self.assertTrue(page.evaluate("document.documentElement.scrollWidth<=innerWidth"))
                page.locator("nav a").last.click()
                self.assertTrue(page.url.endswith("#c2"))
                self.assertIn("Ciclo consistente", page.inner_text("#c2"))
                self.assertEqual(page.locator("img,script").count(), 0)
                page.close()
            browser.close()

    def test_contours_without_point_support(self):
        import runpy
        from rea3d.matching import match_directory
        from rea3d.review import build_review
        example = Path(__file__).resolve().parents[1]/"examples/vision-synthetic/contours.py"
        with tempfile.TemporaryDirectory() as folder, sync_playwright() as playwright:
            root = Path(folder)
            runpy.run_path(str(example))["generate"](root)
            match_directory(root/"photos", root/"detail", "detail", regions=root/"regions.json")
            html = root/"review.html"
            build_review(root/"photos", root/"detail/match-report.json", html)
            browser = playwright.chromium.launch(executable_path=os.environ.get("REA_CHROME"))
            for width in (390, 1280):
                with self.subTest(width=width):
                    page = browser.new_page(viewport={"width": width, "height": 850}, offline=True)
                    page.set_default_timeout(5000)
                    errors = []
                    page.on("pageerror", lambda e: errors.append(str(e)))
                    page.goto(html.as_uri())
                    page.wait_for_function("pair.ids.every(k=>views[k].naturalWidth>0)")
                    self.assertIn("4 formas", page.inner_text("#layoutInfo"))
                    self.assertTrue(page.is_disabled("#markers"))
                    self.assertTrue(page.evaluate("document.documentElement.scrollWidth<=innerWidth"))
                    before = page.locator("#scene").screenshot()
                    page.uncheck("#outlines")
                    self.assertNotEqual(before, page.locator("#scene").screenshot())
                    page.check("#outlines")
                    page.locator("#pairs button").last.click()
                    self.assertIn("Faltam formas", page.inner_text("#layoutInfo"))
                    self.assertEqual(errors, [])
                    page.close()
            browser.close()

    def test_detail_shape_review(self):
        from PIL import Image
        import numpy as np
        from rea3d.adaptive import _pack
        from rea3d.matching import match_directory
        from rea3d.review import build_review
        with tempfile.TemporaryDirectory() as folder, sync_playwright() as playwright:
            root = Path(folder)
            photos = root/"photos"
            photos.mkdir()
            items = {}
            for i in range(2):
                path = photos/f"{i}.png"
                Image.new("L", (200, 160), 50+i).save(path)
                area = np.ones((160, 200), bool)
                area[50:100, 40:80] = False
                items[path.name] = dict(sha256=hashlib.sha256(path.read_bytes()).hexdigest(),
                                        target=[0,0,1,1], group="", clahe=False, allow_auto=False,
                                        exclude=[], mask=_pack(area), method="guided", reviewed=True)
            regions = root/"reviewed.json"
            regions.write_text(json.dumps(dict(version=3, manual_only=True, images=items)))
            for name in ("detail", "sift"):
                match_directory(photos, root/name, name, regions=regions)
            html = root/"review.html"
            build_review(photos, root/"detail/match-report.json", html, root/"sift/match-report.json")
            browser = playwright.chromium.launch(executable_path=os.environ.get("REA_CHROME"))
            for width in (390,1280):
                with self.subTest(width=width):
                    page = browser.new_page(viewport={"width":width,"height":850},offline=True)
                    page.set_default_timeout(5000)
                    page.goto(html.as_uri())
                    self.assertIn("1,000", page.inner_text("#shape"))
                    self.assertIn("Poucos detalhes", page.inner_text("#summary"))
                    self.assertIn("DETAIL", page.inner_text("#warning"))
                    self.assertTrue(page.evaluate("document.documentElement.scrollWidth<=innerWidth"))
                    page.get_by_role("button", name="SIFT").click()
                    self.assertTrue(page.is_hidden("#shape"))
                    page.get_by_role("button", name="DETAIL").click()
                    self.assertTrue(page.is_visible("#shape"))
                    page.close()
            browser.close()

    def test_pixel_review_offline(self):
        from PIL import Image
        from rea3d.adaptive import adapt, load_regions, unpack
        from rea3d.matching import match_directory
        with tempfile.TemporaryDirectory() as folder, sync_playwright() as playwright:
            root = Path(folder)
            photos = root / "photos"
            photos.mkdir()
            for i in range(2):
                Image.new("RGB", (361, 241), (100+i, 100, 100)).save(photos/f"{i}.png")
            adapt(photos, root/"plan")
            regions = root/"plan/regions.json"
            data = json.loads(regions.read_bytes())
            for item in data["images"].values():
                item.update(target=[.1,.1,.9,.9], exclude=[[.2,.2,.3,.3]])
            regions.write_text(json.dumps(data))
            subprocess.run(["rea3d","vision","segment",photos,"--regions",regions,
                            "--output",root/"out"], check=True)
            browser = playwright.chromium.launch(executable_path=os.environ.get("REA_CHROME"))
            for width in (390,1280):
                with self.subTest(width=width):
                    page = browser.new_page(viewport={"width":width,"height":850},offline=True)
                    page.set_default_timeout(5000)
                    errors = []
                    page.on("pageerror", lambda e: errors.append(str(e)))
                    page.goto((root/"out/pixels.html").as_uri())
                    page.wait_for_function("image.naturalWidth>0")
                    self.assertTrue(page.evaluate("document.documentElement.scrollWidth<=innerWidth"))
                    self.assertTrue(page.is_disabled("#save"))
                    self.assertTrue(page.is_disabled("#confirm"))
                    page.click("#fill")
                    page.check("#confirm")
                    page.click("#canvas")
                    self.assertFalse(page.is_checked("#confirm"))
                    page.click("#undo")
                    page.click("#canvas")
                    page.check("#confirm")
                    page.click("#next")
                    page.wait_for_function("image.naturalWidth>0")
                    page.click("#add")
                    page.click("#canvas")
                    page.check("#confirm")
                    page.click("#prev")
                    self.assertTrue(page.is_checked("#confirm"))
                    with page.expect_download() as download:
                        page.click("#save")
                    path = root/f"pixels-{width}.json"
                    download.value.save_as(path)
                    reviewed = load_regions(path,set(data["images"]))
                    masks = [unpack(r["mask"],(361,241)) for r in reviewed["images"].values()]
                    self.assertFalse(masks[0][120,180])
                    self.assertFalse(masks[0][60,90])
                    self.assertTrue(masks[0][80,180])
                    self.assertTrue(masks[1][120,180])
                    report = match_directory(photos,root/str(width),regions=path)
                    self.assertEqual([i["region"] for i in report["images"]],["pixels"]*2)
                    self.assertEqual(errors,[])
                    page.close()
            browser.close()

    def test_named_reference_review(self):
        from PIL import Image
        import numpy as np
        with tempfile.TemporaryDirectory() as folder, sync_playwright() as playwright:
            root = Path(folder)
            photos = root / "photos"
            photos.mkdir()
            crop = np.random.default_rng(10).integers(0, 256, (180,220), dtype=np.uint8)
            Image.fromarray(crop).save(root/"crop.png")
            for n in range(2):
                frame = np.full((300,400), 200, dtype=np.uint8)
                frame[30:210, 50+n*25:270+n*25] = crop
                Image.fromarray(frame).save(photos/f"{n}.png")
            out = root/"plan"
            label = "base </script> teste"
            subprocess.run(["rea3d","vision","adapt",photos,"--output",out,"--reference",
                            root/"crop.png","--target",label], check=True)
            browser = playwright.chromium.launch(executable_path=os.environ.get("REA_CHROME"))
            for width in (390,1280):
                with self.subTest(width=width):
                    page = browser.new_page(viewport={"width":width,"height":850},offline=True)
                    page.goto((out/"regions.html").as_uri())
                    page.wait_for_function("image.naturalWidth>0")
                    self.assertTrue(page.evaluate("document.documentElement.scrollWidth<=innerWidth"))
                    self.assertIn(label, page.inner_text("#choice"))
                    page.click("#omit")
                    self.assertIn("Exclusões: 1",page.inner_text("#status"))
                    page.click("#undo")
                    page.click("#pick")
                    page.click("#next")
                    page.click("#pick")
                    with page.expect_download() as download:
                        page.click("#save")
                    regions = root/f"selected-{width}.json"
                    download.value.save_as(regions)
                    result = json.loads(regions.read_bytes())
                    for i,item in enumerate(result["images"].values()):
                        self.assertAlmostEqual(item["target"][0], (50+i*25)/400, delta=.01)
                        self.assertEqual(item["exclude"], [])
                    matched = root/f"reviewed-{width}"
                    subprocess.run(["rea3d","vision","match",photos,"--regions",regions,
                                    "--output",matched], check=True)
                    self.assertEqual(len(json.loads((matched/"match-report.json").read_bytes())["graph"]["edges"]),1)
                    page.close()
            browser.close()

    def test_photo_specific_confirmation(self):
        from PIL import Image
        with tempfile.TemporaryDirectory() as folder, sync_playwright() as playwright:
            root = Path(folder)
            photos = root / "photos"
            photos.mkdir()
            for i in range(2):
                photo = Image.new("RGB", (270, 170), "white")
                photo.paste("black", (60+i, 20, 210, 155))
                photo.save(photos / f"{i}.png")
            out = root / "plan"
            subprocess.run(["rea3d", "vision", "adapt", photos, "--request", "mão ao fundo",
                            "--output", out], check=True)
            browser = playwright.chromium.launch(executable_path=os.environ.get("REA_CHROME"))
            for width in (390, 1280):
                with self.subTest(width=width):
                    page = browser.new_page(viewport={"width": width, "height": 850}, offline=True)
                    page.goto((out / "regions.html").as_uri())
                    page.wait_for_function("overlay?.naturalWidth>0 && image.naturalWidth>0")
                    self.assertFalse(page.is_checked("#use"))
                    self.assertGreater(page.evaluate("ctx.getImageData(80,80,1,1).data[2]"), 60)
                    page.uncheck("#preview")
                    self.assertLess(page.evaluate("ctx.getImageData(80,80,1,1).data[2]"), 10)
                    page.check("#use")
                    page.click("#next")
                    self.assertFalse(page.is_checked("#use"))
                    page.click("#prev")
                    self.assertTrue(page.is_checked("#use"))
                    with page.expect_download() as download:
                        page.click("#save")
                    data = json.loads(download.value.path().read_text())
                    self.assertEqual([item["allow_auto"] for item in data["images"].values()], [True, False])
                    page.close()
            browser.close()

    def test_target_editor(self):
        with tempfile.TemporaryDirectory() as folder, sync_playwright() as playwright:
            root = Path(folder)
            photos = root / "photos"
            subprocess.run([sys.executable, "examples/vision-synthetic/matching.py", photos], check=True)
            out = root / "plan"
            subprocess.run(["rea3d", "vision", "adapt", photos, "--request", "mãos",
                            "--output", out], check=True)
            browser = playwright.chromium.launch(executable_path=os.environ.get("REA_CHROME"))
            for width in (1280, 390):
                with self.subTest(width=width):
                    page = browser.new_page(viewport={"width": width, "height": 850},
                                            offline=True, has_touch=True)
                    errors, requests = [], []
                    page.on("pageerror", lambda e: errors.append(str(e)))
                    page.on("request", lambda r: requests.append(r.url))
                    page.goto((out / "regions.html").as_uri())
                    page.wait_for_function("document.querySelector('canvas').width===640")
                    self.assertTrue(page.evaluate("document.documentElement.scrollWidth<=innerWidth"))
                    page.fill("#group", "base")
                    box = page.locator("#area").bounding_box()

                    def drag(start, end):
                        page.mouse.move(box["x"] + start*box["width"], box["y"] + start*box["height"])
                        page.mouse.down()
                        page.mouse.move(box["x"] + end*box["width"], box["y"] + end*box["height"])
                        page.mouse.up()

                    drag(.9, .1)
                    page.tap("#exclude")
                    drag(.2, .3)
                    page.click("#undo")
                    drag(.5, .6)
                    page.click("#next")
                    page.click("#prev")
                    self.assertEqual(page.input_value("#group"), "base")
                    with page.expect_download() as download:
                        page.click("#save")
                    regions = root / f"boxes-{width}.json"
                    download.value.save_as(regions)
                    data = json.loads(regions.read_text())
                    first = next(iter(data["images"].values()))
                    for value, expected in zip(first["target"], [.1, .1, .9, .9]):
                        self.assertAlmostEqual(value, expected, delta=.01)
                    self.assertEqual(len(first["exclude"]), 1)
                    self.assertAlmostEqual(first["exclude"][0][0], .5, delta=.01)
                    self.assertEqual(data["version"], 2)
                    self.assertFalse(any(item["allow_auto"] for item in data["images"].values()))
                    self.assertFalse(any(url.startswith("http") for url in requests))
                    self.assertEqual(errors, [])
                    subprocess.run(["rea3d", "vision", "match", photos, "--regions", regions,
                                    "--output", root / str(width)], check=True)
                    page.close()
            browser.close()

    def test_window_coverage(self):
        with tempfile.TemporaryDirectory() as folder, sync_playwright() as playwright:
            root = Path(folder)
            photos = root / "photos"
            subprocess.run([sys.executable, "examples/vision-synthetic/matching.py", photos], check=True)
            for mode, options in (("sift", ["--window", "1"]), ("orb", [])):
                subprocess.run(["rea3d", "vision", "match", photos, "--detector", mode,
                                "--output", root / mode, *options], check=True)
            first = root / "sift/match-report.json"
            # Legacy reports have no coverage field. Infer missing pairs by ID.
            report = json.loads(first.read_bytes())
            del report["coverage"]
            first.write_text(json.dumps(report))
            html = root / "review.html"
            subprocess.run(["rea3d", "vision", "review", photos, "--report", first,
                            "--compare", root / "orb/match-report.json", "--output", html], check=True)
            browser = playwright.chromium.launch(executable_path=os.environ.get("REA_CHROME"))
            for width in (390, 1280):
                page = browser.new_page(viewport={"width": width, "height": 850}, offline=True)
                page.goto(html.as_uri())
                self.assertEqual(page.inner_text("#total"), "2 / 3")
                self.assertIn("1 não avaliado", page.inner_text("#coverage"))
                self.assertIn("cobertura incompleta", page.inner_text("#note"))
                page.select_option("#filter", "photo-0003")
                self.assertIn("03 ↔ 01", page.inner_text("#pairs"))
                self.assertIn("Rejeitado", page.inner_text("#pairs"))
                self.assertEqual(page.locator("#pairs button").count(), 1)
                page.get_by_role("button", name="ORB", exact=True).click()
                self.assertEqual(page.inner_text("#total"), "3 / 3")
                self.assertIn("0 não avaliado", page.inner_text("#coverage"))
                page.close()
            browser.close()

    def test_private_review(self):
        with tempfile.TemporaryDirectory() as folder, sync_playwright() as playwright:
            root = Path(folder)
            photos = root / "photos"
            subprocess.run([sys.executable, "examples/vision-synthetic/matching.py", photos], check=True)
            for mode in ("sift", "orb"):
                subprocess.run(["rea3d", "vision", "match", photos, "--detector", mode,
                                "--output", root / mode], check=True)
            first = root / "sift/match-report.json"
            second = root / "orb/match-report.json"
            report = json.loads(first.read_bytes())
            html = root / "review.html"
            subprocess.run(["rea3d", "vision", "review", photos, "--report", first,
                            "--compare", second, "--output", html], check=True)
            browser = playwright.chromium.launch(executable_path=os.environ.get("REA_CHROME"))
            for width in (1280, 390):
                with self.subTest(width=width):
                    page = browser.new_page(viewport={"width": width, "height": 850}, offline=True)
                    errors, requests = [], []
                    page.on("pageerror", lambda e: errors.append(str(e)))
                    page.on("request", lambda r: requests.append(r.url))
                    page.goto(html.as_uri())
                    page.wait_for_function("Object.values(views).every(img=>img.naturalWidth>0)")
                    self.assertTrue(page.evaluate("document.documentElement.scrollWidth<=innerWidth"))
                    self.assertEqual(page.locator("#pairs button").count(), 3)
                    self.assertIn("03", page.inner_text("#note"))
                    page.check("#grid")
                    self.assertTrue(page.is_visible("#gridInfo"))
                    page.uncheck("#lines")
                    page.uncheck("#markers")
                    page.check("#markers")
                    page.check("#lines")
                    page.click("#plus")
                    self.assertEqual(page.inner_text("#fit"), "150%")
                    # Verify projection against known sample dimensions, across zoom levels.
                    x, y, x2, y2 = report["pairs"][0]["inlier_xyxy"][0]
                    for zoom in (1.5, 1):
                        if zoom == 1:
                            page.click("#fit")
                        w, h, u, v = page.evaluate("""() => {
                            const canvas=document.getElementById('scene');
                            return [canvas.clientWidth,canvas.clientHeight,dots.at(-1).u,dots.at(-1).v]
                        }""")
                        scale = (w-14)/1280
                        for actual, expected in zip(u+v, [(x+.5)*scale, (y+.5)*scale,
                                                         (w+14)/2+(x2+.5)*scale, (y2+.5)*scale]):
                            self.assertAlmostEqual(actual, expected, delta=1)
                        self.assertAlmostEqual(h, 480*scale, delta=1)
                    page.locator("#point").press("ArrowRight")
                    page.click("#flag")
                    page.select_option("#decision", "background")
                    page.get_by_role("button", name="ORB", exact=True).click()
                    self.assertEqual(page.input_value("#decision"), "pending")
                    page.get_by_role("button", name="SIFT", exact=True).click()
                    self.assertEqual(page.input_value("#decision"), "background")
                    self.assertEqual(page.input_value("#point"), "1")
                    self.assertEqual(page.inner_text("#flag"), "Remover marcação")
                    page.select_option("#filter", "photo-0003")
                    self.assertEqual(page.locator("#pairs button").count(), 2)
                    self.assertFalse(page.is_visible("#inspection"))
                    with page.expect_download() as download:
                        page.click("#save")
                    result = json.loads(download.value.path().read_text())
                    self.assertEqual(result["reviews"], [{
                        "detector": "sift", "report_sha256": hashlib.sha256(first.read_bytes()).hexdigest(),
                        "images": ["photo-0001", "photo-0002"], "decision": "background", "suspects": [1]
                    }])
                    self.assertFalse(any(url.startswith("http") for url in requests))
                    self.assertEqual(errors, [])
                    page.close()
            browser.close()


if __name__ == "__main__":
    unittest.main()
