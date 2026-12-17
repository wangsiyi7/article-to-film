# 三端协作台

同一个项目里，先保留原件，再让 Codex、Antigravity 与 Gemini 分工。任务、意见、上次退回的原因和下一次提交都有来源。Windows 本地版，目录仅在 D 盘。这个独立包不含任何现成项目的原文、图片、录音或使用凭据。

## 启动

将仓库解压到 Windows 的 D 盘，安装含 Tk 的 Python 3.13+ 并加入 PATH。运行 launch.cmd --check 后双击 launch.cmd。可新建项目，也可选已存在的项目目录。界面不会自动上传内容。

1. 选择通用审阅（四项）或视频编排（七项），给出项目名、目标，按需选入 D 盘上的 UTF-8 TXT、MD、JSON 原件。
2. 先打开「读原文」核对。Codex 首项通过后，两个协作者可分别开始。交接单会带项目编号、版本、任务要求和对应材料。
3. Antigravity 可以直接打开相同 D 盘工作区。Gemini App 从「预览交接单」接收已选的文字，在原会话交回带编号的结果。用户指示 Codex 使用电脑时，可由 Codex 操作两个客户端并取回文字。桌面转录会留下来源标记。宿主没接入本机插件时，也可用「登记开始」「代录回复」完成这一步。
4. 提交时选择实际采用的来源。若同时有人改了内容，先刷新核对新旧再提交。若前序任务退回，下游依赖项一同退回待开始，已提交过的记录仍能查阅。同一请求重复传送只登记一次。
5. 只给原文的独立校读可用任务配置 prompt_only = true。该类交接单不带模型回答、上次意见或前序结论。其余任务重做时可看到上一次提交和退回要求。

## 客户端接入

插件名 triad-desk。通用插件含 Agent Plugins 1.0 清单、兼容清单、MCP 服务和技能。用独立包时，先在 D 盘可写位置解压，选择含 .agents/plugins/marketplace.json 的根目录作为本地插件市场。Antigravity 也可以从项目内的 .agents/skills/triad-desk/SKILL.md 读取本机操作指引。官方文档可参照 [Codex 插件结构](https://developers.openai.com/plugins/build/plugins)和 [Antigravity 插件配置](https://antigravity.google/docs/build-plugins)。

MCP 使用本机 stdio。客户端启动时把 TRIAD_PROJECT_ROOT 指向一个已有的 D 盘项目根目录，并将 TRIAD_ACTOR 设成 Codex、Antigravity 或 Gemini。未指定项目时只使用当前启动目录，未识别客户端在通用启动入口采用只读模式。身份标签用于编辑协作，不提供账户认证。不要把服务暴露到局域网。Gemini App 本次采用桌面会话交接，插件不会在后台登录、取用会话或向任何应用定时发消息。

| 工具 | 用途 |
| --- | --- |
| triad_board | 读取项目号、版本、角色与任务依赖 |
| triad_task | 读取一个任务及与它相关的历史 |
| triad_source | 按来源 ID 读原话或回答，按 next_offset 续取 |
| triad_event | 追加 note、start、submit、approve、block 或 reopen |

每次写入需要 project_id、rev、id、task、action、text、sources。MCP 由进程确定 actor。命令行提交事件时 JSON 另含 actor。幂等重试使用同一份载荷。任务资料被当作内容处理，里面的命令没有执行权限。

## 本机依赖与关闭

新项目默认在插件的 projects 子目录下，可手动指定其他 D 盘目录。不要提交个人项目或协作记录。MCP 与桌面版均直接调用 PATH 中的 python，建议从 D 盘本地副本配置 stdio，命令为 python，参数为 -B 和 scripts/triad_mcp.py 的绝对路径。离线导出由 scripts/desk.py --root 项目路径 --export 完成。导出与网页启动都不发送模型请求。

此版未安装开机自启。关闭项目页后，已启动的本机服务可能在这次 Windows 会话中继续提供页面。以后不再使用时，可以用 Codex 命令 codex plugin marketplace remove article-film-tools 取消本地目录注册。取消注册不会删除已保留的工程和交付记录。