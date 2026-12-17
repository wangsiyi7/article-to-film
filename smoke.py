"""Offline integration test. With --media, exercise actual FFmpeg and ffprobe."""
import json
from pathlib import Path
import subprocess
import sys
import tempfile

HERE = Path(__file__).resolve().parent


def main():
    with tempfile.TemporaryDirectory(dir=HERE) as tmp:
        project = Path(tmp) / "两把伞 demo"

        def run(action, *args, ok=True):
            result = subprocess.run([sys.executable, "-B", HERE / "film.py", action,
                                     *args, project], capture_output=True)
            if (result.returncode == 0) != ok:
                raise RuntimeError((action, result.stderr))
            return result.stdout

        run("init", HERE / "examples/rain.txt")
        run("init", HERE / "examples/rain.txt", ok=False)
        run("flow", ok=False)
        path = project / "shots.json"
        shots = json.loads((HERE / "examples/shots.json").read_text(encoding="utf8"))
        assert [s["text"] for s in shots] == [s["text"] for s in json.loads(path.read_text(encoding="utf8"))]
        for bad in ("../S001", "S002"):
            path.write_text(json.dumps([dict(shots[0], id=bad), shots[1]]), encoding="utf8")
            run("flow", ok=False)
        path.write_text(json.dumps(shots), encoding="utf8")
        run("flow")
        run("flow")
        export = (project / "flow.txt").read_text(encoding="utf8")
        assert all(s["prompt"] in export and s["text"] not in export for s in shots)
        run("check", ok=False)
        print("PASS init, validation, Flow export, missing clip")
        if "--media" in sys.argv:
            for idx, size in enumerate(["320x180", "180x320"]):
                audio = ["-f", "lavfi", "-i", "anullsrc"] if idx else []
                subprocess.run(["ffmpeg", "-v", "error", "-f", "lavfi", "-i",
                                "testsrc2=size=" + size, *audio, "-t", "1", "-c:v", "libx264",
                                project / "clips" / (shots[idx]["id"] + ".mp4")], check=True)
            clips = json.loads(run("check"))
            assert [c["audio"] for c in clips] == [False, True]
            receipt = json.loads(run("cut"))
            assert receipt["audio"] and abs(receipt["seconds"] - 2) < 0.1
            assert (receipt["width"], receipt["height"]) == (1280, 720)
            run("cut", ok=False)
            print("PASS probe, mixed media cut, overwrite protection")


if __name__ == "__main__":
    main()
