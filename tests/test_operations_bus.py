"""The Operation Bus: one owner per action, and a receipt that cannot be borrowed.

Ported from upstream akashic's Self-CLI bus. The two properties worth pinning
are the ones that make it better than a handler per entry point:

* a request_id is bound to the *call* (actor, session, argv), so replaying it
  returns that call's result and reusing the id for a different call is a
  conflict rather than someone else's answer;
* `audience="user_only"` operations are invisible and unreachable to the agent,
  which is what lets a UI-only action live on the same bus.
"""
from __future__ import annotations

import asyncio
from types import SimpleNamespace

import pytest

from plugins.operations.contract import (
    ExtensionSpec,
    OperationProof,
    OperationRequest,
    OperationResult,
    OperationSpec,
    OptionSpec,
)
from plugins.operations.registry import OperationRegistry


class _Ctx:
    """The slice of Context the registry touches."""

    def __init__(self, plugin_id: str = "fixture") -> None:
        self.runtime = SimpleNamespace(plugin_id=plugin_id)
        self.provided: dict[object, object] = {}

    async def effect(self, setup, *, label: str = "effect"):
        detach = setup()
        return SimpleNamespace(label=label, detach=detach)

    async def provide(self, key, value, **_kwargs):
        self.provided[key] = value
        return value

    def runtime_scope(self):
        ctx = self

        class _Scope:
            async def __aenter__(self):
                ctx.entered = True

            async def __aexit__(self, *_exc):
                return False

        return _Scope()


async def _register(registry: OperationRegistry, ctx: _Ctx, **kwargs):
    calls: list[OperationRequest] = []

    async def handler(request: OperationRequest) -> OperationResult:
        calls.append(request)
        return OperationResult(True, "done", data={"seen": dict(request.args)})

    spec = OperationSpec(handler=handler, **kwargs)
    effect = await registry.register(ctx, spec)
    return spec, calls, effect


@pytest.mark.asyncio
async def test_one_owner_per_path_and_the_node_is_published():
    registry, ctx = OperationRegistry(), _Ctx()
    _, calls, effect = await _register(
        registry, ctx, operation_id="fixture.create", path=("thing", "create"),
        summary="建一个", options=(OptionSpec("name", "名字", required=True),),
        mirrors=("rpc:fixture/create",))

    # The isomorphic subtree node is published for this path.
    assert any(getattr(key, "name", "") == "cli.node:thing.create" for key in ctx.provided)
    assert registry.mirrors() == {"fixture.create": ("rpc:fixture/create",)}

    # A second owner cannot claim the same id or the same path.
    with pytest.raises(ValueError):
        await _register(registry, ctx, operation_id="fixture.create",
                        path=("thing", "other"), summary="重复 id")
    with pytest.raises(ValueError):
        await _register(registry, ctx, operation_id="other.create",
                        path=("thing", "create"), summary="重复路径")
    # Paths are validated, so a stray argv token cannot become a command.
    for bad in (("Thing",), ("--flag",), ()):
        with pytest.raises(ValueError):
            await _register(registry, ctx, operation_id=f"bad{len(bad)}.x",
                            path=bad, summary="非法路径")

    result = await registry.invoke(["thing", "create", "--name", "甲"], actor="agent")
    assert result.ok and result.data["seen"] == {"name": "甲"}
    assert calls[0].operation_id == "fixture.create" and calls[0].actor == "agent"

    # Unregistering removes the route; the bus stops answering for it.
    effect.detach()
    missing = await registry.invoke(["thing", "create", "--name", "甲"], actor="agent")
    assert not missing.ok and missing.error_code == "unknown_operation"


@pytest.mark.asyncio
async def test_arguments_are_validated_before_the_handler_runs():
    registry, ctx = OperationRegistry(), _Ctx()
    _, calls, _ = await _register(
        registry, ctx, operation_id="fixture.set", path=("thing", "set"), summary="设置",
        options=(OptionSpec("name", "名字", required=True),
                 OptionSpec("count", "次数", value_type="int", default=3),
                 OptionSpec("mode", "模式", choices=("fast", "slow")),
                 OptionSpec("flag", "开关", value_type="bool"),
                 OptionSpec("blob", "负载", value_type="json")))

    ok = await registry.invoke(
        ["thing", "set", "--name", "甲", "--flag", "--blob", '{"k":1}', "--mode=fast"],
        actor="agent")
    assert ok.ok
    # Defaults fill in, bare flags mean true, and typed values are coerced.
    assert ok.data["seen"] == {"name": "甲", "flag": True, "blob": {"k": 1},
                               "mode": "fast", "count": 3}

    for argv, code in (
        (["thing", "set"], "invalid_arguments"),                       # required missing
        (["thing", "set", "--name", "甲", "--count", "x"], "invalid_arguments"),
        (["thing", "set", "--name", "甲", "--mode", "medium"], "invalid_arguments"),
        (["thing", "set", "--name", "甲", "--nope", "1"], "invalid_arguments"),
        (["thing", "set", "--name", "甲", "--name", "乙"], "invalid_arguments"),
    ):
        bad = await registry.invoke(argv, actor="agent")
        assert not bad.ok and bad.error_code == code, argv
    # A bad JSON value must not echo the value back: it may be a credential.
    bad = await registry.invoke(["thing", "set", "--name", "甲", "--blob", "s3cret-not-json"],
                                actor="agent")
    assert not bad.ok and "s3cret" not in bad.summary
    # Nothing above reached the handler except the one valid call.
    assert len(calls) == 1


@pytest.mark.asyncio
async def test_a_receipt_belongs_to_its_call_and_not_to_its_id():
    registry, ctx = OperationRegistry(), _Ctx()
    _, calls, _ = await _register(
        registry, ctx, operation_id="fixture.run", path=("thing", "run"), summary="跑一次",
        options=(OptionSpec("name", "名字"),))

    first = await registry.invoke(["thing", "run", "--name", "甲"], actor="agent",
                                  session_id="s1", request_id="r1")
    assert first.ok and len(calls) == 1
    # The same call replays the receipt instead of running the side effect again.
    again = await registry.invoke(["thing", "run", "--name", "甲"], actor="agent",
                                  session_id="s1", request_id="r1")
    assert again is first or again.data == first.data
    assert len(calls) == 1

    # The same id with different argv, a different actor, or a different session
    # is a conflict -- not a way to collect someone else's result.
    for argv, actor, session in (
        (["thing", "run", "--name", "乙"], "agent", "s1"),
        (["thing", "run", "--name", "甲"], "user", "s1"),
        (["thing", "run", "--name", "甲"], "agent", "s2"),
    ):
        clash = await registry.invoke(argv, actor=actor, session_id=session, request_id="r1")
        assert not clash.ok and clash.error_code == "conflict"
    assert len(calls) == 1

    # `receipt` only answers the original caller.
    mine = await registry.invoke(["receipt", "r1"], actor="agent", session_id="s1")
    assert mine.ok
    theirs = await registry.invoke(["receipt", "r1"], actor="agent", session_id="s2")
    assert not theirs.ok and theirs.error_code == "not_found"
    assert registry.receipt("r1") is not None and registry.receipt("nope") is None


@pytest.mark.asyncio
async def test_concurrent_retries_of_one_request_id_run_the_effect_once():
    registry, ctx = OperationRegistry(), _Ctx()
    gate = asyncio.Event()
    runs = 0

    async def handler(_request: OperationRequest) -> OperationResult:
        nonlocal runs
        runs += 1
        await gate.wait()
        return OperationResult(True, "done")

    await registry.register(ctx, OperationSpec(
        operation_id="fixture.slow", path=("thing", "slow"), summary="慢", handler=handler))
    first = asyncio.create_task(registry.invoke(["thing", "slow"], actor="agent",
                                                session_id="s", request_id="r"))
    await asyncio.sleep(0)
    second = asyncio.create_task(registry.invoke(["thing", "slow"], actor="agent",
                                                 session_id="s", request_id="r"))
    await asyncio.sleep(0)
    gate.set()
    assert (await first).ok and (await second).ok
    assert runs == 1


@pytest.mark.asyncio
async def test_user_only_operations_are_invisible_and_unreachable_to_the_agent():
    registry, ctx = OperationRegistry(), _Ctx()
    await _register(registry, ctx, operation_id="fixture.danger", path=("thing", "danger"),
                    summary="仅用户", audience="user_only")
    assert "danger" not in registry.render_help(actor="agent")
    assert "danger" in registry.render_help(actor="user")
    assert registry.describe(actor="agent")["operations"] == []
    refused = await registry.invoke(["thing", "danger"], actor="agent")
    assert not refused.ok and refused.error_code == "forbidden"
    assert (await registry.invoke(["thing", "danger"], actor="user")).ok


@pytest.mark.asyncio
async def test_an_extension_adds_namespaced_options_without_the_owner_knowing():
    registry, ctx = OperationRegistry(), _Ctx()
    _, calls, _ = await _register(
        registry, ctx, operation_id="fixture.make", path=("thing", "make"), summary="造",
        options=(OptionSpec("name", "名字"),), extension_points=("thing.make",))

    seen: list[tuple[str, object]] = []

    async def validate(_request, values):
        seen.append(("validate", dict(values)))
        if values.get("tag") == "bad":
            raise ValueError("标签不允许")

    async def apply(_request, _result, values):
        seen.append(("apply", dict(values)))
        return {"tagged": values.get("tag")}

    await registry.extend(ctx, ExtensionSpec(
        namespace="label", options=(OptionSpec("tag", "标签"),),
        validate=validate, apply=apply, extension_point="thing.make"))

    # The owner's handler never learns the extension exists; its output is merged.
    result = await registry.invoke(["thing", "make", "--name", "甲", "--label.tag", "x"],
                                   actor="agent")
    assert result.ok and result.data["extensions"] == {"label": {"tagged": "x"}}
    assert calls[0].extensions == {"label": {"tag": "x"}}
    assert [kind for kind, _ in seen] == ["validate", "apply"]

    # A rejecting extension stops the call before the handler runs.
    before = len(calls)
    refused = await registry.invoke(["thing", "make", "--label.tag", "bad"], actor="agent")
    assert not refused.ok and refused.error_code == "validation_failed"
    assert len(calls) == before
    # An unknown namespace is an argument error, not a silently ignored flag.
    unknown = await registry.invoke(["thing", "make", "--nope.tag", "x"], actor="agent")
    assert not unknown.ok and unknown.error_code == "invalid_arguments"
    # Two extensions cannot claim one namespace on the same mount point.
    with pytest.raises(ValueError):
        await registry.extend(ctx, ExtensionSpec(
            namespace="label", options=(), extension_point="thing.make"))
    # An extension must pick exactly one mount point.
    for kwargs in ({}, {"target_operation": "fixture.make", "extension_point": "thing.make"}):
        with pytest.raises(ValueError):
            await registry.extend(ctx, ExtensionSpec(namespace="other", options=(), **kwargs))


@pytest.mark.asyncio
async def test_a_failing_handler_is_reported_and_does_not_escape():
    registry, ctx = OperationRegistry(), _Ctx()

    async def rejects(_request):
        raise PermissionError("不允许")

    async def breaks(_request):
        raise RuntimeError("内部坏了")

    await registry.register(ctx, OperationSpec(
        operation_id="fixture.no", path=("thing", "no"), summary="拒绝", handler=rejects))
    await registry.register(ctx, OperationSpec(
        operation_id="fixture.boom", path=("thing", "boom"), summary="崩", handler=breaks))

    rejected = await registry.invoke(["thing", "no"], actor="agent")
    assert not rejected.ok and rejected.error_code == "rejected" and "不允许" in rejected.summary
    failed = await registry.invoke(["thing", "boom"], actor="agent")
    assert not failed.ok and failed.error_code == "failed" and "RuntimeError" in failed.summary


@pytest.mark.asyncio
async def test_help_and_describe_are_reachable_without_a_command():
    registry, ctx = OperationRegistry(), _Ctx()
    assert "没有可用命令" in registry.render_help()
    await _register(registry, ctx, operation_id="fixture.one", path=("group", "one"),
                    summary="一", options=(OptionSpec("name", "名字", set_once=True),))
    for argv in ([], ["help"], ["--help"], ["-h"], ["group", "--help"]):
        assert (await registry.invoke(argv, actor="agent")).ok
    listed = await registry.invoke(["describe"], actor="agent")
    assert listed.ok and listed.data["operations"][0]["operation_id"] == "fixture.one"
    assert "[set-once]" in registry.render_help()
    assert "未找到匹配命令" in registry.render_help(("nope",))


def test_the_bus_is_actually_selected_by_the_distribution():
    """A plugin in `plugins/` that no bundle selects never loads.

    The bus is a registry other plugins mount onto, so if it is absent the
    mounts fail at composition rather than at a call site -- and a tool-surface
    diff would still report it as present. Checked here because this exact shape
    (registered but never reached) is how `recall_memory` stayed broken.
    """
    import tomllib
    from pathlib import Path

    from agent.plugins.static_manifest import load_static_plugin_manifest
    from kirakira_agent.runtime import HEADLESS

    manifest = load_static_plugin_manifest(Path("plugins/operations"))
    assert manifest.name == "operations" and manifest.api_version == 3
    assert manifest.name in HEADLESS, "the bus must be selected in the headless profile"
    for bundle in ("base", "minimal"):
        rows = tomllib.loads(Path(f"bundles/{bundle}.toml").read_text(encoding="utf-8"))["rows"]
        assert "operations" in rows, f"{bundle} does not select the bus"
        assert rows["operations"]["plugin"].startswith("operations@")


def test_the_self_tool_and_the_user_entry_share_one_operation_table():
    """`self` and `self/invoke` must differ only by actor.

    Two entry points that each reimplement the dispatch is the shape this bus
    exists to remove, so the agent side and the user side are pinned to the same
    `invoke`, and the user-only audience check is left to the bus rather than
    duplicated in either caller.
    """
    import ast
    from pathlib import Path

    import tomllib

    from agent.plugins.static_manifest import load_static_plugin_manifest
    from kirakira_agent.runtime import HEADLESS

    source = Path("plugins/self_cli/plugin.py").read_text(encoding="utf-8")
    tree = ast.parse(source)
    actors = sorted(
        keyword.value.value
        for node in ast.walk(tree) if isinstance(node, ast.Call)
        and getattr(node.func, "attr", "") == "invoke"
        for keyword in node.keywords
        if keyword.arg == "actor" and isinstance(keyword.value, ast.Constant))
    assert actors == ["agent", "user"], actors
    # The tool call key is the bus request id, so a retried tool call replays
    # the receipt instead of repeating the write.
    assert "request_id=key" in source
    assert "self/invoke" in source

    manifest = load_static_plugin_manifest(Path("plugins/self_cli"))
    assert manifest.name == "self_cli" and manifest.name in HEADLESS
    for bundle in ("base", "minimal"):
        rows = tomllib.loads(Path(f"bundles/{bundle}.toml").read_text(encoding="utf-8"))["rows"]
        assert "self_cli" in rows, f"{bundle} does not select the self tool"


def test_the_parity_gate_holds_and_its_backlog_only_shrinks():
    """The gate is the point: `mirrors` has to be checkable, not decorative."""
    import subprocess
    import sys

    done = subprocess.run([sys.executable, "scripts/check_operation_parity.py"],
                          capture_output=True, text=True)
    assert done.returncode == 0, done.stdout + done.stderr
    # All three classes of user entry are collected; a gate blind to slash commands
    # would have called the surface fully triaged while five were unexamined.
    assert "slash" in done.stdout and "ws" in done.stdout, done.stdout

    import json
    from pathlib import Path

    manifest = json.loads(Path("scripts/operation_parity_manifest.json").read_text(encoding="utf-8"))
    backlog = manifest["unmirrored"]
    # entry -> reason, kept sorted so a diff to this file reads as one line added
    # or removed rather than a reshuffle.
    assert isinstance(backlog, dict)
    assert list(backlog) == sorted(backlog), "the backlog must be sorted by entry"
    # Every slice already on the bus must be gone from the backlog, which is the
    # ratchet: mirroring an entry and leaving its line in place fails the gate.
    for mirrored in ("ui:working_directory/directory.current", "ui:skills/skills.list",
                     "ui:akasha/scope.policy.get", "ui:projects/project.list",
                     "ui:projects/project.directory", "ui:host_execution/bridge.state",
                     "ui:projects/project.rename"):
        assert mirrored not in backlog, mirrored
    # The backlog only shrinks. If this number goes up, a UI entry was added
    # without an agent-callable path and recorded instead of mirrored -- which is
    # allowed, but it should be a deliberate edit to this line.
    assert len(backlog) <= 20, f"backlog grew to {len(backlog)}"
    # Every entry carries a kind from the fixed vocabulary and a reason, so the
    # backlog cannot hide a silent decision behind a bare list.
    sys.path.insert(0, "scripts")
    from check_operation_parity import KINDS

    for name, row in backlog.items():
        assert row["kind"] in KINDS, (name, row)
        assert str(row["reason"]).strip(), name
    # The headline number is not the backlog size but how much of it is actually
    # undone: everything else is a recorded decision. If this rises, real
    # alignment work appeared and should be visible in a diff of this line.
    pending = [name for name, row in backlog.items() if row["kind"] == "pending"]
    assert pending == [
        "ws:akashic_clients/message.send", "ws:akashic_clients/message.steer",
        "ws:akashic_clients/message.steer.withdraw", "ws:akashic_clients/session.create",
    ], pending


def test_the_parity_gate_rejects_a_backlog_line_whose_entry_is_gone(tmp_path, monkeypatch, capsys):
    """A removed UI entry must take its backlog line with it, or the count lies."""
    import json
    import sys
    from pathlib import Path

    sys.path.insert(0, "scripts")
    import check_operation_parity as gate

    manifest = json.loads(gate.MANIFEST.read_text(encoding="utf-8"))
    manifest["unmirrored"]["ui:projects/project.gone"] = {"kind": "pending", "reason": "x"}
    altered = tmp_path / "manifest.json"
    altered.write_text(json.dumps(manifest, ensure_ascii=False), encoding="utf-8")
    monkeypatch.setattr(gate, "ROOT", Path(tmp_path))
    monkeypatch.setattr(gate, "MANIFEST", altered)
    real_entries = {name: "" for name in manifest["unmirrored"] if not name.endswith(".gone")}
    monkeypatch.setattr(gate, "ui_entries", lambda: real_entries)
    monkeypatch.setattr(gate, "slash_commands", dict)
    monkeypatch.setattr(gate, "ws_frames", dict)
    monkeypatch.setattr(gate, "declared_mirrors", dict)
    monkeypatch.setattr(sys, "argv", ["check_operation_parity"])
    assert gate.main() == 1
    assert "ui:projects/project.gone" in capsys.readouterr().err


def test_a_mirror_claim_cannot_point_at_another_plugins_entry():
    """Pointing at a neighbour's UI entry would satisfy the gate while proving nothing.

    The declaring plugin has to own the entry it mirrors, or a plugin with no
    agent-callable path could borrow one and look compliant.
    """
    import sys
    sys.path.insert(0, "scripts")
    from check_operation_parity import declared_mirrors, ui_entries

    entries = ui_entries()
    for operation, (names, owner) in declared_mirrors().items():
        for name in names:
            assert name in entries, f"{operation} mirrors a non-existent {name}"
            assert name.removeprefix("ui:").split("/", 1)[0] == owner, (
                f"{operation} is declared by {owner} but mirrors {name}")


@pytest.mark.asyncio
async def test_an_agent_write_must_be_receiptable_and_leaves_a_proof():
    """A write the agent performs has to be repeat-safe and traceable.

    Both are structural rather than left to each handler: a convention-based
    audit record is no audit record. The proof says who did it in which call --
    it does not say anyone authorised it, which is why writes needing consent
    stay user_only or stay in the parity backlog.
    """
    registry, ctx = OperationRegistry(), _Ctx()
    runs: list[OperationRequest] = []

    async def handler(request: OperationRequest) -> OperationResult:
        runs.append(request)
        return OperationResult(True, "renamed", data={"name": request.args.get("name")})

    await registry.register(ctx, OperationSpec(
        operation_id="fixture.rename", path=("thing", "rename"), summary="改名",
        handler=handler, effect="write",
        options=(OptionSpec("name", "新名字", required=True),)))

    # Without a request id there is no receipt, so a retry would write twice.
    refused = await registry.invoke(["thing", "rename", "--name", "甲"], actor="agent")
    assert not refused.ok and refused.error_code == "request_id_required"
    assert runs == []

    ok = await registry.invoke(["thing", "rename", "--name", "甲"], actor="agent",
                               session_id="s1", request_id="r1")
    assert ok.ok and len(runs) == 1
    proofs = [part for part in ok.parts if part.kind == "operation.proof"]
    assert len(proofs) == 1, ok.parts
    proof = OperationProof.model_validate(proofs[0].value)
    assert proof.operation_id == "fixture.rename" and proof.actor == "agent"
    assert proof.request_id == "r1" and proof.session_id == "s1"
    assert proof.args == {"name": "甲"}

    # The user side is not forced through a request id -- the UI already has its
    # own call identity -- and carries no agent proof.
    as_user = await registry.invoke(["thing", "rename", "--name", "乙"], actor="user")
    assert as_user.ok and not [p for p in as_user.parts if p.kind == "operation.proof"]

    # A read operation gets no proof, so the part means what it says.
    await registry.register(ctx, OperationSpec(
        operation_id="fixture.peek", path=("thing", "peek"), summary="看",
        handler=lambda _request: _ok()))
    peeked = await registry.invoke(["thing", "peek"], actor="agent", request_id="r2")
    assert peeked.ok and not [p for p in peeked.parts if p.kind == "operation.proof"]


async def _ok() -> OperationResult:
    return OperationResult(True, "read")


def test_every_write_operation_declares_itself():
    """A handler that mutates must say `effect="write"`, or it skips both rules.

    The default is read, which is the safe default for the bus but the unsafe
    one for a careless registration -- so the set of operations whose UI entry
    is a write is pinned here by name.
    """
    import ast
    from pathlib import Path

    declared: dict[str, str] = {}
    for path in sorted(Path("plugins").rglob("*.py")):
        if "__pycache__" in path.parts:
            continue
        try:
            tree = ast.parse(path.read_text(encoding="utf-8", errors="ignore"))
        except SyntaxError:
            continue
        for node in ast.walk(tree):
            if not (isinstance(node, ast.Call)
                    and getattr(node.func, "id", getattr(node.func, "attr", "")) == "OperationSpec"):
                continue
            fields = {keyword.arg: keyword.value for keyword in node.keywords}
            identity = fields.get("operation_id")
            if not (isinstance(identity, ast.Constant) and isinstance(identity.value, str)):
                continue
            effect = fields.get("effect")
            declared[identity.value] = (effect.value if isinstance(effect, ast.Constant)
                                        else "read")

    writes = {name for name, effect in declared.items() if effect == "write"}
    # Mirrors of a write-shaped UI entry. Adding one without effect="write" means
    # the bus will neither require a request id nor attach a proof.
    assert writes == {"projects.rename"}, declared
