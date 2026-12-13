(backend-pi)=

# Pi

pi stores each coding-agent conversation as an append-only JSONL transcript.
Because pi has no dedicated prompt-history store, `--exhaustive` is required
even for prompt-scope results. Assistant, tool, summary, and branch
records are available through the conversation scope. Targeted effort cannot
route this backend.

Base path: `~/.pi/agent` (env override: `PI_CODING_AGENT_DIR`).

`observed_version`: `pi v1.10.0` (observed 2026-12-13).

pi (the earendil-works "Pi Agent Harness") groups transcripts by
working directory. The directory key is the cwd with its leading slash
stripped and `/`, `\`, and `:` replaced by `-`, wrapped in double
dashes (e.g. `--home-d-work-python-agentgrep--`). Each session file is
named `<iso-timestamp>_<session-uuid>.jsonl`.

Unlike Codex, Claude Code, or Grok, pi has no separate prompt-history log;
ordinary sessions use the JSONL transcript as their searchable surface.
`--exhaustive` projects user turns, while conversation and all scopes admit
assistant, tool, summary, and branch records. Pi's optional context-mode SQLite
store is reserved for those explicit broad scopes.

The optional `PI_CODING_AGENT_SESSION_DIR` override points at the
sessions directory directly. When it is set, pi writes session files
flat into that directory with no per-working-directory subdirectory;
agentgrep then recovers the cwd from each session's header rather than
the directory name.

## Stores

```{storage:agent} pi
```

## Record schemas

### Session transcripts

{storage:storeref}`pi.sessions` files start with a session header; `version` is `3` and
may be absent in older (v1) files.

```json
{"type": "session", "version": 3, "id": "019e5691-...",
 "timestamp": "2026-05-23T20:41:01.417Z",
 "cwd": "/home/you/work/project"}
```

Every later line is a `SessionEntry` sharing `id` / `parentId` /
`timestamp` (an append-only tree, not a flat list). A `message` entry
wraps an LLM message; `role` is `user`, `assistant`, or `toolResult`,
and `content` is a string or a content-blocks array. Assistant turns
carry `model` and `provider` inline. A `bashExecution` role has no
`content`; agentgrep joins its shell `command` and `output` as the
searchable text. Error/aborted assistant turns carry a diagnostic
`errorMessage` string in place of `content`.

```json
{"type": "message", "id": "...", "parentId": "...",
 "timestamp": "2026-05-23T20:41:05.000Z",
 "message": {"role": "user",
             "content": [{"type": "text", "text": "..."}],
             "timestamp": 1779999665000}}
```

User turns surface as prompts and assistant / tool turns as history via
the shared role-to-kind mapping. `compaction` and `branch_summary`
entries contribute their `summary` text, and `session_info` contributes
its user-set `name`; `model_change`, `thinking_level_change`, `custom`,
and `label` entries are metadata only. Entry-level timestamps are
ISO-8601; the inner `message.timestamp` is unix-milliseconds and is used
only as a fallback.

### Context-mode database

{storage:storeref}`pi.context_mode_db` is a per-project SQLite database at
`~/.pi/context-mode/sessions/<project_hash>.db`, rooted outside the agent dir.
The stem is `sha256(project_dir)[:16]`, so it is a hashed `cwd` grouping holding
multiple sessions (each row carries its own `session_id`). Its `session_events`
table holds events (`type` = role/intent/decision/tool_call/file_read/
blocker_resolved/data) with a JSON `data` payload, emitted as inspectable
records; sibling `session_meta`/`session_resume`/`tool_calls` tables exist but
only `session_events` is parsed.

## Project context

| Store | `model` | `cwd` | `branch` |
|-------|---------|-------|----------|
| {storage:storeref}`pi.sessions` | turn's `message.model` | `session` entry's `cwd` | — |
| {storage:storeref}`pi.context_mode_db` | — | `session_events.project_dir` | — |

Pi names a context-mode database after `sha256(project_dir)[:16]`, and it
repeats that absolute `project_dir` on every `session_events` row — so a
record reports the working directory it came from *and* the digest Pi
filed it under. Both are searchable: `--cwd` reaches this store like any
other ({ref}`lossless <backend-cwd-tiers>`, straight from the column), and
`cwd_hash:` still answers with the digest Pi itself wrote. agentgrep reads
the digest off the file stem and never computes it from the recovered
path, and it admits the stem only when it has a digest's shape, so a
hand-copied `backup.db` beside a real database does not publish its own
name as a project identity. The database is reachable at
`--scope conversations`, not at the default prompt scope.

The `project_dir` column arrived in a Pi migration. A database that
predates it reads back as records without a `cwd` rather than as no
records at all.

Pi records no git branch, so `branch:` does not reach this backend.

## Documentary stores

The remaining `pi.*` rows are catalogued for completeness but not
searched: `pi.settings`, `pi.models`, `pi.themes`, `pi.tools`,
`pi.bin`, `pi.prompts`, `pi.debug_log`, and `pi.extensions_npm` (the
managed npm extension install root). `pi.auth` holds provider
credentials and is documented but never enumerated from disk.

## Changes by version

Each entry brackets a change between the observation that first saw it and
the last one that did not; see {ref}`storage-observations`.

### 1.10.0

Observed 2026-12-13: no store changes since 1.4.0 (2026-10-25).

### 1.4.0

Seen in 1.4.0 (2026-10-25); absent in 0.85.1 (2026-09-11).

- The session store did not change shape across the move from 0.85.1 to a
  1.x release.
- Three extension-state paths appear in the agent directory, catalogued since
  as {storage:storeref}`pi.mcp_adapter`, {storage:storeref}`pi.mcp_onboarding`, and
  {storage:storeref}`pi.subagents_state`.

### 0.85.1

Seen in 0.85.1 (2026-09-11); absent in 0.84.1 (2026-08-08).

- `mcp.json`, an `mcpServers` map read by the third-party `pi-mcp-adapter`
  extension rather than by pi, and `mcp-cache.json`, holding `servers` and
  `version`, appear in the agent directory, catalogued as
  {storage:storeref}`pi.mcp_config` and {storage:storeref}`pi.mcp_cache`.
