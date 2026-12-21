# 陈情 · 我的世界观

**字帧 00**　·　17:30　·　20 章　·　303 镜　·　24 fps

[![在线打开镜头手册，无需下载](../../docs/open-handbook.svg)](https://wangsiyi7.github.io/article-to-film/cases/chenqing/)

[看正片 ↗](https://www.bilibili.com/video/BV1KnUMzrEDv/) · [逐镜目录](shots.md) · [摄影与表演](guides/style.md) · [声音实验](guides/sound.md) · [制作复盘](guides/retrospective.md) · [全部手册](https://wangsiyi7.github.io/article-to-film/)

[![S213，街坊在左，少年从纸上抬眼](images/S213.webp)](https://wangsiyi7.github.io/article-to-film/cases/chenqing/#S213)

第一次看这条巷子，少年能说出谁坐在哪里。再次回到巷口，他得把自己也算进去。影片花了十几分钟，让一张椅子从一道作文题旁边的座位，变成一双双陌生人的手。

## 从三个问题进片

| [那只手在招呼谁？](https://wangsiyi7.github.io/article-to-film/cases/chenqing/#S050) | [她看见他了吗？](https://wangsiyi7.github.io/article-to-film/cases/chenqing/#S085) | [谁让他坐在这里？](https://wangsiyi7.github.io/article-to-film/cases/chenqing/#S241) |
| --- | --- | --- |
| ![木椅边，手落向空位](images/S050.webp) | ![亭边正在看书的女孩](images/S085.webp) | ![少年把手落回有孔的铁椅上](images/S241.webp) |
| 先看 S001，后看 S050。两下拍椅和一句邀请都还在。 | 从 S085 跳到 S100。中间的问话发生在体育课之前。 | 从 S031 到 S241，椅子没变，少年认出的东西变了。 |

手册支持搜镜号、时间或关键词。输入 `50` 可以直达 S050。输入 `02:20.250` 会得到同一镜。搜“铁椅”，按回车依次翻到每一次出现。到 [S292](https://wangsiyi7.github.io/article-to-film/cases/chenqing/#S292) 时，画面有意暗了 60 帧。原稿在这里空了一行。

## 这一次用哪一版

采用第二版电影高清定剪，1920 × 960，共 25,200 帧。与同版手稿共用时间轴，画面有五处换源。后来 4K 发行版另有 30 秒校景。本册到 17:30 为止，未把那段延展混入。保留片内已有字幕和题字。剧情和观点属于故事中的少年。

- [逐镜时间轴](data/timeline.json)以剪辑表为准，镜号 S001–S303，0 起算，左闭右开。P01–P51 为原段含义摘要，包含空行的用途。
- [声音数据](data/sound.json)记录 238 条人声的起止和意图，以及两次拍椅的电平对照。没有单独的人声录音。
- [复盘数据](data/metrics.json)保留 20 章和 303 镜的高清合成计时。缺少计量的工作没有被折算成零成本。

## 让 Agent 试一次重剪

从仓库根目录运行。导出只生成学习用的镜头卡、项目说明和时间索引，需选择尚不存在的目录。

```sh
python -B pages/study.py check chenqing
python -B pages/study.py shot chenqing S001 S050 S061 S210
python -B pages/study.py export chenqing ../chenqing-study
```

**练习**　找一段动作完全可以保留、观众的理解却会翻转的文字。把第二次出现的动作剪到片头，暂时藏起受影响的人。何时补回被藏起的人，能让观众先受到邀请，随后才感到迟疑？只用自己的素材完成这次试拍。
