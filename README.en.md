# Article to Film

[中文](README.md) · [Agent instructions](AGENTS.md) · [Four film projects](README.md#公开片例)

[Local review canvas and Codex handoff](studio/README.md)

A local workflow for adapting prose into shots and assembling a review cut. Python 3.11+ recommended. The editorial templates are in Chinese. No account or API key is needed for the local workflow.

```sh
git clone https://github.com/wangsiyi7/article-to-film.git
cd article-to-film
python -B smoke.py
python -B film.py init examples/rain.txt ../rain-demo
```

Read project.md and replace the demo project's shots.json with [the worked example](examples/shots.json). For your own UTF-8 article, use a fresh directory, edit the paragraph drafts into shots, and supply a prompt for each. Keep unique IDs like S001. The array determines playback order.

```sh
python -B film.py flow ../rain-demo
```

Review flow.txt locally. Submit approved prompts manually in Google Flow or use your own footage. Put the chosen clips in the project as clips/S001.mp4 and clips/S002.mp4. For a packed Blender scene, the [video notebook](notebooks/Blender-Video-Share.ipynb) mounts your Drive and renders silent MP4. Review permissions and cost first, then verify the checksum and session shutdown. The optional [MCP bridge](plugins/colab-render-bridge/README.md) renders preset PNG previews only.

The optional [Triad Desk](plugins/triad-desk/README.md) tracks local handoffs between Codex, Antigravity and Gemini on Windows with a D: drive. Keep its workspace separate and copy accepted decisions into shots.json.

With FFmpeg (libx264, AAC) and ffprobe on PATH, run these commands. The first creates its own temporary test clips.

```sh
python -B smoke.py --media
python -B film.py check ../rain-demo
python -B film.py cut ../rain-demo
```

Look for review.mp4 in the project directory. Cuts use actual durations, scale to 720p at 24 fps and fill missing audio with silence. Archive previous outputs before rerunning. Review story, sound and rights separately before publication.
