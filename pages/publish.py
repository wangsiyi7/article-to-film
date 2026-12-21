"""Validate a public release locally. Add --publish to update the existing gh-pages branch."""
import argparse
import os
from pathlib import Path
import re
import subprocess
import tempfile

from build import ROOT, build, expect

BRANCH = "gh-pages"
REMOTE = "https://github.com/wangsiyi7/article-to-film.git"


def git(*args, data=None):
    return subprocess.check_output(
        ["git", *args], cwd=ROOT, input=data, timeout=180,
        env={**os.environ, "GIT_TERMINAL_PROMPT": "0", "GCM_INTERACTIVE": "Never"},
        creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0)
    ).decode("utf-8").strip()


def snapshot(folder):
    """Create objects only from build output. Never touch the user's Git index."""
    entries = []
    for entry in sorted(folder.iterdir()):
        expect(entry.resolve() == entry and not entry.is_symlink(), "No links in site output")
        expect(re.fullmatch("[a-zA-Z0-9_.-]+", entry.name) and entry.name != ".git",
               "Unsafe output name")
        if entry.is_dir():
            blob = "040000 tree " + snapshot(entry)
        else:
            blob = "100644 blob " + git("hash-object", "-w", "--stdin", data=entry.read_bytes())
        entries.append(f"{blob}\t{entry.name}\n")
    return git("mktree", data="".join(entries).encode("utf-8"))


def preflight():
    expect(git("remote", "get-url", "origin") == REMOTE and
           git("remote", "get-url", "--push", "--all", "origin") == REMOTE,
           "This publisher targets only the article-to-film origin")
    expect(git("branch", "--show-current") == "main", "Run on main")
    expect(not git("status", "--porcelain", "--untracked-files=all", "--ignored",
                   "--", "cases", "pages"), "Check uncommitted or ignored files under cases/ and pages/")
    head = git("rev-parse", "HEAD")
    expect(git("ls-remote", "origin", "refs/heads/main").split()[0] == head,
           "Publish the reviewed source to main first")
    git("fetch", "--no-tags", "--no-write-fetch-head", "origin",
        f"refs/heads/{BRANCH}:refs/remotes/origin/{BRANCH}")
    parent = git("rev-parse", f"refs/remotes/origin/{BRANCH}")
    return head, parent


def publish(folder, head, parent):
    before = set(git("ls-tree", "--name-only", "-r", parent).splitlines())
    after = {f.relative_to(folder).as_posix() for f in folder.rglob("*") if f.is_file()}
    expect({"index.html", ".nojekyll", "viewer.js", "site.css"} <= before,
           "Unexpected Pages branch. Review it manually.")
    removed = before - after
    expect(not removed, f"Additive release only. Check missing published paths {sorted(removed)[:5]}")
    expect(git("rev-parse", "HEAD") == head, "Source changed while building")
    tree = snapshot(folder)
    if git("rev-parse", parent+"^{tree}") == tree:
        print("Already up to date. No new deployment.")
        return
    commit = git("commit-tree", tree, "-p", parent, "-m", f"Build shot handbooks from {head}")
    git("push", "origin", commit + ":refs/heads/" + BRANCH)
    expect(git("ls-remote", "origin", "refs/heads/" + BRANCH).split()[0] == commit,
           "Check the remote branch before retrying")
    print("Published branch", commit)
    print("Check GitHub Pages deployment and the live URLs before reporting success.")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--publish", action="store_true", help="Push a fast-forward static commit")
    args = parser.parse_args()
    if args.publish:
        head, parent = preflight()
    base = Path(os.environ.get("TMPDIR") or os.environ.get("TEMP") or tempfile.gettempdir()).resolve()
    if os.name == "nt":
        expect(base.drive.upper() == "D:", "Set TMPDIR and TEMP to a D-drive workspace first")
    with tempfile.TemporaryDirectory(dir=base) as temp:
        folder = Path(temp).resolve() / "site"
        build(ROOT / "cases", folder)
        (folder/".nojekyll").touch()
        if args.publish:
            publish(folder, head, parent)
        else:
            print("Local check only. No network, commit or deployment.")


if __name__ == "__main__":
    main()
