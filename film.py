"""Local article planning, Flow handoff and rough cut. Python 3.10+."""
import argparse
import hashlib
import json
import math
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path


def init(article, root):
    source = article.read_text(encoding="utf-8-sig")
    paragraphs = re.split(r"\n(?:[ \t]*\n)+", source.strip())
    if not source.strip():
        raise ValueError("Empty article")
    template = Path(__file__).resolve().parent / "skills/article-to-film/assets/project.md"
    card = template.read_text(encoding="utf-8")
    shots = [dict(id=f"S{i:03}", text=p, prompt="", seconds=5)
             for i, p in enumerate(paragraphs, 1)]
    root.mkdir(mode=0o700, parents=True, exist_ok=False)
    (root / ".gitignore").write_text("*\n", encoding="utf-8")
    (root / "clips").mkdir()
    shutil.copyfile(article, root / "article.txt")
    (root / "project.md").write_text(card, encoding="utf-8")
    (root / "shots.json").write_text(
        json.dumps(shots, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"Edit {root / 'project.md'} and shots.json ({len(shots)} draft shots).")


def load(root):
    shots = json.loads((root / "shots.json").read_text(encoding="utf-8-sig"))
    if not isinstance(shots, list) or not shots:
        raise ValueError("Expected a nonempty array in shots.json")
    seen = set()
    for i, shot in enumerate(shots, 1):
        if not isinstance(shot, dict) or not all(
            isinstance(shot.get(key), str) for key in ("id", "text", "prompt")
        ):
            raise ValueError(f"Row {i} needs id, text and prompt strings")
        name = shot["id"]
        if not re.fullmatch(r"S[0-9]{3,}", name) or name in seen:
            raise ValueError(f"Row {i} needs a unique ID like S001")
        seen.add(name)
        seconds = shot.get("seconds")
        if type(seconds) not in (int, float) or not 0 < seconds < math.inf:
            raise ValueError(f"{name}: seconds must be positive and finite")
    return shots


def flow(root, shots):
    blocks = []
    for shot in shots:
        name = shot["id"]
        if not shot["prompt"].strip():
            raise ValueError(f"{name}: fill prompt in shots.json before export")
        blocks.append(f"--- {name} | {shot['seconds']} s | clips/{name}.mp4 ---\n"
                      + shot["prompt"].strip())
    target = root / "flow.txt"
    data = "\n\n".join(blocks) + "\n"
    if target.exists() and target.read_text(encoding="utf-8") == data:
        print(target)
        return
    with target.open("x", encoding="utf-8") as f:
        f.write(data)
    print(target)


def probe(path):
    if not path.is_file():
        raise ValueError(f"Missing clip: {path}")
    result = subprocess.run([
        "ffprobe", "-v", "error", "-protocol_whitelist", "file", "-f", "mov",
        "-show_streams", "-of", "json", str(path)
    ], check=True, capture_output=True)
    streams = json.loads(result.stdout)["streams"]
    video = next((s for s in streams if s["codec_type"] == "video"
                  and not s.get("disposition", {}).get("attached_pic")), None)
    if not video or not video.get("width") or not video.get("height"):
        raise ValueError(f"No video: {path}")
    seconds = float(video.get("duration", 0))
    if not 0 < seconds < math.inf:
        raise ValueError(f"Invalid video duration: {path}")
    digest = hashlib.sha256()
    with path.open("rb") as f:
        for block in iter(lambda: f.read(1024 * 1024), b""):
            digest.update(block)
    return dict(file=path.name, seconds=seconds, width=video["width"],
                height=video["height"], video_index=video["index"],
                audio=any(s["codec_type"] == "audio" for s in streams),
                sha256=digest.hexdigest())


def cut(root, clips):
    output = root / "review.mp4"
    if output.exists():
        raise FileExistsError(output)
    ff = ["ffmpeg", "-nostdin", "-v", "error", "-xerror", "-n"]
    # Bound memory and open input count on long projects.
    with tempfile.TemporaryDirectory(dir=root) as tmp:
        scratch = Path(tmp)
        files = []
        for i, clip in enumerate(clips):
            dest = scratch / f"{i}.mov"
            args = ff + ["-protocol_whitelist", "file", "-f", "mov",
                         "-i", str(root / "clips" / clip["file"])]
            if not clip["audio"]:
                args += ["-f", "lavfi", "-i", "anullsrc=r=48000:cl=stereo"]
            subprocess.run(args + [
                "-map", f"0:{clip['video_index']}", "-map", "0:a:0" if clip["audio"] else "1:a:0",
                "-vf", "setpts=PTS-STARTPTS,fps=24,scale=1280:720:force_original_aspect_ratio=decrease:"
                       "force_divisible_by=2,pad=1280:720:(ow-iw)/2:(oh-ih)/2,setsar=1,format=yuv420p",
                "-af", "asetpts=PTS-STARTPTS,apad", "-t", str(clip["seconds"]),
                "-c:v", "libx264", "-preset", "veryfast", "-crf", "20",
                "-c:a", "pcm_s16le", "-ar", "48000", "-ac", "2", str(dest)
            ], check=True)
            files.append(f"file '{dest.name}'\n")
        (scratch / "list.txt").write_text("".join(files), encoding="ascii")
        subprocess.run(ff + ["-f", "concat", "-safe", "1", "-i", "list.txt",
                             "-c:v", "copy", "-c:a", "aac", "-movflags", "+faststart", "review.mp4"],
                       check=True, cwd=scratch)
        result = scratch / "review.mp4"
        receipt = probe(result)
        with result.open("rb") as src, output.open("xb") as dest:
            shutil.copyfileobj(src, dest)
        print(json.dumps(receipt))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    for name, help_text in [
        ("init", "Create a new project from UTF-8 text"),
        ("flow", "Export prompts to flow.txt for manual use"),
        ("check", "Probe clips and print SHA-256 receipts"),
        ("cut", "Join clips in array order at actual duration into review.mp4")
    ]:
        sub = commands.add_parser(name, help=help_text)
        if name == "init":
            sub.add_argument("article", type=Path)
        sub.add_argument("project", type=Path)
    args = parser.parse_args()
    root = args.project.absolute()
    if args.command == "init":
        return init(args.article, root)
    shots = load(root)
    if args.command == "flow":
        return flow(root, shots)
    clips = [probe(root / "clips" / (s["id"] + ".mp4")) for s in shots]
    if args.command == "check":
        print(json.dumps(clips, indent=2))
    else:
        cut(root, clips)


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError, subprocess.CalledProcessError) as error:
        if getattr(error, "stderr", None):
            print(error.stderr.decode(errors="replace"), file=sys.stderr)
        sys.exit(f"film: {error}")
