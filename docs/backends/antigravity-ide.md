(backend-antigravity-ide)=

# Antigravity IDE

Antigravity IDE is an inventory-only backend for chat. Its persisted
conversation artifacts are encrypted, so agentgrep catalogues where they live
but cannot read them — `--agent antigravity-ide` never returns chat recall, at
any scope. Antigravity 2 also keeps a plain SQLite index of conversation
summaries, which agentgrep does not read yet. What you *can* reach is its
Markdown: brain notes, resolved task plans, and skills. For searchable
Antigravity history, reach for {ref}`backend-antigravity-cli` instead.

Base path: `~/.gemini/antigravity` (no observed env override).

`observed_version`: `Antigravity 2.40.1` (observed 2026-12-14).

Antigravity 2 is an Electron desktop app, not the VS Code fork that
Antigravity 1 was; the agent id keeps its old name. The version is the WSL
remote-server build under `~/.antigravity-server/bin/`, the build that last
wrote these stores. Antigravity 2 names that folder after its version and
keeps only a `language_server` in it; Antigravity 1 kept a per-commit folder
whose `product.json` carried the version in `ideVersion`. The Windows app
installed beside it (Antigravity 2.40.0) keeps its own store tree in the
Windows profile, and its Electron profile and app state under
`%APPDATA%/Antigravity`. The catalogue names those Windows locations; they are
not searched.

Antigravity IDE is documented as its own backend instead of being folded
into Gemini CLI.

## Stores

```{storage:agent} antigravity-ide
```

## Record schemas

### Conversation artifacts (encrypted, unsupported)

{storage:storeref}`antigravity-ide.conversations` stores one conversation
artifact at `conversations/<conversation_uuid>.pb`. The payloads are
high-entropy bytes with no extractable UTF-8 runs, no protobuf field framing,
and no gzip/zlib magic: they are encrypted or custom-encoded, and agentgrep
cannot read them. The store is catalogued for storage inventory only and is
never searched.

The encryption is on the loose `.pb` file, not on protobuf. The sibling
`user_settings.pb` is plaintext protobuf, and the protobuf blobs inside
{storage:storeref}`antigravity-cli.conversations`' SQLite rows still decode —
which is why that store stays readable while this one does not.

### Conversation summaries (readable, not searched)

{storage:storeref}`antigravity-ide.conversation_summaries` is plain SQLite at
`conversation_summaries.db`, written by Antigravity 2. Its
`conversation_summaries` table has one row per conversation, with `title` and
`preview` as text, a `raw_summary` blob, step counts, timestamps, workspace
URIs, and parent links. Its `conversations_fts` FTS5 table indexes chunks of
whole conversations, with `user_body` and `agent_body` stored as text. The
text is readable, but no adapter reads it yet.

### Implicit artifacts (encrypted, unsupported)

{storage:storeref}`antigravity-ide.implicit` files at
`implicit/<conversation_uuid>.pb` have the same encrypted payload shape and the
same catalogue-only treatment.

### Brain and skills Markdown

{storage:storeref}`antigravity-ide.brain` and {storage:storeref}`antigravity-ide.skills` are
Markdown planning, memory, and instruction artifacts under `brain/**/*.md` and
`skills/**/*.md`. They are safe to inventory, but they are not prompt history or
chat transcripts and are not searched by default.

### Resolved task Markdown

{storage:storeref}`antigravity-ide.brain_resolved` covers expanded task Markdown at
`brain/<uuid>/task.md.resolved` plus numbered `.resolved.0..N` snapshots. The
`.resolved` suffix keeps it outside the `**/*.md` brain glob, so it is
catalogued separately as inspectable plan text.

## Changes by version

Each entry brackets a change between the observation that first saw it and
the last one that did not; see {ref}`storage-observations`.

### 2.40.1

Seen in 2.40.1 (2026-12-14); absent in 2.38.0 (2026-12-13).

- On Windows the app writes an empty `lockfile` launch marker beside its
  desktop state, now named in {storage:storeref}`antigravity-ide.desktop_state`.
  No catalogued store changed shape.

### 2.38.0

Seen in 2.38.0 (2026-12-13); absent in 1.13.3 (2026-10-25).

- Antigravity 2, an Electron desktop app, replaced the VS Code-based
  Antigravity on 2026-12-03. Its remote server keeps
  `bin/<version>/language_server` with no `product.json`, so the observer
  now reads the version from that folder's name.
- `conversation_summaries.db` appears: plain SQLite with one summary per
  conversation and an FTS5 index holding user and agent text. It is
  catalogued as {storage:storeref}`antigravity-ide.conversation_summaries` and is not
  searched.
- `agyhub_summaries_proto.pb` and `antigravity_state.pbtxt` appear, the
  counterparts of agy's `jetbox_summaries_proto.pb` and `jetski_state.pbtxt`,
  catalogued as {storage:storeref}`antigravity-ide.hub_summaries` and
  {storage:storeref}`antigravity-ide.state`.
- The install unpacks `bin/`, `lib/`, and `builtin/`
  ({storage:storeref}`antigravity-ide.runtime`), creates `crashes/`, `daemon/`,
  `sidecar_data/`, `plugin_data/`, and `cache/marketplaces/`
  ({storage:storeref}`antigravity-ide.runtime_state`, {storage:storeref}`antigravity-ide.plugin_data`,
  {storage:storeref}`antigravity-ide.marketplaces`), and writes
  `~/.gemini/jetski-standalone-oauth-token`
  ({storage:storeref}`antigravity-ide.standalone_oauth`, private).
- `conversations/` gained four `.pb` files during the install and none since,
  while the summaries kept changing through 2026-12-06, so where Antigravity 2
  keeps its transcripts on the observed machine is unknown.

### Observed 2026-10-25

No store changes since 2026-09-11. The observer now reads a version for
the WSL remote-server build, Antigravity 1.13.3, from its `ideVersion`. That
build is dated 2025-12-19, so the 2026-09-11 observation walked it too.

### Observed 2026-09-11

No store changes since 2026-08-08. The observer reads no version for the
desktop app, so both observations are bracketed by date. The WSL
remote-server build at each was Antigravity 1.13.3; the 1.104.0 its
`version` key reports is the VS Code release it forks.
