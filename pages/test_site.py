"""Build checks with a second temporary film. No network and no cloud accounts."""
from html.parser import HTMLParser
import json
from pathlib import Path
import tempfile
import unittest

from build import ROOT, build, discover


class Links(HTMLParser):
    def __init__(self):
        super().__init__()
        self.urls = []

    def handle_starttag(self, tag, attrs):
        self.urls.extend(v for k, v in attrs if k in {"src", "href"})


class Handbooks(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name).resolve()
        self.cases = self.root / "cases"
        self.dest = self.root / "dist"
        self.pic = (ROOT / "cases/first-nostalgia/images/S02.webp").read_bytes()

    def add(self, slug="second", public=True, order=1):
        c = self.cases / slug
        (c / "images").mkdir(parents=True)
        (c / "data").mkdir()
        (c / "images/S01.webp").write_bytes(self.pic)
        (c / "images/unused.webp").write_bytes(self.pic)
        (c / "author.txt").write_text("not for the site", encoding="utf-8")
        self.write(c / "handbook.json", dict(label="Test", intro="A & B", order=order,
                                              publish=public, _internal="private config"))
        self.write(c / "data/timeline.json", dict(
            title="Light <雨>", fps=25, frames=50, _private="private note",
            chapters=[dict(id="A",name="One")],
            shots=[dict(id="S01", name="Cloud", part="A", start_frame=0, end_frame=50,
                        visual="light", sound="rain", cut="</script><script>alert(1)</script>",
                        private="private outtake")]))
        return c

    @staticmethod
    def write(path, data):
        path.write_text(json.dumps(data), encoding="utf-8")

    def test_incremental_and_opt_in(self):
        self.add()
        self.add("first", order=2)
        self.add("work", public=False)
        self.add("maybe", public="true")
        (self.cases/"absent").mkdir()
        films = build(self.cases, self.dest)
        self.assertEqual([f["slug"] for f in films], ["first", "second"])
        home = (self.dest/"index.html").read_text(encoding="utf-8")
        self.assertIn('href="#second"', home)
        self.assertIn("Light &lt;雨&gt;", home)
        self.assertEqual({p.name for p in (self.dest/"cases").iterdir()}, {"first", "second"})
        case = self.dest/"cases/second"
        self.assertEqual({p.name for p in case.rglob("*") if p.is_file()}, {"index.html", "S01.webp"})
        body = (case/"index.html").read_text(encoding="utf-8")
        self.assertNotIn("private ", body)
        self.assertNotIn("<script>alert", body)
        self.assertNotIn('href="#compare"', body)
        self.assertNotIn("看正片", body)
        self.assertIn("00:02", body)
        with self.assertRaisesRegex(ValueError, "new output"):
            build(self.cases, self.dest)

    def test_bad_shot_bounds(self):
        c = self.add()
        p = c/"data/timeline.json"
        data = json.loads(p.read_text(encoding="utf-8"))
        data["shots"][0]["start_frame"] = 1
        self.write(p, data)
        with self.assertRaisesRegex(ValueError, "Non-contiguous"):
            discover(self.cases)

    def test_bad_links(self):
        c = self.add()
        config = c/"handbook.json"
        value = json.loads(config.read_text(encoding="utf-8"))
        self.write(config, dict(value, watch="javascript:alert(1)"))
        with self.assertRaisesRegex(ValueError, "HTTPS"):
            discover(self.cases)
        self.write(config, dict(value, pairs=[["S01", "S02"]]))
        with self.assertRaisesRegex(ValueError, "partner"):
            discover(self.cases)

    def test_missing_still(self):
        c = self.add()
        (c/"images/S01.webp").rename(c/"images/other.webp")
        with self.assertRaisesRegex(ValueError, "Missing"):
            discover(self.cases)

    def test_release_rejects_removal(self):
        import publish
        from unittest.mock import patch
        self.add()
        build(self.cases, self.dest)
        (self.dest/".nojekyll").touch()
        paths = [p.relative_to(self.dest).as_posix() for p in self.dest.rglob("*") if p.is_file()]
        with patch.object(publish, "git", return_value="\n".join(paths+["cases/old/index.html"])) as cmd:
            with self.assertRaisesRegex(ValueError, "missing published paths"):
                publish.publish(self.dest, "main-version", "published-version")
            self.assertEqual(cmd.call_count, 1)

    def test_push_is_additive(self):
        import publish
        from unittest.mock import patch
        self.add()
        build(self.cases, self.dest)
        (self.dest/".nojekyll").touch()
        history = []
        def fake_git(*args, data=None):
            history.append(args)
            return {"ls-tree": ".nojekyll\nindex.html\nviewer.js\nsite.css",
                    "rev-parse": "old-tree" if args[-1].endswith("^{tree}") else "source",
                    "mktree": "new-tree", "hash-object": "image",
                    "commit-tree":"published", "push": "", "ls-remote":"published\trefs/heads/gh-pages"}[args[0]]
        with patch.object(publish, "git", side_effect=fake_git):
            publish.publish(self.dest, "source", "parent")
        self.assertIn(("push", "origin", "published:refs/heads/gh-pages"), history)
        self.assertIn(("commit-tree","new-tree","-p","parent","-m","Build shot handbooks from source"),
                      history)

    def test_registered_handbooks(self):
        import study
        for slug, total, chapters, cues, pair, span in [
            ("chenqing", 303, 20, 238, ("S001","S050"), 2.75),
            ("zhaohui", 76, 7, 78, ("S50","S51"), 3.25),
            ("first-nostalgia",38, 6, 34, ("S09","S26"), 8)
        ]:
            with self.subTest(slug=slug):
                case = study.entry(slug)
                stats = study.check(case)
                self.assertEqual((stats["shots"],stats["chapters"],stats["cues"]),
                                 (total,chapters,cues))
                t = case["study"]
                a,b = pair
                self.assertEqual(t["pairs"][a], b)
                self.assertEqual(t["pairs"][b], a)
                exp = t["comparison"]
                self.assertEqual(exp["ids"], [a,b])
                self.assertAlmostEqual(len(exp["series"][0])*exp["step"], span)
                if slug != "first-nostalgia":
                    self.assertEqual(t["strip_columns"],12)
                out = self.root / slug
                study.export(t, out)
                self.assertEqual(len(json.loads((out/"shots.json").read_text(encoding="utf-8"))),total)
                self.assertEqual(json.loads((out/"study-dialog.json").read_text(encoding="utf-8"))[-1][1],
                                 stats["seconds"])
                with self.assertRaises(ValueError):
                    study.export(t, out)

    def test_short_comparison_is_explicit(self):
        from build import compare
        meta = dict(shots=["S01","S02"], at=0, window=.25, title="Two windows",note="RMS")
        shots = dict(S01=dict(start_frame=0,end_frame=24), S02=dict(start_frame=24,end_frame=72))
        sound = dict(envelope=dict(step=.05,S01=[-20]*20,S02=[-21]*20))
        with self.assertRaises(ValueError):
            compare(meta, sound, shots, 24)
        self.assertEqual(compare(dict(meta,duration=1),sound,shots,24)["count"],5)
        with self.assertRaises(ValueError):
            compare(dict(meta,duration=2),sound,shots,24)
        with self.assertRaises(ValueError):
            compare(dict(meta,duration=1,at=.9),sound,shots,24)

    def test_voice_crosses_cut(self):
        import study
        t = study.entry("first-nostalgia")["study"]
        a, b = [study.card(t,s) for s in t["shots"][9:11]]
        self.assertEqual(a["voice"][-1]["id"], b["voice"][0]["id"])

    def test_public_links(self):
        films = build(ROOT/"cases", self.dest)
        first = next(f for f in films if f["slug"] == "first-nostalgia")
        self.assertEqual(len(first["study"]["shots"]), 38)
        self.assertEqual(first["study"]["pairs"]["S09"], "S26")
        self.assertEqual(first["study"]["comparison"]["index"], 100)
        for page in self.dest.rglob("*.html"):
            links = Links()
            links.feed(page.read_text(encoding="utf-8"))
            for url in links.urls:
                if url.startswith(("https://", "#")):
                    continue
                path = (page.parent/url.split("#")[0]).resolve()
                self.assertTrue(path.is_relative_to(self.dest))
                if path.is_dir():
                    path /= "index.html"
                self.assertTrue(path.is_file(), url)


if __name__ == "__main__":
    unittest.main()
