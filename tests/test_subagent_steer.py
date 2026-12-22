"""subagent_send 的投递保证：插话不取消任务、不静默丢失，续跑后仍能再次失败或取消。"""
import asyncio
from contextlib import asynccontextmanager
from types import SimpleNamespace

import pytest
import pytest_asyncio

from agent.plugin_composition.tasks import TASKS, Tasks
from plugins.ledger.contract import (
    BINDINGS, MESSAGE_CATALOG, MESSAGE_WRITERS, OWNER_STATE,
    ContentPart, ContentReferences, Control, Input, Output, SessionAttributes,
)
from plugins.ledger.log import MessageLog
from plugins.reply_program.contract import REPLY_EXECUTE_V4
from plugins.sources.contract import SOURCE_CHECK_V2
from plugins.sources.session import check_source
from plugins.subagent import plugin as subagent_plugin
from plugins.subagent.inputs import CONTENT, TOOLS
from plugins.subagent.request import PROFILE_TOOLS, Request, check_request
from plugins.subagent.runtime import SUBAGENT_PROGRAM, SubagentBusy, Subagents


def _text(value):
    return (ContentPart("text", value),)


class Harness:
    """真实账本、真实 Tasks 和真实来源检查；只有模型程序是替身。"""

    def __init__(self, tmp_path):
        self.log = MessageLog(tmp_path / "messages.db")
        self.tasks = Tasks()
        self.state = self.log.owner("subagent")
        self.program = None
        for binding in ("program", "sender", *PROFILE_TOOLS["research"]):
            self.log.save_binding(binding, {"fixture": binding})

        @asynccontextmanager
        async def open_binding(_identity, _key):
            yield self.program, None

        self.services = {
            OWNER_STATE: SimpleNamespace(open=lambda _ctx: self.state),
            MESSAGE_CATALOG: self.log.catalog(),
            MESSAGE_WRITERS: SimpleNamespace(
                bind=lambda _ctx, **kw: (lambda sid: self.log.writer(sid, **kw))),
            CONTENT: SimpleNamespace(check_text=lambda _part: ContentReferences()),
            TASKS: SimpleNamespace(open=lambda _ctx: self.tasks),
            BINDINGS: SimpleNamespace(open=open_binding),
            SOURCE_CHECK_V2: check_source,
        }
        self.ctx = SimpleNamespace(
            require=self.services.__getitem__, config={},
            workspace_file=lambda relative: tmp_path / relative,
            workspace_root=lambda relative: tmp_path / relative)
        self.jobs = Subagents(self.ctx)

    def seed(self, *, background):
        job_id = "a" * 32
        request = Request(
            job_id=job_id, label="资料研究", profile="research", background=background, retry_count=0,
            parent_session_id="parent", parent_message_id="parent-call", parent_part_index=0,
            origin={"channel": "test", "chat_id": "room", "sender": "user"},
            sink={"name": "test", "binding_id": "sender", "address": "room"},
            program_binding="program", tools={name: name for name in PROFILE_TOOLS["research"]})
        self.log.ensure_session(request.session_id, SessionAttributes(visibility="internal", learning="excluded"))
        self.log.writer(
            request.session_id, author="subagent", source="subagent", body_types=(Input,),
            content={"subagent.request": lambda part: check_request(part, check_origin=lambda _p: ContentReferences())},
        ).append(request.input_id, Input((ContentPart("subagent.request", request.model_dump(mode="json")),)))
        self.state.transact(lambda tx: tx.save(
            "job", {"session_id": request.session_id, "input_id": request.input_id, "settled": False},
            expected_version=None))
        return request

    def answer(self, request, message_id, text):
        return self.log.writer(
            request.session_id, author="subagent", source="subagent", body_types=(Output,),
            content={"text": lambda _p: ContentReferences()},
        ).append(message_id, Output(_text(text), "complete"))

    def rows(self, request, body):
        return [row for row in self.log.reader(request.session_id).snapshot() if isinstance(row.body, body)]

    async def run(self):
        task = await self.jobs.start("job")
        assert task is not None
        await asyncio.wait_for(task.join(), 5)


@pytest_asyncio.fixture
async def harness(tmp_path):
    value = Harness(tmp_path)
    try:
        yield value
    finally:
        await value.tasks.close()
        value.log.close()


@pytest.mark.asyncio
async def test_registered_program_survives_a_steer_but_not_a_foreign_input(harness, monkeypatch):
    """走插件实际注册的程序：插话推进边界，未经插话的新 Input 仍会撤销准入。"""
    opened, provided = {}, {}

    async def noop(*_args, **_kwargs):
        return None

    async def register(_ctx, *, name, open, **_kwargs):
        opened[name] = open

    async def provide(key, value):
        provided[key] = value

    monkeypatch.setattr(subagent_plugin, "mount_settings", noop)
    harness.services[TOOLS] = SimpleNamespace(declare_group=noop, register=register)
    harness.ctx.provide, harness.ctx.on = provide, noop
    await subagent_plugin.apply(harness.ctx)
    async with opened["subagent_send"]({}) as tool:
        jobs = harness.jobs = tool.jobs
    request = harness.seed(background=False)
    checked = []

    async def execute(_ctx, _task, reader, _source, *, check_admission, before_step, **_kwargs):
        check_admission()
        value = await jobs.send("parent", request.job_id, "预算上限改成三万")
        assert value["status"] == "queued"
        await before_step()
        check_admission()
        checked.append("after-steer")
        harness.log.writer(reader.session_id, author="other", source="subagent", body_types=(Input,),
                           content={}).append("foreign", Input(()))
        with pytest.raises(asyncio.CancelledError):
            check_admission()
        checked.append("after-foreign")
        return harness.answer(request, "answer", "完成")

    harness.services[REPLY_EXECUTE_V4] = execute
    harness.program = provided[SUBAGENT_PROGRAM]
    await harness.run()
    assert checked == ["after-steer", "after-foreign"]
    assert not harness.rows(request, Control)
    assert await jobs.outcome(harness.log.reader(request.session_id)) == ("completed", "完成")


@pytest.mark.asyncio
async def test_background_job_awaiting_announcement_refuses_instead_of_queueing(harness):
    """后台任务跑完到回传结算之间没有人再读插话队列，所以必须拒绝而不是回 queued。"""
    request = harness.seed(background=True)
    rounds = []

    async def program(_task, _reader, _request):
        rounds.append(len(rounds))
        answer = harness.answer(request, f"answer-{len(rounds)}", f"第{len(rounds)}轮")
        if len(rounds) == 2:
            # 回合末、循环仍在：这条必须被接住并再跑一轮。
            assert (await harness.jobs.send("parent", request.job_id, "回合末"))["status"] == "queued"
        return answer

    harness.program = program
    # 尚未启动：排队，由第一轮之后的排空接住。
    assert (await harness.jobs.send("parent", request.job_id, "启动前"))["status"] == "queued"
    await harness.run()
    assert len(rounds) == 3
    assert [row.body.parts[0].value for row in harness.rows(request, Input)[1:]] == ["启动前", "回合末"]

    assert harness.state.read("job").value["settled"] is False
    before = harness.log.reader(request.session_id).snapshot()
    with pytest.raises(SubagentBusy, match="未送达"):
        await harness.jobs.send("parent", request.job_id, "太晚了")
    assert harness.log.reader(request.session_id).snapshot() == before
    assert not harness.jobs._steers


@pytest.mark.asyncio
async def test_resumed_job_can_fail_and_be_cancelled_again(harness):
    """控制消息按轮取 id；固定 id 会让第二次失败撞上不可变内容，任务永远无法结算。"""
    request = harness.seed(background=False)
    entered = asyncio.Event()
    hang = False

    async def program(_task, _reader, _request):
        if hang:
            entered.set()
            await asyncio.Event().wait()
        raise RuntimeError("上游不可用")

    harness.program = program
    await harness.run()
    value = await asyncio.wait_for(harness.jobs.send("parent", request.job_id, "再试一次"), 5)
    assert (value["status"], value["result"]) == ("failed", "上游不可用")
    assert harness.state.read("job").value["settled"] is True

    hang = True
    for text in ("第三次", "第四次"):
        entered.clear()
        value = await harness.jobs.send("parent", request.job_id, text, background=True)
        assert "不会主动回传" in value["note"]
        await asyncio.wait_for(entered.wait(), 5)
        assert await asyncio.wait_for(harness.jobs.cancel(request.job_id, parent_session_id="parent"), 5)
        assert harness.state.read("job").value["settled"] is True

    controls = harness.rows(request, Control)
    assert [row.body.action for row in controls] == ["failure", "failure", "pause", "pause"]
    assert controls[0].message_id == request.input_id + ":failure"
    assert len({row.message_id for row in controls}) == 4
