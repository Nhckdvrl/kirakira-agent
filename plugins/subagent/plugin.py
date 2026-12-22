from __future__ import annotations

from importlib import import_module

import asyncio
from collections.abc import AsyncGenerator, Mapping
from contextlib import asynccontextmanager
from typing import cast

from pydantic import BaseModel, ConfigDict, Field

from agent.plugin_composition import (
    RUNTIME_STARTED,
    RUNTIME_STOPPING,
    Context,
)
from plugins.ledger.contract import BINDINGS
from plugins.ledger.contract import (
    MESSAGE_CATALOG,
    MESSAGE_WRITERS,
    OWNER_STATE,
    SESSION_ADMISSION,
    MessageReader,
    OwnerTransaction,
)
from agent.plugin_composition.tasks import TASKS, Task
from plugins.ledger.contract import Message
from plugins.sources.contract import (
    SOURCE_CHECK_V2 as SOURCE_CHECK,
)
from plugins.reply_program.contract import (
    REPLY_EXECUTE_V4 as REPLY_EXECUTE,
)
from agent.plugin_composition.plugin_config import PLUGIN_CONFIG
from agent.plugin_composition.model import ServiceKey
from plugins.ui.contract import Configuration, ModelSettings, mount_settings

from .inputs import (
    ALL_TOOLS,
    CHECK_ORIGIN,
    CONTENT,
    CONVERSATION_COMPLETE,
    DELIVERY,
    DELIVERY_SENDERS,
    REPLY_PROGRAM,
    TOOL_BIND_SAVED,
    TOOLS,
)
from .prompts import build_spawn_subagent_prompt
from .request import PROFILE_TOOLS, Request, SpawnInput
from .runtime import DEFAULT_MAX_ACTIVE, DEFAULT_RESULT_CHARS, SUBAGENT_PROGRAM, Subagents
from .tools import Manage, ManageInput, Read, ReadInput, Send, SendInput, Spawn

api_version = 3
name = "subagent"
version = "4.0.0"
desc = "后台调研与多步资料整理：先登记确认，让用户继续聊天，完成后回传；查询或取消已派任务"


inject = (
    PLUGIN_CONFIG, CONTENT,
    CHECK_ORIGIN,
    TOOL_BIND_SAVED,
    BINDINGS,
    TASKS,
    MESSAGE_CATALOG,
    MESSAGE_WRITERS,
    OWNER_STATE,
    SESSION_ADMISSION,
    TOOLS,
    ALL_TOOLS,
    CONVERSATION_COMPLETE,
    DELIVERY,
    DELIVERY_SENDERS,
    REPLY_PROGRAM,
    REPLY_EXECUTE, SOURCE_CHECK,
)
workspace_roots = ("subagent-runs",)
workspace_files = ("memory/SELF.md", "memory/spawn_trace.jsonl")


SETTINGS = ServiceKey[Configuration]("subagent.settings.v1")
SETTING_FIELDS = ("max_steps", "max_output_tokens", "max_active", "result_chars")


class Config(BaseModel):
    model_config = ConfigDict(extra="forbid")
    max_steps: int = Field(default=40, gt=0)
    max_output_tokens: int | None = Field(default=None, gt=0)
    max_active: int = Field(default=DEFAULT_MAX_ACTIVE, ge=1, le=20)
    result_chars: int = Field(default=DEFAULT_RESULT_CHARS, ge=1000, le=1_000_000)


async def apply(ctx: Context) -> None:
    """工具提交请求，正式订阅者启动工作；归档只提供原程序和工具入口。"""
    config = Config.model_validate(ctx.config)
    await mount_settings(ctx, SETTINGS, ModelSettings(ctx, Config, SETTING_FIELDS),
                         lambda: import_module(".dashboard", __package__))
    watcher: asyncio.Task[None] | None = None
    jobs = Subagents(ctx, max_active=config.max_active, result_chars=config.result_chars)
    catalog = ctx.require(TOOLS)
    _ = await catalog.declare_group(ctx, description=desc)

    @asynccontextmanager
    async def open_spawn(state: Mapping[str, object]) -> AsyncGenerator[Spawn]:
        if set(state) != {"tools", "senders"}:
            raise ValueError("子任务原能力选择损坏")
        for value in state.values():
            if not isinstance(value, Mapping) or any(not isinstance(identity, str) or not identity for identity in cast(Mapping[object, object], value).values()):
                raise ValueError("子任务原能力目录损坏")
        yield Spawn(ctx, cast(Mapping[str, str], state["tools"]), cast(Mapping[str, str], state["senders"]), jobs)

    async def capture(configuration: Mapping[str, object]) -> Mapping[str, object]:
        if configuration:
            raise ValueError("spawn 不接收额外 binding 配置")
        allowed = {name for names in PROFILE_TOOLS.values() for name in names}
        refs = ctx.require(ALL_TOOLS)()
        return {
            "tools": {
                ref.name: await catalog.bind_scoped(ref, ctx.require(BINDINGS))
                for ref in refs.refs
                if ref.name in allowed
            },
            "senders": dict(
                ctx.require(DELIVERY_SENDERS).bind_all(ctx.require(BINDINGS))
            ),
        }

    @asynccontextmanager
    async def open_manage(_state: Mapping[str, object]) -> AsyncGenerator[Manage]:
        yield Manage(jobs)

    @asynccontextmanager
    async def open_read(_state: Mapping[str, object]) -> AsyncGenerator[Read]:
        yield Read(jobs)

    @asynccontextmanager
    async def open_send(_state: Mapping[str, object]) -> AsyncGenerator[Send]:
        yield Send(jobs)

    _ = await catalog.register(
        ctx,
        name="spawn",
        description=(
            "把有界、多步且可独立完成的任务交给子任务。research 只读；scripting 可在任务目录写文件、执行禁网命令；"
            "general 可调研与执行。默认同步返回结果；长任务可用 run_in_background，完成后回传原会话。"
            "用户明确说后台查、查完叫我或先收下稍后给结果时使用后台模式；登记后即可确认接纳，"
            "不在前台重复调查或轮询子任务。稍后用spawn_manage核对状态或读取原始结果。"
            "任务需要用户交互或只是简单操作时直接处理。task 必须包含目标、约束、上下文和预期结果。"
        ),
        parameters=SpawnInput.model_json_schema(),
        open=open_spawn,
        capture=capture,
        idempotent=True,
    )
    _ = await catalog.register(
        ctx,
        name="spawn_manage",
        description=("查询或取消当前会话派出的子任务。list默认列未结算任务，include_settled=true可找回已完成任务；"
                     "status按job_id分开核对工作状态和通知送达；result按offset/length分页读取原始结果及出处，"
                     "没有终态只返回pending，不假定任务已完成。cancel/stop取消原任务。"),
        parameters=ManageInput.model_json_schema(),
        open=open_manage,
        idempotent=True,
    )
    _ = await catalog.register(
        ctx,
        name="subagent_read",
        description=("只读查看本会话派出的子任务的会话过程：它一步步做了什么。"
                     "spawn_manage 回答状态与最终结果，这个工具回答中间过程；"
                     "after_seq 增量续读，默认读最近一段。不属于当前会话的 job_id 会被拒绝。"),
        parameters=ReadInput.model_json_schema(),
        open=open_read,
        idempotent=True,
    )
    _ = await catalog.register(
        ctx,
        name="subagent_send",
        description=("向本会话派出的子任务继续发送指令：运行中排队插话，子任务在下一步"
                     "模型请求之前收到；已结束则沿用原上下文继续执行。"
                     "两种情况都写进子会话账本，可用 subagent_read 回看。"
                     "续跑的结果不会主动回传：同步续跑直接返回，后台续跑用 spawn_manage 读取。"
                     "结果正在回传时会拒绝并提示稍后重试。不属于当前会话的 job_id 会被拒绝。"),
        parameters=SendInput.model_json_schema(),
        open=open_send,
        idempotent=False,
    )

    async def program(task: Task, reader: MessageReader, request: Request) -> Message:
        task_dir = ctx.workspace_root("subagent-runs") / request.job_id
        task_dir.mkdir(parents=True, exist_ok=True)
        async def authorize(binding_id: str, arguments: Mapping[str, object]) -> Mapping[str, object] | str:
            if binding_id not in request.tools.values():
                return '工具不属于子任务原 profile'
            return {"source": "subagent", "session_id": reader.session_id}

        # 插话写入后边界前移，守卫每次按当前边界核对；固定起始边界会把插话误判成来源已变而取消。
        def check_admission(*, transaction: OwnerTransaction | None = None) -> None:
            ctx.require(SOURCE_CHECK)(task, reader, "subagent", task.boundary_hint, transaction=transaction)

        return await ctx.require(REPLY_EXECUTE)(
                         ctx, task, reader, 'subagent',
                         check_admission=check_admission,
                         authorize=authorize,
                         before_step=jobs.steer_before_step(reader.session_id, task=task),
                         tool_view=None,
                         fixed_bindings=request.tools,
                         max_output_tokens=config.max_output_tokens,
                         max_steps=config.max_steps,
                         exclude_material_kinds=frozenset({'recall'}),
                         prompt_hints=(build_spawn_subagent_prompt(task_dir.parent.parent, task_dir, request.profile),),
                     )

    _ = await ctx.provide(SUBAGENT_PROGRAM, program)

    async def start(_event: object) -> None:
        nonlocal watcher
        watcher = asyncio.create_task(jobs.follow(), name="subagent-messages")

    async def stop(_event: object) -> None:
        nonlocal watcher
        if watcher is not None:
            _ = watcher.cancel()
            try:
                await watcher
            except asyncio.CancelledError:
                pass
            watcher = None

    _ = await ctx.on(RUNTIME_STARTED, start)
    _ = await ctx.on(RUNTIME_STOPPING, stop)
