"""Operation Bus 插件入口：提供 OPERATIONS_V1。

硬依赖只有 ledger 契约，处在插件依赖图底层，所以任何业务插件都能软挂载 operation 而
不成环。模型可调用的 CLI 入口由上层插件挂到工具目录，本插件不注册工具。
"""
from __future__ import annotations

from agent.plugin_composition import Context
from plugins.content.contract import CONTENT
from plugins.ui.contract import hidden_part, part_display_key

from .contract import OPERATIONS_V1, check_proof
from .registry import OperationRegistry

api_version = 3
name = "operations"
version = "1.0.0"
desc = "Operation Bus 与正交扩展注册中心：一个领域动作一个 owner，用户与 Agent 同一入口"
inject = ()


async def apply(ctx: Context) -> None:
    """发布 OPERATIONS_V1；内容目录在时登记写操作回执的类型。"""
    _ = await ctx.provide(OPERATIONS_V1, OperationRegistry())
    # 回执是内部材料，不进聊天正文。
    _ = await ctx.provide(part_display_key("operation.proof"), hidden_part)

    async def register_content(child: Context) -> None:
        _ = await child.require(CONTENT).register(
            child, {"name": "operations", "content": {"operation.proof": check_proof}})

    _ = await ctx.inject((CONTENT,), register_content, name="operations-content")
