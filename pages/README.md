# 在线镜头手册维护指南

[全部手册](https://wangsiyi7.github.io/article-to-film/) · [回问](https://wangsiyi7.github.io/article-to-film/cases/huiwen/) · [字帧 00](https://wangsiyi7.github.io/article-to-film/cases/chenqing/) · [字帧 01](https://wangsiyi7.github.io/article-to-film/cases/zhaohui/) · [字帧 02](https://wangsiyi7.github.io/article-to-film/cases/first-nostalgia/) · [查看部署记录](https://github.com/wangsiyi7/article-to-film/deployments/github-pages) · [回到仓库](../README.md)

给每部电影一个固定目录。主分支合入新的公开案例后，运行一次发布命令，目录、封面、章节与镜头页一起更新。无需修改首页、旧片或部署脚本。网页托管的是逐镜图文与可选电平数据。看正片的链接指向作者选择的放映平台。

## 在线阅片

在[四片索引](../cases/README.md)选择作品。搜索支持镜号、分秒或关键词。例如在《陈情》中输入 S050、50 或 02:20.250 可到同一镜。用回车或匹配按钮切换关键词结果。点击主图放大，左右方向键换镜，Esc 退出。缩略条一次载入小图集，单镜按需取大图。公开表的校验与导出见 [study.py](study.py)。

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
- 只有 `publish` 为布尔值 true 的目录才进入站点。未上线的新片可以先设为 false。正式上线后的下架需单独审核，增量脚本会拦截文件删除。**公开仓库本身始终可读**，这个设置不能保护隐私。未获许可的项目、独立人声、私稿、令牌、工作日志和试镜文件都放在仓库外。

## 可选功能

用 [study.py](study.py) 检查各片时间与素材，可按镜号提取、导出练习。示例见[案例索引](../cases/README.md)。

参照 [first-nostalgia/handbook.json](../cases/first-nostalgia/handbook.json)，按实际需要加入以下字段。切勿直接照搬上一部的片名、镜号或授权。

| 字段 | 用途 |
| --- | --- |
| `watch` | 作者确认的公开 HTTPS 正片链接。不提供就没有“看正片”按钮。 |
| `highlights` | 目录上的精选镜头，每项包含 shot、title、note，点击直达镜号。建议 2 至 4 项。 |
| `pairs` | 成对的镜号数组，如 `[["S01","S09"]]`。点对照可往返，同一镜不能重复指定。 |
| `voice` | 设为 true 时，从 `data/sound.json` 读取 cues，每项为 start、end 秒和 role 意图。跨切点的记录会在两镜展示。 |
| `comparison` | 比较两条等长的电平序列。需要 shots、title、note、at 与 window。可用 duration 指定从镜头起点开始的等长选段，不能超过任一镜。时间都用秒。 |
| `strip_columns` | 可选，加速长片缩略条。图片名为 images/strip.webp，按放映顺序从左到右逐行平铺，行数为镜数除列数向上取整，末行补空，不加间距。帧序变更时重建。 |

声音对照另需 [sound.json](../cases/first-nostalgia/data/sound.json) 中的 envelope。step 是每格的秒数。两个镜号各对应等长的 RMS dBFS 数列，每列最多 4096 格，默认覆盖整镜，指定 duration 时必须刚好覆盖该时长。比较窗的起点和长度都要落在格线上。网页按线性功率合并各格再换算成分贝。图中读数为摘要，听感仍需回看原片。

《陈情》共 303 镜，示例命令在其案例目录运行。已生成的图集不要覆盖。重新制作时先在目录外检查新文件，再替换并验证章节与首尾帧。三位镜号格式为 S001–S303。

```sh
ffmpeg -n -start_number 1 -i "images/S%03d.webp" -vf "scale=216:108:flags=lanczos,tile=12x26:nb_frames=303" -frames:v 1 -vcodec libwebp -quality 74 ../strip-preview.webp
```

## 双线对读与同镜双听点

《回问》的 [handbook.json](../cases/huiwen/handbook.json) 显式选择 dialogues。只有该片会加载双线对读、浏览器合成演示、开场对照和本地回问卡。配置使用 [dialogues.json](../cases/huiwen/data/dialogues.json) 的九组摘要。没有对应方时保留 null。构建会核对 C/G 与 K/J 的归属、发声起点所在镜头、同一编号是否重复及未登记的输入。

同一镜头中需要比较两个片段时，可在 comparison 中提供两个 takes，分别含 key（A 或 B）、at_sample 和 rate。两段均按绝对采样帧定位，duration 以秒计。对应 envelope 改用 A 与 B 为键。跨镜越界、起点重叠或电平长度不符都会中止构建。旧片仍按各自的镜号和镜头起点读取。

网站不接收观众输入。试听只在用户主动点击后运行，回问卡在浏览器里生成，只有用户点复制时才尝试写剪贴板。切勿把私人原话、录音标识或原始对话链接放进公开 JSON。

## 预览和发布

从仓库根用 Python 3.11 或以上版本运行。以下示例将静态文件生成到仓库旁一个**尚不存在**的目录。再次运行请换一个输出目录。

```sh
python -B -m unittest discover -s pages -v
python -B pages/build.py ../film-pages-preview
python -B -m http.server 8080 --bind 127.0.0.1 --directory ../film-pages-preview
```

打开 [本机预览](http://127.0.0.1:8080/)，核对首尾镜、切点、手机排版、复制链接和音频读数，完成后在终端按 Ctrl+C 关闭。构建只选取公开数据中的指定字段与对应的镜号图片，不复制整套案例目录。原来的单片离线版仍可独立使用。

### 发布一次增量

确认可以公开后，只提交审过的新增目录，合入并推送到 `main`。在已同步的主仓库根目录运行下列命令。Windows 用户先把 TEMP、TMP 和 TMPDIR 设为现有的 D 盘工作临时目录。

```sh
python -B pages/publish.py --publish
```

不带 `--publish` 时只在临时目录验证构建，无需 GitHub 登录。带参数时使用已有 Git 推送权限，不需要把令牌写进脚本。脚本检查远端、主分支版本及案例目录，重新生成静态文件。它只向 `gh-pages` 分支追加变更，不切换当前分支，不改暂存区，不强推，不自动删除旧片。若有未提交文件、旧网址将消失或远端已更新，先解决问题再执行。发布目录未变则不会制造空提交。

本站使用 GitHub Pages 的 **Deploy from a branch** 模式，来源为 `gh-pages` 根目录，含 `.nojekyll`。GitHub 收到新提交后会发布静态文件。单独推送 `main` 只更新源码。维护者须在[部署记录](https://github.com/wangsiyi7/article-to-film/deployments/github-pages)中确认成功，再实际打开新增页和之前的镜头链接。不要把推送成功当成网页已经更新。

此脚本只允许向本仓库的 HTTPS origin 发布。Fork 可以用 `build.py` 在自己的目录生成站点，重新配置目标与页面中的仓库链接。

- 总入口固定为 `https://wangsiyi7.github.io/article-to-film/`。
- 新片入口为 `https://wangsiyi7.github.io/article-to-film/cases/<目录名>/`。
- 链接末尾加 `#S08` 可直达对应镜头，有声音对照时还可加 `#compare`。页面上的“复制链接”会自动带上当前镜号。
