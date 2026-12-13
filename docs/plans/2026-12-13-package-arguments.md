# Package arguments in generated setup (BrainOS report, 2026-12-13)

## Problem
Publisher report (BrainOS): every generated stdio command and config omitted `serve`, so
`npx -y brain-os` prints help and exits. `client_setup()` built stdio args from `_RUNNERS`
only and ignored server.json `packageArguments` / `runtimeArguments` unless one was
`isRequired` (then it blocked). The detail page also said "Needs Node 18+", but brain-os
0.12.0 declares `engines.node: ">=20"`.

Verified 2026-12-13: registry.modelcontextprotocol.io lists brain-os 0.12.0 with
`packageArguments: [{"type": "positional", "value": "serve"}]`;
registry.npmjs.org/brain-os/0.12.0 has `engines.node: ">=20"`.

## Design
- `_cli_args()` turns a server.json argument list into argv tokens: positional -> its
  `value` (else `default`); named -> `name value`. Optional arguments with no fixed value
  are left out (unchanged behaviour). A required argument with no fixed value (or a
  `{template}` value) still blocks the snippet. A flag name that is not `-x`/`--x`, or a
  value with control characters, blocks it with a "cannot be shown safely" note.
- Order: runner prefix, (`-e` env flags for docker), runtime arguments, package
  coordinate, package arguments. Same order the registry schema and VS Code use.
- Shell one-liners (Claude Code, Codex CLI, Gemini CLI, OpenCode, ChatGPT) quote each
  token with `shlex.quote`; tokens that were already safe are unchanged, so listings
  without arguments render byte-identically. JSON/TOML configs carry raw tokens.
- `/api/ai/*` install lines get the same npm tokens via `npx_args` in the API catalog.
- Node note: the pipeline does not collect `engines.node` (one npm request per package,
  not cheap), so `_NODE_MIN` records the one value read by hand (brain-os -> 20).
  Other npx listings keep the existing note. The client guide no longer names Node 18.

## Assumptions (recorded, not asked)
- No version pin is added (`brain-os@0.12.0`): pinning would change every npm/PyPI/OCI
  listing and is a separate decision; the daily rebuild tracks the registry's latest.
- `default` is treated like `value`, as the brief asked.
- Gemini CLI documents `--` before dash-arguments; existing lines don't use it (pre-existing).
- An optional positional with no fixed value followed by a fixed positional blocks the
  snippet rather than shifting later positionals. API install lines are shell-quoted.

## Verification
- tests/test_client_setup.py (PackageArguments), tests/api-install-line.test.mjs.
- Catalog diff on the 2026-12-12 capture (92,962 records): only records that declare
  package/runtime arguments change.
