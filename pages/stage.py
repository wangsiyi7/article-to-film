"""Preview a generated candidate, or install one reviewed case without committing or uploading."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import sys
import tempfile

from build import ROOT, build, collect, expect, load, source
from offline import offline


def sha(path):
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def absolute(path):
    expect(path.is_absolute() and path.resolve() == path and not path.is_symlink(),
           "Expected an absolute path without links")
    if os.name == "nt":
        expect(path.drive.upper() == "D:", "Choose a D-drive workspace")
    return path


def check_package(directory, movie=None, plan=None):
    directory = absolute(directory)
    expect(not directory.is_relative_to(ROOT), "Keep candidates outside this checkout")
    receipt = load(directory/"receipt.json")
    for label, path in (("movie", movie), ("plan", plan)):
        if path is not None:
            expect(sha(source(absolute(path))) == receipt["input_sha256"][label],
                   f"Current {label} differs from the reviewed candidate")
    slug = receipt["slug"]
    expect(receipt["version"] == 1 and re.fullmatch("[a-z0-9]+(?:-[a-z0-9]+)*", slug),
           "Invalid receipt or slug")
    src = absolute(directory/"cases"/slug)
    cfg = load(src/"handbook.json")
    expect(cfg["publish"] is False, "Expected an unpublished candidate")
    data = collect(src,cfg)["study"]
    master = receipt["master"]
    expect(master["frames"] == data["frames"] and
           abs(master["fps"] - data["fps"]) <= 1e-7 * data["fps"], "Master mismatch")
    files = {"README.md","shots.md","guides/retrospective.md","handbook.json",
             "data/timeline.json","data/metrics.json"}
    files.update("images/"+s["id"]+".webp" for s in data["shots"])
    if data["strip_columns"]:
        files.add("images/strip.webp")
    if cfg.get("voice") or cfg.get("comparison"):
        files.add("data/sound.json")
    present = set()
    for item in src.rglob("*"):
        absolute(item)
        if item.is_file():
            expect(item.stat().st_nlink == 1, "Unexpected hard link")
            present.add(item.relative_to(src).as_posix())
    expect(present == files == set(receipt["files"]), "Unexpected or missing candidate file")
    for name in files:
        expect(sha(src/name) == receipt["files"][name], f"Regenerate changed file: {name}")
    return src, cfg, receipt["files"]


def stage(directory, preview=None, *, install=False, movie=None, plan=None, root=ROOT):
    expect((preview is not None) != install, "Select --preview or --install")
    if install:
        expect(movie and plan, "For --install supply the reviewed --movie and --plan")
    src, cfg, hashes = check_package(directory, movie, plan)
    if preview is not None:
        dest = absolute(preview)
        expect(not dest.is_relative_to(root) and not dest.is_relative_to(directory)
               and not dest.exists() and dest.parent.is_dir(), "Choose a new, separate preview folder")
    else:
        expect(src.name != "rain-exercise", "Do not install the training example. Choose the film's own slug.")
        dest = absolute(root/"cases"/src.name)
        expect(dest.parent.is_dir() and not dest.exists(), "Case exists. Review it as a revision.")
    # Build using only receipt-bound files. No arbitrary recursive copy or Git commands.
    base = absolute(directory.parent)
    with tempfile.TemporaryDirectory(dir=base) as work:
        staging = Path(work).resolve()/"cases"
        film = staging/src.name
        for name, expected in hashes.items():
            path = absolute(film/name)
            path.parent.mkdir(exist_ok=True,parents=True)
            shutil.copyfile(absolute(src/name),path)
            expect(sha(path)==expected, f"Changed during copy: {name}")
        cfg["publish"] = True
        (film/"handbook.json").write_text(json.dumps(cfg,ensure_ascii=False,indent=2)+"\n",
                                         encoding="utf-8",newline="\n")
        generated = staging.parent/"rendered"
        if install:
            build(staging, generated)
        else:
            offline(staging, generated)
        chosen = film if install else generated
        # Use a new sibling so the final move stays on one filesystem.
        with tempfile.TemporaryDirectory(dir=dest.parent) as parent:
            ready = absolute(Path(parent).resolve()/"verified")
            shutil.copytree(chosen,ready)
            for p in chosen.rglob("*"):
                if p.is_file():
                    expect(sha(p) == sha(ready/p.relative_to(chosen)), "Verification failed")
            expect(not dest.exists() and not dest.is_symlink(), "Destination changed")
            ready.rename(dest)
    return dest


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("candidate", type=Path, help="Folder containing receipt.json")
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--preview", type=Path, help="Build just this film into a new local folder")
    mode.add_argument("--install", action="store_true", help="After review, add a NEW case to this checkout")
    parser.add_argument("--movie", type=Path, help="Approved master MP4, required on install")
    parser.add_argument("--plan", type=Path, help="Reviewed JSON plan, required on install")
    args = parser.parse_args()
    path = stage(args.candidate, args.preview, install=args.install, movie=args.movie, plan=args.plan)
    print("Installed locally. Not committed or deployed." if args.install else "Local preview.", path)


if __name__ == "__main__":
    try:
        main()
    except (OSError, KeyError, IndexError, TypeError, ValueError) as error:
        sys.exit(f"stage: {error}")
