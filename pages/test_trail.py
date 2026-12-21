"""Offline checks for the optional, film-specific viewing exercise."""
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from build import ROOT, build, load, trail


def exercise(key):
    return dict(title="门缝里的光", prompt="先看门槛。",
                steps=[dict(shot=key, ask="光从哪边来？", reveal="门下的光落在鞋尖。")],
                closing="再看一遍，哪一刻你猜到门外有人？")


class ViewingTrail(unittest.TestCase):
    def test_public_fields_and_independent_steps(self):
        spec = exercise("S02")
        spec["steps"] += [dict(shot="S01", ask=" 谁先动？ ", reveal="影子。"),
                          dict(shot="S02", ask="这一次呢？", reveal="鞋尖。")]
        spec["draft"] = spec["steps"][0]["raw"] = "private"
        out = trail(spec, {"S01", "S02"})
        self.assertEqual(set(out), {"title", "prompt", "steps", "closing"})
        self.assertEqual([s["shot"] for s in out["steps"]], ["S02", "S01", "S02"])
        self.assertEqual(out["steps"][1]["ask"], "谁先动？")
        for step in out["steps"]:
            self.assertEqual(set(step), {"shot", "ask", "reveal"})

    def test_structure_and_exact_shot_references(self):
        spec = exercise("S01")
        bad = [None, False, "", [], {}, dict(spec, steps=[]), dict(spec, steps={}),
               dict(spec, steps="S01"), dict(spec, steps=[None]), dict(spec, steps=[{}])]
        for value in bad:
            with self.subTest(value=value), self.assertRaisesRegex(ValueError, "trail"):
                trail(value, {"S01"})
        for key in (None, 1, True, {}, [], "S02", "S1", "s01", "S001", " S01", "S01 ", "#S01"):
            with self.subTest(shot=key), self.assertRaisesRegex(ValueError, "shot"):
                trail(exercise(key), {"S01"})

    def test_required_text(self):
        for key in ("title", "prompt", "closing", "ask", "reveal"):
            for value in (None, "", "\n　 ", True, 1, {}, []):
                spec = exercise("S01")
                node = spec["steps"][0] if key in ("ask", "reveal") else spec
                if value is None:
                    del node[key]
                else:
                    node[key] = value
                with self.subTest(key=key, value=value), self.assertRaisesRegex(ValueError, key):
                    trail(spec, {"S01"})

    def test_local_assets_escaping_and_dialogue_coexistence(self):
        # Override manifests only in memory. Leave the published cases untouched.
        selected = {"huiwen": "S015", "zhaohui": "S40", "first-nostalgia": None}
        attack = '</script><img src=x onerror="alert(1)">'

        def manifest(path):
            obj = load(path)
            if path.name == "handbook.json":
                slug = path.parent.name
                obj.pop("trail", None)
                if slug not in selected:
                    obj["publish"] = False
                elif selected[slug]:
                    obj["trail"] = dict(exercise(selected[slug]), title=attack, raw="unlisted-field")
                    obj["trail"]["steps"][0].update(reveal=attack, draft="unlisted-step")
            return obj

        with tempfile.TemporaryDirectory() as tmp, patch("build.load", side_effect=manifest):
            output = Path(tmp).resolve() / "site"
            build(ROOT / "cases", output)
            for slug, key in selected.items():
                folder = output / "cases" / slug
                page = (folder / "index.html").read_text(encoding="utf-8")
                data = json.loads(page.split('id="study">', 1)[1].split("</script>", 1)[0])
                for ext in ("css", "js"):
                    self.assertEqual((folder / ("trail." + ext)).is_file(), bool(key))
                    self.assertEqual((folder / ("huiwen." + ext)).is_file(), slug == "huiwen")
                for marker in ('id="trail"', 'href="#trail"', 'src="trail.js"', 'href="trail.css"'):
                    self.assertEqual(page.count(marker), int(bool(key)))
                self.assertEqual('id="dialogues"' in page, slug == "huiwen")
                self.assertEqual("trail" in data, bool(key))
                if key:
                    self.assertLess(page.index('src="../../viewer.js"'), page.index('src="trail.js"'))
                    self.assertNotIn("unlisted-", page)
                    self.assertNotIn(attack, page)
                    self.assertIn("&lt;/script&gt;&lt;img", page)
                    self.assertEqual(data["trail"]["steps"][0]["reveal"], attack)


if __name__ == "__main__":
    unittest.main()
