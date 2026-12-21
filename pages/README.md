# 在线镜头手册维护指南

[全部手册](https://wangsiyi7.github.io/article-to-film/) · [字帧 02](https://wangsiyi7.github.io/article-to-film/cases/first-nostalgia/) · [查看部署记录](https://github.com/wangsiyi7/article-to-film/actions/workflows/handbooks.yml) · [回到仓库](../README.md)

给每部电影一个固定目录。主分支合入新的公开案例后，站点自动更新目录、封面、章节与镜头页，无需修改首页、旧片或部署脚本。网页托管的是逐镜图文与可选电平数据。看正片的链接指向作者选择的放映平台。

## 新片最少需要三个文件

下例是两秒钟的格式示意。用自己的新目录名、文字和获准公开的剧照替换。目录名只能使用小写英文字母、数字和中间的短横线，上线后保持不变。

```text
cases/
  next-film/
    handbook.json
    data/
      timeline.json
    images/
      S01.webp
```

**1 · 登记手册**　`cases/next-film/handbook.json`

```json
{
  "publish": true,
  "order": 3,
  "label": "作品 03",
  "intro": "一扇门打开之前，观众先听到了什么？",
  "cover": "S01"
}
```

**2 · 给出按剪辑顺序排列的镜头**　`cases/next-film/data/timeline.json`

```json
{
  "title": "门外的声音",
  "fps": 24,
  "frames": 48,
  "chapters": [{"id": "A", "name": "门外"}],
  "units": {"P01": "先听见雨，再看见门槛。"},
  "shots": [
    {
      "id": "S01",
      "part": "A",
      "name": "门缝",
      "start_frame": 0,
      "end_frame": 48,
      "still_frame": 25,
      "units": ["P01"],
      "visual": "门下亮出一线天光，水沿门槛流进来。",
      "sound": "门外先有三声雨响。",
      "cut": "水碰到鞋尖才切。"
    }
  ]
}
```

**3 · 按镜号放一张代表帧**　用 WebP 格式，文件名与 id 完全一致，区分大小写。建议为每镜准备相同比例的清晰横幅，本案例使用 1056 × 480。先检查画面和元数据中有没有不适合公开的内容。镜头号用大写 S 加 2 至 6 位数字。每部电影可以从 S01 重新编号。

- `start_frame` 从 0 开始，`end_frame` 指下一镜第一帧，末镜的终点等于 frames。每个区间必须连续。可选的 still_frame 指选帧位置。
- `chapters` 中的每章都要出现，按列出的顺序连续排列。各镜的 part 回指章号。没有段意资料时可省略 units。
- 目录按 order 降序排列，同值时按目录名排序。新片有需要时再在根 README 上增加专题推荐。
- 只有 `publish` 为布尔值 true 的目录才进入站点。移除该字段或设为 false 后，下一次发布会撤下这一部。**公开仓库本身始终可读**，这个设置不能保护隐私。未获许可的项目、独立人声、私稿、令牌、工作日志和试镜文件都放在仓库外。

## 可选功能

参照 [first-nostalgia/handbook.json](../cases/first-nostalgia/handbook.json)，按实际需要加入以下字段。切勿直接照搬上一部的片名、镜号或授权。

| 字段 | 用途 |
| --- | --- |
| `watch` | 作者确认的公开 HTTPS 正片链接。不提供就没有“看正片”按钮。 |
| `highlights` | 目录上的精选镜头，每项包含 shot、title、note，点击直达镜号。建议 2 至 4 项。 |
| `pairs` | 成对的镜号数组，如 `[["S01","S09"]]`。点对照可往返，同一镜不能重复指定。 |
| `voice` | 设为 true 时，从 `data/sound.json` 读取 cues，每项为 start、end 秒和 role 意图。跨切点的记录会在两镜展示。 |
| `comparison` | 两个等长镜头的电平实验。必须有 shots、title、note、at 与 window。后两个量均为镜内秒数。 |

声音对照另需 [sound.json](../cases/first-nostalgia/data/sound.json) 中的 envelope。step 是每格的秒数。两个镜号各对应等长的 RMS dBFS 数列，每列最多 4096 格，必须刚好覆盖整镜。比较窗的起点和长度都要落在格线上。网页按线性功率合并各格再换算成分贝。图中读数为摘要，听感仍需回看原片。

## 预览和发布

从仓库根用 Python 3.11 或以上版本运行。以下示例将静态文件生成到仓库旁一个**尚不存在**的目录。再次运行请换一个输出目录。

```sh
python -B -m unittest discover -s pages -v
python -B pages/build.py ../film-pages-preview
python -B -m http.server 8080 --bind 127.0.0.1 --directory ../film-pages-preview
```

打开 [本机预览](http://127.0.0.1:8080/)，核对首尾镜、切点、手机排版、复制链接和音频读数，完成后在终端按 Ctrl+C 关闭。构建只选取公开数据中的指定字段与对应的镜号图片，不复制整套案例目录。原来的单片离线版仍可独立使用。

在已有授权的前提下只提交该片的公开文件。合入 main 后，[Pages 工作流](../.github/workflows/handbooks.yml) 会在案例、站点代码或工作流文件变化时自动验证并部署整个静态目录。仅修改仓库根 README 时不会触发重新部署。失败时先看最早一项出错的目录、镜号与原因，修正数据再提交。也可在 Actions 手动选择 main 重新发布。

- 总入口固定为 `https://wangsiyi7.github.io/article-to-film/`。
- 新片入口为 `https://wangsiyi7.github.io/article-to-film/cases/<目录名>/`。
- 链接末尾加 `#S08` 可直达对应镜头，有声音对照时还可加 `#compare`。页面上的“复制链接”会自动带上当前镜号。
