"""Inspect a public film or make a fresh film.py study project, entirely offline."""
import argparse
import json
from pathlib import Path
import sys

from build import ROOT, collect, expect, load


def check(case):
    """Verify extra editorial records when available, independent of the website."""
    data = case["study"]
    key = case["slug"]
    fps = data["fps"]
    stats_file = ROOT / "cases" / key / "data" / "metrics.json"
    shots = data["shots"]
    if stats_file.is_file():
        stats = load(stats_file)
        if "shot_count" in stats:
            expect(stats["shot_count"] == len(shots), "Shot count mismatch")
            expect(stats["frames"] == data["frames"] and stats["fps"] == fps, "Frame count mismatch")
            expect(stats["voice_cues"] == len(data["cues"]), "Cue count mismatch")
            expect(stats["units"] == len(data["units"]), "Unit count mismatch")
            expect(len(stats["chapters"]) == len(data["chapters"]), "Chapter count mismatch")
            for row, chapter in zip(stats["chapters"], data["chapters"]):
                group = [s for s in shots if s["part"] == chapter["id"]]
                start, end = group[0]["start_frame"], group[-1]["end_frame"]
                expect((chapter["id"], group[0]["id"], group[-1]["id"], start, end, end-start)
                       == tuple(row[k] for k in ("id","first","last","start_frame","end_frame","frames")),
                       "Chapter range mismatch")
                expect(sum(start <= c["start"] * fps < end for c in data["cues"]) == row["voice_starts"],
                       "Chapter cue count mismatch")
        if "shot_costs" in stats:
            rows = stats["shot_costs"]
            expect([r["id"] for r in rows] == [s["id"] for s in shots], "Missing time records")
            for kind in ["cinema", "reading"]:
                for chapter in stats["chapters"]:
                    total = sum(r[kind+"_s"] for s,r in zip(shots,rows) if s["part"] == chapter["id"])
                    expect(abs(total-chapter[kind+"_composite_seconds"]) < .011, "Timing drift")
    return dict(slug=key, title=data["title"], shots=len(shots), chapters=len(data["chapters"]),
                frames=data["frames"], fps=fps, seconds=round(data["frames"]/fps,3),
                cues=len(data["cues"]), pairs=len(data["pairs"])//2)


def entry(slug):
    expect(slug and slug.isascii() and all(c.islower() or c.isdigit() or c=="-" for c in slug),
           "Use a film directory name")
    folder = ROOT/"cases"/slug
    cfg = load(folder/"handbook.json")
    expect(cfg.get("publish") is True, "Expected a published case")
    return collect(folder, cfg)


def card(t, s):
    extra = {}
    if "dialogues" in t:
        extra["dialogues"] = [q for q in t["dialogues"] if q["id"] in s["units"]]
    return dict(**extra, reference=t["title"], fps=t["fps"], **s, pair=t["pairs"].get(s["id"]),
                source_notes={u:t["units"][u] for u in s["units"]},
                voice=[c for c in t["cues"] if c["start"]*t["fps"] < s["end_frame"]
                       and c["end"]*t["fps"] > s["start_frame"]])


def export(t, destination):
    dest = destination.expanduser().absolute()
    expect(not dest.exists() and not dest.is_symlink() and dest.parent.is_dir(),
           "Choose an unused name in an existing directory")
    dest = dest.resolve()
    expect(not dest.is_relative_to(ROOT), "Keep the study project outside the repository")
    cards, dialog = [], []
    for n, s in enumerate(t["shots"], 1):
        a, b = s["start_frame"]/t["fps"], s["end_frame"]/t["fps"]
        cards.append(dict(id=f"S{n:03d}", case_id=s["id"], text=s["name"],
                          seconds=round(b-a, 9), prompt=s["visual"], sound=s["sound"],
                          cut=s["cut"], units=s["units"]))
        dialog.append([a, b, s["id"]+" · "+s["name"]])
    dest.mkdir(mode=0o700)
    (dest/"clips").mkdir()
    files = {
        ".gitignore": "*\n",
        "shots.json": dumps(cards)+"\n",
        "study-dialog.json": dumps(dialog)+"\n",
        "project.md": f"# {t['title']} · 镜头练习\n\n"
                      "按镜号阅读剪辑设计。text 是镜头名，prompt 是画面提示。"
                      "没有原片、台词全文或素材授权。另做新片时先回到自己的文章。\n",
    }
    for name, content in files.items():
        with (dest/name).open("x", encoding="utf-8", newline="\n") as out:
            out.write(content)
    return dict(project=str(dest), shots=len(cards), media_included=False)


def dumps(data):
    return json.dumps(data, ensure_ascii=False, indent=2, allow_nan=False)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    subs = parser.add_subparsers(dest="op", required=True)
    subs.add_parser("check").add_argument("film", nargs="?")
    show = subs.add_parser("shot")
    show.add_argument("film")
    show.add_argument("ids", nargs="+")
    write = subs.add_parser("export")
    write.add_argument("film")
    write.add_argument("destination", type=Path)
    args = parser.parse_args()
    if args.op == "check":
        keys = [args.film] if args.film else [
            p.parent.name for p in sorted((ROOT/"cases").glob("*/handbook.json"))
            if load(p).get("publish") is True]
        expect(keys, "No published cases")
        print(dumps([check(entry(key)) for key in keys]))
        return
    case = entry(args.film)
    check(case)
    data = case["study"]
    if args.op == "shot":
        by_id = {s["id"]:s for s in data["shots"]}
        print(dumps([card(data,by_id[key]) for key in args.ids]))
    else:
        print(dumps(export(data,args.destination)))


if __name__ == "__main__":
    if sys.stdout.encoding.lower() != "utf-8":
        sys.stdout.reconfigure(encoding="utf-8")
    try:
        main()
    except (ValueError, KeyError, OSError, TypeError) as e:
        sys.exit(f"study: {e}")
