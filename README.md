[![文章成片 · Article to Film — 给作者与 AI Agent 的电影制作手册，封面取自字帧 02《那天我第一次怀旧》](cases/first-nostalgia/images/cover.jpg)](https://wangsiyi7.github.io/article-to-film/)

<p align="center">
  <a href="https://wangsiyi7.github.io/article-to-film/"><img src="docs/open-handbook.svg" alt="在线打开全部交互式镜头手册，无需下载" width="364"></a>
</p>

<p align="center">
  <a href="https://wangsiyi7.github.io/article-to-film/"><strong>全部手册</strong></a> ·
  <a href="cases/README.md"><strong>片例与复盘</strong></a> ·
  <a href="AGENTS.md">Agent 入口</a> ·
  <a href="https://github.com/wangsiyi7/article-to-film/archive/refs/heads/main.zip">下载</a> ·
  <a href="README.en.md">English</a>
</p>

# 从一篇文章到一部电影

读者在哪一句改变了理解？观众应该在哪一秒发现？**文章成片**把这两个问题连起来。作者可以跟着片例做文学映射，Agent 可以提取镜头卡、整理生成提示词、核验素材，再用本地工具剪出审片版。

- **看作品**　[完整影片](https://www.bilibili.com/video/BV1vfm9zEECz/) → [38 镜选帧](cases/first-nostalgia/shots.md) → [一次重做](cases/first-nostalgia/guides/retrospective.md#s23-为什么从头重做)
- **做改编**　[任务](#复制给你的-agent) → [映射卡](skills/article-to-film/assets/literary-map.md) → [镜头卡](skills/article-to-film/assets/shot-card.md)
- **用工具**　[本地入门](#先跑通一个小项目) → [素材与剪辑](docs/workflow.md) → [见意审片](studio/README.md)

## 四部电影，四种重看方式

**[对话电影 · 回问　/　如果把结果拿走 ↗](https://wangsiyi7.github.io/article-to-film/cases/huiwen/)**　 13:07　·　7 章　·　104 个研读位置

<p align="center">
  <a href="https://wangsiyi7.github.io/article-to-film/cases/huiwen/#recut"><img width="32%" src="cases/huiwen/images/S008.webp" alt="桌边的观看者，比较改剪前后"></a>
  <a href="https://wangsiyi7.github.io/article-to-film/cases/huiwen/#Q4"><img width="32%" src="cases/huiwen/images/S055.webp" alt="两边的清单，独立对读"></a>
  <a href="https://wangsiyi7.github.io/article-to-film/cases/huiwen/#your-turn"><img width="32%" src="cases/huiwen/images/S065.webp" alt="一个没画完的圈，写下自己的三问"></a>
</p>

一次暂停、两份独立对话、十五次发问。把它们按主题并排读，检查一条反馈如何改变电影的开头。

[九组对读](https://wangsiyi7.github.io/article-to-film/cases/huiwen/#Q1) · [两秒试听](https://wangsiyi7.github.io/article-to-film/cases/huiwen/#lab) · [开场改剪](https://wangsiyi7.github.io/article-to-film/cases/huiwen/#recut) · [我的回问](https://wangsiyi7.github.io/article-to-film/cases/huiwen/#your-turn) · [制作复盘](cases/huiwen/guides/retrospective.md)

### 字帧系列

| [字帧 00 · 陈情](https://wangsiyi7.github.io/article-to-film/cases/chenqing/) | [字帧 01 · 曌·慧](https://wangsiyi7.github.io/article-to-film/cases/zhaohui/) | [字帧 02 · 第一次怀旧](https://wangsiyi7.github.io/article-to-film/cases/first-nostalgia/) |
| --- | --- | --- |
| [![街坊和少年视线相遇](cases/chenqing/images/S213.webp)](https://wangsiyi7.github.io/article-to-film/cases/chenqing/#S213) | [![慧与白鹤雪地共舞](cases/zhaohui/images/S40.webp)](https://wangsiyi7.github.io/article-to-film/cases/zhaohui/#S40) | [![旧电视里飞过一双燕子](cases/first-nostalgia/images/S09.webp)](https://wangsiyi7.github.io/article-to-film/cases/first-nostalgia/#S09) |
| 303 镜 · 20 章 | 76 镜 · 7 章 | 38 镜 · 6 章 |
| 同一句邀请，前后为何不同？[对照](https://wangsiyi7.github.io/article-to-film/cases/chenqing/#compare) | 风声先于画面停下。[对照](https://wangsiyi7.github.io/article-to-film/cases/zhaohui/#compare) | 同样八秒，第三声变了。[对照](https://wangsiyi7.github.io/article-to-film/cases/first-nostalgia/#compare) |

点片名打开镜头手册。可按镜号、时间或关键词查找，放大选帧，复制单镜链接或 JSON。[全部案例与复盘](cases/README.md) · [给 Agent 的跨片练习](cases/README.md#从一个剪辑问题选镜头)

## 字帧 02　那天我第一次怀旧

**[在线翻阅 38 镜 ↗](https://wangsiyi7.github.io/article-to-film/cases/first-nostalgia/)** · [完整案例](cases/first-nostalgia/README.md) · [声音对照](https://wangsiyi7.github.io/article-to-film/cases/first-nostalgia/#compare)

05:32　 /　 38 镜　 /　 24 fps　 /　 3D 动画

<p align="center">
  <a href="https://wangsiyi7.github.io/article-to-film/cases/first-nostalgia/#S02"><img width="32%" src="cases/first-nostalgia/images/S02.webp" alt="00:07 · 玻璃滴管里，两秒落下一滴水"></a>
  <a href="https://wangsiyi7.github.io/article-to-film/cases/first-nostalgia/#S08"><img width="32%" src="cases/first-nostalgia/images/S08.webp" alt="00:51 · 爷爷挪开一点，孩子重新看清电视"></a>
  <a href="https://wangsiyi7.github.io/article-to-film/cases/first-nostalgia/#S36"><img width="32%" src="cases/first-nostalgia/images/S36.webp" alt="04:54 · 两道伞影交错，路面再空两秒"></a>
</p>

旧电视里的燕子飞过两次。**[第一次在 00:54](https://wangsiyi7.github.io/article-to-film/cases/first-nostalgia/#S09)，[第二次在 03:29](https://wangsiyi7.github.io/article-to-film/cases/first-nostalgia/#S26)。** 两次八秒的画面逐帧相同。等到第三个音，耳朵却先回到了病房。

[制作流程](cases/first-nostalgia/guides/process.md) · [摄影与表演](cases/first-nostalgia/guides/style.md) · [声音对照](cases/first-nostalgia/guides/sound.md) · [逐镜数据](cases/first-nostalgia/data/timeline.json)

<details>
<summary><strong>查看界面、分享镜头和离线使用方法</strong></summary>

![离线镜头手册，按章节翻阅原文依据、画面、声音与切点](cases/first-nostalgia/images/desk.jpg)

<a href="https://wangsiyi7.github.io/article-to-film/cases/first-nostalgia/">在线手册</a>支持左右键换镜、前后对照、声音标尺和复制 JSON。点击“复制链接”可把选中的镜头发给合作者。也可以下载并解压仓库，双击 <code>cases/first-nostalgia/index.html</code> 使用离线版。<a href="pages/README.md">为另一部电影新增手册 →</a>
</details>

**第 23 镜为什么要从头重做？** 首次渲染的进度已到 276/336 帧，断线后本地能验收的却是零帧。[制作复盘](cases/first-nostalgia/guides/retrospective.md)把 7,968 帧的来源、设备耗时、重做和最后 12 处声音修订放回同一条时间线，附可复算数据和下一次的试验方法。

## 每部电影自己的镜头手册

定剪通过后，沿用已有工程，先选一个值得观众自己验证的问题。可以分步揭示一处剪辑线索，也可以做声画对照、同题对读或两个版本的时间尺。生成器负责按帧取图、核对时间与整理公开文件。专属设计、素材授权和成片判断仍由创作者与 Agent 核实。

[随片交付协议](skills/article-to-film/references/protocols/10-shot-handbook.md) · [字段样例](skills/article-to-film/assets/handbook.example.json) · [本地预览与授权发布](pages/README.md#新片交付路线)

## 复制给你的 Agent

```text
请使用 https://github.com/wangsiyi7/article-to-film ，先读 AGENTS.md 和导演技能。
读完我提供的文章，找一句改变读者理解的话，给出两种拍法及删掉这一句的代价。
从 cases/first-nostalgia 中挑一组有关的镜头，说明可以借用的手法和要换掉的元素。
用我的文章写 3–6 张镜头卡，交代谁先动、观众何时发现、旁白何时进入。
本轮只做本地策划。没有原稿就用 examples/rain.txt 练习。
不外发、不花费、不启用云端、不投稿。交回项目位置、证据缺口与下一步。
```

只有聊天能力时也能用[导演技能](skills/article-to-film/SKILL.md)和[逐岗提示](cases/first-nostalgia/guides/agent.md)。具有本地执行能力时，可用下面的命令直接提取案例。

## 先跑通一个小项目

使用 Python 3.11 或更高版本。已经解压 ZIP 的读者直接在仓库根目录执行第三行。Windows 可用 `py -3`，macOS 和 Linux 可用 `python3`。

```sh
git clone https://github.com/wangsiyi7/article-to-film.git
cd article-to-film
python -B smoke.py
python -B cases/first-nostalgia/case.py check
python -B cases/first-nostalgia/case.py shot S09 S26
```

前两项检查只用标准库。最后一行输出两张镜头卡。想改编自己的作品，先用下面的练习熟悉项目结构。

```sh
python -B film.py init examples/rain.txt ../rain-demo
```

在新目录打开 `project.md` 和 `shots.json`。先别急着写“雨夜，电影感”。试着藏住第二把伞，直到观众听见水滴。用[两镜示例](examples/shots.json)或[三镜改写](cases/first-nostalgia/guides/agent.md#一张能退回的工作卡)对照自己的决定。直接试三镜版可运行 `python -B cases/first-nostalgia/case.py exercise ../rain-three`。

| 下一步 | 工具与边界 |
| --- | --- |
| 整理素材、检查、粗剪 | [完整命令与排错](docs/workflow.md) · FFmpeg 生成 720p 审片版，最终混音和母版另做 |
| 生成或渲染镜头 | [Flow 交接](skills/flow-handoff/SKILL.md) · [Blender 视频笔记本](notebooks/Blender-Video-Share.ipynb) · [渲染桥](plugins/colab-render-bridge/README.md) · [离线调度模拟](extras/colab-astra-pool/README.md) |
| 多人、跨会话协作 | [三端协作台](plugins/triad-desk/README.md) · [长片交接](skills/article-to-film/references/long-form.md) · [插件安装](docs/workflow.md#可选安装-codex-插件) |
| 正式交付前 | [分阶段制作协议](skills/article-to-film/references/protocols/README.md) · [动作语义复核](skills/article-to-film/references/protocols/09-action-semantics.md) · [独立审片与验收](skills/article-to-film/references/protocols/07-red-team.md) |

## 见意 · 本地审片工作站

手上已有视频时，可以从这里直接开始。用镜头画布回放一段前后的动作，比较不同素材，按句留下意见，并把需要重做的部分交给 Agent。需要 Python 3.11+、FFmpeg 和 ffprobe。

```sh
python -B studio/prepare.py "/path/to/film.mp4"
python -B studio/studio.py "/path/to/film.studio.json"
```

[从本机打开画布与安全退出](studio/README.md) · [导入案例的逐镜索引](cases/first-nostalgia/guides/agent.md#文件和工具怎么接)

## 公开片例

点击片名在 B 站观看。[希の逸的作品页 ↗](https://space.bilibili.com/1682894207/)

| 系列 | 作品 | 时长 | 从哪个问题看起 |
| --- | --- | ---: | --- |
| 字帧 00 | [陈情：我的世界观](https://www.bilibili.com/video/BV1KnUMzrEDv/) | 17:30 | 谁让少年坐在这里？[在线手册](https://wangsiyi7.github.io/article-to-film/cases/chenqing/) · [复盘](cases/chenqing/guides/retrospective.md) |
| 字帧 01 | [曌·慧](https://www.bilibili.com/video/BV1R1UMzWE7p/) | 07:29 | 怎样拍一场共舞？[在线手册](https://wangsiyi7.github.io/article-to-film/cases/zhaohui/) · [复盘](https://github.com/wangsiyi7/article-to-film-review) · [下载 MP4](https://github.com/wangsiyi7/article-to-film-review/releases/download/film-v1/film-lite.mp4) |
| 字帧 02 | [那天我第一次怀旧](https://www.bilibili.com/video/BV1vfm9zEECz/) | 05:32 | 如何让观众也拥有一段记忆？[在线手册](https://wangsiyi7.github.io/article-to-film/cases/first-nostalgia/) · [复盘](cases/first-nostalgia/guides/retrospective.md) |
| 如果把结果拿走 | [回问](https://www.bilibili.com/video/BV1dLm9zmEzT/) | 13:07 | 同一个问题如何通过两段独立对话展开？[在线手册](https://wangsiyi7.github.io/article-to-film/cases/huiwen/) · [复盘](cases/huiwen/guides/retrospective.md) |

时长沿用作者作品列表，平台显示可能相差一秒。仓库用于学习制作方法，影片、原文与声音的其他用途请另行确认授权。私稿、凭据、声纹和未获许可的素材留在受控工作目录。
