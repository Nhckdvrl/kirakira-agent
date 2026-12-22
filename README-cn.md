<p align="center">
  <img src="./docs/assets/readme/kirakira-agent-hero.png" alt="空舞台、乐器与星光" width="100%">
</p>

<h1 align="center">Kirakira Agent</h1>

<p align="center">
  <strong>记得你、会主动找你，也能把事办好的个人 AI 伙伴</strong>
</p>

<p align="center">
  <a href="https://github.com/Nhckdvrl/kirakira-agent/actions/workflows/ci.yml"><img src="https://github.com/Nhckdvrl/kirakira-agent/actions/workflows/ci.yml/badge.svg?branch=main" alt="CI"></a>
  <img src="https://img.shields.io/badge/Python-3.14-64a8df" alt="Python 3.14">
  <a href="./LICENSE"><img src="https://img.shields.io/github/license/Nhckdvrl/kirakira-agent?color=738bd7" alt="MIT License"></a>
</p>

<p align="center">
  <a href="./README.md">English</a> ·
  <b>简体中文</b> ·
  <a href="./docs/INDEX.md">文档</a>
</p>

Kirakira 是一个自己部署的个人 Agent，陪你聊天、学习、折腾兴趣，也帮你处理工作。
它运行在你自己的机器上，可以在网页或 Telegram 里使用，聊天模型由你选择。

## 特点

- **记忆可以核对。** 从过去的对话里学习；细节重要时，能翻回当时的原话。
  [记忆怎样工作](docs/architecture/memory.md)
- **个性由你调。** 温暖、直率、幽默、追问、详略和表情可以分别调整，也可以自己写人物设定。
  [个性与相处](docs/handbook/personality.md)
- **有理由才主动找你。** 可以盯着订阅源、网页和邮箱，也能接着上次的话题聊。空闲聊天默认关闭。
  [持续跟进](docs/handbook/followups.md)
- **真的能办事。** 文件、命令行、网页、MCP 工具、提醒和后台任务，进展随时能查。
- **由插件组成。** 模型、渠道、工具和记忆都可以替换。
  [架构](docs/architecture/overview.md)

## 快速开始

需要 [Git](https://git-scm.com)、[uv](https://docs.astral.sh/uv/getting-started/installation/)、
[Node.js 24](https://nodejs.org)，以及一个支持工具调用的聊天模型的 API key。
Python 由 uv 自动安装。项目在 Linux 上开发和测试。

**1. 安装**

```bash
git clone https://github.com/Nhckdvrl/kirakira-agent.git
cd kirakira-agent
uv sync --frozen --extra providers --extra memory
npm ci && npm run build
```

**2. 创建工作区并启动**

```bash
source .venv/bin/activate
kirakira-agent init --profile web --workspace ~/.kirakira/workspace
kirakira-agent supervise --workspace ~/.kirakira/workspace --config ~/.kirakira/workspace/config.toml
```

**3. 登录**

打开 <http://localhost:2236>，用户名是 `kirakira`，初始密码在
`~/.kirakira/workspace/web-auth/initial-password` 里。改掉密码，连接模型，就可以开始聊天了。

以后启动只需要 `source` 和 `supervise` 两行，按 `Ctrl+C` 停止。

## 可以这样用

> “读这篇资料，整理成表格，保存后再核对一遍。”

> “十分钟后提醒我读五页书。”

> “盯着这个活动页，符合我之前说的条件再告诉我。”

最后一种要先[配置记忆和通知位置](docs/handbook/memory-proactive.md)。

## 更多文档

| | |
| --- | --- |
| [启动与日常使用](docs/handbook/start.md) | Telegram、无网页运行、各项设置与升级 |
| [记忆与主动交互](docs/handbook/memory-proactive.md) | 本地向量模型、空闲聊天、预算 |
| [Python SDK](sdk/python/README.md) | 在自己的代码里使用 Kirakira |
| [评测记录](docs/operations/verification.md) | 测过什么、结果如何，包括失败的 |
| [路线图](docs/status/roadmap.md) | 已完成和接下来要做的 |

## 隐私

消息、记忆和设置都保存在你的工作区里。你连接的聊天模型和在线工具，会收到完成每次请求所需的内容。

## 开发

```bash
uv run --frozen --no-sync pytest -q
npm run typecheck
```

完整的检查步骤见[开发流程](docs/engineering/development-workflow.md)。

## 致谢

Kirakira 基于 [akashic-agent](https://github.com/kachofugetsu09/akashic-agent) 开发，运行时、插件系统和
核心记忆设计都来自它。我们改了什么见[与上游的区别](docs/architecture/fork-vs-upstream.md)，
其他来源见[第三方声明](third_party/THIRD_PARTY.md)。

## License

[MIT](LICENSE)
