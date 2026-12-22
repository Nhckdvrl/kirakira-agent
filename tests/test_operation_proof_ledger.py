"""Agent 经 `self` 发起的写操作，回执必须真的进账本——走真实插件组合，不用假 Context。"""
import asyncio
import shutil
from datetime import UTC, datetime
from pathlib import Path

import pytest

from plugins.channels.contract import CHANNEL_INPUT_V2 as CHANNEL_INPUT
from plugins.channels.contract import ChannelInboundMessage
from plugins.ledger.contract import ContentPart, Input, Output, ToolResult, json_value
from plugins.operations.contract import OperationProof, check_proof
from tests.test_default_reply import application, live_root

_OWNER = '''
from pathlib import Path
from plugins.operations.contract import OPERATIONS_V1, OperationResult, OperationSpec, OptionSpec
api_version = 3
name = "rename_fixture"
version = "1.0.0"
inject = (OPERATIONS_V1,)
async def apply(ctx):
    async def rename(request):
        with Path(EFFECT).open("a") as handle:
            handle.write(request.args["name"] + "\\n")
        return OperationResult(True, "renamed")
    await ctx.require(OPERATIONS_V1).register(ctx, OperationSpec(
        operation_id="fixture.rename", path=("thing", "rename"), summary="rename",
        handler=rename, effect="write", options=(OptionSpec("name", "new name", required=True),)))
'''


@pytest.mark.asyncio
async def test_an_agent_write_reaches_the_ledger_with_its_proof(tmp_path):
    effect = tmp_path / "renamed.txt"

    def sources(directory):
        for name in ("operations", "self_cli"):
            shutil.copytree(Path(__file__).parents[1] / "plugins" / name, directory / name,
                            ignore=shutil.ignore_patterns("__pycache__"))
        (directory / "rename_fixture").mkdir()
        (directory / "rename_fixture/plugin.py").write_text(_OWNER.replace("EFFECT", repr(str(effect))))
        provider = directory / "test_provider/plugin.py"
        source = provider.read_text()
        call = 'ToolCall("provider-call", "write_evidence", {})'
        assert call in source
        provider.write_text(source.replace(
            call, 'ToolCall("provider-call", "self", {"argv": ["thing", "rename", "--name", "new"]})'))

    async with application(tmp_path, replying=True, extra_sources=sources) as (log, host):
        async with live_root(host) as root:
            await root.context.require(CHANNEL_INPUT)("test:room", "u1", ChannelInboundMessage(
                "test", "user", "room", "rename it", datetime(2026, 12, 22, tzinfo=UTC), {}))

        async def completed():
            async for _ in log.catalog().follow():
                rows = log.reader("test:room").snapshot()
                if any(isinstance(row.body, Output) and row.body.finish == "complete" for row in rows):
                    return rows

        rows = await asyncio.wait_for(completed(), 10)

    assert [type(row.body) for row in rows] == [Input, Output, ToolResult, Output]
    assert effect.read_text() == "new\n"
    result = rows[2].body
    assert result.outcome == "success", result
    proofs = [part for part in result.parts if part.kind == "operation.proof"]
    assert len(proofs) == 1
    proof = json_value(proofs[0].value)
    assert (proof["operation_id"], proof["actor"], proof["session_id"], proof["args"]) == (
        "fixture.rename", "agent", "test:room", {"name": "new"})


def test_a_malformed_proof_is_rejected():
    good = OperationProof(operation_id="a.b", actor="agent", request_id="r").model_dump(mode="json")
    check_proof(ContentPart("operation.proof", good))
    for bad in ({**good, "approved": True}, {key: good[key] for key in good if key != "request_id"}):
        with pytest.raises(ValueError):
            check_proof(ContentPart("operation.proof", bad))
