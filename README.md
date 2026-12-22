<p align="center">
  <img src="./docs/assets/readme/kirakira-agent-icon.png" alt="Kirakira Agent icon" width="96">
</p>

<h1 align="center">Kirakira Agent</h1>

<p align="center">
  <strong>A personal AI companion with lasting memory and a personality you can shape</strong><br>
  <sub>Everyday companionship · Practical help · Proactive interaction · Local-first</sub>
</p>

<p align="center">
  <a href="./README.md"><b>English</b></a> ·
  <a href="./README-cn.md">简体中文</a> ·
  <a href="./docs/INDEX.md">Documentation</a>
</p>

<p align="center">
  <a href="https://github.com/Nhckdvrl/kirakira-agent/stargazers"><img src="https://img.shields.io/github/stars/Nhckdvrl/kirakira-agent?style=flat&color=f29ab2" alt="GitHub Stars"></a>
  <a href="https://github.com/Nhckdvrl/kirakira-agent/actions/workflows/ci.yml"><img src="https://github.com/Nhckdvrl/kirakira-agent/actions/workflows/ci.yml/badge.svg?branch=main" alt="CI"></a>
  <a href="./LICENSE"><img src="https://img.shields.io/github/license/Nhckdvrl/kirakira-agent?color=738bd7" alt="MIT License"></a>
  <img src="https://img.shields.io/badge/Python-3.14.6-64a8df" alt="Python 3.14.6">
  <img src="https://img.shields.io/badge/runtime-local--first-f2b84b" alt="Local-first runtime">
</p>

<p align="center">
  <img src="./docs/assets/readme/kirakira-agent-hero.png" alt="Kirakira Agent: an empty stage, instruments, starlight, and three execution paths" width="100%">
</p>

## What is Kirakira?

Kirakira is a personal AI companion and assistant for everyday conversation,
interests, learning, life and work. Talk something through, share a small discovery,
or ask it to get something done. With proactive interaction enabled, it can also
investigate incoming information or pick up an invited conversation after an idle wait.

The focus is continuity: a familiar way of interacting, memory it can return to,
and practical help that carries across conversations. Personality, memory and
proactive behavior work within the same runtime as tools, tasks and delivery.

## The experience

**Make it your kind of companion.** Combine warmth, candor, humor, curiosity,
answer depth and emoji use independently. Choose whether it should listen first
or offer a small next step, and whether casual chat should include suggestions.
An editable character foundation and optional voice examples add room for a personal
voice. Explicit requests and task formats take priority.
[Personality and interaction →](docs/handbook/personality.md)

**Remember, then check.** Akasha learns from completed conversations, combining
semantic recall with episodic associations. When a recalled snippet is insufficient,
the agent can locate and read the original text, including corrections and conditions.
Recall spends its character budget on what the request cannot already see: an
original still quoted in the conversation costs one index line rather than a second
copy, and that line stays readable back to the exact source. The card shows which
form each recalled original arrived in, so a quiet recall is legible rather than
mysterious. Markdown memory holds the long-term profile; source messages remain intact.
[How memory works →](docs/architecture/memory.md)

**Reach out for a reason, and take correction.** Two paths share the same execution
and delivery chain: configured sources can trigger investigation, and optional idle
planning can propose a conversation, practical help or research. Both can choose to
skip. Rating a delivered follow-up changes how loud that source is next time, within
fixed bounds and never for something you asked to see. Each path can run on its own
cheaper model, since neither waits for you. A stated goal is carried forward on its
own turns with a token budget and a circuit breaker for idle spinning, and idle
planning stands down while one is running so the two do not both reach you about the
same work. Idle conversation has its own opt-in; budgets, deduplication, pause and
topic completion bound initiative.
[Memory and proactive setup →](docs/handbook/memory-proactive.md)

**Follow through on real tasks.** Streaming conversation, files, Shell, MCP, child
agents and background tasks use the same task lifecycle. Tool results, interruption,
cancellation, recovery and delivery receipts stay connected to their original execution.
Models, channels and tools are replaceable plugins; chat and embedding models are
configured independently.
[Runtime architecture →](docs/architecture/overview.md)

For example, an ongoing interest can become a conversation, a remembered constraint,
and later a useful response to a new event. A configured feed, webpage or mailbox
provides the event; the agent checks the relevant history before deciding to share
or stay quiet. You can inspect the sources and delivery, change the rule, or pause it.
[Follow-up workflows →](docs/handbook/followups.md)

You can hand over practical work directly in chat:

| Ask | What happens |
| --- | --- |
| “Read this page, save a table, then check the file.” | Fetch the page, write the file and read it back |
| “Remind me to read five pages in ten minutes.” | Register a scheduled reminder and deliver it when due |
| “Watch this event page and notify me when it fits my earlier conditions.” | Check proactive setup, bind the original request and investigate changes with history |
| “Only notify me about weekends; pause this for now.” | Save the new rule, pause collection and retain the records |

Follow-ups require configured memory and a notification destination. Decisions,
supporting history and confirmed deliveries can also be inspected from chat.

## Get started

Use Python **3.14.6**, [uv](https://docs.astral.sh/uv/), and **Node.js 24** for the
Web workspace. All Python commands use one project `.venv` and the checked-in lockfile.
Choose a new, empty workspace on a local disk:

```bash
git clone https://github.com/Nhckdvrl/kirakira-agent.git
cd kirakira-agent
uv sync --frozen --extra providers --extra memory
npm ci
npm run build

uv run --frozen --no-sync kirakira-agent init --workspace "$HOME/.kirakira/workspace" --profile web
uv run --frozen --no-sync kirakira-agent gateway --config "$HOME/.kirakira/workspace/config.toml" --workspace "$HOME/.kirakira/workspace"
```

Open **http://localhost:2236**. On first launch, the owner account is `kirakira`;
the initial password is stored privately in `workspace/web-auth/initial-password`.
Set your own password, connect a model, and start a conversation. The gateway runs
in the foreground; keep it running while using the agent.

Then shape its **Personality and interaction** settings, enable
[local memory](docs/handbook/memory-proactive.md#本地记忆), or set up
[follow-ups](docs/handbook/followups.md). Idle initiative is off by default.
For terminal model configuration, headless use, Telegram and upgrades, follow the
[getting started guide](docs/handbook/start.md).

“Local-first” means messages and execution state live in your workspace.
A configured remote model or external tool still receives the inputs needed for
its request. The embedding encoder runs locally on CPU after an explicit model download.

## What we have measured

| Question | Observed result | Conditions and records |
| --- | --- | --- |
| Does following a memory clue back to the source help? | Evidence-supported answers **0/8 → 5/8** on difficult middle/tail questions | Same initial material; source access adds evidence and model calls. [Memory scenarios](docs/operations/evaluations/2026-10-22-memory-scenarios.md) |
| Can past personal conditions affect a new event decision? | **Removing the memory collapses the decision**: over 17 paired trials, only the arm with memory was right 8 times, only the arm without it 0 times, **McNemar exact p = 0.0078** | One mail body, byte-identical across arms, and two opposing stored conditions, so the mail alone cannot decide. 11 of 48 trials lost to timeouts, not at random — stated in full. [Paired intervention](docs/operations/evaluations/2026-11-07-mail-history-intervention.md) |
| Can I delegate in chat and change my instructions later? | **12/12 functional checks** in each of two everyday scenarios | Corrected history, revised rules, evidence, pause and restart recovery. [Assistant workflow experiment](docs/operations/evaluations/2026-10-23-personal-assistant.md) |
| Can feedback push the proactive side off course? | Swept over all 1,680 rating states: the weight reaches zero **0 times** (the obvious proportional policy: 40, and zero silences a source for good), and that policy tops out at exactly neutral, so praise can only restore a source while criticism can bury it; 8 of 8 crafted payloads resolve to neutral | A proactive agent that can be trained into silence, or into noise, is the same unbounded-weight bug. Bounds and monotonicity reproduce with no model. [Why not off-the-shelf](docs/architecture/why-not-off-the-shelf.md) |
| Can it pick up everyday conversations and stop? | **32/32 assertions** across four invited topics | Actual idle waits; source, delivery, duplicate and stopping checks. [Companion experiment](docs/operations/evaluations/2026-10-22-companion-personality.md) |
| Does the execution chain work with a real model? | **13/13 runtime scenarios** | Files, Shell, MCP, child tasks, interruption and recovery. [Verification records](docs/operations/verification.md) |
| What does recall cost per turn, and can that be cut? | Live injection **2393 → 757 characters** a turn; learning 150 turns **47.66 → 20.34 s**; one recall **47.96 → 11.62 ms** | Three runs each, medians, no chat model. [`eval.cost_report`](eval/cost_report.py) reproduces all of it without an API key |
| Does spending less material lose the answer? | Initial material **2390 → 820 characters** (−65.7%) with the reference value still reachable **12/12** in both arms; answer quality is 9/12 against 6/12 but **paired McNemar p = 0.45, so the suite cannot separate them** | Only the presentation differs and neither arm ever invented an identifier; that a withheld body is still quoted verbatim in the request is held by a mutation-tested regression. [Window rule](docs/operations/evaluations/2026-11-06-memory-window.md) |
| Does the memory actually do anything? | Over the answerable public-benchmark questions: **0/120** with no history, about **56%** with memory, 68 against 2 paired (p < 10⁻¹⁵) | LongMemEval-S cleaned, dataset digest and selection seed pinned. [310-question comparison](docs/operations/evaluations/2026-11-06-memory-parity.md) |
| Can the agent do what the user can do, and is that checked? | Both go through one Operation Bus: the `self` tool passes `actor="agent"`, the `self/invoke` RPC passes `actor="user"`, and **nothing else differs** — so a user-only action is gated in one place rather than in two implementations. `scripts/check_operation_parity.py` holds the correspondence over UI queries, slash commands and websocket frames: a declared mirror must exist, it must belong to the plugin declaring it, every user entry is either mirrored or in the backlog, and **every backlog entry states a kind and a reason** | 7 of 27 mirrored; 4 of the other 20 are work not done yet. The gate checks that each entry has a judgement, not that the number reaches zero — some user entries should never have an agent path, and "not yet" versus "never" are different states a bare list cannot tell apart. [Alignment list](docs/architecture/upstream-alignment.md) |
| How far behind upstream are you, and what is missing? | Measured, not estimated: as of 2026-12-22 the pin is 664 commits behind, and comparing the model-callable tool surface across this fork, upstream core and upstream's extra repo leaves **16 tools upstream has and we do not** — reproducible with `scripts/diff_upstream_tools.py`, and re-measured every week by the [upstream drift workflow](https://github.com/Nhckdvrl/kirakira-agent/actions/workflows/upstream-drift.yml). The 13 known in November are triaged as equivalent-under-another-name, optional, or deliberately not followed; the ones added since are not triaged yet | `subagent_read`, `subagent_send` and `self` are ported; session handoff is not, because it needs upstream's `SessionOperations`. [Alignment list](docs/architecture/upstream-alignment.md) |
| This is a fork of akashic-agent — what is yours? | The provenance system (`ContextSource` / `ToolSource` / `ProgramSource`, the immutable receipt, `presented_message_ids`) **was already upstream at the fork point** and is inherited, not invented here. Upstream also shipped the window rule **17 hours before** our own commit. What is this fork's: character-level provenance (`EvidenceSpan`), and a read gate keyed to **the retrieval** rather than to the graph — upstream's `fetch_messages` admits anything learned in a readable graph | The sharpest form of the question, answered with upstream commit ids and ADRs rather than adjectives. [What this fork changed](docs/architecture/fork-vs-upstream.md) |
| Why not a superagent dispatching sub-ReAct-agents? | We are that shape — `plugins/subagent` runs sub-tasks as full turns, `plugins/react` is the loop. The difference is the boundary: a sub-agent hands back **a turn written into the same ledger**, not a block of text, so provenance does not stop at the sub-agent edge. The cost is real and stated: we cannot drop in a third-party agent | No head-to-head experiment, so no claim about task quality — the comparison is structural. [Why not off-the-shelf](docs/architecture/why-not-off-the-shelf.md) |
| Why not use an off-the-shelf memory service? | Accuracy is **equivalent** over 310 questions (difference 95% CI [−5.0, +3.6] points, so it is not the claim); replay identity is **matched by a per-request cache at lower storage cost**, and that is reported. What a cache does not buy: out-of-receipt reads refused **75/75 against 0/75**, recalls with a recorded cause **25/25 against 0/25**, passages that are byte-exact slices of a stored original **50/50** | Reproducible with no model and no key; the matched axis and competitors' own capabilities are both stated. [Why not off-the-shelf](docs/architecture/why-not-off-the-shelf.md) |
| Is the imported upstream boundary actually checkable? | **969 files pinned**; all **12 patch artifacts** reproduce this tree when applied to the baseline | Adopted, declined-with-reason and deliberate divergence recorded. [Third-party notice](third_party/THIRD_PARTY.md) |

Each row has its own denominator and conditions; the [reports](docs/operations/verification.md)
keep the failures, costs and versions rather than a single success rate. The
regression suite guards invariants, not smoke: scope routing must not block the
event loop, a pre-v3 checkpoint must be refused rather than silently rewritten,
an index line must stay citable and readable. Eight of them guard the evaluation
itself: measurement code goes wrong in ways the product's own tests never see,
and this round found three such defects and pinned each as a regression. Three questions stay open and need
continuous real use: cross-model consistency, long-term companionship, and the
ratio of useful alerts to interruptions. [Design direction](docs/architecture/design-direction.md)
explains the choices.

## Development and verification

```bash
uv run --frozen --no-sync pytest -q
npm run typecheck
uv run --frozen --no-sync python -m scripts.check_docs
```

The [evaluation guide](eval/README.md) provides isolated real-model tests and
reproducible memory experiments. The [maintenance guide](scripts/README.md) covers
source checks and generated-file cleanup.

```text
agent/          composition, lifecycle, configuration and supervisor
bootstrap/      host resources and startup
plugins/        conversation, personality, memory, tools, initiative and channels
frontend/       Web interface, theme, shared packages, types and tooling
kirakira_agent/ public CLI and workspace setup
sdk/            programmatic client
eval/           functional verification and memory experiments
tests/          runtime and integration contracts
scripts/        build, migration and maintenance
docs/           guides, architecture and evaluation evidence
third_party/    source provenance, notices and reviewed patches
```

[Documentation](docs/INDEX.md) · [Getting started](docs/handbook/start.md) ·
[Personality](docs/handbook/personality.md) · [Memory and initiative](docs/handbook/memory-proactive.md) ·
[Architecture](docs/architecture/overview.md) · [SDK](sdk/python/README.md) ·
[Current state](docs/status/current.md) · [Roadmap](docs/status/roadmap.md)

## License

MIT. See [LICENSE](LICENSE).
