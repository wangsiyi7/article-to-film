[![Article to Film · The Day I First Felt Nostalgic](cases/first-nostalgia/images/cover.jpg)](https://wangsiyi7.github.io/article-to-film/)

# Article to Film

**[Open all interactive shot handbooks →](https://wangsiyi7.github.io/article-to-film/)** · [All handbooks](https://wangsiyi7.github.io/article-to-film/) · [Compare sound levels](https://wangsiyi7.github.io/article-to-film/cases/first-nostalgia/#compare)

[中文首页](README.md)　·　[Agent instructions](AGENTS.md)　·　[Film catalogue](README.md#公开片例)　·　[Download ZIP](https://github.com/wangsiyi7/article-to-film/archive/refs/heads/main.zip)

Find the sentence that changes how a reader understands a story. Decide when a viewer should make that discovery. This toolkit connects close reading, shot planning, production handoffs, a local rough cut and a review canvas. The editorial material is primarily in Chinese.

## Four films, 521 study positions

| Film | Timing | Study a decision |
| --- | --- | --- |
| [Huiwen · What if we set the result aside?](https://wangsiyi7.github.io/article-to-film/cases/huiwen/) | 104 positions / 13:07 | [Two independent conversations](https://wangsiyi7.github.io/article-to-film/cases/huiwen/#Q1) · [Compare two edits](https://wangsiyi7.github.io/article-to-film/cases/huiwen/#recut) |
| [Chenqing · My Worldview](https://wangsiyi7.github.io/article-to-film/cases/chenqing/) | 303 shots / 17:30 | [One invitation, two contexts](https://wangsiyi7.github.io/article-to-film/cases/chenqing/#compare) |
| [Zhao Hui](https://wangsiyi7.github.io/article-to-film/cases/zhaohui/) | 76 shots / 07:29 | [A crane and a girl move together](https://wangsiyi7.github.io/article-to-film/cases/zhaohui/#S40) |
| [The Day I First Felt Nostalgic](https://wangsiyi7.github.io/article-to-film/cases/first-nostalgia/) | 38 shots / 05:32 | [When a note becomes a drip](https://wangsiyi7.github.io/article-to-film/cases/first-nostalgia/#compare) |

Search by ID, time or Chinese keyword. Click a frame to enlarge it. Select **复制链接** for a deep link and **复制镜头卡** for JSON. From the repository root, run `python -B pages/study.py check` to verify all four studies. See [editorial comparisons and export commands](cases/README.md).

[Huiwen](https://wangsiyi7.github.io/article-to-film/cases/huiwen/) follows fifteen inputs across two independent conversations. Explore nine paired or single-sided topics, try the [two-second listening exercise](https://wangsiyi7.github.io/article-to-film/cases/huiwen/#lab) or write a private [reflection card](https://wangsiyi7.github.io/article-to-film/cases/huiwen/#your-turn). Its 104 study positions include 93 film stills and 11 diagrams. The audio demonstration is synthesized in the browser from the film’s original note sequence.

## A film in 38 shots

Watch [The Day I First Felt Nostalgic](https://www.bilibili.com/video/BV1vfm9zEECz/) at **00:54 and 03:29**. The same eight seconds of swallows play twice. Listen for the third note. The second time, a drip takes its place. The viewer hears the hospital before the picture leaves the childhood living room.

| Wait for a drip | Make room | Echo the movement |
| --- | --- | --- |
| ![A suspended drop](cases/first-nostalgia/images/S02.webp) | ![A child and grandfather watching TV](cases/first-nostalgia/images/S08.webp) | ![The teenager moves aside](cases/first-nostalgia/images/S32.webp) |

Use the [live viewer](https://wangsiyi7.github.io/article-to-film/cases/first-nostalgia/) to share a link to any shot. For offline viewing, download the repository and open `cases/first-nostalgia/index.html` locally. Use the arrow keys to step through shots. The final chart compares 50 ms RMS levels, without shipping recordings. [Story decisions](cases/first-nostalgia/guides/process.md) · [Camera and acting](cases/first-nostalgia/guides/style.md) · [Sound](cases/first-nostalgia/guides/sound.md) · [Production retrospective](cases/first-nostalgia/guides/retrospective.md)

## Try it locally

Use Python 3.11+ from the repository root. No API key or GPU is needed. If you already extracted the ZIP, skip the first two commands.

```sh
git clone https://github.com/wangsiyi7/article-to-film.git
cd article-to-film
python -B smoke.py
python -B cases/first-nostalgia/case.py check
python -B cases/first-nostalgia/case.py shot S08 S32
python -B cases/first-nostalgia/case.py export ../nostalgia-study
```

The check validates the public study data. It does not certify a film. The export creates a **new** directory containing 38 study cards and a shot index for the review canvas. The source essay, clips, voice profile and private logs are excluded.

- [Timeline](cases/first-nostalgia/data/timeline.json) uses zero-based frame ranges with an exclusive end. The study export maps S08 to S008 for the CLI.
- [Sound](cases/first-nostalgia/data/sound.json) uses seconds. A cue can cross a cut.
- [Production metrics](cases/first-nostalgia/data/metrics.json) use relative milliseconds for the render history. The 7,104 logged frames plus 864 other frames account for the full 7,968-frame edit.

[Add a film to the published catalogue](pages/README.md) with a manifest, timeline and WebP stills.

## Finish a film with its own handbook

Use the [handbook protocol](skills/article-to-film/references/protocols/10-shot-handbook.md) after final-cut review. Start with a question only this film can answer. Build the [local candidate and preview](pages/README.md#新片交付路线) outside Git. A staged case does not publish anything. With explicit authorization for the target, release the reviewed case and verify the live site and previous links.

## Give this to an agent

```text
Read AGENTS.md and the directing skill. Work locally, using examples/rain.txt if
I supply no manuscript. Trace one change of meaning back to the text. Compare
two ways to stage it, then use one pair of shots in cases/first-nostalgia as a
reference for technique. Write three new shot cards and a listening test.
Stop at planning. Do not upload, spend credits, generate voices or publish.
```

## Start a different film

```sh
python -B film.py init examples/rain.txt ../rain-demo
```

Edit `project.md`. Replace the demo's draft `shots.json` with [the worked example](examples/shots.json). For your own article, initialize a fresh directory from UTF-8 text. Use unique shot IDs like S001. Array order determines playback.

```sh
python -B film.py flow ../rain-demo
```

Review `flow.txt` locally. Submit approved prompts manually or supply your own footage. Place clips at `clips/S001.mp4` and `clips/S002.mp4` inside the project. Use FFmpeg with libx264 and AAC and make ffprobe available on PATH.

```sh
python -B smoke.py --media
python -B film.py check ../rain-demo
python -B film.py cut ../rain-demo
```

The 720p review cut uses actual clip durations. Check the sound, subtitles, source permissions and final master separately. Archive previous outputs before rerunning.

## Choose only the tools you need

- [Review canvas](studio/README.md) indexes local footage and keeps shot notes and candidate takes together.
- [Flow handoff](skills/flow-handoff/SKILL.md) prepares prompts locally. [Triad Desk](plugins/triad-desk/README.md) manages handoffs on Windows with a D drive.
- [Blender notebook](notebooks/Blender-Video-Share.ipynb) mounts Drive and renders silent MP4. Inspect access, rates and budget first. Verify the checksum and the runtime shutdown.
- [Render bridge](plugins/colab-render-bridge/README.md) renders preset PNG previews. [Pool simulation](extras/colab-astra-pool/README.md) is an offline scheduling exercise.
- [Directing protocol](skills/article-to-film/references/protocols/README.md) describes the evidence required for each stage. [Detailed commands](docs/workflow.md) cover optional installation and troubleshooting.

The examples illustrate production decisions. Obtain permission for other uses of the films, writing, stills and voices.
