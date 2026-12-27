# Improvements

Staff notes for the public archive tool. This file is a ranked backlog, not a product plan.
Examples stay synthetic. Private paths, real titles, and operator-specific workflows stay out of the repository.

The current slice added optional Codex homes, honest token records, and a local archive dashboard.
The items below are the next cuts that keep the tool small and correct.

## Keep

- Stdlib-only Python and one parser per agent.
- Default discovery on the historical single home. Extra homes stay opt-in through a private config.
- Missing usage, dates, and compaction counts stay labeled unavailable. Do not coerce them to zero.
- Dashboard and stats read exported archive fields only. They do not re-judge transcripts.
- Public-surface check before push. Generated dashboards stay outside Git.

## Next

1. **Generic selectors.** `link --prd` is a product-shaped flag on a public archive CLI. Replace it with a generic label or recorded-text query. Do not add more workflow-specific selectors.
2. **Source doctor per home.** Report each configured home separately: sessions directory, title index, and hook file. A present default home must not hide a missing extra home.
3. **Parser fixtures.** Keep synthetic fixtures for last-snapshot tokens, unique compaction windows, and multi-home resume segments. Add a fixture when a real export shape breaks.
4. **New agents.** Add an agent only when a stable local transcript store exists. The parser returns a `Session` with `token_basis` and optional `compactions`. Do not special-case one operator's tool list in defaults or docs.
5. **Dashboard limits.** Cap or page the session table for large archives. Keep titles escaped. Do not add a local web server.
6. **Surface freeze.** Leave experimental commands optional. Add a CLI command only after it has a stated archive use case and a synthetic test.

## Done in 0.6.0

- **Archive identity.** Index v2 keys entries by agent, profile, and native session ID. Duplicate IDs from separate profiles or agents get separate transcript files. Index v1 remains readable and is upgraded on write.
- **One metrics contract.** Token basis uses the shared helper and appears in both JSON and Markdown exports.
- **Compaction coverage.** Compaction counts are `null` when the source has no recorded compaction events. The Codex parser counts recorded events; other agents remain unavailable.
- **Public-surface check.** The script documents that it scans tracked and staged paths only.

## Do not

- Hosted analytics, team sync, or cloud upload.
- Judgment reports, skill scorecards, or workflow attribution in the public dashboard.
- Hardcoded extra home paths or profile names.
- Treating cache-read totals or wall-clock duration as spend or active work.
- Shipping real transcripts, exports, or home-directory examples.

## Done when a follow-up lands

- Synthetic tests cover the new behavior.
- `docs/guide.md` matches the CLI.
- `python3 -m unittest discover -s tests -q` and `python3 scripts/check_public_surface.py` pass.
- No private archive artifacts are tracked.
