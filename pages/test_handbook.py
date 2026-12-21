"""Offline regression tests for the film-to-handbook handoff. No real deployment."""
import copy
import runpy
import importlib.util
import json
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest
from unittest.mock import patch

from build import ROOT, load
from stage import check_package, stage
import verify

SKILL = ROOT / "skills" / "article-to-film"
spec = importlib.util.spec_from_file_location("handbook", SKILL / "scripts" / "handbook.py")
handbook = importlib.util.module_from_spec(spec)
spec.loader.exec_module(handbook)


class Handoff(unittest.TestCase):
    def setUp(self):
        work = tempfile.TemporaryDirectory()
        self.addCleanup(work.cleanup)
        self.base = Path(work.name).resolve()
        self.movie = self.base / "master.mp4"
        self.plan = self.base / "plan.json"
        self.candidate = self.base / "candidate"
        self.preview = self.base / "preview"
        self.root = self.base / "checkout"
        (self.root / "cases").mkdir(parents=True)
        self.data = load(SKILL / "assets" / "handbook.example.json")
        self.data["slug"] = "rehearsal"
        self.shot = self.candidate / "cases/rehearsal"
        self.info = dict(width=640, height=360, fps=24, frames=264)

    def draft(self):
        def pictures(movie, plan, diagrams, output):
            for s in plan["timeline"]["shots"]:
                shutil.copyfile(ROOT / "cases/first-nostalgia/images/S01.webp",
                                output / (s["id"] + ".webp"))

        self.movie.write_bytes(b"fixture")
        handbook.put(self.plan, self.data)
        with patch.object(handbook, "inspect", return_value=self.info), \
             patch.object(handbook, "media", side_effect=pictures):
            handbook.prepare(self.plan, self.movie, self.candidate)

    def install(self):
        return stage(self.candidate, install=True, root=self.root, movie=self.movie, plan=self.plan)

    def test_only_final_evidence_points_to_the_handbook(self):
        verify_evidence = runpy.run_path(str(SKILL / "scripts/film_gate.py"))["verify"]
        doc = dict(project_id="fixture", director="fixture", asset_mode="footage",
                   version="1", gates=[], issues=[])
        kinds = ["literary_map", "asset_manifest", "geometry", "lookdev",
                 "continuity", "screening", "technical"]
        for key, kind in zip("ABCDEFG", kinds):
            evidence = self.base / (key + ".txt")
            evidence.write_text("unit test " + kind, encoding="utf8")
            item = dict(kind=kind, path=evidence.name, sha256=handbook.digest(evidence))
            doc["gates"].append(dict(id=key, reviewer="test-1", owner="test-2",
                                     version="1", status="VERIFIED", evidence=[item]))
        for scope in ("trial", "final"):
            review = self.base / (scope + ".json")
            handbook.put(review, dict(doc, scope=scope))
            result = verify_evidence(review)
            self.assertIn("REQUIRES_INDEPENDENT", result["art_approval"])
            if scope == "trial":
                self.assertNotIn("after_independent_acceptance", result)
            else:
                step = result["after_independent_acceptance"]
                self.assertEqual(step["stage"], "L11")
                self.assertTrue((SKILL / step["protocol"]).is_file())

    def test_preview_with_local_navigation_and_review(self):
        self.data["review"]["limits"] = "<b>no markup</b>"
        self.draft()
        stage(self.candidate, self.preview)
        page = self.preview / "cases/rehearsal"
        self.assertIn('href="cases/rehearsal/index.html#S02"', (self.preview / "index.html").read_text("utf8"))
        body = (page / "index.html").read_text("utf8")
        self.assertIn('href="../../index.html"', body)
        self.assertIn('href="review.html"', body)
        self.assertNotIn("/tree/main/cases/rehearsal", body)
        for path in (self.preview / "viewer.js", page / "trail.js"):
            self.assertIn("protocol === 'file:'", path.read_text("utf8"))
        self.assertIn("&lt;b&gt;", (page / "review.html").read_text("utf8"))
        self.assertFalse(load(self.shot / "handbook.json")["publish"])
        self.assertFalse((self.preview / "receipt.json").exists())
        with self.assertRaisesRegex(ValueError, "new, separate"):
            stage(self.candidate, self.preview)

    def test_revision_prevents_install_and_no_overwrite(self):
        self.draft()
        with self.assertRaisesRegex(ValueError, "movie and --plan"):
            stage(self.candidate, install=True, root=self.root)
        for path in (self.movie, self.plan):
            original = path.read_bytes()
            path.write_bytes(original + b" ")
            with self.assertRaisesRegex(ValueError, "differs"):
                self.install()
            self.assertFalse((self.root / "cases/rehearsal").exists())
            path.write_bytes(original)
        installed = self.install()
        self.assertTrue(load(installed / "handbook.json")["publish"])
        self.assertFalse(load(self.shot / "handbook.json")["publish"])
        self.assertFalse((installed / "receipt.json").exists())
        with self.assertRaisesRegex(ValueError, "Case exists"):
            self.install()

    def test_package_file_allowlist_and_hashes(self):
        self.draft()
        extra = self.shot / "data" / "private.json"
        handbook.put(extra, {"note": "not for publication"})
        with self.assertRaisesRegex(ValueError, "Unexpected"):
            check_package(self.candidate)
        extra.unlink()
        (self.shot / "README.md").write_text("post-review change", encoding="utf8")
        with self.assertRaisesRegex(ValueError, "Regenerate"):
            self.install()

    def test_bad_plan_rejected(self):
        for path, value in [
            (("timeline", "shots", 0, "end_frame"), 94),
            (("timeline", "shots", 1, "still_frame"), 168),
            (("timeline", "frames"), 265),
            (("timeline", "chapters", 0, "question"), "D:/tmp/notes"),
            (("handbook", "trail", "steps", 0, "shot"), "S99"),
            (("handbook", "watch"), "https://chatgpt.com/share/placeholder"),
            (("cues",), [dict(start=8, end=12, role="outside")]),
            (("credits",), "file:///tmp/private"),
        ]:
            with self.subTest(path=path):
                plan = copy.deepcopy(self.data)
                target = plan
                for k in path[:-1]:
                    target = target[k]
                target[path[-1]] = value
                with self.assertRaises(ValueError):
                    handbook.validate(plan, self.info)

    def test_silent_master_with_comparison(self):
        self.data["handbook"]["comparison"] = dict(
            shots=["S01", "S03"], title="A/B", note="RMS", at=0, window=.2, duration=1)
        with patch.object(handbook, "run", return_value=b'{"streams":[]}'):
            with self.assertRaisesRegex(ValueError, "No audio track"):
                handbook.measure(self.movie, self.data)

    @unittest.skipUnless(shutil.which("ffmpeg") and shutil.which("ffprobe"), "FFmpeg not installed")
    def test_real_frame_extraction_and_crossing_cue(self):
        subprocess.run(["ffmpeg", "-nostdin", "-v", "error", "-n", "-f", "lavfi",
                        "-i", "testsrc2=s=160x90:r=24:d=11", "-threads", "1", "-vcodec", "mpeg4",
                        str(self.movie)], check=True)
        self.data["cues"] = [dict(start=3.95, end=4.1, role="voice across two shots")]
        self.data["timeline"]["chapters"][0]["question"] = "Why this cut?"
        handbook.put(self.plan, self.data)
        handbook.prepare(self.plan, self.movie, self.candidate)
        src, _, _ = check_package(self.candidate, self.movie, self.plan)
        self.assertEqual(len(list((src / "images").glob("*.webp"))), 3)
        self.assertEqual(load(src / "data/metrics.json")["voice_cues"], 1)
        self.assertEqual(load(src / "data/timeline.json")["shots"][0]["still_frame"], 48)
        self.assertIn("Why this cut?", (src / "shots.md").read_text("utf8"))

    def test_live_check_requires_correct_content_and_successful_run(self):
        site = self.base / "site"
        site.mkdir()
        (site / "index.html").write_bytes(b"new")
        with patch.object(verify.http.client, "HTTPSConnection") as factory:
            reply = factory.return_value.getresponse.return_value
            reply.status = 200
            reply.read.return_value = b"stale"
            with self.assertRaisesRegex(ValueError, "index.html"):
                verify.check_site(site)
            reply.read.return_value = b"new"
            self.assertEqual(verify.check_site(site), 1)
        run = dict(id=15, head_sha="abc", head_branch="gh-pages", name="pages build and deployment",
                   status="queued", conclusion=None, run_started_at="2026", html_url="test")
        with patch.object(verify, "get", side_effect=lambda _: json.dumps(dict(workflow_runs=[run]))):
            with self.assertRaisesRegex(ValueError, "queued"):
                verify.deployment("abc")
            run.update(status="completed", conclusion="success")
            self.assertEqual(verify.deployment("abc"), "test")
            with self.assertRaisesRegex(ValueError, "No Pages deployment"):
                verify.deployment("xyz")


if __name__ == "__main__":
    unittest.main()
