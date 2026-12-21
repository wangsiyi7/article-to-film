"""Read-only GitHub Pages verification. Run after the publish command.

Checks the deployed commit and SHA-256 content of the public URLs generated
locally, including previously published paths. Re-run while a deployment settles.
"""
from concurrent.futures import ThreadPoolExecutor
import hashlib
import http.client
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import threading
from urllib.parse import urlsplit
import urllib.request

from build import ROOT, SITE, build, expect
from publish import BRANCH, REMOTE, git

API = "https://api.github.com/repos/wangsiyi7/article-to-film"


def get(url):
    request = urllib.request.Request(url, headers={
        "User-Agent": "article-to-film-release-check", "Cache-Control": "no-cache"})
    with urllib.request.urlopen(request, timeout=40) as r:
        expect(r.status == 200 and r.url == url, "Check unexpected response for "+url)
        return r.read()


def deployment(commit):
    page = json.loads(get(f"{API}/actions/runs?branch={BRANCH}&head_sha={commit}&per_page=20"))
    runs = [r for r in page["workflow_runs"] if r["head_sha"] == commit
            and r["head_branch"] == BRANCH and "pages" in r["name"].lower()]
    expect(runs, f"No Pages deployment found yet for {commit}")
    run = max(runs, key=lambda r: (r["run_started_at"], r["id"]))
    expect(run["status"] == "completed" and run["conclusion"] == "success",
           f"Deployment {run['id']} {run['status']} / {run['conclusion']}")
    return run["html_url"]


def check_site(folder):
    """Use relative paths in the output tree, never URLs supplied by a case."""
    names = sorted(p.relative_to(folder).as_posix() for p in folder.rglob("*") if p.is_file())
    # Keep one HTTPS connection per worker. Do not follow redirects or send credentials.
    site = urlsplit(SITE)
    local = threading.local()
    def read_live(suffix):
        if not getattr(local, "conn", None):
            local.conn = http.client.HTTPSConnection(site.hostname, timeout=35)
        local.conn.request("GET", site.path + suffix, headers={
            "User-Agent": "article-to-film-release-check", "Cache-Control": "no-cache"})
        reply = local.conn.getresponse()
        data = reply.read()
        expect(reply.status == 200, f"HTTP {reply.status}")
        return data

    def check(name):
        if Path(name).name == "index.html":
            suffix = name[:-len("index.html")]
        else:
            suffix = name
        expected = hashlib.sha256((folder / name).read_bytes()).digest()
        for attempt in range(2):
            try:
                data = read_live(suffix)
                return None if expected == hashlib.sha256(data).digest() else name
            except (OSError, ValueError, http.client.HTTPException) as exc:
                if getattr(local, "conn", None):
                    local.conn.close()
                    local.conn = None
                if attempt:
                    return f"{name} ({exc})"
    with ThreadPoolExecutor(max_workers=4) as pool:
        errors = [item for item in pool.map(check,names) if item]
    expect(not errors, f"{len(errors)} live files not verified: {errors[:5]}")
    return len(names)


def remote(ref):
    rows = git("ls-remote", "origin", "refs/heads/"+ref).split()
    expect(len(rows)==2 and rows[1]=="refs/heads/"+ref, f"Check remote {ref}")
    return rows[0]


def main():
    expect(git("remote","get-url","origin") == REMOTE and git("branch","--show-current")=="main",
           "Verify from the official main checkout")
    expect(git("remote", "get-url", "--push", "--all", "origin") == REMOTE, "Unexpected push URL")
    expect(not git("status","--porcelain","--untracked-files=all","--ignored","--","cases","pages"),
           "Uncommitted site sources")
    head, published = remote("main"), remote(BRANCH)
    expect(git("rev-parse","HEAD")==head, "Local version differs from main")
    url = deployment(published)
    temp = Path(os.environ.get("TMPDIR") or os.environ.get("TEMP") or tempfile.gettempdir()).resolve()
    if os.name == "nt":
        expect(temp.drive.upper()=="D:", "Use a D-drive workspace")
    with tempfile.TemporaryDirectory(dir=temp) as work:
        site = Path(work)/"site"
        cases = build(ROOT/"cases",site)
        count = check_site(site)
    expect(remote("main")==head and remote(BRANCH)==published, "Remote changed while verifying")
    print(json.dumps(dict(main=head, pages=published, deployment=url, verified_files=count,
                          films=[c["slug"] for c in cases], website=SITE), ensure_ascii=False))


if __name__=="__main__":
    try:
        main()
    except (KeyError, OSError, ValueError, subprocess.CalledProcessError) as exc:
        sys.exit(f"verify: {exc}")
