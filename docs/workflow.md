# 本地工具与可选接入

[回到首页](../README.md) · [案例练习](../cases/first-nostalgia/guides/agent.md) · [见意工作站](../studio/README.md)

## 先跑通一个小项目

推荐 Python 3.11+。从 ZIP 解压后在仓库根目录打开终端，或执行前两行。macOS 和 Linux 可把 `python` 换成 `python3`。

```sh
git clone https://github.com/wangsiyi7/article-to-film.git
cd article-to-film
python -B smoke.py
python -B film.py init examples/rain.txt ../rain-demo
```

换成个人稿件时先保留原件，将 UTF-8 文本传给 init。示例里输入路径和新目录都相对于仓库根。

看到 PASS 后，打开新目录里的 `project.md` 和 `shots.json`。初始分段按空行拆开，留空的 prompt 等你决定镜头。示例里最关键的一句是「第二把还在滴水」。先让观众看到两把伞，等他们以为只是多了一把，再切到水滴，让观众自己意识到有人刚来。

把 [examples/shots.json](../examples/shots.json) 的内容复制到刚创建的示例项目的 shots.json，保存为 UTF-8。处理自己的文章时保留 text，按文意合并或拆分镜头，填好 prompt 和目标秒数。每个 id 唯一，按数组顺序剪辑。

```sh
python -B film.py flow ../rain-demo
```

打开 `../rain-demo/flow.txt`。只复制分隔线下的提示。先看下表选择素材来源，也可直接使用本地 MP4。将两段选好的视频分别放进项目的 `clips/S001.mp4` 和 `clips/S002.mp4`。

| 你已有的条件 | 从这里开始 | 会得到什么 |
| --- | --- | --- |
| Google Flow 账号 | [逐镜交接技能](../skills/flow-handoff/SKILL.md) | 本地整理提示，人工提交与下载，未接入自动生成 API |
| 一个打包好的 Blender 工程 | [在 Colab 打开视频笔记本](https://colab.research.google.com/github/wangsiyi7/article-to-film/blob/main/notebooks/Blender-Video-Share.ipynb) | 默认 CPU 试渲 24 帧，输出无声 MP4 和校验值 |
| 想先验证 Blender 环境 | [Colab Render Bridge](../plugins/colab-render-bridge/README.md) · [CPU 小样](https://colab.research.google.com/github/wangsiyi7/article-to-film/blob/main/plugins/colab-render-bridge/notebooks/colab-cpu-preview.ipynb) | 预设场景 PNG 与 SHA-256，插件默认本地运行 |
| 想练习并发与预算 | [渲染池 MCP 离线演练](../extras/colab-astra-pool/README.md) | 模拟帧段分配、余额与释放，输出不能用于成片 |

**使用 Colab 前**先确认云端权限与费用，只使用可信工程。将外部资源打包进 .blend，放到自己云端硬盘的 `BlenderRender/input.blend`。读完[笔记本源码](../notebooks/Blender-Video-Share.ipynb)后再授权挂载。检查 Blender 版本、帧段和帧率。取回 `BlenderRender/outputs/<任务目录>/render.mp4` 并核对 SHA256.txt。笔记本会请求释放，在管理会话中确认退出。挂载盘权限不局限于单个工程。

## 校验素材，输出审片版

安装带 libx264 和 AAC 的 FFmpeg，确保 ffmpeg、ffprobe 都在 PATH 中。没有真实素材也可以先运行第一行，它会生成临时测试图并验证拼接，完成后自动清理。

```sh
python -B smoke.py --media
python -B film.py check ../rain-demo
python -B film.py cut ../rain-demo
```

check 输出每镜实长、尺寸、音轨和 SHA-256。cut 使用素材实际时长，按比例加黑边，保留首条音轨，缺音补静音，生成 1280×720、24 fps 的 `review.mp4`。目标秒数只用于策划。旁白、混音、字幕、调色和正式母版需另行完成。[成片验收规则](../skills/article-to-film/references/protocols/07-red-team.md)包含独立审片与证据检查。

已有项目不要再次 init。若提示文件有变化或 review.mp4 已存在，请先归档旧版本。缺镜时按报错的镜号补齐。项目内的 .gitignore 仅防止误提交，私稿与凭据应留在受控目录。

## 多人或多 Agent 协作

[三端协作台](../plugins/triad-desk/README.md) 供使用 Windows D 盘的团队选装。它能在本地保存原件、分工、退回原因和每次提交。一个可用的分工是让 Codex 先核对原文，让 Gemini 独立梳理叙事，让 Antigravity 复核来源和制作条件，最后由导演把采纳的意见写回 shots.json。请先在协作台新建独立项目，再按需导入获准的文本。两套目录不会自动同步。

不使用协作台也能工作。每次结束时记录已通过的镜号、正在处理的帧段、未完成的决定和下一步命令。详见[长片交接](../skills/article-to-film/references/long-form.md)。

## 可选安装 Codex 插件

可直接从克隆目录读技能。支持插件市场的 Codex CLI 也可以按需安装，第二个插件需要 uv 和 Blender，渲染桥依赖 POSIX 的 fcntl，Windows 请在 WSL 中运行。

```sh
codex plugin marketplace add wangsiyi7/article-to-film
```

市场名为 `article-film-tools`。在支持插件的客户端打开插件页面，按需选择 `article-to-film`、`colab-render-bridge` 或 `triad-desk`。部分 CLI 仅支持注册市场，请运行 `codex plugin --help` 查看当前命令。没有安装界面时，直接让 Agent 读取克隆目录的 AGENTS.md 和对应 SKILL.md，使用上面的 Python 命令即可。

主插件内含 [article-to-film](../skills/article-to-film/SKILL.md) 和 [flow-handoff](../skills/flow-handoff/SKILL.md)。渲染桥来自 [上游 0.1.3](https://github.com/wangsiyi7/colab-render-bridge/tree/250b03a58c6cad69ad0520d77bb979223f5eb03e)，已有同名插件时沿用即可。[其他 MCP 客户端与环境设置](../plugins/colab-render-bridge/docs/SETUP.md)。
