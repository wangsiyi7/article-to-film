# 曌·慧

**字帧 01**　·　电影版　·　07:29　·　76 镜　·　7 章　·　24 fps

[![在线打开镜头手册，无需下载](../../docs/open-handbook.svg)](https://wangsiyi7.github.io/article-to-film/cases/zhaohui/)

[看正片 ↗](https://www.bilibili.com/video/BV1R1UMzWE7p/) · [全部选帧](shots.md) · [摄影与原文](guides/style.md) · [声音实测](guides/sound.md) · [制作复盘](guides/retrospective.md) · [全部手册](https://wangsiyi7.github.io/article-to-film/)

[![S40，雪地上慧转身，白鹤张开双翼](images/S40.webp)](https://wangsiyi7.github.io/article-to-film/cases/zhaohui/#S40)

原作可以让读者很晚才知道那位“佳人”是谁。银幕却很早就露出了黑色翼尖。那还剩什么悬念？雪落下来的时候，画面里多了一位女孩。直到四月，叙述者才开始怀疑自己是否真的遇见过她。

## 先看三次辨认

| [01:42 左右 · 第一眼](https://wangsiyi7.github.io/article-to-film/cases/zhaohui/#S18) | [03:43 · 尚未相触](https://wangsiyi7.github.io/article-to-film/cases/zhaohui/#S39) | [05:43 · 桌上的证据](https://wangsiyi7.github.io/article-to-film/cases/zhaohui/#S61) |
| --- | --- | --- |
| ![红色面颊与眼睛](images/S18.webp) | ![两者之间尚有一段空隙](images/S39.webp) | ![红蓼和白羽同在纸上](images/S61.webp) |
| 等到 S66，旁白才直接说出名字。 | 先给出距离，再用旋身消掉距离。 | 留下花和羽毛，屋里的人却不在了。 |

- 点 [S40 和 S46](https://wangsiyi7.github.io/article-to-film/cases/zhaohui/#S40) 之间的“对照”，观察同一组动作怎样被风雪打乱。
- 在[声音实验](https://wangsiyi7.github.io/article-to-film/cases/zhaohui/#compare)查看 S50 与 S51。配乐收住和画面切换相差一帧。这里的安静有自己的起伏。
- 再看 [S71 与 S72](https://wangsiyi7.github.io/article-to-film/cases/zhaohui/#S71)。同一个“等”字，先说给白鹤，再说给人。

## 取一组镜头交给 Agent

在仓库根运行，Python 3.11+，无模型或云端调用。

```sh
python -B pages/study.py check zhaohui
python -B pages/study.py shot zhaohui S18 S66 S71 S72
python -B pages/study.py export zhaohui ../zhaohui-study
```

**可直接交给导演的练习**　从另一篇文章中找出一个可以靠称谓保密、却会被画面提前揭开的对象。允许第一镜就认出它。还有哪件事必须等到最后才知道？用两个重复细节和一次空场写三张镜头卡，标出观众第一次会误会什么。

[时间轴](data/timeline.json)含 25 个回看用的意义单元 M01–M25，编号由这次复盘划分。每镜按零基帧区间左闭右开记录，still_frame 对应选帧。[声音表](data/sound.json)保留 78 段表演意图及两个电平序列。[制作表](data/metrics.json)按章保留原有计时。更大范围的两版比较可见[原制作研究](https://github.com/wangsiyi7/article-to-film-review)。

这里使用电影版 3840 × 1728 成片取帧。伴读版有独立的 92 镜时间轴。学习包不包含录音、完整原稿、角色源文件或试镜。请按授权使用影像。
