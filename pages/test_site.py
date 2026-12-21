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


    def test_huiwen_source_and_recut(self):
        import study
        item = study.entry("huiwen")
        t = item["study"]
        self.assertEqual(study.check(item)["seconds"],787.25)
        self.assertEqual((len(t["shots"]),len(t["chapters"]),len(t["cues"])),(104,7,80))
        self.assertEqual(sum(s["source"]=="剪辑示意图" for s in t["shots"]),11)
        self.assertEqual([(s["start_frame"],s["end_frame"]) for s in t["shots"][7:16]],
                         list(zip([1143,1218,1644,1684,1732,1784,1860,1899,2212],
                                  [1218,1644,1684,1732,1784,1860,1899,2212,2356])))
        self.assertEqual(t["comparison"]["ids"],["S031","S031"])
        self.assertEqual(t["comparison"]["offsets"], [9703900/48000,10001986/48000])
        a,b = t["comparison"]["series"]
        self.assertEqual(len(a),40)
        self.assertEqual(a,b)
        self.assertEqual(len(t["dialogues"]),9)
        self.assertEqual([q["id"] for q in t["dialogues"] if q["relation"]=="单侧"],["Q6","Q7","Q8"])
        self.assertIsNone(t["dialogues"][5]["gemini"])
        self.assertIsNone(t["dialogues"][6]["chatgpt"])
        self.assertEqual(study.card(t,t["shots"][95])["dialogues"],[])
        self.assertIn("H01",t["shots"][95]["units"])
        self.assertEqual(study.card(t,t["shots"][55])["dialogues"][0]["id"],"Q4")
        self.assertEqual(study.card(t,t["shots"][59])["dialogues"][0]["id"],"Q4")
        self.assertEqual(sum(len(q[k]["responses"]) for q in t["dialogues"]
                             for k in ("chatgpt","gemini") if q[k]),14)
        study.export(t,self.dest)
        self.assertEqual(len(json.loads((self.dest/"shots.json").read_text(encoding="utf-8"))),104)

    def test_dialogue_ownership_and_public_fields(self):
        import study
        from build import dialogue_notes
        from unittest.mock import patch
        t = study.entry("huiwen")["study"]
        shots = {s["id"]:s for s in t["shots"]}
        groups = t["dialogues"]
        with patch("build.load",return_value=groups):
            groups[0]["private_note"] = "not public"
            projected = dialogue_notes(Path(),shots,t["cues"],t["fps"])
            self.assertNotIn("private_note",projected[0])
            groups[0]["chatgpt"]["id"] = "G01"
            with self.assertRaisesRegex(ValueError,"misattributed"):
                dialogue_notes(Path(),shots,t["cues"],t["fps"])
            groups[0]["chatgpt"]["id"] = "C01"
            groups[0]["gemini"]["shot"] = "S015"
            with self.assertRaisesRegex(ValueError,"misattributed"):
                dialogue_notes(Path(),shots,t["cues"],t["fps"])

    def test_two_windows_inside_one_shot(self):
        from build import compare
        meta = dict(shots=["S01","S01"],at=0,window=.5,title="Test",note="Note",duration=1)
        shots = dict(S01=dict(start_frame=24,end_frame=72))
        sound = dict(envelope=dict(step=.5,A=[-9,-2],B=[-9,-2]))
        with self.assertRaises(ValueError):
            compare(meta,sound,shots,24)
        meta["takes"] = [dict(key="A",rate=48000,at_sample=48000),
                         dict(key="B",rate=48000,at_sample=96000)]
        self.assertEqual(compare(meta,sound,shots,24)["offsets"],[1,2])
        for bad in (95999,96001,0,-1):
            meta["takes"][1]["at_sample"] = bad
            with self.assertRaises(ValueError):
                compare(meta,sound,shots,24)

    def test_dialogue_tools_only_on_huiwen(self):
        films = build(ROOT/"cases", self.dest)
        for case in films:
            folder = self.dest/"cases"/case["slug"]
            body = (folder/"index.html").read_text(encoding="utf8")
            special = case["slug"]=="huiwen"
            for marker in ('id="dialogues"','id="edit-time"','id="play-a"','id="your-turn"'):
                self.assertEqual(marker in body,special)
            self.assertEqual((folder/"huiwen.js").exists(),special)
            self.assertEqual((folder/"huiwen.css").exists(),special)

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
