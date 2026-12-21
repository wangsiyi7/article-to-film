"""Create a separate, navigable file:// edition with local production notes."""
import argparse
import os
from pathlib import Path
import re

from build import REPO, ROOT, build, esc, expect, source


def review_html(title, report):
    # A small safe subset for local reading. Never interpret raw HTML from notes.
    parts = []
    for block in re.split(r"\n\s*\n", report.strip()):
        header = re.fullmatch(r"#{1,5} (.+)", block.strip())
        if header:
            parts.append("<h2>" + esc(header[1]) + "</h2>")
        else:
            parts.append("<p>" + esc(block) + "</p>")
    return f"""<!doctype html>
<html lang="zh-CN"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>{esc(title)} · 制作复盘</title><link rel="stylesheet" href="../../site.css">
<style>
article{{max-width:44rem;margin:3rem auto;padding:0 1.25rem;overflow-wrap:anywhere}}
article p{{white-space:pre-wrap;line-height:1.9}} article h2{{font-size:1.2rem;margin-top:2em}}
article nav{{display:flex;flex-wrap:wrap;gap:1rem;margin:3rem 0}} article a{{text-decoration:underline}}
</style><article>
<nav><a href="../../index.html">全部手册</a><a href="index.html">返回镜头</a></nav>
<h1>{esc(title)}</h1>{"".join(parts)}
<nav><a href="index.html">返回镜头 ↑</a></nav></article></html>"""


def offline(cases, output):
    expect(output.is_absolute() and output == output.resolve() and not output.is_relative_to(ROOT),
           "Use a separate, absolute folder outside the checkout")
    if os.name == "nt":
        expect(output.drive.upper() == "D:", "Use a D-drive workspace")
    films = build(cases, output)
    index = output / "index.html"
    home = index.read_text(encoding="utf-8").replace('href="./"', 'href="index.html"')
    for film in films:
        slug = film["slug"]
        directory = f"cases/{slug}/"
        home = home.replace(f'href="{directory}', f'href="{directory}index.html')
        page = output / directory / "index.html"
        body = page.read_text(encoding="utf-8").replace('href="../../"', 'href="../../index.html"')
        report = cases / slug / "guides" / "retrospective.md"
        if report.is_file():
            notes = review_html(film["study"]["title"], source(report).read_text(encoding="utf-8-sig"))
            (page.parent / "review.html").write_text(notes, encoding="utf-8")
            body = body.replace(f'href="{REPO}/tree/main/cases/{slug}"', 'href="review.html"')
            body = body.replace("在 GitHub 阅读案例", "阅读本地复盘").replace("案例与复盘 ↗", "本地复盘 →")
        page.write_text(body, encoding="utf-8")
    index.write_text(home, encoding="utf-8")
    # A copied file URL would reveal the user's local directory. Copy a relative deep link instead.
    for script in [output / "viewer.js", *output.glob("cases/*/*.js")]:
        content = script.read_text(encoding="utf-8")
        content = re.sub(
            r"\b(url|link)\.href(?=[);,])",
            r"(\1.protocol === 'file:' ? 'index.html' + \1.hash : \1.href)", content,
        )
        script.write_text(content, encoding="utf-8")
    return films


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path, help="New local directory")
    args = parser.parse_args()
    offline(ROOT / "cases", args.output)
