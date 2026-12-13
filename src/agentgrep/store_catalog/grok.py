"""grok store descriptors for the agentgrep catalogue."""

from __future__ import annotations

from agentgrep.store_catalog._common import _GROK_OBSERVED_AT, with_windows_home_variants
from agentgrep.stores import (
    DiscoverySpec,
    StoreCoverage,
    StoreDescriptor,
    StoreFormat,
    StoreRole,
)

_GROK_OBSERVED_VERSION = "grok 1.0.112"
"""App version the Grok CLI rows below were verified against.

The observation date lives in ``observed_at`` alone. Repeating it here
is how one row drifted to a date its own module constant disagreed with.
``observations/`` records the store shapes seen at this version.
"""


_GROK_STORES: tuple[StoreDescriptor, ...] = (
    StoreDescriptor(
        agent="grok",
        store_id="grok.prompt_history",
        role=StoreRole.PROMPT_HISTORY,
        format=StoreFormat.JSONL,
        path_pattern=(
            "${GROK_HOME or ${HOME}/.grok}/sessions/<url_encoded_project>/prompt_history.jsonl"
        ),
        env_overrides=("GROK_HOME",),
        observed_version=_GROK_OBSERVED_VERSION,
        observed_at=_GROK_OBSERVED_AT,
        schema_notes=(
            "JSONL per-project user-prompt audit log. Keys: `timestamp` "
            "(ISO-8601 nanosecond), `session_id` (UUIDv7), `prompt` (text), "
            "`is_bash` (bool)."
        ),
        sample_record=(
            '{"timestamp":"2026-05-25T10:00:00.000000000Z",'
            '"session_id":"...","prompt":"<redacted>","is_bash":false}'
        ),
        search_by_default=True,
        discovery=(
            DiscoverySpec(
                store="grok.prompt_history",
                adapter_id="grok.prompt_history_jsonl.v1",
                path_kind="history_file",
                source_kind="jsonl",
                home_subpath=("sessions",),
                glob="prompt_history.jsonl",
            ),
        ),
    ),
    StoreDescriptor(
        agent="grok",
        store_id="grok.sessions",
        role=StoreRole.PRIMARY_CHAT,
        format=StoreFormat.JSONL,
        path_pattern=(
            "${GROK_HOME or ${HOME}/.grok}/sessions/"
            "<url_encoded_project>/<session_uuid>/chat_history.jsonl"
        ),
        env_overrides=("GROK_HOME",),
        observed_version=_GROK_OBSERVED_VERSION,
        observed_at=_GROK_OBSERVED_AT,
        schema_notes=(
            "JSONL full session transcripts. `type` discriminates "
            "system/user/assistant/reasoning/tool_result/backend_tool_call. "
            "Assistant tool calls live in a `tool_calls` array on the "
            "assistant record; `backend_tool_call` records host-side calls. "
            "`reasoning` records carry a readable `summary` array of "
            "`{type: summary_text, text}` blocks plus an opaque "
            "`encrypted_content` blob; agentgrep does not surface them because "
            "the adapter reads only `content`, which reasoning records omit. "
            "`content` is text or a content-blocks array. No record of any "
            "type carries a `timestamp` key, so the adapter backfills the "
            "source mtime. Agent-injected turns are written as `user` records "
            "tagged with `synthetic_reason` (`system_reminder`, "
            "`project_instructions`); the adapter does not yet read that key, "
            "so they are indexed as user prompts."
        ),
        sample_record=(
            '{"type":"user","content":"<redacted>","synthetic_reason":"system_reminder"}'
        ),
        distinguishes_from=("grok.prompt_history",),
        search_by_default=True,
        search_notes=(
            "Full per-session transcript with tool calls; "
            "`grok.prompt_history` is the user-prompts-only audit log."
        ),
        discovery=(
            DiscoverySpec(
                store="grok.sessions",
                adapter_id="grok.sessions_jsonl.v1",
                path_kind="session_file",
                source_kind="jsonl",
                home_subpath=("sessions",),
                glob="chat_history.jsonl",
            ),
        ),
    ),
    StoreDescriptor(
        agent="grok",
        store_id="grok.session_search",
        role=StoreRole.SUPPLEMENTARY_CHAT,
        format=StoreFormat.SQLITE,
        path_pattern="${GROK_HOME or ${HOME}/.grok}/sessions/session_search.sqlite",
        env_overrides=("GROK_HOME",),
        observed_version=_GROK_OBSERVED_VERSION,
        observed_at=_GROK_OBSERVED_AT,
        schema_notes=(
            "SQLite with FTS5. Table `session_docs`: session_id, cwd, "
            "updated_at (unix seconds), title (generated), content "
            "(full-text index), content_hash, last_indexed_offset. A `meta` "
            "table carries session_search_schema_version (4) and "
            "last_bootstrap_at; `PRAGMA user_version` stays 0."
        ),
        search_by_default=True,
        search_notes=(
            "Pre-indexed session titles and content for fast lookup. "
            "De-duplicate against `grok.sessions` by session_id."
        ),
        discovery=(
            DiscoverySpec(
                store="grok.session_search",
                adapter_id="grok.session_search_sqlite.v1",
                path_kind="sqlite_db",
                source_kind="sqlite",
                home_subpath=("sessions",),
                files=("session_search.sqlite",),
            ),
        ),
    ),
    StoreDescriptor(
        agent="grok",
        store_id="grok.subagents",
        role=StoreRole.SUPPLEMENTARY_CHAT,
        format=StoreFormat.JSON_OBJECT,
        path_pattern=(
            "${GROK_HOME or ${HOME}/.grok}/sessions/<url_encoded_project>/"
            "<session_uuid>/subagents/<subagent_uuid>/meta.json"
        ),
        env_overrides=("GROK_HOME",),
        observed_version=_GROK_OBSERVED_VERSION,
        observed_at=_GROK_OBSERVED_AT,
        schema_notes=(
            "Per-subagent dispatch record. One JSON object per delegated "
            "subagent: `prompt` (the delegated instruction), `description`, "
            "`subagent_type`, `tool_calls`, `turns`, and parent/child session "
            "linkage. `effective_model_id` and `child_cwd` name the model and "
            "working directory the child ran under. The child session keeps its "
            "own `chat_history.jsonl`, read as `grok.sessions`; this record is "
            "the delegation itself. `tool_calls` is a count, not a list."
        ),
        sample_record=(
            '{"subagent_id":"...","parent_session_id":"...",'
            '"subagent_type":"...","description":"<redacted>",'
            '"prompt":"<redacted>","tool_calls":0}'
        ),
        distinguishes_from=("grok.sessions",),
        search_by_default=True,
        search_notes=(
            "Subagent dispatch prompts are conversation content; the child's own "
            "turns are in its session transcript. Parity with "
            "claude.projects.subagent and cursor-cli.subagent_transcripts."
        ),
        discovery=(
            DiscoverySpec(
                store="grok.subagents",
                adapter_id="grok.subagents_json.v1",
                path_kind="session_file",
                source_kind="json",
                home_subpath=("sessions",),
                glob="meta.json",
                path_parts_required=("subagents",),
            ),
        ),
    ),
    StoreDescriptor(
        agent="grok",
        store_id="grok.sessions.events",
        role=StoreRole.APP_STATE,
        format=StoreFormat.JSONL,
        path_pattern=(
            "${GROK_HOME or ${HOME}/.grok}/sessions/"
            "<url_encoded_project>/<session_uuid>/events.jsonl"
        ),
        env_overrides=("GROK_HOME",),
        observed_version=_GROK_OBSERVED_VERSION,
        observed_at=_GROK_OBSERVED_AT,
        schema_notes=(
            "Per-session event stream. `type` values include turn_started, "
            "turn_ended, loop_started, first_token, phase_changed, "
            "tool_started, tool_completed, permission_requested/resolved, and "
            "an mcp_* lifecycle family (illustrative, not exhaustive). A "
            'per-record `schema_version` ("1.0") rides on turn_started.'
        ),
    ),
    StoreDescriptor(
        agent="grok",
        store_id="grok.sessions.summary",
        role=StoreRole.APP_STATE,
        format=StoreFormat.JSON_OBJECT,
        path_pattern=(
            "${GROK_HOME or ${HOME}/.grok}/sessions/"
            "<url_encoded_project>/<session_uuid>/summary.json"
        ),
        env_overrides=("GROK_HOME",),
        observed_version=_GROK_OBSERVED_VERSION,
        observed_at=_GROK_OBSERVED_AT,
        schema_notes=(
            "Per-session summary: id, cwd, session_summary, created_at, "
            "updated_at, num_messages, current_model_id, git metadata, "
            "generated_title, agent_name."
        ),
    ),
    StoreDescriptor(
        agent="grok",
        store_id="grok.memory",
        role=StoreRole.PERSISTENT_MEMORY,
        format=StoreFormat.MARKDOWN_FRONTMATTER,
        path_pattern="${GROK_HOME or ${HOME}/.grok}/memory/**/MEMORY.md",
        env_overrides=("GROK_HOME",),
        observed_version=_GROK_OBSERVED_VERSION,
        observed_at=_GROK_OBSERVED_AT,
        schema_notes=(
            "Persistent memory Markdown managed by Grok's memory system. Covers "
            "the flat `memory/MEMORY.md` and the per-project "
            "`memory/<project-slug>-<hash8>/MEMORY.md` subtree. The companion "
            "`index.sqlite` is not separately enumerated; it is a chunk store "
            "(`chunks`) with both an FTS5 mirror (`chunks_fts`) and a "
            "sqlite-vec embedding index (`chunks_vec`), not an FTS index "
            "alone. Grok derives the directory name from the git remote URL, "
            "so every clone and worktree of one repository shares a memory "
            "directory. Inspectable opt-in."
        ),
        coverage=StoreCoverage.INSPECTABLE,
        search_by_default=False,
        discovery=(
            DiscoverySpec(
                store="grok.memory",
                adapter_id="grok.memory_text.v1",
                path_kind="store_file",
                source_kind="text",
                home_subpath=("memory",),
                glob="**/MEMORY.md",
            ),
        ),
    ),
    StoreDescriptor(
        agent="grok",
        store_id="grok.logs",
        role=StoreRole.APP_STATE,
        format=StoreFormat.JSONL,
        path_pattern="${GROK_HOME or ${HOME}/.grok}/logs/unified.jsonl",
        env_overrides=("GROK_HOME",),
        observed_version=_GROK_OBSERVED_VERSION,
        observed_at=_GROK_OBSERVED_AT,
        schema_notes=(
            "Structured application logs: ts, src, pid, lvl, msg, ctx. "
            "Debugging diagnostics, not chat content."
        ),
        search_by_default=False,
    ),
    StoreDescriptor(
        agent="grok",
        store_id="grok.worktrees_db",
        role=StoreRole.APP_STATE,
        format=StoreFormat.SQLITE,
        path_pattern="${GROK_HOME or ${HOME}/.grok}/worktrees.db",
        env_overrides=("GROK_HOME",),
        observed_version=_GROK_OBSERVED_VERSION,
        observed_at=_GROK_OBSERVED_AT,
        schema_notes="SQLite database tracking git worktrees created by Grok.",
        search_by_default=False,
    ),
    StoreDescriptor(
        agent="grok",
        store_id="grok.config",
        role=StoreRole.APP_STATE,
        format=StoreFormat.OPAQUE,
        path_pattern="${GROK_HOME or ${HOME}/.grok}/config.toml",
        env_overrides=("GROK_HOME",),
        observed_version=_GROK_OBSERVED_VERSION,
        observed_at=_GROK_OBSERVED_AT,
        schema_notes="TOML configuration file.",
        search_by_default=False,
    ),
    StoreDescriptor(
        agent="grok",
        store_id="grok.plans",
        role=StoreRole.PLAN,
        format=StoreFormat.MARKDOWN_FRONTMATTER,
        path_pattern=(
            "${GROK_HOME or ${HOME}/.grok}/sessions/<url_encoded_project>/<session_uuid>/plan.md"
        ),
        env_overrides=("GROK_HOME",),
        observed_version=_GROK_OBSERVED_VERSION,
        observed_at=_GROK_OBSERVED_AT,
        schema_notes=(
            "Per-session plan-mode Markdown — the agent's working plan for the "
            "session. Inspectable, parity with claude.plans and "
            "cursor-cli.plans; not searched by default."
        ),
        coverage=StoreCoverage.INSPECTABLE,
        search_by_default=False,
        discovery=(
            DiscoverySpec(
                store="grok.plans",
                adapter_id="grok.plans_text.v1",
                path_kind="store_file",
                source_kind="text",
                home_subpath=("sessions",),
                glob="plan.md",
            ),
        ),
    ),
    StoreDescriptor(
        agent="grok",
        store_id="grok.sessions.system_prompt",
        role=StoreRole.APP_STATE,
        format=StoreFormat.TEXT,
        path_pattern=(
            "${GROK_HOME or ${HOME}/.grok}/sessions/<url_encoded_project>/"
            "<session_uuid>/system_prompt.txt"
        ),
        env_overrides=("GROK_HOME",),
        observed_version=_GROK_OBSERVED_VERSION,
        observed_at=_GROK_OBSERVED_AT,
        schema_notes=(
            "The rendered system prompt for the session (agent instructions "
            "plus injected context). Agent-side boilerplate, largely shared "
            "across sessions; documented for inventory, not searched."
        ),
        search_by_default=False,
    ),
    StoreDescriptor(
        agent="grok",
        store_id="grok.sessions.prompt_context",
        role=StoreRole.APP_STATE,
        format=StoreFormat.JSON_OBJECT,
        path_pattern=(
            "${GROK_HOME or ${HOME}/.grok}/sessions/<url_encoded_project>/"
            "<session_uuid>/prompt_context.json"
        ),
        env_overrides=("GROK_HOME",),
        observed_version=_GROK_OBSERVED_VERSION,
        observed_at=_GROK_OBSERVED_AT,
        schema_notes=(
            "Session prompt-context metadata: working_directory, "
            "agents_md_files, persona_summaries, os_name, current_date, "
            "prompt_mode, audience, version. Configuration, not chat."
        ),
        search_by_default=False,
    ),
    StoreDescriptor(
        agent="grok",
        store_id="grok.sessions.hunk_records",
        role=StoreRole.APP_STATE,
        format=StoreFormat.JSONL,
        path_pattern=(
            "${GROK_HOME or ${HOME}/.grok}/sessions/<url_encoded_project>/"
            "<session_uuid>/hunk_records.jsonl"
        ),
        env_overrides=("GROK_HOME",),
        observed_version=_GROK_OBSERVED_VERSION,
        observed_at=_GROK_OBSERVED_AT,
        schema_notes=(
            "Edit-attribution JSONL (filePath, hunkStart/End, linesAdded/"
            "Removed, authorType, promptIndex, eventType). Code-change "
            "telemetry, no prompt payload; documented, not searched."
        ),
        search_by_default=False,
    ),
    StoreDescriptor(
        agent="grok",
        store_id="grok.sessions.updates",
        role=StoreRole.APP_STATE,
        format=StoreFormat.JSONL,
        path_pattern=(
            "${GROK_HOME or ${HOME}/.grok}/sessions/<url_encoded_project>/"
            "<session_uuid>/updates.jsonl"
        ),
        env_overrides=("GROK_HOME",),
        observed_version=_GROK_OBSERVED_VERSION,
        observed_at=_GROK_OBSERVED_AT,
        schema_notes=(
            "ACP-style session/update notification stream (method, "
            "params.sessionId, update payloads). Protocol traffic, not chat; "
            "documented, not searched."
        ),
        search_by_default=False,
    ),
    StoreDescriptor(
        agent="grok",
        store_id="grok.sessions.terminal",
        role=StoreRole.APP_STATE,
        format=StoreFormat.TEXT,
        path_pattern=(
            "${GROK_HOME or ${HOME}/.grok}/sessions/<url_encoded_project>/"
            "<session_uuid>/terminal/call-<id>.log"
        ),
        env_overrides=("GROK_HOME",),
        observed_version=_GROK_OBSERVED_VERSION,
        observed_at=_GROK_OBSERVED_AT,
        schema_notes=(
            "Per-tool-call terminal stdout/stderr logs (thousands per active "
            "project). Tool output, not chat, and high-volume; documented for "
            "inventory and deliberately not searched."
        ),
        search_by_default=False,
    ),
    StoreDescriptor(
        agent="grok",
        store_id="grok.skills",
        role=StoreRole.INSTRUCTION,
        format=StoreFormat.MARKDOWN_FRONTMATTER,
        path_pattern="${GROK_HOME or ${HOME}/.grok}/skills/<name>/SKILL.md",
        env_overrides=("GROK_HOME",),
        observed_version=_GROK_OBSERVED_VERSION,
        observed_at=_GROK_OBSERVED_AT,
        schema_notes=(
            "`skills/<name>/SKILL.md` skill-instruction files a user authors. "
            "The directory is present but empty at grok 1.0.25: the bundled "
            "set lives under `bundled/skills/` and is no longer mirrored here. "
            "Parity with claude.skills and cursor-cli.skills."
        ),
        coverage=StoreCoverage.CATALOG_ONLY,
        search_by_default=False,
    ),
    StoreDescriptor(
        agent="grok",
        store_id="grok.grove",
        role=StoreRole.APP_STATE,
        format=StoreFormat.JSON_OBJECT,
        path_pattern="${GROK_HOME or ${HOME}/.grok}/grove/pin_gc_orphans.json",
        env_overrides=("GROK_HOME",),
        observed_version=_GROK_OBSERVED_VERSION,
        observed_at=_GROK_OBSERVED_AT,
        schema_notes=("Pin garbage-collection state: an `orphans` list. Not conversation content."),
        coverage=StoreCoverage.CATALOG_ONLY,
        search_by_default=False,
    ),
    StoreDescriptor(
        agent="grok",
        store_id="grok.campaigns_state",
        role=StoreRole.APP_STATE,
        format=StoreFormat.JSON_OBJECT,
        path_pattern="${GROK_HOME or ${HOME}/.grok}/campaigns_state.json",
        env_overrides=("GROK_HOME",),
        observed_version=_GROK_OBSERVED_VERSION,
        observed_at=_GROK_OBSERVED_AT,
        schema_notes=("Holds `dismissed_ids`. Not conversation content."),
        coverage=StoreCoverage.CATALOG_ONLY,
        search_by_default=False,
    ),
    StoreDescriptor(
        agent="grok",
        store_id="grok.dashboard_db",
        role=StoreRole.APP_STATE,
        format=StoreFormat.SQLITE,
        path_pattern="${GROK_HOME or ${HOME}/.grok}/dashboard/workspace.db",
        env_overrides=("GROK_HOME",),
        observed_version=_GROK_OBSERVED_VERSION,
        observed_at=_GROK_OBSERVED_AT,
        schema_notes=(
            "SQLite database with `members` and `meta` tables, beside its `-wal` and `-shm` "
            "sidecars. Dashboard state, not conversation content."
        ),
        coverage=StoreCoverage.CATALOG_ONLY,
        search_by_default=False,
    ),
    StoreDescriptor(
        agent="grok",
        store_id="grok.background_tasks",
        role=StoreRole.APP_STATE,
        format=StoreFormat.TEXT,
        path_pattern=(
            "${GROK_HOME or ${HOME}/.grok}/long-running-background-tasks/<task>.{sh,trace}"
        ),
        env_overrides=("GROK_HOME",),
        observed_version=_GROK_OBSERVED_VERSION,
        observed_at=_GROK_OBSERVED_AT,
        schema_notes=(
            "Shell scripts and `.trace` output files for background jobs the agent started. They "
            "can quote commands and their output, so they stay unread."
        ),
        coverage=StoreCoverage.CATALOG_ONLY,
        search_by_default=False,
    ),
    StoreDescriptor(
        agent="grok",
        store_id="grok.memory_v2",
        role=StoreRole.PERSISTENT_MEMORY,
        format=StoreFormat.MARKDOWN_FRONTMATTER,
        path_pattern="${GROK_HOME or ${HOME}/.grok}/memory-v2/**/*.md",
        env_overrides=("GROK_HOME",),
        observed_version=_GROK_OBSERVED_VERSION,
        observed_at=_GROK_OBSERVED_AT,
        schema_notes=(
            "The second-generation memory tree, beside `memory/`, which Grok Build no longer "
            "writes. Each of `global/` and `workspaces/<workspace>/` holds a generated "
            "`MEMORY.md` index, `topics/`, `archive/`, "
            "`observations/_inbox/<session>__t<turn>-<turn>__n<index>.md` notes, and the SQLite "
            "files `index.sqlite` and `memory_state.sqlite`. Inbox and archived notes open with "
            "YAML front matter (`schema_version: 2`, `type`, `topic_hint`, `session_id`, and "
            "others). agentgrep reads every Markdown note as one text record; the SQLite files "
            "are not read."
        ),
        sample_record=(
            '---\nschema_version: 2\nprompt_version: "memory-v2-capture-1"\ntype: project\n'
            "topic_hint: <topic>\nsession_id: <uuid>\n---\n# <title>\n<redacted>"
        ),
        distinguishes_from=("grok.memory",),
        coverage=StoreCoverage.INSPECTABLE,
        search_by_default=False,
        discovery=(
            DiscoverySpec(
                store="grok.memory_v2",
                adapter_id="grok.memory_text.v1",
                path_kind="store_file",
                source_kind="text",
                home_subpath=("memory-v2",),
                glob="**/*.md",
            ),
        ),
    ),
    StoreDescriptor(
        agent="grok",
        store_id="grok.pager_config",
        role=StoreRole.APP_STATE,
        format=StoreFormat.TEXT,
        path_pattern="${GROK_HOME or ${HOME}/.grok}/pager.toml",
        env_overrides=("GROK_HOME",),
        observed_version=_GROK_OBSERVED_VERSION,
        observed_at=_GROK_OBSERVED_AT,
        schema_notes=(
            "Pager preferences in a `[scrollback.scroll]` table. Not conversation content."
        ),
        coverage=StoreCoverage.CATALOG_ONLY,
        search_by_default=False,
    ),
    StoreDescriptor(
        agent="grok",
        store_id="grok.settings_cache",
        role=StoreRole.CACHE,
        format=StoreFormat.JSON_OBJECT,
        path_pattern="${GROK_HOME or ${HOME}/.grok}/settings_cache.json",
        env_overrides=("GROK_HOME",),
        observed_version=_GROK_OBSERVED_VERSION,
        observed_at=_GROK_OBSERVED_AT,
        schema_notes=(
            "A signed copy of server-side settings: a `payload` string and its `signature`. Not "
            "conversation content."
        ),
        coverage=StoreCoverage.CATALOG_ONLY,
        search_by_default=False,
    ),
    StoreDescriptor(
        agent="grok",
        store_id="grok.mcp_logs",
        role=StoreRole.APP_STATE,
        format=StoreFormat.TEXT,
        path_pattern="${GROK_HOME or ${HOME}/.grok}/logs/mcp/<server>.stderr.log",
        env_overrides=("GROK_HOME",),
        distinguishes_from=("grok.logs",),
        observed_version=_GROK_OBSERVED_VERSION,
        observed_at=_GROK_OBSERVED_AT,
        schema_notes=(
            "The standard error of each MCP server Grok starts, one file per server. Debugging "
            "diagnostics, not chat content."
        ),
        coverage=StoreCoverage.CATALOG_ONLY,
        search_by_default=False,
    ),
    StoreDescriptor(
        agent="grok",
        store_id="grok.agent_host_sessions",
        role=StoreRole.PRIMARY_CHAT,
        format=StoreFormat.SQLITE,
        path_pattern=(
            "${GROK_HOME or ${HOME}/.grok}/agent-host-daemon/sessions/<session_id>/"
            "{session.sqlite,meta.json}"
        ),
        env_overrides=("GROK_HOME",),
        distinguishes_from=("grok.sessions",),
        observed_version=_GROK_OBSERVED_VERSION,
        observed_at=_GROK_OBSERVED_AT,
        schema_notes=(
            "Sessions run through the Grok Build desktop app's agent host. `session.sqlite` is "
            "a key-value store with VS Code's two tables: `ItemTable` holds "
            "`agentHost:sessionManifest` and `agentHost:listingProjection`, and `cursorDiskKV` "
            "holds `agentHost:prompt:<n>` keys and `agentKv:blob:<hex>` conversation blobs. "
            "`meta.json` carries `title`, `origin`, `createdAtMs`, `updatedAtMs`, `isArchived`, "
            "and `latestRootBlobIdHex`. One session on the Windows side and none here. "
            "agentgrep does not read it."
        ),
        coverage=StoreCoverage.CATALOG_ONLY,
        search_by_default=False,
    ),
    StoreDescriptor(
        agent="grok",
        store_id="grok.agent_host_daemon",
        role=StoreRole.APP_STATE,
        format=StoreFormat.OPAQUE,
        path_pattern="${GROK_HOME or ${HOME}/.grok}/agent-host-daemon/<entry>",
        env_overrides=("GROK_HOME",),
        distinguishes_from=("grok.agent_host_sessions",),
        observed_version=_GROK_OBSERVED_VERSION,
        observed_at=_GROK_OBSERVED_AT,
        schema_notes=(
            "The Grok Build agent-host daemon's own state: `data.sqlite` (daemon config keys "
            "only), `versions/<hash>/` with `current` and `channel` pointers, "
            "`node-compile-cache/`, `daemon.log`, and lock and pid files. Its sessions are "
            "`grok.agent_host_sessions`."
        ),
        coverage=StoreCoverage.CATALOG_ONLY,
        search_by_default=False,
    ),
    StoreDescriptor(
        agent="grok",
        store_id="grok.build_desktop",
        role=StoreRole.APP_STATE,
        format=StoreFormat.JSON_OBJECT,
        path_pattern="${GROK_HOME or ${HOME}/.grok}/build-desktop/",
        env_overrides=("GROK_HOME",),
        observed_version=_GROK_OBSERVED_VERSION,
        observed_at=_GROK_OBSERVED_AT,
        schema_notes=(
            "The Grok Build desktop app's model catalogue and picker caches, beside "
            "`byok.json`, which holds bring-your-own API keys. Seen on the Windows side only. "
            "Documented but never enumerated."
        ),
        coverage=StoreCoverage.PRIVATE,
        search_by_default=False,
    ),
    StoreDescriptor(
        agent="grok",
        store_id="grok.experiments_remote",
        role=StoreRole.CACHE,
        format=StoreFormat.JSON_OBJECT,
        path_pattern="${GROK_HOME or ${HOME}/.grok}/experiments_remote.json",
        env_overrides=("GROK_HOME",),
        observed_version=_GROK_OBSERVED_VERSION,
        observed_at=_GROK_OBSERVED_AT,
        schema_notes=(
            "Server-assigned experiment flags: `experiments`, `fetched_at`, and `user_id`. Not "
            "conversation content."
        ),
        coverage=StoreCoverage.CATALOG_ONLY,
        search_by_default=False,
    ),
    StoreDescriptor(
        agent="grok",
        store_id="grok.mcp_credentials",
        role=StoreRole.APP_STATE,
        format=StoreFormat.JSON_OBJECT,
        path_pattern="${GROK_HOME or ${HOME}/.grok}/mcp_credentials.json",
        env_overrides=("GROK_HOME",),
        observed_version=_GROK_OBSERVED_VERSION,
        observed_at=_GROK_OBSERVED_AT,
        schema_notes=("Credentials for MCP servers. Documented but never enumerated."),
        coverage=StoreCoverage.PRIVATE,
        search_by_default=False,
    ),
    StoreDescriptor(
        agent="grok",
        store_id="grok.process_records",
        role=StoreRole.APP_STATE,
        format=StoreFormat.OPAQUE,
        path_pattern="${GROK_HOME or ${HOME}/.grok}/process-records/",
        env_overrides=("GROK_HOME",),
        observed_version=_GROK_OBSERVED_VERSION,
        observed_at=_GROK_OBSERVED_AT,
        schema_notes=("A directory for records of processes Grok starts. Empty when observed."),
        coverage=StoreCoverage.CATALOG_ONLY,
        search_by_default=False,
    ),
    StoreDescriptor(
        agent="grok",
        store_id="grok.desktop_profile",
        role=StoreRole.CACHE,
        format=StoreFormat.OPAQUE,
        path_pattern=(
            "%APPDATA%/Grok Bot/{Cache,Code Cache,Crashpad,DawnGraphiteCache,"
            "DawnWebGPUCache,GPUCache,Local Storage,Network,Partitions,"
            "Session Storage,Shared Dictionary,blob_storage,DIPS,Local State,"
            "Preferences}"
        ),
        platform_variants={
            "win32": (
                "%APPDATA%/Grok Bot/{Cache,Code Cache,Crashpad,DawnGraphiteCache,"
                "DawnWebGPUCache,GPUCache,Local Storage,Network,Partitions,"
                "Session Storage,Shared Dictionary,blob_storage,DIPS,Local State,"
                "Preferences}"
            )
        },
        observed_version=_GROK_OBSERVED_VERSION,
        observed_at=_GROK_OBSERVED_AT,
        schema_notes=(
            "The Grok Bot desktop app on Windows. Electron's Chromium profile: caches "
            "(`Cache`, `Code Cache`, `GPUCache`, and the Dawn and shader caches), "
            "`Local Storage`, `Session Storage`, `Network` (cookies), `Local State`, "
            "and `Preferences`. Cookies and web storage can hold sign-in tokens, so "
            "it is documented and never enumerated."
        ),
        coverage=StoreCoverage.PRIVATE,
        search_by_default=False,
    ),
    StoreDescriptor(
        agent="grok",
        store_id="grok.desktop_secrets",
        role=StoreRole.APP_STATE,
        format=StoreFormat.JSON_OBJECT,
        path_pattern="%APPDATA%/Grok Bot/sand-secrets.json",
        platform_variants={"win32": "%APPDATA%/Grok Bot/sand-secrets.json"},
        observed_version=_GROK_OBSERVED_VERSION,
        observed_at=_GROK_OBSERVED_AT,
        schema_notes=("The Grok Bot desktop app's secrets file. Documented but never enumerated."),
        coverage=StoreCoverage.PRIVATE,
        search_by_default=False,
    ),
    StoreDescriptor(
        agent="grok",
        store_id="grok.desktop_state",
        role=StoreRole.APP_STATE,
        format=StoreFormat.OPAQUE,
        path_pattern=(
            "%APPDATA%/Grok Bot/{sand-client-persistence,sentry,"
            "desktop-structured-log-spill.v1.json,sand-statsig-bootstrap.json,"
            "window-state.json}"
        ),
        platform_variants={
            "win32": (
                "%APPDATA%/Grok Bot/{sand-client-persistence,sentry,"
                "desktop-structured-log-spill.v1.json,sand-statsig-bootstrap.json,"
                "window-state.json}"
            )
        },
        observed_version=_GROK_OBSERVED_VERSION,
        observed_at=_GROK_OBSERVED_AT,
        schema_notes=(
            "The Grok Bot desktop app's state on Windows: a client persistence folder "
            "holding one opaque blob, crash reports, a structured-log spill file, a "
            "feature-flag bootstrap, and window state. Not searched."
        ),
        coverage=StoreCoverage.CATALOG_ONLY,
        search_by_default=False,
    ),
    StoreDescriptor(
        agent="grok",
        store_id="grok.bot_settings",
        role=StoreRole.APP_STATE,
        format=StoreFormat.JSON_OBJECT,
        path_pattern="%USERPROFILE%/.grokbot/{settings.json,.grokbot-data-root-v1}",
        platform_variants={"win32": "%USERPROFILE%/.grokbot/{settings.json,.grokbot-data-root-v1}"},
        observed_version=_GROK_OBSERVED_VERSION,
        observed_at=_GROK_OBSERVED_AT,
        schema_notes=(
            "The Grok Bot desktop app's settings in the Windows profile: MCP servers, "
            "per-server custom instructions and disabled tools, update, tunnel, and "
            "WebAuthn proxy switches, and a `.grokbot-data-root-v1` marker. Not searched."
        ),
        coverage=StoreCoverage.CATALOG_ONLY,
        search_by_default=False,
    ),
)

# Grok resolves `GROK_HOME` or `~/.grok` from the user's home on every platform:
# https://github.com/xai-org/grok-build/blob/2bdd1d6/crates/codegen/xai-dirs/src/lib.rs#L28-L55
_GROK_STORES = with_windows_home_variants(_GROK_STORES)
