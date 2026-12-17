# Colab 渲染池 · 离线调度演练

这是原生产调度组件的离线分支。只保留模拟后端、SQLite 账本、帧段调度和 MCP stdio 接口。无需授权，不会调用 Google 或实际渲染。费率、余额、型号和工单均为模拟数据。返回的 PNG 和 MP4 是测试占位文件，不能交给成片流程。真实预览请从仓库首页进入 Colab Render Bridge。

## 本地自检

在本目录用 Python 3.10+ 执行，依赖均为标准库。

~~~sh
python -B -m unittest discover -s tests -v
python -B colab_pool_mcp.py --mock --status
~~~

检查四个测试通过，状态显示 MOCK_SIMULATION。默认账本放在当前目录 .simulation/，输出放在 renders/。可用 COLAB_POOL_HOME 和 COLAB_LOCAL_RENDER_DIR 指定两个新的独立目录。演练中仅使用虚构输入，勿传私稿、密钥和真实工程。

## 交给 Agent

将 MCP 客户端的 stdio 命令设为 Python 解释器，参数依次为 -B、此目录下 colab_pool_mcp.py 的绝对路径和 --mock。为每次演练使用独立工作目录，在同一进程内执行以下步骤。

1. 调用 pool_status，核对 mode。先试一次预算不足的 acquire_worker，再检查余额。
2. 用 submit_blender_job 演练单帧，按 job_id 调用 poll_job。随后用 shard_blender_animation 将 1 至 48 帧分两组，核对各组起止帧、无重复且无缺口。
3. 对所有分组轮询状态，在结束或异常时调用 release_worker，设置 teardown_all 为 true，核对 active_worker_count 为零。只报告模拟结果。完整参数示例见 [测试](tests/test_mvp.py)。
