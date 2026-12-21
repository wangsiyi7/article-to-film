"""Build the public shot handbooks from opt-in case manifests. No network."""
import argparse
import html
import json
import math
from pathlib import Path
import re
import shutil
from string import Template
from urllib.parse import urlsplit

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
REPO = "https://github.com/wangsiyi7/article-to-film"
SITE = "https://wangsiyi7.github.io/article-to-film/"
esc = html.escape


def expect(condition, label):
    if not condition:
        raise ValueError(label)


def source(path):
    expect(path.is_file() and path.resolve() == path, f"Missing file or link: {path.name}")
    return path


def load(path):
    return json.loads(source(path).read_text(encoding="utf-8-sig"))


def text(value):
    expect(isinstance(value, str) and value.strip(), "Expected non-empty text")
    return value.strip()


def number(value):
    expect(type(value) in (int, float) and math.isfinite(value), "Expected finite number")
    return value


def integer(value):
    expect(type(value) is int, "Expected integer")
    return value


def frame_image(folder, key):
    p = source(folder / "images" / (key + ".webp"))
    with p.open("rb") as f:
        head = f.read(16)
    expect(head[:4] == b"RIFF" and head[8:12] == b"WEBP"
           and int.from_bytes(head[4:8], "little") + 8 == p.stat().st_size,
           f"Invalid WebP: {key}")
    return p


def compare(spec, sound, shots, fps):
    first, second = spec["shots"]
    expect(first != second and first in shots and second in shots, "Comparison shots")
    env = sound["envelope"]
    step, at, width = map(number, (env["step"], spec["at"], spec["window"]))
    expect(step > 0 and at >= 0 and width > 0, "Comparison timing")
    span = number(spec["duration"]) if "duration" in spec else None
    series = []
    for key in (first, second):
        s = shots[key]
        bins = [number(v) for v in env[key]]
        expect(1 <= len(bins) <= 4096 and all(-200 <= v <= 12 for v in bins),
               f"Invalid RMS bins: {key}")
        # Default to full shots. A declared window compares equal-length
        # prefixes only and must fit inside both cuts.
        length = (s["end_frame"]-s["start_frame"]) / fps
        expected = length if span is None else span
        expect(0 < expected <= length + 1e-8 and math.isclose(len(bins)*step, expected),
               f"Envelope duration: {key}")
        series.append(bins)
    n = len(series[0])
    expect(len(series[1]) == n and at+width <= n*step+1e-8 and
           all(math.isclose(v/step, round(v/step)) for v in (at, width)), "Window off grid")
    return dict(ids=[first, second], step=step, series=series, index=round(at/step),
                count=round(width/step), title=text(spec["title"]), note=text(spec["note"]))


def collect(folder, cfg):
    """Select only fields shown in the public interface, never the input directory."""
    slug = folder.name
    expect(re.fullmatch(r"[a-z0-9]+(?:-[a-z0-9]+)*", slug), "Use a lowercase slug")
    tl = load(folder/"data"/"timeline.json")
    fps, frames = number(tl["fps"]), integer(tl["frames"])
    expect(0 < fps <= 240 and frames > 0, "Invalid film timing")
    chapters = {}
    for c in tl["chapters"]:
        key = text(c["id"])
        expect(key not in chapters, f"Duplicate chapter: {key}")
        chapters[key] = text(c["name"])
    units, shots, parts = {}, {}, []
    cursor = 0
    for row in tl["shots"]:
        key = text(row["id"])
        expect(re.fullmatch(r"S[0-9]{2,6}", key) and key not in shots, f"Invalid shot: {key}")
        part = text(row["part"])
        if not parts or part != parts[-1]:
            parts.append(part)
        a, b = integer(row["start_frame"]), integer(row["end_frame"])
        expect(cursor == a < b, f"Non-contiguous shot: {key}")
        cursor = b
        ids = row.get("units", [])
        expect(isinstance(ids, list), "Expected unit list")
        for unit in ids:
            units[text(unit)] = text(tl["units"][unit])
        item = dict(id=key, part=part, start_frame=a, end_frame=b, units=ids)
        for field in ("name", "visual", "sound", "cut"):
            item[field] = text(row[field])
        if "still_frame" in row:
            frame = integer(row["still_frame"])
            expect(a <= frame < b, f"Still out of range: {key}")
            item["still_frame"] = frame
        if "source" in row:
            item["source"] = text(row["source"])
        frame_image(folder, key)
        shots[key] = item
    expect(shots and cursor == frames and parts == list(chapters), "Check chapters and last frame")
    cover = cfg.get("cover", next(iter(shots)))
    expect(cover in shots, "Cover must name a shot")
    watch = cfg.get("watch", "")
    if watch:
        url = urlsplit(watch)
        expect(watch.startswith("https://") and url.hostname and not url.username
               and not url.password and not any(c.isspace() for c in watch), "Use a public HTTPS URL")
    pairs = {}
    for a, b in cfg.get("pairs", []):
        expect(a != b and a in shots and b in shots and a not in pairs and b not in pairs,
               "Each shot may have one distinct partner")
        pairs[a], pairs[b] = b, a
    highlights = []
    for h in cfg.get("highlights", []):
        expect(h["shot"] in shots, "Unknown highlight")
        highlights.append(dict(shot=h["shot"], title=text(h["title"]), note=text(h["note"])))
    spec = cfg.get("comparison")
    cues = []
    if cfg.get("voice") is True or spec:
        sound = load(folder/"data"/"sound.json")
        if cfg.get("voice") is True:
            for i, c in enumerate(sound["cues"], 1):
                a, b = number(c["start"]), number(c["end"])
                expect(0 <= a < b <= frames/fps, f"Invalid cue {i}")
                cues.append(dict(id=i, start=a, end=b, role=text(c["role"])))
    strip = cfg.get("strip_columns")
    if strip is not None:
        expect(1 <= integer(strip) <= 64, "Invalid contact sheet width")
        frame_image(folder, "strip")
    study = dict(strip_columns=strip, title=text(tl["title"]), fps=fps, frames=frames,
                 chapters=[dict(id=k, name=v) for k, v in chapters.items()],
                 units=units, shots=list(shots.values()), cover=cover, cues=cues,
                 pairs=pairs, comparison=compare(spec, sound, shots, fps) if spec else None)
    return dict(slug=slug, order=integer(cfg.get("order", 0)), label=text(cfg["label"]),
                intro=text(cfg["intro"]), watch=watch, highlights=highlights, study=study)


def discover(cases):
    films = []
    for path in sorted(cases.glob("*/handbook.json")):
        try:
            cfg = load(path)
            if cfg.get("publish") is True:
                films.append(collect(path.parent, cfg))
        except (ValueError, KeyError, TypeError, AttributeError) as exc:
            raise ValueError(f"{path.parent.name}: {exc}") from exc
    expect(films, "No published handbooks")
    return sorted(films, key=lambda film: (-film["order"], film["slug"]))


def clock(seconds):
    m, s = divmod(round(seconds), 60)
    return f"{m:02d}:{s:02d}"


def render(file, **values):
    return Template(source(HERE/file).read_text(encoding="utf-8")).substitute(**values)


def stats(data):
    return f'{clock(data["frames"]/data["fps"])}　·　{len(data["shots"])} 镜　·　{data["fps"]} fps'


def watch(film):
    if not film["watch"]:
        return ""
    return f'<a class="watch" href="{esc(film["watch"])}" target="_blank" rel="noopener">看正片 ↗</a>'


def feature(film):
    data = film["study"]
    url = "cases/" + film["slug"] + "/"
    title = esc(data["title"])
    image = url + "images/" + data["cover"] + ".webp"
    cards = []
    for h in film["highlights"]:
        key = h["shot"]
        shot = next(s for s in data["shots"] if s["id"] == key)
        time = clock(shot["start_frame"]/data["fps"])
        cards.append(f'''<a class="entry" href="{url}#{key}">
<img src="{url}images/{key}.webp" width="1056" height="480" alt="" loading="lazy">
<span class="sub">{key}　/　{esc(h["note"])} <time>{time}</time></span>
<b>{esc(h["title"])}</b></a>''')
    jumps = f'<div class="entries">{"".join(cards)}</div>' if cards else ""
    return f'''<article class="edition" id="{film["slug"]}">
<div class="hero">
<img src="{image}" alt="{title}选帧" width="1056" height="480">
<div class="copy">
<p class="kicker">{esc(film["label"])}　 /　 {stats(data)}</p>
<h2>{title}</h2>
<p class="intro">{esc(film["intro"])}</p>
<div class="actions"><a class="primary" href="{url}">打开镜头手册　→</a>{watch(film)}</div>
</div></div>{jumps}</article>'''


def build(cases, output):
    films = discover(cases)
    expect(not output.exists() and not output.is_symlink(), "Choose a new output directory")
    output = output.resolve()
    expect(not output.is_relative_to(cases.resolve()), "Keep output outside cases")
    output.mkdir(parents=True)
    for name in ("site.css", "viewer.js", "mark.svg"):
        src = source(HERE/name)
        shutil.copyfile(src, output/name)
    links = ""
    if len(films) > 1:
        items = "".join(f'<a href="#{f["slug"]}"><span>{esc(f["label"])}</span>{esc(f["study"]["title"])}</a>' for f in films)
        links = f'<nav class="catalog" aria-label="跳至影片">{items}</nav>'
    common = dict(repo=REPO, site=SITE, logo=source(HERE/"mark.svg").read_text(encoding="utf-8"))
    home = render("library.html", **common, count=f"{len(films):02d}",
                  catalog=links, films="\n".join(map(feature, films)))
    (output/"index.html").write_text(home, encoding="utf-8")
    for film in films:
        slug, data = film["slug"], film["study"]
        dest = output/"cases"/slug
        (dest/"images").mkdir(parents=True)
        for row in data["shots"]:
            src = frame_image(cases/slug, row["id"])
            shutil.copyfile(src, dest/"images"/src.name)
        if data["strip_columns"]:
            shutil.copyfile(frame_image(cases/slug, "strip"), dest/"images"/"strip.webp")
        snapshot = json.dumps(data, ensure_ascii=False, separators=(",", ":"), allow_nan=False)
        page = render("handbook.html", **common, slug=slug, film=esc(data["title"]),
                      label=esc(film["label"]), intro=esc(film["intro"]), watch=watch(film),
                      cover=data["cover"], stats=stats(data), study=snapshot.replace("<", r"\u003c"),
                      compare='<a href="#compare">声音对照</a>' if data["comparison"] else "")
        (dest/"index.html").write_text(page, encoding="utf-8")
        print(f'{slug}  {stats(data)}')
    return films


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path, help="New directory for the public site")
    build(ROOT/"cases", parser.parse_args().output)
