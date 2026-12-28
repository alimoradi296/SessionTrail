# SessionTrail

**Find the decision you made in a Claude Code, Codex, or Cursor chat.**

You remember fixing duplicate invoices last week. You switched agents, and the fix is buried in an old chat. SessionTrail searches all three histories from one terminal and points you to the original passage in a local Markdown archive.

![SessionTrail finds the invoice retry decision in synthetic Claude Code history](docs/assets/search-demo.gif)

[Static preview](docs/assets/search-preview.png)

## Try it in one command

Install the [SessionTrail 0.7.0 release](https://github.com/alimoradi296/agent-sessions/releases/tag/v0.7.0) with [uv](https://docs.astral.sh/uv/getting-started/installation/) and Python 3.10 or later.

```bash
uvx --from https://github.com/alimoradi296/agent-sessions/releases/download/v0.7.0/sessiontrail-0.7.0-py3-none-any.whl sessiontrail demo
```

The demo uses invented transcripts in a temporary directory. It leaves your agent history and settings alone.

## Search your own history

```bash
uv tool install https://github.com/alimoradi296/agent-sessions/releases/download/v0.7.0/sessiontrail-0.7.0-py3-none-any.whl
sessiontrail search "retry limit" --sync
```

Replace `retry limit` with a phrase you remember. `--sync` imports the transcripts currently available on this machine into `~/.agent-sessions/exports/` before searching. On a large history, the first import can take a while. Later searches can skip `--sync` to search the existing archive. SessionTrail runs locally and needs no account or API key. Archive files can contain code and secrets, so keep them private.

- Add `--role assistant` to look for an answer or `--project "$PWD"` to search the current project.
- Run `sessiontrail brief` for a summary of recent chats.
- Run `sessiontrail resume --here --paste` from your project to prepare a short context block for a new chat.
- Run `sessiontrail install claude` to turn on automatic exports. Substitute `codex` or `cursor` for the other agents. Preview changes with `--dry-run`. Hooks are optional.

## Browse the archive

Run `sessiontrail dashboard` and open the HTML file it prints. The dashboard summarizes recorded activity and token usage across agents. This example uses synthetic data.

![Local dashboard showing activity across Claude Code, Codex and Cursor](docs/assets/dashboard-preview.png)

## Learn more

- [Command reference](docs/guide.md) and [hook configuration](docs/hooks.md)
- [Privacy and storage](docs/privacy.md)
- [Recover a captured Codex file](docs/captured-file-restoration.md) with a synthetic walkthrough. Recovery depends on the operations recorded in the source transcript.
- [Changelog](CHANGELOG.md) and [contributor checklist](MAINTAINER.md)

SessionTrail was previously called `agent-sessions` and `claude-session-exporter`. Version 0.7.0 keeps the `agent-sessions` command, archive paths and hook launchers for existing users. The PyPI project called `agent-sessions` belongs to a different tool.

To develop from a checkout, run `python -m pip install -e .` inside a virtual environment. Run `python -m unittest discover -s tests -q` and `python3 scripts/check_public_surface.py` before contributing.
