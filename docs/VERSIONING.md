# Versioning

- **Package version** lives in `agent_sessions/_version.py` only (`pip install` and `agent-sessions --version` read it). `pyproject.toml` reads it dynamically.

## Semver (what you install)

| Series | Meaning |
|--------|---------|
| **0.3.x** | Cleanup, research removal, CI, CLI split |
| **0.4.x** | **Generation v4** — lean archive product (see [V4.md](V4.md)) |
| **0.5.x** | Habit-layer recall (`brief`, `resume --here`) on the same export format |
| **0.6.x** | Archive index v2 identity, configurable Codex homes, dashboard, and explicit token/compaction metadata |
| **1.0.0** | Future: frozen archive CLI surface (not released yet) |

**“Generation v4” is a product name, not semver 4.x.** Historical **4.0.0** / **4.0.1** tags on GitHub were mistakes and should be ignored. For a release, tag the current package version from `agent_sessions/_version.py` with a `v` prefix.

Experimental commands: [EXPERIMENTAL.md](EXPERIMENTAL.md).
