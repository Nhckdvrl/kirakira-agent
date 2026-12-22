<p align="center">
  <img src="./docs/assets/readme/kirakira-agent-hero.png" alt="An empty stage with instruments and starlight" width="100%">
</p>

<h1 align="center">Kirakira Agent</h1>

<p align="center">
  <strong>A personal AI companion that remembers, reaches out, and gets things done.</strong>
</p>

<p align="center">
  <a href="https://github.com/Nhckdvrl/kirakira-agent/actions/workflows/ci.yml"><img src="https://github.com/Nhckdvrl/kirakira-agent/actions/workflows/ci.yml/badge.svg?branch=main" alt="CI"></a>
  <img src="https://img.shields.io/badge/Python-3.14-64a8df" alt="Python 3.14">
  <a href="./LICENSE"><img src="https://img.shields.io/github/license/Nhckdvrl/kirakira-agent?color=738bd7" alt="MIT License"></a>
</p>

<p align="center">
  <b>English</b> ·
  <a href="./README-cn.md">简体中文</a> ·
  <a href="./docs/INDEX.md">Documentation</a>
</p>

Kirakira is a self-hosted agent for everyday life: chatting, learning, hobbies and work.
It runs on your own machine, talks to you on the web or Telegram, and works with the
chat model you choose.

## Features

- **Memory you can check.** It learns from past conversations and can go back to the
  original message when a detail matters. [How memory works](docs/architecture/memory.md)
- **A personality you shape.** Adjust warmth, candor, humor, curiosity, answer length and
  emoji separately, or write your own character. [Personality](docs/handbook/personality.md)
- **Reaches out when there is a reason.** It can watch feeds, web pages and mailboxes,
  or pick a conversation back up. Idle chat is off until you turn it on.
  [Follow-ups](docs/handbook/followups.md)
- **Does real work.** Files, shell, web, MCP tools, reminders and background tasks,
  with progress you can look up later.
- **Built from plugins.** Models, channels, tools and memory can each be replaced.
  [Architecture](docs/architecture/overview.md)

## Quick start

You need [Git](https://git-scm.com), [uv](https://docs.astral.sh/uv/getting-started/installation/),
[Node.js 24](https://nodejs.org) and an API key for a chat model that supports tool calling.
uv installs the right Python for you. Kirakira is developed and tested on Linux.

**1. Install**

```bash
git clone https://github.com/Nhckdvrl/kirakira-agent.git
cd kirakira-agent
uv sync --frozen --extra providers --extra memory
npm ci && npm run build
```

**2. Create a workspace and start**

```bash
source .venv/bin/activate
kirakira-agent init --profile web --workspace ~/.kirakira/workspace
kirakira-agent supervise --workspace ~/.kirakira/workspace --config ~/.kirakira/workspace/config.toml
```

**3. Sign in**

Open <http://localhost:2236> and sign in as `kirakira`. The first password is in
`~/.kirakira/workspace/web-auth/initial-password`. Change it, connect your model, and say hello.

Next time, only the `source` and `supervise` lines are needed. Press `Ctrl+C` to stop.

## Things to try

> "Read this page, turn it into a table, save it, then check the file."

> "Remind me to read five pages in ten minutes."

> "Watch this event page and tell me when it fits what I said earlier."

The last one needs [memory and a notification destination](docs/handbook/memory-proactive.md) set up first.

## Learn more

| | |
| --- | --- |
| [Getting started](docs/handbook/start.md) | Telegram, running without a web page, settings, upgrades |
| [Memory and proactive setup](docs/handbook/memory-proactive.md) | Local embedding model, idle conversation, budgets |
| [Python SDK](sdk/python/README.md) | Use Kirakira from your own code |
| [Evaluations](docs/operations/verification.md) | What has been measured, including what failed |
| [Roadmap](docs/status/roadmap.md) | What is done and what comes next |

Most of the documentation is in Chinese.

## Privacy

Messages, memory and settings stay in your workspace. The chat model and any online tools
you connect receive what they need to answer each request.

## Development

```bash
uv run --frozen --no-sync pytest -q
npm run typecheck
```

See the [development workflow](docs/engineering/development-workflow.md) for the full set of checks.

## Acknowledgements

Kirakira is built on [akashic-agent](https://github.com/kachofugetsu09/akashic-agent), which provides
the runtime, the plugin system and the core memory design. [What this fork changes](docs/architecture/fork-vs-upstream.md)
lists the differences, and [third-party notices](third_party/THIRD_PARTY.md) covers the rest.

## License

[MIT](LICENSE)
