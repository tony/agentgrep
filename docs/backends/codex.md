(backend-codex)=

# Codex

Codex stores a prompt-recall log, JSONL session transcripts, rollout
summaries, and optional SQLite state. Normal search reads the prompt-recall
log. Targeted search can resolve a history record's session UUID to one
verified rollout; `--exhaustive` also projects prompts from every eligible
session transcript. Metadata caches remain inventory or sample-only. The state
database is searchable only under explicit `conversations` and `all` scopes,
not through targeted prompt routing.

Base path: `~/.codex` (env override: `CODEX_HOME`).
SQLite path: `CODEX_SQLITE_HOME`, then `sqlite_home` from
`config.toml`, then `CODEX_HOME`. On WSL, each Windows profile's
`%USERPROFILE%/.codex`, where Codex desktop keeps the same layout, is searched
too, with its SQLite files read from beside its sessions; see {doc}`windows`.

`observed_version`: `codex-cli 0.177.4` (observed 2026-12-13).

## Stores

Default-search coverage marks eligibility, not an unconditional read.
Fast prompt effort opens only prompt-history roles; exhaustive effort and
broad scopes may add searchable chat stores. Catalog-only stores remain
outside search, and private stores are not enumerated. Some catalog stores
have safe sample parsers for `inspect_record_sample`.

```{storage:agent} codex
```

## Version detection

Codex exposes both app-version context and concrete data-shape
versions in source discovery. `models_cache.json.client_version`
provides app-version context when present; `version.json.latest_version`
is not treated as the installed version. Session transcripts can carry
`session_meta.payload.cli_version`, which is stronger evidence for
that transcript than the global cache.

Metadata-rich discovery reads the root client-version cache once per
discovery pass and reuses it for every Codex source. Normal search and
find paths skip version evidence entirely, so broad all-agent lookups do
not reread root metadata before the query planner narrows the source set.

Data-shape detection is based on the source itself. `history.jsonl`
records with `session_id`, `ts`, and `text` are reported as
`codex.history_jsonl.current`; legacy `history.json` array records with
`command` and `timestamp` are reported as
`codex.history_json.legacy`. Legacy root `sessions/rollout-*.json`
objects with `session` and `items` are reported as
`codex.sessions.legacy_json.v1`. SQLite stores derive data versions
from their migration suffixes, such as `state_5.sqlite` →
`codex.state.sqlite.v5`. Config, app-state, skill, rule, and plugin
adapters infer shape from TOML keys, JSON keys, manifest keys, hook
event names, marketplace keys, file metadata, or instruction paths
while keeping those sources outside default search.

## Record schemas

### Prompt history

{storage:storeref}`codex.history` is one record per user prompt, append-only across
all threads. Modern Codex writes `history.jsonl` records with `session_id`,
Unix-second `ts`, and `text`; older installs may carry `history.json` records
with `command` and `timestamp`. agentgrep supports both shapes but reports the
JSONL shape through `codex.history_jsonl.v1`.

```json
{"session_id": "...", "ts": 1747509826, "text": "<user prompt>"}
```

Upstream type: `HistoryEntry { session_id: String, ts: u64, text: String }`
([`codex-rs/message-history/src/lib.rs:56`](https://github.com/openai/codex/blob/3fb81667/codex-rs/message-history/src/lib.rs#L56)).

### Session transcripts

{storage:storeref}`codex.sessions` is a JSONL `RolloutItem` tagged enum (`type` +
`payload`). agentgrep reads `session_meta`, `turn_context`, and `response_item`
and skips the other variants, among them `compacted`, `event_msg`, and
`token_usage_record`.

```json
{"type": "response_item", "payload": {"role": "user", "content": "<prompt>"}}
```

Upstream type: [`codex-rs/protocol/src/protocol.rs:2929`](https://github.com/openai/codex/blob/3fb81667/codex-rs/protocol/src/protocol.rs#L2929).

With its `local_thread_store_compression` feature on (under development and
off by default), Codex compresses each rollout last written seven or more days
ago in place to `rollout-*.jsonl.zst`: the same lines in one zstd frame. They
are catalogued as {storage:storeref}`codex.sessions_zst`, and agentgrep
discovers `*.jsonl` only, so a compressed thread is not searched. When
observed on 2026-10-25 with the feature on, 9,420 files were compressed and 170
were plain.

Older installs can also have root-level
`sessions/rollout-YYYY-MM-DD-*.json` files. Those are JSON objects
with `session` metadata and an `items` array carrying message-like
records with `role`, `type`, and `content`. agentgrep treats them as
the same primary chat store through `codex.sessions_legacy_json.v1`.

### Session index

{storage:storeref}`codex.session_index` is an append-only index with `id`,
`thread_name`, and `updated_at`. It is useful for inventory and session
selection, but the full transcript remains `sessions/YYYY/MM/DD/rollout-*.jsonl`
(or its compressed `.jsonl.zst` form) or the legacy root
`sessions/rollout-*.json` shape.

### SQLite Stores

Codex resolves SQLite storage from `CODEX_SQLITE_HOME`, then
`sqlite_home` in `config.toml`, then `CODEX_HOME`. The known DB files
are:

| Store | File | Notes |
|-------|------|-------|
| {storage:storeref}`codex.state_db` | `state_5.sqlite` | Threads, previews, dynamic tools, agent jobs, spawn edges, and job instructions. |
| {storage:storeref}`codex.logs_db` | `logs_2.sqlite` | Structured logs and feedback log payloads; catalog-only samples read `feedback_log_body`. |
| {storage:storeref}`codex.memories_db` | `memories_1.sqlite` | Memory pipeline outputs, rollout summaries, usage, and selection state. |
| {storage:storeref}`codex.goals_db` | `goals_1.sqlite` | Thread goal objectives, statuses, token budgets, and usage. |

These DBs are not searched by default because they can duplicate
transcripts, contain runtime state, or mix prompt-bearing fields with
operational metadata.

### Instructions, Memory, And Runtime State

`instructions.md`, `skills/`, `rules/`, project `.codex/skills/`, and
plugin bundles are instruction surfaces rather than chat transcripts.
The root instructions file, user skills, project skills, rules, plugin
manifests, plugin marketplace metadata, plugin hooks, and plugin
command/agent/skill/custom-skill Markdown are inspectable but stay
outside default search. Project-local files are discovered only from
roots already referenced by local Codex session metadata; agentgrep
does not recursively scan `$HOME` for arbitrary `.codex` directories.

`memories/` and `memories_1.sqlite` hold retained memory and rollout
summaries; the Markdown workspace is inspectable through
`codex.memories_text.v1`. {storage:storeref}`codex.attachments` holds the
text the desktop app kept out of a turn (pasted text, goal text), one
directory per attachment; with `--scope all` or `--scope conversations`,
each `.txt` or `.md` file is one record, and images and the excerpt manifest are not
read. The external-agent import ledger exposes
imported thread ids and source file names for explicit inspection
without indexing full imported content. Config TOML, managed config,
environment TOML, config backups, project config,
update/version/model/internal JSON, hooks, arg0 runtime state, and
process-manager state expose only key/type summaries. Raw logs, shell
snapshots, and personality-migration markers expose metadata-only file
summaries.
Auth, installation id, secrets, `.env`, and policy state are private;
caches, SQLite sidecars, and temp directories are catalogued for audits
but stay outside default search.

{storage:storeref}`codex.editor_drafts` is the `editor/` directory where the
TUI writes the Markdown file it opens in your external editor. Codex deletes
the file once the editor exits, so one that remains holds a draft from an edit
that never returned. The store is catalogued and never opened.

## Project context

| Store | `model` | `cwd` | `branch` |
|-------|---------|-------|----------|
| {storage:storeref}`codex.sessions` | first `turn_context` payload's `model` | `session_meta` `cwd` | `session_meta` `git.branch` |
| {storage:storeref}`codex.state_db` | `threads.model` | `threads.cwd` | `threads.git_branch` |
| {storage:storeref}`codex.history` | — | — | — |

The two stores that know where a session ran write the path literally, so
they land in the {ref}`lossless tier <backend-cwd-tiers>` and answer
`--cwd`, `cwd:`, and `branch:` with the real values.

A rollout's `session_meta` header names `model_provider` — the provider
id, not a model slug — so the session model is read from the first valid
per-turn `turn_context` record instead, which is where Codex writes the
slug the session actually ran as. The reader scans complete JSONL records,
discarding unrelated large records in bounded chunks rather than imposing a
fixed byte cutoff. `session_meta` is the fallback only when the rollout has
no valid model-bearing `turn_context` record.

A {storage:storeref}`codex.state_db` `threads` row keeps the model, the
working directory, the git branch, and the remote URL beside the prompt
text, so those records carry an origin without re-reading the rollout
file. `git_origin_url` lands on `origin.remote`. The `agent_jobs` rows in
the same database stay origin-less: the shipped table has no `thread_id`
column to reach a `threads` row through. The database is reachable at
`--scope conversations`, not at the default prompt scope.

The state database is an index and fallback, not a second canonical
transcript. When a matching `first_user_message` row and a matching rollout
prompt have the same text and identify the same conversation by exact rollout
path or thread id, agentgrep keeps the rollout result. Resolution happens
across matching candidates before ranking and limits, so index-only matches
such as a state-database title, model, or working directory remain searchable.
Explicit store, path, and adapter filters still select the physical state row;
`--no-dedupe` and genuinely different state previews remain unchanged.

{storage:storeref}`codex.history` carries no project context in any shape
Codex has shipped: the JSONL rows are `session_id`, `ts`, and `text`, and
the legacy JSON rows are `command` and `timestamp`. That store is
searchable by text, agent, and time, and it does not satisfy an origin
filter.

## Changes by version

Each entry brackets a change between the observation that first saw it and
the last one that did not; see {ref}`storage-observations`.

### 0.177.4

Seen in 0.177.4 (2026-12-13); absent in 0.164.0 (2026-10-25).

- `archived_sessions/` appears: archived threads, moved out of the
  date-sharded `sessions/` tree into one flat directory. All 7,423 files
  there were compressed rollouts last written from 2025-09 to 2026-11. They
  are catalogued as {storage:storeref}`codex.archived_sessions` and are not searched.
- `sessions/` now holds 3,598 compressed rollouts beside a few plain ones and
  the 227 legacy `.json` sessions. The observer counts only the plain and
  legacy files, so its source count falls well below 0.164.0's. With so few
  plain rollouts, the newest-files key sample now reaches the
  legacy sessions, whose `session`, `items`, `record_type`, and role-tagged
  `message` keys appear in the manifest. Those keys are not new.
- `turn_metadata_1.sqlite` appears: the app server stages per-turn facts
  there until the turn completes. A `steer` fact carries text sent mid-turn.
  It is catalogued as {storage:storeref}`codex.turn_metadata` and is not searched.
- `generated_images/`, `visualizations/`, `slash_command_usage.json`, and
  `.credentials.json` appear, catalogued as {storage:storeref}`codex.generated_images`,
  {storage:storeref}`codex.visualizations`, {storage:storeref}`codex.slash_command_usage`, and
  {storage:storeref}`codex.credentials`; the credentials are private.

### 0.164.0

Seen in 0.164.0 (2026-10-25); absent in 0.154.0 (2026-09-11).

- Rollouts last written seven or more days ago are stored as
  `rollout-*.jsonl.zst`: the same lines in one zstd frame. Codex does this
  only with its `local_thread_store_compression` feature on, which is under
  development and off by default and shipped in 0.137.0, before the first
  observation here, so this entry records when compressed rollouts were first
  recorded on the observed machine, not when Codex added them. The plain
  rollouts the observer counts fell from 6,256 in 0.147.0 to 2,782 in 0.154.0
  to 397 in 0.164.0, so compressed rollouts were already present at the
  0.154.0 observation, which did not record them. When observed, 9,420 files
  were compressed and 170 were plain. They are catalogued as
  {storage:storeref}`codex.sessions_zst`; agentgrep discovers `*.jsonl` only,
  so every compressed thread is not searched.
- `response_item` payloads add `metadata`. Search reads none.
- Eight paths appear, catalogued since as {storage:storeref}`codex.hook_trust`,
  {storage:storeref}`codex.app_server_control`, {storage:storeref}`codex.app_server_daemon`,
  {storage:storeref}`codex.packages`, {storage:storeref}`codex.backups`, {storage:storeref}`codex.mention_usage`,
  {storage:storeref}`codex.tui_luna_reserve`, and {storage:storeref}`codex.worktrees`.

### 0.154.0

Seen in 0.154.0 (2026-09-11); absent in 0.147.0 (2026-08-08).

- Rollout files add `token_usage_record` items, which carry token counts and
  no message text, and `compacted` and `inter_agent_communication_metadata`
  items gain an `ordinal`. Search reads neither.
- `editor/` appears, holding the external-editor drafts catalogued as
  {storage:storeref}`codex.editor_drafts`.
- `tui-thread-reference-capabilities/` appears, holding one empty marker file
  per thread, catalogued as {storage:storeref}`codex.tui_thread_capabilities`.
