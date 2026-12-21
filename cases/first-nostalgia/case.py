"""Explore the published case, check the data, or export a local study project.

Python 3.11+, standard library only. No API, model, account or media required.
Only 'pair' invokes ffmpeg and ffprobe on an explicit local MP4.
"""
import argparse
from collections import Counter
import json
import math
from pathlib import Path
import subprocess
import sys

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]
PAIR = ("S09", "S26")


def read(name):
    return json.loads((HERE / "data" / name).read_text(encoding="utf-8"))


def require(ok, message):
    if not ok:
        raise ValueError(message)


def dump(value):
    return json.dumps(value, ensure_ascii=False, indent=2, allow_nan=False)


def snapshot(timeline, sound):
    data = json.dumps(dict(timeline=timeline, sound=sound), ensure_ascii=False,
                      separators=(",", ":"), allow_nan=False)
    return data.replace("<", r"\u003c")


def check(timeline, sound, metrics):
    shots = timeline["shots"]
    fps = timeline["fps"]
    require((fps, timeline["frames"], timeline["width"], timeline["height"]) ==
            (24, 7968, 2112, 960), "master format")
    require(len(shots) == len(metrics["shots"]) == 38, "expected 38 shots")
    require(len(sound["cues"]) == metrics["audio"]["final_cues"] == 34, "voice count")
    require(sound["duration"] * fps == timeline["frames"], "duration")
    require(metrics["timeline"]["frame_count"] == timeline["frames"] and
            metrics["timeline"]["fps"] == fps, "metrics time base")
    last = 0
    for i, cue in enumerate(sound["cues"], 1):
        require(cue["id"] == i and last <= cue["start"] < cue["end"] <= sound["duration"]
                and cue["role"].strip(), f"voice {i}")
        last = cue["end"]
    sources, counts = Counter(), Counter()
    previous, parts = 0, []
    for i, (s, m) in enumerate(zip(shots, metrics["shots"]), 1):
        key = f"S{i:02d}"
        a, b = s["start_frame"], s["end_frame"]
        require(s["id"] == m["id"] == key, f"shot order {key}")
        require(all(type(n) is int for n in (a, b, s["still_frame"])) and
                previous == a <= s["still_frame"] < b, f"range {key}")
        require((a, b, b-a) == (m["start_frame"], m["end_frame"], m["frame_count"]),
                f"frame ledger {key}")
        require(s["units"] and set(s["units"]) <= timeline["units"].keys(), f"units {key}")
        require(all(s[k].strip() for k in ("name", "visual", "sound", "cut")), f"notes {key}")
        require(s["source"] == m["source"], f"origin {key}")
        starts = sum(a <= c["start"] * fps < b for c in sound["cues"])
        require(starts == m["voice_cues"], f"cue starts {key}")
        image = (HERE / "images" / (key + ".webp")).read_bytes()
        require(image[:4] == b"RIFF" and image[8:12] == b"WEBP" and
                int.from_bytes(image[4:8], "little") + 8 == len(image), f"image {key}")
        if not parts or parts[-1] != s["part"]:
            parts.append(s["part"])
        previous = b
        sources[m["source"]] += b - a
        counts[m["source"]] += 1
    require(previous == timeline["frames"], "missing tail")
    require(parts == [p["id"] for p in timeline["chapters"]] == list("ABCDEF"), "chapters")
    for k, record in metrics["sources"].items():
        require((sources[k], counts[k]) == (record["frame_count"], record["shot_count"]),
                f"source totals {k}")
    require(set(sources) == set(metrics["sources"]), "unknown source")
    timing = metrics["timing"]
    bins = timing["coverage_by_concurrent_frames_ms"]
    require(sum(bins.values()) == timing["span_ms"], "frame coverage")
    require(sum(int(k)*v for k, v in bins.items()) == timing["frame_time_ms"], "worker time")
    require(sum(d["frame_count"] for d in metrics["devices"].values()) == sources["cycles"],
            "frame log total")
    for k,r in metrics["requests"].items():
        require(r["attempts"] == r["successful"] + r["failed"], f"requests {k}")
    tables = {s["shot"]:s for s in sound["comparisons"]}
    env = sound["envelope"]
    for key in PAIR:
        s = shots[int(key[1:])-1]
        a, b = s["start_frame"], s["end_frame"]
        require((a/fps, b/fps) == (tables[key]["start"], tables[key]["end"])
                and b-a == 192, f"repeat {key}")
        require(not any(c["start"]*fps < b and c["end"]*fps > a for c in sound["cues"]),
                f"unexpected voice {key}")
        require(len(env[key]) == 160 and env["step"] == .05 and
                all(math.isfinite(v) and -96 <= v <= 0 for v in env[key]), f"envelope {key}")
        # Combine five equal-width RMS windows in linear power, not in dB.
        for beat, offset in (("first", 20), ("before", 60), ("during", 100)):
            window = env[key][offset:offset+5]
            level = 10 * math.log10(sum(10 ** (v/10) for v in window) / len(window))
            require(abs(level - tables[key][beat]["dbfs"]) < .01, f"RMS {key} {beat}")
    delta = tables["S26"]["during"]["dbfs"] - tables["S09"]["during"]["dbfs"]
    require(abs(delta - sound["measurement"]["thirdBeatDeltaDb"]) < .001, "third beat")
    require(env["S09"][:90] == env["S26"][:90], "first 90 RMS bins")
    require((HERE/"images/S09.webp").read_bytes() == (HERE/"images/S26.webp").read_bytes(),
            "paired stills")
    html = (HERE/"index.html").read_text(encoding="utf-8")
    require('id="study">' + snapshot(timeline, sound) + '</script>' in html,
            "viewer data out of date")
    return dict(result="PASS", shots=len(shots), frames=previous, seconds=previous/fps,
                voice_cues=len(sound["cues"]), third_beat_delta_db=round(delta, 2),
                scope="Published data and stills only. No original video or artistic review.")


def card(timeline, sound, shot):
    a, b = shot["start_frame"], shot["end_frame"]
    fps = timeline["fps"]
    return dict(reference=timeline["title"], fps=fps, **shot,
                source_notes={k:timeline["units"][k] for k in shot["units"]},
                voice=[c for c in sound["cues"] if c["start"]*fps < b and c["end"]*fps > a])


def new_folder(dest):
    dest = dest.expanduser().absolute()
    require(not dest.exists() and not dest.is_symlink(), "choose an unused directory")
    require(dest.parent.is_dir(), "parent directory does not exist")
    dest = dest.resolve()
    require(not dest.is_relative_to(HERE), "keep the study project outside the case")
    if (REPO / "film.py").exists():
        require(not dest.is_relative_to(REPO), "keep the study project outside the repository")
    dest.mkdir(mode=0o700)
    (dest / "clips").mkdir()
    (dest / ".gitignore").write_text("*\n", encoding="utf-8")
    return dest


def exercise(dest):
    rows = read("rain-shots.json")
    require([s["id"] for s in rows] == ["S001","S002","S003"], "rain shots")
    require([s["seconds"] for s in rows] == [4,3,4], "rain timing")
    dest = new_folder(dest)
    with (dest / "shots.json").open("x", encoding="utf-8", newline="\n") as f:
        f.write(dump(rows) + "\n")
    with (dest / "project.md").open("x", encoding="utf-8", newline="\n") as f:
        f.write("# 两把伞 · 三镜练习\n\n先听见，后认出。试着拿掉第一声水滴，再听一次。\n")
    return dict(project=str(dest), shots=len(rows), seconds=11, media_included=False)


def export(timeline, dest):
    dest = new_folder(dest)
    rows, dialog = [], []
    for i,s in enumerate(timeline["shots"], 1):
        key = f"S{i:03d}"
        start = s["start_frame"] / timeline["fps"]
        end = s["end_frame"] / timeline["fps"]
        rows.append(dict(id=key, case_id=s["id"], text=s["name"], seconds=end-start,
                         prompt=s["visual"], sound=s["sound"], cut=s["cut"],
                         units=s["units"], source=s["source"]))
        dialog.append([start, end, s["id"] + " · " + s["name"]])
    for name, body in {
        "shots.json": dump(rows) + "\n",
        "study-dialog.json": dump(dialog) + "\n",
        "project.md": "# 镜头练习 · 那天我第一次怀旧\n\n"
                      "本目录是分析副本。text 为镜头名，prompt 为取景笔记，不含原文、原始提示或素材授权。\n"
                      "S009 与 S026 共用画面，声音不同。重用视觉源时不要误复制带声成品。\n"
                      "study-dialog.json 仅供同一版 332 秒视频按镜索引。换文章时另做文学映射。\n"
    }.items():
        with (dest/name).open("x", encoding="utf-8", newline="\n") as f:
            f.write(body)
    return dict(project=str(dest), shots=len(rows), media_included=False)


def compare(path):
    """Compare decoded frames of the two passages of a supplied 24 fps master."""
    movie = path.resolve(strict=True)
    require(movie.is_file(), "expected a local file")
    source = ["-protocol_whitelist", "file", "-f", "mov", "-i", str(movie)]
    probe = subprocess.check_output(
        ["ffprobe", "-v", "error", *source, "-select_streams", "v:0",
         "-show_entries", "stream=width,height,avg_frame_rate,start_time,duration,nb_frames",
         "-of", "json"])
    v = json.loads(probe)["streams"][0]
    require(v["avg_frame_rate"] == "24/1" and v["nb_frames"] == "7968" and
            abs(float(v["duration"])-332)<.001 and abs(float(v["start_time"]))<.001,
            "expected the zero-based 332 s, 24 fps edition")
    def hashes(t):
        out = subprocess.check_output(
            ["ffmpeg", "-nostdin", "-v", "error", "-xerror", "-ss", str(t), *source,
             "-map", "0:v:0", "-an", "-frames:v", "192", "-fps_mode", "passthrough",
             "-f", "framehash", "-hash", "sha256", "-"], text=True)
        rows = [line.split(",") for line in out.splitlines() if line and not line.startswith("#")]
        require(len(rows) == 192 and [int(row[2]) for row in rows] == list(range(192)),
                f"incomplete or variable-rate passage at {t}s")
        return [row[-1].strip() for row in rows]
    a, b = hashes(54), hashes(209)
    count = sum(x == y for x,y in zip(a,b))
    print(dump(dict(decoded_pairs=len(a), identical=count, width=v["width"], height=v["height"])))
    require(count == 192, "not bit-identical; a re-encode or a different edit may differ")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    cmd = parser.add_subparsers(dest="op", required=True)
    cmd.add_parser("check", help="cross-check public data and the offline viewer")
    cmd.add_parser("shot", help="inspect one or more shot cards").add_argument("ids", nargs="+")
    cmd.add_parser("export", help="write a new film.py study project").add_argument("dest", type=Path)
    cmd.add_parser("exercise", help="create a three-shot rain exercise").add_argument("dest", type=Path)
    cmd.add_parser("pair", help="test S09 and S26 on your local MP4").add_argument("movie", type=Path)
    args = parser.parse_args()
    timeline, sound = read("timeline.json"), read("sound.json")
    result = check(timeline, sound, read("metrics.json"))
    if args.op == "shot":
        shots = {s["id"]:s for s in timeline["shots"]}
        for key in args.ids:
            require(key in shots, f"unknown shot {key}; use S01 through S38")
        result = [card(timeline, sound, shots[k]) for k in args.ids]
    if args.op == "export":
        result = export(timeline, args.dest)
    if args.op == "exercise":
        result = exercise(args.dest)
    if args.op == "pair":
        return compare(args.movie)
    print(dump(result))


if __name__ == "__main__":
    if sys.stdout.encoding.lower() != "utf-8":
        sys.stdout.reconfigure(encoding="utf-8")
    try:
        main()
    except (OSError, ValueError, IndexError, KeyError, TypeError, subprocess.CalledProcessError) as e:
        sys.exit(f"case: {e}")
