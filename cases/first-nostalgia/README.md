# 那天我第一次怀旧

[![在线打开镜头手册，无需下载](../../docs/open-handbook.svg)](https://wangsiyi7.github.io/article-to-film/cases/first-nostalgia/)

[全部手册](https://wangsiyi7.github.io/article-to-film/) · [爷爷让位](https://wangsiyi7.github.io/article-to-film/cases/first-nostalgia/#S08) · [第二遍燕子](https://wangsiyi7.github.io/article-to-film/cases/first-nostalgia/#S26) · [两次声音对照](https://wangsiyi7.github.io/article-to-film/cases/first-nostalgia/#compare)

**字帧 02**　·　05:32　·　38 镜　·　24 fps　·　2112 × 960

[看完整影片 ↗](https://www.bilibili.com/video/BV1vfm9zEECz/)　 /　 [直接读复盘](guides/retrospective.md)　 /　 [38 镜选帧](shots.md)　 /　 [复制给 Agent](guides/agent.md)　 /　 [English](#english)

[![S08，孩子坐在爷爷右侧，等他让出电视屏幕的一角](images/S08.webp)](guides/style.md)

**为什么第二遍看见同一对燕子，心里却已经回到病房？** 先看 00:54，再看 03:29。每次八秒。第一次听三个音，第二次在第三声的位置听到药水落下来。两遍影像共 192 对帧，逐帧相同。

这篇案例从一篇作文出发，沿着一滴水、一次让位和一句没有说完的诗，追踪文学判断怎样变成机位、动作和剪辑。复盘保留试镜退回、声音返工、一次渲染丢失和可以复算的数字。

## 从哪里开始

| 你想解决的问题 | 打开这份材料 |
| --- | --- |
| 原稿里有大片议论，怎样找到一场戏？ | [从精读到交付](guides/process.md) · 11 组段意、删节代价、试拍、协作及版本管理 |
| 为什么是这个机位、这束光？ | [摄影与表演手册](guides/style.md) · 让位、杯口反光、两扇窗和雨中的伞影 |
| 怎样避免旁白听起来像朗读？ | [声音实验](guides/sound.md) · 34 段独白、59 条字幕、跨镜呼吸和两次混音的实测 |
| 哪些时间花得值，哪一次失败能避免？ | [完整制作复盘](guides/retrospective.md) · 逐镜来源、并行覆盖、断线重做、下次试验 |
| 怎样应用到自己的文章？ | [Agent 任务单](guides/agent.md) · 可复制委托、逐岗提示和一个全新的三镜练习 |

## 在 GitHub 上看六段剪辑

| A　00:00　等一滴 | B　00:41　让一点 |
| --- | --- |
| [![S02，玻璃管中的水滴](images/S02.webp)](shots.md#a) | [![S09，电视里的两只燕子](images/S09.webp)](shots.md#b) |
| 先认出玻璃和水，晚一点再让观众知道片名。 | 先给孩子一处看不见的地方，爷爷让开的动作才成立。 |
| **C　01:34　那道蓝光** | **D　02:22　远处也有人听见** |
| [![S14，杯口上出现青色帘影](images/S14.webp)](shots.md#c) | [![S22，月亮照着另一扇窗](images/S22.webp)](shots.md#d) |
| 杯子的花纹没有变。今天的窗光进入了记忆。 | 一句诗前半句在这间屋子，后半句由另一扇窗接住。 |
| **E　03:19　同一遍** | **F　04:10　还空着一行** |
| [![S26，和 S09 同一帧的燕子](images/S26.webp)](shots.md#e) | [![S36，斑马线上交错的伞影](images/S36.webp)](shots.md#f) |
| 把 B 段还给观众，只换掉耳朵等着的那一声。 | 这次轮到少年让位。视线穿过窗户，一直走到雨后的街口。 |

## 在线翻阅镜头

[立即打开手册](https://wangsiyi7.github.io/article-to-film/cases/first-nostalgia/)，在手机或电脑上点选镜头。点“复制链接”能直接分享当前镜号，比如 [S32 少年让开](https://wangsiyi7.github.io/article-to-film/cases/first-nostalgia/#S32)。[新电影如何加入目录](../../pages/README.md)

### 离线使用

[下载仓库 ZIP](https://github.com/wangsiyi7/article-to-film/archive/refs/heads/main.zip)，解压后双击 `cases/first-nostalgia/index.html`。保留整个案例目录即可离线查阅，无需运行服务器。GitHub 文件页只显示源码。

![本地镜头手册界面，左侧为选帧，右侧为画面、声音和切点，下方为六章镜头条](images/desk.jpg)

- 按左右键或点缩略图切镜，点“对照”跳到呼应镜头。地址末尾加 `#S32` 可直达少年让位。
- 点“复制镜头卡”带走当前镜头的 JSON。浏览器不允许直接复制时会显示可选取的文字。
- 滑到“声音对照”，拖动标尺查看两次回放的 50 毫秒电平。图里只有测量值，声音请在正片相应时间听。

## 让 Agent 直接取用

在仓库根运行，Python 3.11+，下列三步仅用标准库。也可以单独取出案例文件夹，在其目录中用 `python -B case.py` 加相同子命令。

```sh
python -B cases/first-nostalgia/case.py check
python -B cases/first-nostalgia/case.py shot S09 S26
python -B cases/first-nostalgia/case.py export ../nostalgia-study
```

第一步核对公开数据、图片与离线页，第二步返回两张带原文依据和独白交集的镜头卡，第三步在新的外部目录生成 [film.py](../../film.py) 可读的 shots.json 和[见意](../../studio/README.md)可读的逐镜索引。已有目录不会被覆盖。[用三镜练习迁移到新文章](guides/agent.md#一张能退回的工作卡)

| 机器可读资料 | 最值得检查的交叉关系 |
| --- | --- |
| [timeline.json](data/timeline.json) | 38 镜从 0 连续到 7968，区间左闭右开。每个镜号配一张来自母版的 WebP。 |
| [sound.json](data/sound.json) | 34 个独白时段和两个 8 秒电平序列。第 5.00–5.25 秒第二遍低 13.96 dB。 |
| [metrics.json](data/metrics.json) | 7104 帧有逐帧验收记录。其余 864 帧来自预演、严格复用或墨迹。 |

使用标准库运行 `python -B cases/first-nostalgia/test_case.py` 可测试坏帧段、跨镜独白、电平误差、并行时长与导出保护。三个数据表是公开摘要。修改时间轴或声音表时，需同步更新离线页内嵌的 study 数据，check 会核对它们是否一致。

### 公开范围

选帧和含义摘要供学习与比较。这里不分发完整原稿、整片、独立人声、声纹、私有工程、试镜链接或原始运行日志。引用与再利用须尊重作者授权。镜头笔记记录创作意图，画面和声音实测以标明的材料为准。工具通过只代表覆盖的校验项，不替代对作品的审看，亦不为这部旧片追认现行协议的全部验收项。

## English

**The Day I First Felt Nostalgic** is a 332-second film study. Compare 00:54 and 03:29 in the [film](https://www.bilibili.com/video/BV1vfm9zEECz/). The same 192 frames appear twice. The third musical note gives way to a hospital drip. You can inspect the [frames](shots.md), run the three offline commands above, use the [online viewer](https://wangsiyi7.github.io/article-to-film/cases/first-nostalgia/), or open `index.html` after downloading the folder. The [agent guide](guides/agent.md) explains shot IDs and timing. Notes are in Chinese. Only use the included stills for authorized purposes.

[返回文章成片](../../README.md) · [English quick start](../../README.en.md)
