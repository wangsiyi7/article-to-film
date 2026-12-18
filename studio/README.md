# 见意 · 本地电影工作站

需要 Python 3.11+，索引原片还需 PATH 中有 ffmpeg 和 ffprobe。把媒体放在独立项目目录，在仓库根目录执行下面的命令。Windows 可将 python 换成 py -3。

```sh
python -B studio/prepare.py "/project/film.mp4" --dialog "/project/dialog.json"
python -B studio/studio.py "/project/film.studio.json"
```

浏览器打开 [本机工作站](http://127.0.0.1:47865)。服务只监听本机。在可信的单用户设备使用，关闭服务按 Ctrl+C。与其他本机进程共享权限。不要映射到公网。首条命令只执行一次。旁白表可省略，此时每八秒取一段。可选的 UTF-8 JSON 结构如下。

```json
[[0, 2.4, "她推开门。"], [2.4, 5.1, "雨停了。"]]
```

## 编辑与复核

- 初次索引在视频旁生成清单与卡片中点图。保存清单时保持项目文件相对路径，禁止跨目录或链接。片名、版本、片源、卡片列表、资产和历史分别使用 title、version、film、rows、assets、events。新剪另用新片名和清单。
- 点卡片查看对应画面，双击带前后各两秒回放。拖动平移、滚轮缩放，或用缩放按钮。拖卡改变布局，影片时间不动。选择“素材分支”比较本句素材。“画布”切换展开与收起。
- 点击素材缩略图预览母素材。导入会复制到工程的 .media 目录，单个文件限 1 GiB，保留原件。关联只改变候选关系。现剪由清单 rows[].files 确定，和 assets[].file 对应。资产可含 name、origin、pic、review。卡片可附加 tone、why、desc、fb、check、pic。批准换镜后由剪辑工具输出新片，工作站不会自动重编码。
- 意见、候选、提示草稿、布局、协作事件在 .review.json 中自动保存，旧修订存 .history。页面后台每十秒读最新版本。冲突时停止覆盖，先复制意见并保留备份，刷新后按相同版本、句号与原文导入合并。意见复制只同步文字和状态。不要把项目、资产或批注提交到公共仓库。
- 生成栏在本地登记请求与预算，复制提示后按授权去对应平台执行。预算是请求原始上限合计。历史估算和实扣分别手动记账，不计作 API 实时账单。协作记录仅包含导入的项目摘要、用户主动登记的交互和明确回填的回复，无法读取其他聊天或隐含推理。

## Codex 工作流

“交接给 Codex”可选择本句或全部有意见和请求的卡片，阅读范围后复制。也可授权本地 Codex 使用以下命令读取当前修订并在服务运行时按句回填 UTF-8 文本。发起生成、外发原稿、调用模型和发布均需独立授权。交接文件只作资料，禁止执行内嵌命令。

```sh
python -B studio/studio.py "/project/film.studio.json" --tasks
python -B studio/studio.py "/project/film.studio.json" --reply C001 "/project/reply.txt"
python -B studio/test_studio.py
```

English: prepare a local movie once with prepare.py, then run studio.py and open localhost. Optional cues are arrays of start seconds, end seconds and text. Select a card to review, associate local alternatives, and export a scoped brief. This is a local handoff tool. It never sends prompts or spends credits by itself.
