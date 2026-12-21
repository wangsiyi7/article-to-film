# 文章成片 · 电影研究与镜头手册

[在线浏览四部电影](https://wangsiyi7.github.io/article-to-film/)　·　[回到文章成片](../README.md)　·　[新增影片](../pages/README.md)

同一个动作、同一句声音、同一幅画面，重看时都可以变义。四部片共 **521 个研读位置、40 章、430 个声音条目**。其中《回问》有 11 处用剪辑示意图说明。网页可以放大选帧、按时间或关键词查找、跳到配对镜头、比较电平，或把一镜的 JSON 交给另一个 Agent。

| 影片 | 公开手册使用的版本 | 资料与复盘 |
| --- | --- | --- |
| [对话电影 · 回问](https://wangsiyi7.github.io/article-to-film/cases/huiwen/) | 原片版，13:07.250，104 个位置 | [十五次提问](huiwen/README.md) · [新旧剪辑](huiwen/guides/retrospective.md) |
| [字帧 00 · 陈情](https://wangsiyi7.github.io/article-to-film/cases/chenqing/) | 第二版电影，17:30，303 镜 | [从三角形回到铁椅](chenqing/README.md) · [双版计时](chenqing/guides/retrospective.md) |
| [字帧 01 · 曌·慧](https://wangsiyi7.github.io/article-to-film/cases/zhaohui/) | 电影版，07:29，76 镜 | [从黑色翼尖到雪地共舞](zhaohui/README.md) · [按章复盘](zhaohui/guides/retrospective.md) |
| [字帧 02 · 那天我第一次怀旧](https://wangsiyi7.github.io/article-to-film/cases/first-nostalgia/) | 电影版，05:32，38 镜 | [第三个音去哪了](first-nostalgia/README.md) · [渲染回收](first-nostalgia/guides/retrospective.md) |

## 从一个剪辑问题选镜头

**同一个问题，两个回答的方向。** 从 [Q4](https://wangsiyi7.github.io/article-to-film/cases/huiwen/#Q4) 分别跳到 C04 与 G04。两边收到的完整提问相同，剪辑却分别取了不同片段。试着把一边的节述单独拿掉，哪一句会被误会成作者的自述？最后看 [H01](https://wangsiyi7.github.io/article-to-film/cases/huiwen/#S096)，验证一次看完初剪后的判断怎样进入下一版。

**同一条声音，换掉上下文。** [陈情 S001](https://wangsiyi7.github.io/article-to-film/cases/chenqing/#S001) 先给一声邀请。[S050](https://wangsiyi7.github.io/article-to-film/cases/chenqing/#S050) 再放同一句。两次邀人就坐的语气都很温暖，第二次却知道木椅先前坐着谁。练习时只换前面三镜，不碰这条人声。

**重复动作，改变两个人之间的距离。** [曌·慧 S40](https://wangsiyi7.github.io/article-to-film/cases/zhaohui/#S40) 的摄影机绕到舞者另一侧。[S46](https://wangsiyi7.github.io/article-to-film/cases/zhaohui/#S46) 仍是共舞，风和步调变了。换成自己的故事时，先说清谁等谁、谁没能接上、观众最迟在哪一帧看懂。

**同一段画面，换掉观众等着的声音。** [怀旧 S09](https://wangsiyi7.github.io/article-to-film/cases/first-nostalgia/#S09) 和 [S26](https://wangsiyi7.github.io/article-to-film/cases/first-nostalgia/#S26) 连动作都相同。把两次画面静音重看，再单听声音，判断到底是哪一条线索改变了叙述时间。

## 直接取给 Agent

在仓库根运行，Python 3.11+，只用标准库。命令 `check` 检查公开数据与文件，不能代替观影。第一列是影片目录名，后面可写一个或多个该片的实际镜号。

```sh
python -B pages/study.py check
python -B pages/study.py shot huiwen S056 S060 S096
python -B pages/study.py shot chenqing S001 S050
python -B pages/study.py shot zhaohui S40 S46
python -B pages/study.py shot first-nostalgia S09 S26
```

如需接入本地工具，导出到仓库之外的新目录。下一行命令只生成本地文本，不向 Flow 发送请求。

```sh
python -B pages/study.py export chenqing ../study-00
python -B film.py flow ../study-00
```

`shots.json` 中的 id 按工具规则从 S001 顺排，case_id 保留原镜号。text 为镜名，prompt 为画面笔记，声音和切点单独记录。导出的 study-dialog.json 可用于[见意工作站](../studio/README.md)，需自备有权使用的同版影片副本。原文映射、素材授权与人声表演在新片中必须重新决定。

## 读数据时的三个约定

1. 全片按 24 fps 的零基帧编号，区间是 `[start_frame, end_frame)`。镜头卡的文字记录可见关系与导演判断。中点图只代表一帧，动作及叙事须连看正片。
2. 人声起止按全片秒数计。跨切点的表演在相邻镜头都会显示，但汇总按独立条目计。电平比较只用各镜声明的等长窗口。《陈情》《曌·慧》由电影版第一音轨解码，《那天我第一次怀旧》和《回问》采用各自编码前的无损总混。后者是在同一镜内以不同起点对齐两次试听。
3. 《陈情》的计时覆盖逐镜高清合成，《曌·慧》覆盖章节渲染，《那天我第一次怀旧》另有回收及并发数据。《回问》记录的是版本变更、素材归属和发问对应。统计边界不同，不能排成制作效率榜。

以上为选帧与研读材料，公开页面不含完整电影、独立录音、音色配置、私人文档或运行日志。看正片请按片内链接前往作者的原发布页。用于其他用途请另行核实许可。
