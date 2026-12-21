"""Turn an edited shot plan into a private handbook candidate. Never uploads.

Python 3.11+, ffmpeg and ffprobe. Supply the approved constant-rate MP4 and
a handwritten public-field plan. Example: assets/handbook.example.json.
"""
from __future__ import annotations

import argparse
from fractions import Fraction
import hashlib
import json
import math
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
from urllib.parse import urlsplit


def require(ok, message):
    if not ok:
        raise ValueError(message)


def fields(obj, allowed, required=""):
    require(isinstance(obj, dict), "Expected an object")
    require(set(obj) <= set(allowed.split()), f"Unexpected field. Allowed here: {allowed}")
    require(set(required.split()) <= set(obj), f"Required fields: {required}")


def number(value, integer=False):
    require(type(value) in (int, float) and math.isfinite(value), "Invalid number")
    require(not integer or type(value) is int, "Expected an integer")
    return value


def text(value):
    require(isinstance(value, str) and value.strip(), "Empty editorial text")
    require(not re.search(
        r"(?i)(?:(?<![a-z0-9])[a-z]:[\\/]|file:/|/(?:users|home|private|tmp)/|"
        r"(?:chatgpt\.com/share|share\.gemini|flow\.google\.com/project)|"
        r"gh[pousr]_|\.dpapi|bearer\s+|-----begin |(?:password|api[_-]?key|secret|token)\s*[:=])",
        value), "Possible private data in public text")
    require(not any(ord(c) < 32 for c in value), "Use single-line fields")
    return value.strip()


def digest(path):
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def put(path, data):
    require(path.resolve() == path and not path.exists(), "Unsafe or used output")
    with path.open("x", encoding="utf-8", newline="\n") as f:
        if isinstance(data, str):
            f.write(data)
        else:
            json.dump(data, f, ensure_ascii=False, allow_nan=False, indent=2)
            f.write("\n")


def safe_input(path):
    require(path.is_absolute() and path.is_file() and path == path.resolve() and
            not path.is_symlink(), "Expected an absolute local file without links")
    if os.name == "nt":
        require(path.drive.upper() == "D:", "Keep working files on D:")
    return path


def safe_out(path):
    require(path.is_absolute() and path == path.resolve() and not path.is_symlink()
            and not path.exists() and path.parent.is_dir(), "Choose a new, absolute output folder")
    require(not any((p / ".git").exists() for p in path.parents),
            "Prepare outside a Git checkout")
    if os.name == "nt":
        require(path.drive.upper() == "D:", "Keep output on D:")
        for key in ("TEMP","TMP","TMPDIR"):
            if key == "TMPDIR" and not os.getenv(key):
                continue
            folder = Path(os.getenv(key, ""))
            require(folder.resolve().drive.upper() == "D:" and folder.is_dir(),
                    "Set TEMP, TMP and TMPDIR to a D-drive workspace")
    return path


def run(args):
    return subprocess.check_output(args, stdin=subprocess.DEVNULL,
                                   creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))


def inspect(movie):
    # Check every presentation timestamp. Average frame rate alone can hide VFR.
    args = ["ffprobe", "-v", "error", "-protocol_whitelist", "file", "-f", "mov",
            "-select_streams", "v:0", "-show_entries",
            "stream=width,height,avg_frame_rate,time_base:frame=best_effort_timestamp",
            "-of", "json", str(movie)]
    info = json.loads(run(args))
    require(info.get("streams") and info.get("frames"), "No decoded video in master")
    stream = info["streams"][0]
    rate = Fraction(stream["avg_frame_rate"])
    tick = Fraction(stream["time_base"])
    frames = info["frames"]
    require(frames and rate > 0 and tick > 0, "No usable video")
    for i, frame in enumerate(frames):
        pts = frame["best_effort_timestamp"]
        require(abs(pts*tick - i/rate) <= min(tick, 1/(4*rate)),
                f"Irregular or non-zero timestamps near frame {i}; use the locked CFR master")
    return dict(fps=float(rate), frames=len(frames), width=stream["width"], height=stream["height"])


def validate(plan, video):
    required = "slug edition handbook timeline review credits"
    fields(plan, required+" cues", required)
    slug = plan["slug"]
    require(re.fullmatch("[a-z0-9]+(?:-[a-z0-9]+)*", slug), "Invalid film slug")
    if os.name == "nt":
        reserved = getattr(os.path, "isreserved", lambda name: Path(name).is_reserved())
        require(not reserved(slug), "Reserved film name")
    for key in ("edition", "credits"):
        text(plan[key])
    review = plan["review"]
    fields(review, "premise choice evidence limits next", "premise choice evidence limits next")
    for v in review.values():
        text(v)
    tl, cfg = plan["timeline"], plan["handbook"]
    fields(tl, "title fps frames chapters units shots", "title fps frames chapters units shots")
    text(tl["title"])
    require(number(tl["frames"], True) == video["frames"] and
            math.isclose(number(tl["fps"]), video["fps"], rel_tol=1e-7),
            "Plan and movie duration or time base differ")
    parts = []
    for part in tl["chapters"]:
        fields(part, "id name question", "id name")
        if "question" in part:
            text(part["question"])
        parts.append(text(part["id"]))
        text(part["name"])
    require(parts and len(parts)==len(set(parts)), "Duplicate or missing chapter")
    for key, val in tl["units"].items():
        text(key)
        text(val)
    order, seen, used = [], set(), set()
    cursor = 0
    for shot in tl["shots"]:
        keys = "id name part start_frame end_frame visual sound cut units"
        fields(shot, keys+" still_frame source", keys)
        key = shot["id"]
        require(re.fullmatch("S[0-9]{2,6}", key) and key not in seen, "Invalid or duplicate shot")
        seen.add(key)
        a, b = number(shot["start_frame"],True), number(shot["end_frame"],True)
        require(cursor == a < b, f"{key} gap or overlap")
        cursor = b
        for name in ("name","visual","sound","cut","part"):
            text(shot[name])
        ids = shot["units"]
        require(isinstance(ids,list) and ids and set(ids) <= tl["units"].keys(),
                f"{key} must reference an editorial unit")
        used.update(ids)
        if not order or order[-1] != shot["part"]:
            order.append(shot["part"])
        src = text(shot.get("source","定剪选帧"))
        if src == "剪辑示意图":
            require("still_frame" not in shot, "A diagram must not claim an actual frame")
        else:
            at = number(shot.setdefault("still_frame", (a+b)//2), True)
            require(a <= at < b, f"{key} still outside shot")
        shot["source"] = src
    require(order == parts and cursor == video["frames"], "Check chapter order and last frame")
    require(used == tl["units"].keys(), "Omit unreferenced material")
    fields(cfg,"label order cover intro watch highlights pairs trail comparison", "label intro cover")
    text(cfg["label"])
    text(cfg["intro"])
    number(cfg.get("order",0),True)
    require(cfg["cover"] in seen, "Unknown cover")
    if "watch" in cfg:
        url = urlsplit(text(cfg["watch"]))
        require(url.scheme=="https" and url.hostname and not url.username and not url.password,
                "Use only an approved public HTTPS film URL")
    linked = set()
    for a,b in cfg.get("pairs",[]):
        require(a != b and {a,b} <= seen - linked, "Invalid shot pair")
        linked.update([a,b])
    for h in cfg.get("highlights",[]):
        fields(h,"shot title note","shot title note")
        require(h["shot"] in seen, "Unknown highlight")
        text(h["title"])
        text(h["note"])
    if "trail" in cfg:
        tr = cfg["trail"]
        fields(tr,"title prompt steps closing","title prompt steps closing")
        for k in ("title","prompt","closing"):
            text(tr[k])
        require(tr["steps"], "Empty trail")
        for step in tr["steps"]:
            fields(step,"shot ask reveal","shot ask reveal")
            require(step["shot"] in seen, "Unknown trail shot")
            text(step["ask"])
            text(step["reveal"])
    for cue in plan.get("cues",[]):
        fields(cue,"start end role","start end role")
        require(0 <= number(cue["start"]) < number(cue["end"]) <= tl["frames"]/tl["fps"],
                "Cue outside the master")
        text(cue["role"])
    tl.update(width=video["width"], height=video["height"])
    # Explicit staging decision. A preview must never opt itself into publication.
    cfg["publish"] = False
    cfg["voice"] = bool(plan.get("cues"))


def expression(numbers):
    # A balanced tree keeps long cuts below the FFmpeg expression recursion limit.
    if len(numbers) == 1:
        return f"eq(n,{numbers[0]})"
    mid = len(numbers)//2
    return f"({expression(numbers[:mid])}+{expression(numbers[mid:])})"


def media(movie, plan, diagrams, images):
    ff = ["ffmpeg", "-nostdin", "-v", "error", "-xerror", "-n",
          "-threads", "3", "-filter_threads", "2", "-protocol_whitelist", "file"]
    opts = ["-map_metadata", "-1", "-vcodec", "libwebp", "-quality", "87", "-threads", "2"]
    shots = plan["timeline"]["shots"]
    real = [s for s in shots if "still_frame" in s]
    for s in shots:
        if "still_frame" not in s:
            require(diagrams, f"Supply --diagrams with {s['id']}.webp")
            src = safe_input(diagrams / (s["id"]+".webp"))
            with src.open('rb') as f:
                header = f.read(12)
            require(header[:4] == b"RIFF" and header[8:12] == b"WEBP",
                    "Expected a WebP diagram")
            run(ff + ["-f","webp_pipe","-i",str(src),"-frames:v","1",*opts,
                      str(images/src.name)])
    for start in range(0,len(real),600):
        batch = real[start:start+600]
        selected = expression([s["still_frame"] for s in batch])
        vf = "select='"+selected+"',scale='min(1056,iw)':-2:flags=lanczos,setsar=1"
        run(ff + ["-f","mov","-i",str(movie),"-map","0:v:0","-vf",vf,
                  "-fps_mode","passthrough",*opts,"-f","image2","-start_number","1",
                  str(images/"take-%04d.webp")])
        for i, s in enumerate(batch,1):
            (images/f"take-{i:04}.webp").rename(images/(s["id"]+".webp"))
    if len(shots) >= 60:
        # Build a strip in editorial order even when shot IDs are non-consecutive.
        columns = 12
        with tempfile.TemporaryDirectory(dir=images) as work:
            for i, s in enumerate(shots,1):
                shutil.copyfile(images/(s["id"]+".webp"), Path(work)/f"{i:05}.webp")
            grid = f"tile={columns}x{math.ceil(len(shots)/columns)}:nb_frames={len(shots)}"
            vf = "scale=224:126:force_original_aspect_ratio=decrease,pad=224:126:(ow-iw)/2:(oh-ih)/2,"+grid
            run(ff + ["-start_number","1","-i",str(Path(work)/"%05d.webp"),"-vf",vf,
                      "-frames:v","1",*opts,str(images/"strip.webp")])
        plan["handbook"]["strip_columns"] = columns

def measure(movie, plan):
    """Measure two windows from the first audio stream. Never persist PCM."""
    import array

    spec = plan["handbook"]["comparison"]
    keys = "shots title note at window duration"
    fields(spec, keys+" takes", keys)
    text(spec["title"])
    text(spec["note"])
    tl = plan["timeline"]
    by_id = {s["id"]: s for s in tl["shots"]}
    ids = spec["shots"]
    require(isinstance(ids, list) and len(ids)==2 and all(k in by_id for k in ids),
            "Select two existing shots")
    step = .05
    at, width, length = (number(spec[k]) for k in ("at","window","duration"))
    require(0 <= at < at+width <= length+1e-8 and 0 < length <= 204.8 and
            all(abs(v/step-round(v/step)) < 1e-6 for v in (at,width,length)),
            "Use complete 50 ms bins and a non-empty comparison window")
    audio = json.loads(run(["ffprobe","-v","error","-protocol_whitelist","file","-f","mov",
                            "-select_streams","a:0","-show_entries",
                            "stream=sample_rate,channels,start_time","-of","json",str(movie)]))
    require(audio.get("streams"), "No audio track. Remove handbook.comparison or supply the aligned master.")
    info = audio["streams"][0]
    rate = int(info["sample_rate"])
    channels = info["channels"]
    require(rate > 0 and rate % 20 == 0 and channels in (1,2) and
            abs(float(info["start_time"])) <= 1/rate, "Supply aligned mono/stereo audio")
    takes = spec.get("takes")
    if takes is not None:
        require(isinstance(takes, list) and len(takes)==2, "Provide two explicit takes")
        for label, item in zip(("A","B"),takes):
            fields(item,"key rate at_sample","key rate at_sample")
            require(item["key"] == label and number(item["rate"], True) == rate, "Take mismatch")
    else:
        require(ids[0] != ids[1], "Same-shot comparisons need two explicit takes")
    bins = round(length/step)
    block = rate//20
    total = block*bins
    env, starts = dict(step=step), []
    for i,key in enumerate(ids):
        shot = by_id[key]
        a, b = (round(shot[k]*rate/tl["fps"]) for k in ("start_frame","end_frame"))
        start = number(takes[i]["at_sample"],True) if takes else a
        require(a <= start and start+total <= b, "Comparison span exceeds its shot")
        if i and key == ids[0]:
            require(starts[0]+total <= start, "Overlapping windows")
        starts.append(start)
        data = array.array("f", run(["ffmpeg","-nostdin","-v","error","-xerror",
            "-protocol_whitelist","file","-f","mov","-i",str(movie),"-map","0:a:0",
            "-af",f"atrim=start_sample={start}:end_sample={start+total}",
            "-f","f32le","pipe:1"]))
        if sys.byteorder == "big":
            data.byteswap()
        require(len(data)==total*channels, "Truncated measurement")
        size = block*channels
        values = []
        for j in range(0,len(data),size):
            power = sum(x*x for x in data[j:j+size])/size
            require(math.isfinite(power), "Invalid audio")
            values.append(round(10*math.log10(max(1e-12,power)),2))
        env[takes[i]["key"] if takes else key] = values
    return {"envelope":env, "measurement":dict(stream="movie a:0 decoded", metric="RMS dBFS",
            sampleRate=rate, channels=channels, floor=-120, starts=starts, samples=total)}


def editorial(folder, plan, sound):
    tl = plan["timeline"]
    cfg = plan["handbook"]
    cues = plan.get("cues", [])
    stats = dict(title=tl["title"], edition=plan["edition"], fps=tl["fps"], frames=tl["frames"],
                 seconds=tl["frames"]/tl["fps"], shot_count=len(tl["shots"]), chapters=[],
                 voice_cues=len(cues), units=len(tl["units"]))
    sections = []
    for chapter in tl["chapters"]:
        shots = [s for s in tl["shots"] if s["part"] == chapter["id"]]
        a, b = shots[0]["start_frame"], shots[-1]["end_frame"]
        stats["chapters"].append(dict(**chapter, first=shots[0]["id"], last=shots[-1]["id"],
                                     start_frame=a, end_frame=b, frames=b-a,
                                     voice_starts=sum(a<=c["start"]*tl["fps"]<b for c in cues)))
        sections.append("## "+chapter["name"])
        if "question" in chapter:
            sections.append(chapter["question"])
        for s in shots:
            name = s["id"]
            sections.append(f"### {name}　{s['name']}\n\n"
                            f"![{name}](images/{name}.webp)\n\n"
                            f"{s['source']} · [{s['start_frame']}, {s['end_frame']})\n\n"
                            f"{s['visual']}\n\n{s['sound']}\n\n{s['cut']}")
    review = plan["review"]
    intro = f"# {tl['title']}\n\n{plan['edition']} · {len(tl['shots'])} 镜 · {tl['fps']} fps\n\n"
    intro += cfg["intro"]+"\n\n[逐镜阅读](shots.md) · [复盘](guides/retrospective.md)"
    intro += " · [时间轴](data/timeline.json) · [统计](data/metrics.json)"
    if cues or sound:
        intro += " · [声音意图](data/sound.json)"
        put(folder/"data/sound.json", dict(duration=stats["seconds"],cues=cues,**sound))
    intro += "\n\n## 素材与署名\n\n"+plan["credits"]+"\n"
    labels = {"premise":"决定性问题","choice":"为什么这样剪","evidence":"观察与证据",
              "limits":"仍未证实","next":"下一次怎样试"}
    report = "\n\n".join("## "+v+"\n\n"+review[k] for k,v in labels.items())
    put(folder/"guides/retrospective.md", "# 制作复盘\n\n"+report+"\n")
    put(folder/"README.md",intro)
    put(folder/"shots.md","# 逐镜阅读\n\n"+"\n\n".join(sections)+"\n")
    put(folder/"data/timeline.json",tl)
    put(folder/"data/metrics.json",stats)
    put(folder/"handbook.json",cfg)


def prepare(plan_file, movie, out, diagrams=None):
    safe_out(out)
    safe_input(movie)
    checksums = dict(movie=digest(movie), plan=digest(safe_input(plan_file)))
    plan = json.loads(plan_file.read_text(encoding="utf-8-sig"))
    video = inspect(movie)
    validate(plan, video)
    with tempfile.TemporaryDirectory(dir=out.parent) as temp:
        scratch = Path(temp).resolve()
        stage = scratch / "candidate"
        folder = stage/"cases"/plan["slug"]
        for name in ["images", "data", "guides"]:
            (folder/name).mkdir(parents=True)
        sound = measure(movie,plan) if "comparison" in plan["handbook"] else {}
        media(movie,plan,diagrams,folder/"images")
        editorial(folder,plan,sound)
        require(digest(movie) == checksums["movie"] and digest(plan_file) == checksums["plan"],
                "Input changed while preparing")
        files = {p.relative_to(folder).as_posix():digest(p) for p in sorted(folder.rglob("*"))
                 if p.is_file()}
        put(stage/"receipt.json", dict(slug=folder.name, version=1, master=video,
                                       input_sha256=checksums, files=files))
        safe_out(out)
        stage.rename(out)
    return dict(candidate=str(out/"cases"/plan["slug"]), receipt=str(out/"receipt.json"),
                shots=len(plan["timeline"]["shots"]), publish=False)


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("plan",type=Path,help="Absolute path to a public-field JSON plan")
    ap.add_argument("--movie",type=Path,required=True,help="Absolute path to a CFR film MP4")
    ap.add_argument("--out",type=Path,required=True,help="New directory outside Git")
    ap.add_argument("--diagrams",type=Path,help="Approved WebPs for 剪辑示意图 rows")
    a = ap.parse_args()
    print(json.dumps(prepare(a.plan,a.movie,a.out,a.diagrams),ensure_ascii=False,indent=2))


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError, KeyError, TypeError, AttributeError, IndexError,
            ZeroDivisionError, subprocess.CalledProcessError) as error:
        sys.exit(f"handbook: {error}")
