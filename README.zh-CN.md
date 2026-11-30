# Agent Harness（中文）

这是一个面向有状态 AI Agent 工作流的轻量、模型无关执行框架。项目包含 LangGraph 状态机、Planner / Executor / Reviewer 职责节点、统一 Function Calling 工具注册、本地 MCP 调用、SQLite checkpoint、人工审批和 Streamlit 界面。

默认 `MockProvider` 完全离线且结果确定。界面中的规划和报告明确标注为“模拟”，不代表真实大模型推理能力。

## 演示流程

`用户任务 → 模拟规划 → 允许清单工具执行 → 结果审核 → 工作流暂停 → 人工批准/拒绝 → 最终输出`

演示使用合成季度销售数据。流程会查询数据、用安全算术解析器独立校验利润、通过本地 MCP stdio 服务复核汇总指标、识别 West Q3 异常，并在交付前暂停等待审批。

## 启动

需要 Python 3.11 和 `uv`：

```bash
uv sync
uv run streamlit run app.py
```

终端演示与测试：

```bash
uv run python scripts/demo.py
uv run pytest
```

运行状态与 LangGraph checkpoint 默认保存在 `data/agent_harness.sqlite`。界面会显示用于恢复任务的 thread ID。

## 技术架构与设计模式

- **图编排模式：** Planner、Executor、Reviewer、审批与交付均为显式状态节点，通过条件边控制执行循环。
- **端口与适配器：** `ModelProvider` 将模型实现与编排逻辑解耦；离线 Mock 和 OpenAI 兼容边界遵循同一协议。
- **命令注册模式：** `ToolRegistry` 生成 OpenAI 风格函数模式，并且只调度显式注册的允许清单工具。
- **安全本地执行：** 计算器仅解释受限 Python AST；数据工具只能读取内置合成数据集。
- **协议适配：** `mcp_sales_summary` 通过真实 MCP stdio 会话连接本地 `agent_harness.mcp_server`。
- **持久化状态：** LangGraph `SqliteSaver` 保存图 checkpoint，`TaskStore` 记录任务快照和执行事件。
- **人工审核：** 使用 `interrupt` 与 `Command(resume=...)`，工作流可在交付前暂停，并通过同一 thread ID 恢复。
- **资源治理：** 最大步骤、模型调用预算、单操作超时、有限重试与错误记录共同约束执行。
- **可观测评估：** 工具轨迹、模拟 token 统计和明确声明的确定性规则使离线路径可检查。

## 安全与能力边界

框架没有 Shell 工具、浏览器控制、客户数据或真实模型请求；工具按允许清单执行，`.env` 与运行数据库不会进入 Git。

这里实现的是**一个工作流中的多角色分工**，不包含独立多 Agent 调度、分布式 Worker、生产级身份鉴权或通用沙箱。外部模型执行被主动禁用；OpenAI 兼容类只是集成边界，不是可直接联网的客户端。

## 依赖与版权说明

项目依赖 LangGraph、Model Context Protocol Python SDK、Streamlit 及 `uv.lock` 中记录的传递依赖。这些依赖从上游发行包安装，没有内嵌到本仓库；各自的版权声明与许可证条款继续有效。除仓库明确包含的许可证外，本仓库不额外授予许可。
