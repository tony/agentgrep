"""codex store descriptors for the agentgrep catalogue."""

from __future__ import annotations

from agentgrep.store_catalog._common import _CODEX_OBSERVED_AT, with_windows_home_variants
from agentgrep.stores import (
    DiscoverySpec,
    StoreCoverage,
    StoreDescriptor,
    StoreFormat,
    StoreRole,
    VersionDetectionStrategy,
)

_CODEX_OBSERVED_VERSION = "codex-cli 0.177.4"
"""App version the Codex rows below were verified against.

The observation date lives in ``observed_at`` alone. Repeating it here
is how one row drifted to a date its own module constant disagreed with.
``observations/`` records the store shapes seen at this version.
"""


_CODEX_STORES: tuple[StoreDescriptor, ...] = (
    StoreDescriptor(
        agent="codex",
        store_id="codex.history",
        role=StoreRole.PROMPT_HISTORY,
        format=StoreFormat.JSONL,
        path_pattern="${CODEX_HOME or ${HOME}/.codex}/history.{jsonl,json}",
        env_overrides=("CODEX_HOME",),
        observed_version=_CODEX_OBSERVED_VERSION,
        observed_at=_CODEX_OBSERVED_AT,
        upstream_ref=("github.com/openai/codex@3fb81667/codex-rs/message-history/src/lib.rs#L56"),
        schema_notes=(
            "`HistoryEntry { session_id: String, ts: u64 (unix seconds), text: "
            "String }` — one record per user prompt, append-only across all threads. "
            "The legacy `history.json` array uses `{command, timestamp}`, where "
            "`timestamp` is a number in milliseconds rather than a string. Neither "
            "shape records a cwd, branch, or model: this is a flat prompt log, so "
            "records carry no origin and no model by design — `codex.sessions` is "
            "the store that has them."
        ),
        sample_record='{"session_id":"...","ts":1747509826,"text":"<redacted>"}',
        distinguishes_from=("codex.sessions",),
        search_by_default=True,
        version_strategies=(
            VersionDetectionStrategy.VERSION_CHECK,
            VersionDetectionStrategy.SHAPE_INFERENCE,
            VersionDetectionStrategy.CATALOG_OBSERVATION,
        ),
        discovery=(
            DiscoverySpec(
                store="codex.history",
                adapter_id="codex.history_json.v1",
                data_version="codex.history_json.legacy",
                path_kind="history_file",
                source_kind="json",
                files=("history.json",),
            ),
            DiscoverySpec(
                store="codex.history",
                adapter_id="codex.history_jsonl.v1",
                data_version="codex.history_jsonl.current",
                path_kind="history_file",
                source_kind="jsonl",
                files=("history.jsonl",),
            ),
        ),
    ),
    StoreDescriptor(
        agent="codex",
        store_id="codex.sessions",
        role=StoreRole.PRIMARY_CHAT,
        format=StoreFormat.JSONL,
        path_pattern=(
            "${CODEX_HOME or ${HOME}/.codex}/sessions/YYYY/MM/DD/"
            "rollout-YYYY-MM-DDThh-mm-ss-<uuid>.jsonl"
        ),
        env_overrides=("CODEX_HOME",),
        platform_variants={
            "win32": (
                "%USERPROFILE%/.codex/sessions/YYYY/MM/DD/rollout-YYYY-MM-DDThh-mm-ss-<uuid>.jsonl"
            ),
        },
        observed_version=_CODEX_OBSERVED_VERSION,
        observed_at=_CODEX_OBSERVED_AT,
        upstream_ref=("github.com/openai/codex@3fb81667/codex-rs/protocol/src/protocol.rs#L2929"),
        schema_notes=(
            "JSONL `RolloutItem` tagged enum (`type` + `payload`). agentgrep reads "
            "`session_meta`, `turn_context`, and `response_item` and skips the other "
            "variants, among them `compacted`, `event_msg`, "
            "`inter_agent_communication_metadata`, and `token_usage_record`. "
            "First line is a `SessionMetaLine` with `id`, `timestamp`, "
            "`cwd`, `cli_version`, optional `git` info — but no model slug: it "
            "carries `model_provider` (`openai`), while the slug lives on the "
            "per-turn `turn_context` payload (`model`). Older root-level "
            "`sessions/rollout-*.json` files are JSON objects with `session` "
            "metadata and an `items` array of message-like records. With its "
            "`local_thread_store_compression` feature on, Codex compresses rollouts "
            "older than seven days to `.jsonl.zst` (`codex.sessions_zst`), which this "
            "store does not read."
        ),
        sample_record='{"type":"response_item","payload":{"role":"user","content":"<redacted>"}}',
        distinguishes_from=("codex.history",),
        search_by_default=True,
        search_notes=(
            "Full per-thread transcript with tool calls; `codex.history` is the "
            "user-prompts-only audit log."
        ),
        version_strategies=(
            VersionDetectionStrategy.EMBEDDED_METADATA,
            VersionDetectionStrategy.SHAPE_INFERENCE,
            VersionDetectionStrategy.CATALOG_OBSERVATION,
        ),
        discovery=(
            DiscoverySpec(
                store="codex.sessions",
                adapter_id="codex.sessions_jsonl.v1",
                data_version="codex.sessions.rollout.v1",
                path_kind="session_file",
                source_kind="jsonl",
                home_subpath=("sessions",),
                glob="*.jsonl",
            ),
            DiscoverySpec(
                store="codex.sessions",
                adapter_id="codex.sessions_legacy_json.v1",
                data_version="codex.sessions.legacy_json.v1",
                path_kind="session_file",
                source_kind="json",
                home_subpath=("sessions",),
                glob="rollout-*.json",
            ),
        ),
    ),
    StoreDescriptor(
        agent="codex",
        store_id="codex.session_index",
        role=StoreRole.APP_STATE,
        format=StoreFormat.JSONL,
        path_pattern="${CODEX_HOME or ${HOME}/.codex}/session_index.jsonl",
        env_overrides=("CODEX_HOME",),
        platform_variants={"win32": "%USERPROFILE%/.codex/session_index.jsonl"},
        observed_version=_CODEX_OBSERVED_VERSION,
        observed_at=_CODEX_OBSERVED_AT,
        upstream_ref="github.com/openai/codex@3fb81667/codex-rs/rollout/src/session_index.rs",
        schema_notes=(
            "Append-only JSONL session index with `id`, `thread_name`, and "
            "`updated_at`. It summarizes sessions but does not replace the full "
            "`sessions/**/*.jsonl` transcripts."
        ),
        coverage=StoreCoverage.INSPECTABLE,
        search_by_default=False,
        version_strategies=(
            VersionDetectionStrategy.SHAPE_INFERENCE,
            VersionDetectionStrategy.CATALOG_OBSERVATION,
        ),
        discovery=(
            DiscoverySpec(
                store="codex.session_index",
                adapter_id="codex.session_index_jsonl.v1",
                data_version="codex.session_index.jsonl.v1",
                path_kind="store_file",
                source_kind="jsonl",
                files=("session_index.jsonl",),
            ),
        ),
    ),
    StoreDescriptor(
        agent="codex",
        store_id="codex.state_db",
        role=StoreRole.APP_STATE,
        format=StoreFormat.SQLITE,
        path_pattern="${CODEX_SQLITE_HOME or ${CODEX_HOME or ${HOME}/.codex}}/state_5.sqlite",
        env_overrides=("CODEX_HOME", "CODEX_SQLITE_HOME"),
        platform_variants={"win32": "%USERPROFILE%/.codex/state_5.sqlite"},
        observed_version=_CODEX_OBSERVED_VERSION,
        observed_at=_CODEX_OBSERVED_AT,
        upstream_ref="github.com/openai/codex@3fb81667/codex-rs/state/src/lib.rs#L95",
        schema_notes=(
            "Codex state DB; schema managed via migrations. Observed prompt-bearing "
            "columns include `threads.first_user_message`, `threads.preview`, "
            "`threads.title`, and `agent_jobs.instruction`."
        ),
        coverage=StoreCoverage.INSPECTABLE,
        search_by_default=False,
        version_strategies=(
            VersionDetectionStrategy.SHAPE_INFERENCE,
            VersionDetectionStrategy.CATALOG_OBSERVATION,
        ),
        discovery=(
            DiscoverySpec(
                store="codex.state_db",
                adapter_id="codex.state_sqlite.v1",
                data_version="codex.state.sqlite.v5",
                path_kind="sqlite_db",
                source_kind="sqlite",
                root_key="codex_sqlite",
                files=("state_5.sqlite",),
            ),
        ),
    ),
    StoreDescriptor(
        agent="codex",
        store_id="codex.logs_db",
        role=StoreRole.APP_STATE,
        format=StoreFormat.SQLITE,
        path_pattern="${CODEX_SQLITE_HOME or ${CODEX_HOME or ${HOME}/.codex}}/logs_2.sqlite",
        env_overrides=("CODEX_HOME", "CODEX_SQLITE_HOME"),
        platform_variants={"win32": "%USERPROFILE%/.codex/logs_2.sqlite"},
        observed_version=_CODEX_OBSERVED_VERSION,
        observed_at=_CODEX_OBSERVED_AT,
        upstream_ref="github.com/openai/codex@3fb81667/codex-rs/state/src/lib.rs#L92",
        schema_notes=(
            "Codex logs DB (`LOGS_DB_FILENAME` in `codex-rs/state/src/lib.rs`). "
            "The `_N.sqlite` files at the Codex root (`logs_2.sqlite`, "
            "`state_5.sqlite`) belong to the Codex CLI, not Cursor."
        ),
        coverage=StoreCoverage.CATALOG_ONLY,
        search_by_default=False,
        version_strategies=(
            VersionDetectionStrategy.SHAPE_INFERENCE,
            VersionDetectionStrategy.CATALOG_OBSERVATION,
        ),
        discovery=(
            DiscoverySpec(
                store="codex.logs_db",
                adapter_id="codex.logs_sqlite.v1",
                data_version="codex.logs.sqlite.v2",
                path_kind="sqlite_db",
                source_kind="sqlite",
                root_key="codex_sqlite",
                files=("logs_2.sqlite",),
            ),
        ),
    ),
    StoreDescriptor(
        agent="codex",
        store_id="codex.memories_db",
        role=StoreRole.PERSISTENT_MEMORY,
        format=StoreFormat.SQLITE,
        path_pattern="${CODEX_SQLITE_HOME or ${CODEX_HOME or ${HOME}/.codex}}/memories_1.sqlite",
        env_overrides=("CODEX_HOME", "CODEX_SQLITE_HOME"),
        platform_variants={"win32": "%USERPROFILE%/.codex/memories_1.sqlite"},
        observed_version=_CODEX_OBSERVED_VERSION,
        observed_at=_CODEX_OBSERVED_AT,
        schema_notes=(
            "SQLite memory pipeline state. Observed tables include `stage1_outputs` "
            "with raw memory, rollout summary, slug, usage, and selection columns."
        ),
        coverage=StoreCoverage.INSPECTABLE,
        search_by_default=False,
        version_strategies=(
            VersionDetectionStrategy.SHAPE_INFERENCE,
            VersionDetectionStrategy.CATALOG_OBSERVATION,
        ),
        discovery=(
            DiscoverySpec(
                store="codex.memories_db",
                adapter_id="codex.memories_sqlite.v1",
                data_version="codex.memories.sqlite.v1",
                path_kind="sqlite_db",
                source_kind="sqlite",
                root_key="codex_sqlite",
                files=("memories_1.sqlite",),
            ),
        ),
    ),
    StoreDescriptor(
        agent="codex",
        store_id="codex.thread_history_db",
        role=StoreRole.PRIMARY_CHAT,
        format=StoreFormat.SQLITE,
        path_pattern=(
            "${CODEX_SQLITE_HOME or ${CODEX_HOME or ${HOME}/.codex}}/thread_history_1.sqlite"
        ),
        env_overrides=("CODEX_HOME", "CODEX_SQLITE_HOME"),
        platform_variants={"win32": "%USERPROFILE%/.codex/thread_history_1.sqlite"},
        observed_version=_CODEX_OBSERVED_VERSION,
        observed_at=_CODEX_OBSERVED_AT,
        schema_notes=(
            "SQLite projection of the rollout transcript. `thread_items(thread_id, "
            "turn_id, item_id, rollout_ordinal, created_at_ms, item_json, item_type, "
            "updated_at_ordinal)` carries the turn payload, with a partial index "
            "`idx_thread_items_user_messages` on `item_type = 'userMessage'`. "
            "`thread_turns` adds `first_user_item_id`, `final_agent_item_id`, and "
            "`rollout_byte_offset`. Documented, not searched: the same turns are "
            "already read from `codex.sessions`, so parsing both would double every "
            "hit. The byte offset makes this the index a targeted route would use."
        ),
        distinguishes_from=("codex.sessions",),
        coverage=StoreCoverage.CATALOG_ONLY,
        search_by_default=False,
        version_strategies=(
            VersionDetectionStrategy.SHAPE_INFERENCE,
            VersionDetectionStrategy.CATALOG_OBSERVATION,
        ),
    ),
    StoreDescriptor(
        agent="codex",
        store_id="codex.queue_db",
        role=StoreRole.APP_STATE,
        format=StoreFormat.SQLITE,
        path_pattern="${CODEX_SQLITE_HOME or ${CODEX_HOME or ${HOME}/.codex}}/queue_1.sqlite",
        env_overrides=("CODEX_HOME", "CODEX_SQLITE_HOME"),
        platform_variants={"win32": "%USERPROFILE%/.codex/queue_1.sqlite"},
        observed_version=_CODEX_OBSERVED_VERSION,
        observed_at=_CODEX_OBSERVED_AT,
        schema_notes=(
            "Pending user turns not yet sent. `queued_items(id, thread_id, "
            "payload_json, queue_order, created_at_ms, updated_at_ms)` with a unique "
            "index on `(thread_id, queue_order)`. `payload_json` holds prompt text, "
            "so the store is prompt-bearing, but a queued turn is one the user has "
            "not committed to; it is documented rather than searched."
        ),
        coverage=StoreCoverage.CATALOG_ONLY,
        search_by_default=False,
        version_strategies=(
            VersionDetectionStrategy.SHAPE_INFERENCE,
            VersionDetectionStrategy.CATALOG_OBSERVATION,
        ),
    ),
    StoreDescriptor(
        agent="codex",
        store_id="codex.attachments",
        role=StoreRole.SUPPLEMENTARY_CHAT,
        format=StoreFormat.TEXT,
        path_pattern=("${CODEX_HOME or ${HOME}/.codex}/attachments/<attachment_uuid>/<file>"),
        env_overrides=("CODEX_HOME",),
        platform_variants={"win32": "%USERPROFILE%/.codex/attachments/<attachment_uuid>/<file>"},
        observed_version=_CODEX_OBSERVED_VERSION,
        observed_at=_CODEX_OBSERVED_AT,
        schema_notes=(
            "Pasted text and goal text kept out of the turn, one directory per "
            "attachment id: `Pasted text.txt`, `pasted-text.txt`, "
            "`pasted-text-<n>.txt`, `goal-objective.md`, and `image-<n>.png`, with "
            "a top-level `pasted-text-attachments.json` manifest (`attachmentPaths`, "
            "`pendingRemovalPaths`, `textExcerptsByPath`). The directory name is "
            "an attachment id, not a thread id, so an attachment does not name the "
            "session that used it. Parity with `cursor-cli.uploads`."
        ),
        coverage=StoreCoverage.INSPECTABLE,
        search_by_default=False,
        search_notes=(
            "Opt-in: each `.txt` or `.md` attachment becomes one record. Images "
            "are skipped, and the manifest is not read, since its excerpts "
            "repeat the files."
        ),
        version_strategies=(VersionDetectionStrategy.CATALOG_OBSERVATION,),
        discovery=tuple(
            DiscoverySpec(
                store="codex.attachments",
                adapter_id="codex.attachments_text.v1",
                data_version="codex.attachments.text.v1",
                path_kind="store_file",
                source_kind="text",
                home_subpath=("attachments",),
                glob=glob,
            )
            for glob in ("*.txt", "*.md")
        ),
    ),
    StoreDescriptor(
        agent="codex",
        store_id="codex.editor_drafts",
        role=StoreRole.APP_STATE,
        format=StoreFormat.TEXT,
        path_pattern="${CODEX_HOME or ${HOME}/.codex}/editor/.tmp<random>.md",
        env_overrides=("CODEX_HOME",),
        observed_version=_CODEX_OBSERVED_VERSION,
        observed_at=_CODEX_OBSERVED_AT,
        upstream_ref=("github.com/openai/codex@6c59264b/codex-rs/tui/src/external_editor.rs#L119"),
        schema_notes=(
            "The Markdown file the TUI hands to your external editor, seeded with "
            "the composer's text. Codex deletes it once the editor exits, so a file "
            "that remains holds a draft from an edit that never returned."
        ),
        distinguishes_from=("codex.history",),
        coverage=StoreCoverage.CATALOG_ONLY,
        search_by_default=False,
        version_strategies=(VersionDetectionStrategy.CATALOG_OBSERVATION,),
    ),
    StoreDescriptor(
        agent="codex",
        store_id="codex.goals_db",
        role=StoreRole.PLAN,
        format=StoreFormat.SQLITE,
        path_pattern="${CODEX_SQLITE_HOME or ${CODEX_HOME or ${HOME}/.codex}}/goals_1.sqlite",
        env_overrides=("CODEX_HOME", "CODEX_SQLITE_HOME"),
        platform_variants={"win32": "%USERPROFILE%/.codex/goals_1.sqlite"},
        observed_version=_CODEX_OBSERVED_VERSION,
        observed_at=_CODEX_OBSERVED_AT,
        schema_notes=(
            "SQLite goal tracker with `thread_goals(objective, status, "
            "token_budget, tokens_used, time_used_seconds, created_at_ms, "
            "updated_at_ms)`."
        ),
        coverage=StoreCoverage.INSPECTABLE,
        search_by_default=False,
        version_strategies=(
            VersionDetectionStrategy.SHAPE_INFERENCE,
            VersionDetectionStrategy.CATALOG_OBSERVATION,
        ),
        discovery=(
            DiscoverySpec(
                store="codex.goals_db",
                adapter_id="codex.goals_sqlite.v1",
                data_version="codex.goals.sqlite.v1",
                path_kind="sqlite_db",
                source_kind="sqlite",
                root_key="codex_sqlite",
                files=("goals_1.sqlite",),
            ),
        ),
    ),
    StoreDescriptor(
        agent="codex",
        store_id="codex.external_agent_imports",
        role=StoreRole.APP_STATE,
        format=StoreFormat.JSON_OBJECT,
        path_pattern="${CODEX_HOME or ${HOME}/.codex}/external_agent_session_imports.json",
        env_overrides=("CODEX_HOME",),
        observed_version=_CODEX_OBSERVED_VERSION,
        observed_at=_CODEX_OBSERVED_AT,
        upstream_ref="github.com/openai/codex@3fb81667/codex-rs/external-agent-sessions/src/ledger.rs",
        schema_notes=(
            "Import ledger with `records` carrying source path, content hash, "
            "imported thread id, and import timestamp."
        ),
        coverage=StoreCoverage.CATALOG_ONLY,
        search_by_default=False,
        version_strategies=(
            VersionDetectionStrategy.SHAPE_INFERENCE,
            VersionDetectionStrategy.CATALOG_OBSERVATION,
        ),
        discovery=(
            DiscoverySpec(
                store="codex.external_agent_imports",
                adapter_id="codex.external_imports_json.v1",
                data_version="codex.external_imports.json.v1",
                path_kind="store_file",
                source_kind="json",
                files=("external_agent_session_imports.json",),
            ),
        ),
    ),
    StoreDescriptor(
        agent="codex",
        store_id="codex.instructions",
        role=StoreRole.INSTRUCTION,
        format=StoreFormat.TEXT,
        path_pattern="${CODEX_HOME or ${HOME}/.codex}/instructions.md",
        env_overrides=("CODEX_HOME",),
        observed_version=_CODEX_OBSERVED_VERSION,
        observed_at=_CODEX_OBSERVED_AT,
        schema_notes="User-level Codex instructions loaded into new sessions.",
        coverage=StoreCoverage.INSPECTABLE,
        search_by_default=False,
        discovery=(
            DiscoverySpec(
                store="codex.instructions",
                adapter_id="codex.instructions_text.v1",
                path_kind="store_file",
                source_kind="text",
                files=("instructions.md",),
            ),
        ),
    ),
    StoreDescriptor(
        agent="codex",
        store_id="codex.memories",
        role=StoreRole.PERSISTENT_MEMORY,
        format=StoreFormat.MARKDOWN_FRONTMATTER,
        path_pattern="${CODEX_HOME or ${HOME}/.codex}/memories/",
        env_overrides=("CODEX_HOME",),
        platform_variants={"win32": "%USERPROFILE%/.codex/memories/"},
        observed_version=_CODEX_OBSERVED_VERSION,
        observed_at=_CODEX_OBSERVED_AT,
        schema_notes=(
            "Persistent memory workspace, kept as a git repository: `MEMORY.md`, "
            "`memory_summary.md`, `raw_memories.md`, `rollout_summaries/*.md`, and "
            "skill memory folders. Model-written summaries, not typed prompts."
        ),
        coverage=StoreCoverage.INSPECTABLE,
        search_by_default=False,
        version_strategies=(
            VersionDetectionStrategy.SHAPE_INFERENCE,
            VersionDetectionStrategy.CATALOG_OBSERVATION,
        ),
        discovery=(
            DiscoverySpec(
                store="codex.memories",
                adapter_id="codex.memories_text.v1",
                data_version="codex.memories.markdown.v1",
                path_kind="store_file",
                source_kind="text",
                home_subpath=("memories",),
                glob="*.md",
                path_parts_excluded=(".git",),
            ),
        ),
    ),
    StoreDescriptor(
        agent="codex",
        store_id="codex.memories_v2",
        role=StoreRole.PERSISTENT_MEMORY,
        format=StoreFormat.MARKDOWN_FRONTMATTER,
        path_pattern="${CODEX_HOME or ${HOME}/.codex}/memories_v2/",
        env_overrides=("CODEX_HOME",),
        platform_variants={"win32": "%USERPROFILE%/.codex/memories_v2/"},
        observed_version=_CODEX_OBSERVED_VERSION,
        observed_at=_CODEX_OBSERVED_AT,
        schema_notes=(
            "Second-generation memory workspace, the directory Codex maps "
            "`MemoryVersion::V2` to (codex-rs/protocol/src/memory_version.rs at "
            "rust-v0.169.0): a git repository with `memory_summary.md` and "
            "`rollout_summaries/*.md`, the same Markdown shape as `codex.memories`."
        ),
        distinguishes_from=("codex.memories",),
        coverage=StoreCoverage.INSPECTABLE,
        search_by_default=False,
        version_strategies=(
            VersionDetectionStrategy.SHAPE_INFERENCE,
            VersionDetectionStrategy.CATALOG_OBSERVATION,
        ),
        discovery=(
            DiscoverySpec(
                store="codex.memories_v2",
                adapter_id="codex.memories_text.v1",
                data_version="codex.memories.markdown.v1",
                path_kind="store_file",
                source_kind="text",
                home_subpath=("memories_v2",),
                glob="*.md",
                path_parts_excluded=(".git",),
            ),
        ),
    ),
    StoreDescriptor(
        agent="codex",
        store_id="codex.config",
        role=StoreRole.APP_STATE,
        format=StoreFormat.TEXT,
        path_pattern="${CODEX_HOME or ${HOME}/.codex}/{config.toml,*.toml}",
        env_overrides=("CODEX_HOME",),
        observed_version=_CODEX_OBSERVED_VERSION,
        observed_at=_CODEX_OBSERVED_AT,
        schema_notes=(
            "Codex TOML configuration, including optional `sqlite_home`. "
            "It can affect discovery roots but is not prompt history."
        ),
        coverage=StoreCoverage.CATALOG_ONLY,
        search_by_default=False,
        discovery=(
            DiscoverySpec(
                store="codex.config",
                adapter_id="codex.config_toml.v1",
                data_version="codex.config.toml.v1",
                path_kind="store_file",
                source_kind="text",
                files=("config.toml",),
            ),
            DiscoverySpec(
                store="codex.config",
                adapter_id="codex.config_toml.v1",
                data_version="codex.managed_config.toml.v1",
                path_kind="store_file",
                source_kind="text",
                files=("managed_config.toml",),
            ),
            DiscoverySpec(
                store="codex.config",
                adapter_id="codex.config_toml.v1",
                data_version="codex.environments.toml.v1",
                path_kind="store_file",
                source_kind="text",
                files=("environments.toml",),
            ),
        ),
    ),
    StoreDescriptor(
        agent="codex",
        store_id="codex.config_backups",
        role=StoreRole.APP_STATE,
        format=StoreFormat.TEXT,
        path_pattern="${CODEX_HOME or ${HOME}/.codex}/{config.toml.bak*,config.toml.backup-*}",
        env_overrides=("CODEX_HOME",),
        observed_version=_CODEX_OBSERVED_VERSION,
        observed_at=_CODEX_OBSERVED_AT,
        schema_notes="Historical config backups. Catalogued separately from active config.",
        coverage=StoreCoverage.CATALOG_ONLY,
        search_by_default=False,
        discovery=(
            DiscoverySpec(
                store="codex.config_backups",
                adapter_id="codex.config_backup_toml.v1",
                data_version="codex.config_backup.toml.v1",
                path_kind="store_file",
                source_kind="text",
                glob="config.toml.bak*",
            ),
            DiscoverySpec(
                store="codex.config_backups",
                adapter_id="codex.config_backup_toml.v1",
                data_version="codex.config_backup.toml.v1",
                path_kind="store_file",
                source_kind="text",
                glob="config.toml.backup-*",
            ),
        ),
    ),
    StoreDescriptor(
        agent="codex",
        store_id="codex.auth",
        role=StoreRole.APP_STATE,
        format=StoreFormat.JSON_OBJECT,
        path_pattern="${CODEX_HOME or ${HOME}/.codex}/auth.json",
        env_overrides=("CODEX_HOME",),
        observed_version=_CODEX_OBSERVED_VERSION,
        observed_at=_CODEX_OBSERVED_AT,
        schema_notes="Authentication state. Documented but never enumerated or searched.",
        coverage=StoreCoverage.PRIVATE,
        search_by_default=False,
    ),
    StoreDescriptor(
        agent="codex",
        store_id="codex.installation_id",
        role=StoreRole.APP_STATE,
        format=StoreFormat.TEXT,
        path_pattern="${CODEX_HOME or ${HOME}/.codex}/installation_id",
        env_overrides=("CODEX_HOME",),
        observed_version=_CODEX_OBSERVED_VERSION,
        observed_at=_CODEX_OBSERVED_AT,
        schema_notes="Stable local installation identifier. Documented but never enumerated.",
        coverage=StoreCoverage.PRIVATE,
        search_by_default=False,
    ),
    StoreDescriptor(
        agent="codex",
        store_id="codex.secrets",
        role=StoreRole.APP_STATE,
        format=StoreFormat.OPAQUE,
        path_pattern="${CODEX_HOME or ${HOME}/.codex}/secrets/",
        env_overrides=("CODEX_HOME",),
        observed_version=_CODEX_OBSERVED_VERSION,
        observed_at=_CODEX_OBSERVED_AT,
        schema_notes="Local secret store. Documented but never enumerated or searched.",
        coverage=StoreCoverage.PRIVATE,
        search_by_default=False,
    ),
    StoreDescriptor(
        agent="codex",
        store_id="codex.env",
        role=StoreRole.APP_STATE,
        format=StoreFormat.TEXT,
        path_pattern="${CODEX_HOME or ${HOME}/.codex}/.env",
        env_overrides=("CODEX_HOME",),
        observed_version=_CODEX_OBSERVED_VERSION,
        observed_at=_CODEX_OBSERVED_AT,
        schema_notes="Environment file for local runtime configuration. Private inventory only.",
        coverage=StoreCoverage.PRIVATE,
        search_by_default=False,
    ),
    StoreDescriptor(
        agent="codex",
        store_id="codex.update_check",
        role=StoreRole.APP_STATE,
        format=StoreFormat.JSON_OBJECT,
        path_pattern="${CODEX_HOME or ${HOME}/.codex}/update-check.json",
        env_overrides=("CODEX_HOME",),
        observed_version=_CODEX_OBSERVED_VERSION,
        observed_at=_CODEX_OBSERVED_AT,
        schema_notes="Update-check cache metadata; not prompt history.",
        coverage=StoreCoverage.CATALOG_ONLY,
        search_by_default=False,
        discovery=(
            DiscoverySpec(
                store="codex.update_check",
                adapter_id="codex.app_state_json_summary.v1",
                data_version="codex.update_check.json.v1",
                path_kind="store_file",
                source_kind="json",
                files=("update-check.json",),
            ),
        ),
    ),
    StoreDescriptor(
        agent="codex",
        store_id="codex.version_file",
        role=StoreRole.APP_STATE,
        format=StoreFormat.JSON_OBJECT,
        path_pattern="${CODEX_HOME or ${HOME}/.codex}/version.json",
        env_overrides=("CODEX_HOME",),
        observed_version=_CODEX_OBSERVED_VERSION,
        observed_at=_CODEX_OBSERVED_AT,
        schema_notes="Local app-version cache used as an inventory hint.",
        coverage=StoreCoverage.CATALOG_ONLY,
        search_by_default=False,
        discovery=(
            DiscoverySpec(
                store="codex.version_file",
                adapter_id="codex.app_state_json_summary.v1",
                data_version="codex.version_file.json.v1",
                path_kind="store_file",
                source_kind="json",
                files=("version.json",),
            ),
        ),
    ),
    StoreDescriptor(
        agent="codex",
        store_id="codex.personality_migration",
        role=StoreRole.APP_STATE,
        format=StoreFormat.TEXT,
        path_pattern="${CODEX_HOME or ${HOME}/.codex}/.personality_migration",
        env_overrides=("CODEX_HOME",),
        observed_version=_CODEX_OBSERVED_VERSION,
        observed_at=_CODEX_OBSERVED_AT,
        schema_notes="Migration marker for Codex personality defaults; not prompt history.",
        coverage=StoreCoverage.CATALOG_ONLY,
        search_by_default=False,
        discovery=(
            DiscoverySpec(
                store="codex.personality_migration",
                adapter_id="codex.file_metadata_summary.v1",
                data_version="codex.personality_migration.marker.v1",
                path_kind="store_file",
                source_kind="text",
                files=(".personality_migration",),
            ),
        ),
    ),
    StoreDescriptor(
        agent="codex",
        store_id="codex.model_cache",
        role=StoreRole.CACHE,
        format=StoreFormat.JSON_OBJECT,
        path_pattern="${CODEX_HOME or ${HOME}/.codex}/models_cache.json",
        env_overrides=("CODEX_HOME",),
        observed_version=_CODEX_OBSERVED_VERSION,
        observed_at=_CODEX_OBSERVED_AT,
        schema_notes="Cached model metadata: client version, ETag, fetch time, and models.",
        coverage=StoreCoverage.CATALOG_ONLY,
        search_by_default=False,
        discovery=(
            DiscoverySpec(
                store="codex.model_cache",
                adapter_id="codex.app_state_json_summary.v1",
                data_version="codex.model_cache.json.v1",
                path_kind="store_file",
                source_kind="json",
                files=("models_cache.json",),
            ),
        ),
    ),
    StoreDescriptor(
        agent="codex",
        store_id="codex.internal_storage",
        role=StoreRole.APP_STATE,
        format=StoreFormat.JSON_OBJECT,
        path_pattern="${CODEX_HOME or ${HOME}/.codex}/internal_storage.json",
        env_overrides=("CODEX_HOME",),
        observed_version=_CODEX_OBSERVED_VERSION,
        observed_at=_CODEX_OBSERVED_AT,
        schema_notes="Small app flags and migration markers.",
        coverage=StoreCoverage.CATALOG_ONLY,
        search_by_default=False,
        discovery=(
            DiscoverySpec(
                store="codex.internal_storage",
                adapter_id="codex.app_state_json_summary.v1",
                data_version="codex.internal_storage.json.v1",
                path_kind="store_file",
                source_kind="json",
                files=("internal_storage.json",),
            ),
        ),
    ),
    StoreDescriptor(
        agent="codex",
        store_id="codex.plugins",
        role=StoreRole.INSTRUCTION,
        format=StoreFormat.OPAQUE,
        path_pattern="${CODEX_HOME or ${HOME}/.codex}/plugins/",
        env_overrides=("CODEX_HOME",),
        observed_version=_CODEX_OBSERVED_VERSION,
        observed_at=_CODEX_OBSERVED_AT,
        schema_notes="Installed plugin bundles, commands, skills, and cached metadata.",
        coverage=StoreCoverage.INSPECTABLE,
        search_by_default=False,
        version_strategies=(
            VersionDetectionStrategy.SHAPE_INFERENCE,
            VersionDetectionStrategy.CATALOG_OBSERVATION,
        ),
        discovery=(
            DiscoverySpec(
                store="codex.plugins",
                adapter_id="codex.plugin_manifest_json.v1",
                data_version="codex.plugin_manifest.json.v1",
                path_kind="store_file",
                source_kind="json",
                home_subpath=("plugins",),
                glob="plugin.json",
                path_parts_excluded=(".git",),
            ),
            DiscoverySpec(
                store="codex.plugins",
                adapter_id="codex.plugin_instruction_text.v1",
                data_version="codex.plugin_instruction.markdown.v1",
                path_kind="store_file",
                source_kind="text",
                home_subpath=("plugins",),
                glob="*.md",
                path_parts_required=("commands",),
                path_parts_excluded=(".git",),
            ),
            DiscoverySpec(
                store="codex.plugins",
                adapter_id="codex.plugin_instruction_text.v1",
                data_version="codex.plugin_instruction.markdown.v1",
                path_kind="store_file",
                source_kind="text",
                home_subpath=("plugins",),
                glob="*.md",
                path_parts_required=("agents",),
                path_parts_excluded=(".git",),
            ),
            DiscoverySpec(
                store="codex.plugins",
                adapter_id="codex.plugin_instruction_text.v1",
                data_version="codex.plugin_instruction.markdown.v1",
                path_kind="store_file",
                source_kind="text",
                home_subpath=("plugins",),
                glob="*.md",
                path_parts_required=("skills",),
                path_parts_excluded=(".git",),
            ),
            DiscoverySpec(
                store="codex.plugins",
                adapter_id="codex.plugin_instruction_text.v1",
                data_version="codex.plugin_instruction.markdown.v1",
                path_kind="store_file",
                source_kind="text",
                home_subpath=("plugins",),
                glob="*.md",
                path_parts_required=("custom-skills",),
                path_parts_excluded=(".git",),
            ),
            DiscoverySpec(
                store="codex.plugins",
                adapter_id="codex.plugin_hooks_json.v1",
                data_version="codex.plugin_hooks.json.v1",
                path_kind="store_file",
                source_kind="json",
                home_subpath=("plugins",),
                glob="hooks.json",
                path_parts_required=("hooks",),
                path_parts_excluded=(".git",),
            ),
        ),
    ),
    StoreDescriptor(
        agent="codex",
        store_id="codex.plugin_marketplace",
        role=StoreRole.APP_STATE,
        format=StoreFormat.JSON_OBJECT,
        path_pattern="${CODEX_HOME or ${HOME}/.codex}/plugins/**/marketplace.json",
        env_overrides=("CODEX_HOME",),
        observed_version=_CODEX_OBSERVED_VERSION,
        observed_at=_CODEX_OBSERVED_AT,
        schema_notes=(
            "Plugin marketplace metadata for installed or project-local plugin roots. "
            "Summarized structurally, not searched as prompt history."
        ),
        coverage=StoreCoverage.INSPECTABLE,
        search_by_default=False,
        version_strategies=(
            VersionDetectionStrategy.SHAPE_INFERENCE,
            VersionDetectionStrategy.CATALOG_OBSERVATION,
        ),
        discovery=(
            DiscoverySpec(
                store="codex.plugin_marketplace",
                adapter_id="codex.plugin_marketplace_json.v1",
                data_version="codex.plugin_marketplace.json.v1",
                path_kind="store_file",
                source_kind="json",
                home_subpath=("plugins",),
                glob="marketplace.json",
                path_parts_excluded=(".git",),
            ),
        ),
    ),
    StoreDescriptor(
        agent="codex",
        store_id="codex.skills",
        role=StoreRole.INSTRUCTION,
        format=StoreFormat.TEXT,
        path_pattern="${CODEX_HOME or ${HOME}/.codex}/skills/",
        env_overrides=("CODEX_HOME",),
        observed_version=_CODEX_OBSERVED_VERSION,
        observed_at=_CODEX_OBSERVED_AT,
        schema_notes="User-level Codex skill instructions.",
        coverage=StoreCoverage.INSPECTABLE,
        search_by_default=False,
        version_strategies=(
            VersionDetectionStrategy.SHAPE_INFERENCE,
            VersionDetectionStrategy.CATALOG_OBSERVATION,
        ),
        discovery=(
            DiscoverySpec(
                store="codex.skills",
                adapter_id="codex.skills_text.v1",
                data_version="codex.skills.markdown.v1",
                path_kind="store_file",
                source_kind="text",
                home_subpath=("skills",),
                glob="*.md",
                path_parts_excluded=(".git",),
            ),
        ),
    ),
    StoreDescriptor(
        agent="codex",
        store_id="codex.rules",
        role=StoreRole.INSTRUCTION,
        format=StoreFormat.TEXT,
        path_pattern="${CODEX_HOME or ${HOME}/.codex}/rules/",
        env_overrides=("CODEX_HOME",),
        observed_version=_CODEX_OBSERVED_VERSION,
        observed_at=_CODEX_OBSERVED_AT,
        schema_notes="User-defined rule files that can affect agent behavior.",
        coverage=StoreCoverage.INSPECTABLE,
        search_by_default=False,
        version_strategies=(
            VersionDetectionStrategy.SHAPE_INFERENCE,
            VersionDetectionStrategy.CATALOG_OBSERVATION,
        ),
        discovery=(
            DiscoverySpec(
                store="codex.rules",
                adapter_id="codex.rules_text.v1",
                data_version="codex.rules.text.v1",
                path_kind="store_file",
                source_kind="text",
                home_subpath=("rules",),
                glob="*.rules",
                path_parts_excluded=(".git",),
            ),
            DiscoverySpec(
                store="codex.rules",
                adapter_id="codex.rules_text.v1",
                data_version="codex.rules.markdown.v1",
                path_kind="store_file",
                source_kind="text",
                home_subpath=("rules",),
                glob="*.md",
                path_parts_excluded=(".git",),
            ),
        ),
    ),
    StoreDescriptor(
        agent="codex",
        store_id="codex.hooks",
        role=StoreRole.APP_STATE,
        format=StoreFormat.JSON_OBJECT,
        path_pattern=(
            "${CODEX_HOME or ${HOME}/.codex}/hooks.json and "
            "${HOME}/<known_project_root>/.codex/hooks.json"
        ),
        env_overrides=("CODEX_HOME",),
        observed_version=_CODEX_OBSERVED_VERSION,
        observed_at=_CODEX_OBSERVED_AT,
        schema_notes=(
            "Hook configuration JSON. User/project hook shape is summarized without "
            "raw command values."
        ),
        coverage=StoreCoverage.CATALOG_ONLY,
        search_by_default=False,
        version_strategies=(
            VersionDetectionStrategy.SHAPE_INFERENCE,
            VersionDetectionStrategy.CATALOG_OBSERVATION,
        ),
        discovery=(
            DiscoverySpec(
                store="codex.hooks",
                adapter_id="codex.hooks_json.v1",
                data_version="codex.hooks.json.v1",
                path_kind="store_file",
                source_kind="json",
                files=("hooks.json",),
            ),
            DiscoverySpec(
                store="codex.hooks",
                adapter_id="codex.hooks_json.v1",
                data_version="codex.project_hooks.json.v1",
                path_kind="store_file",
                source_kind="json",
                root_key="codex_project",
                home_subpath=(".codex",),
                files=("hooks.json",),
            ),
        ),
    ),
    StoreDescriptor(
        agent="codex",
        store_id="codex.project_config",
        role=StoreRole.APP_STATE,
        format=StoreFormat.TEXT,
        path_pattern="${HOME}/<known_project_root>/.codex/config.toml",
        env_overrides=("CODEX_HOME",),
        observed_version=_CODEX_OBSERVED_VERSION,
        observed_at=_CODEX_OBSERVED_AT,
        schema_notes=(
            "Project-local Codex configuration discovered only from roots already "
            "referenced by local Codex sessions."
        ),
        coverage=StoreCoverage.CATALOG_ONLY,
        search_by_default=False,
        version_strategies=(
            VersionDetectionStrategy.SHAPE_INFERENCE,
            VersionDetectionStrategy.CATALOG_OBSERVATION,
        ),
        discovery=(
            DiscoverySpec(
                store="codex.project_config",
                adapter_id="codex.project_config_toml.v1",
                data_version="codex.project_config.toml.v1",
                path_kind="store_file",
                source_kind="text",
                root_key="codex_project",
                home_subpath=(".codex",),
                files=("config.toml",),
            ),
        ),
    ),
    StoreDescriptor(
        agent="codex",
        store_id="codex.project_skills",
        role=StoreRole.INSTRUCTION,
        format=StoreFormat.TEXT,
        path_pattern="${HOME}/<known_project_root>/.codex/skills/",
        env_overrides=("CODEX_HOME",),
        observed_version=_CODEX_OBSERVED_VERSION,
        observed_at=_CODEX_OBSERVED_AT,
        schema_notes=(
            "Project-local Codex skill Markdown from known project roots. Kept "
            "non-default because project instructions are broader than chat history."
        ),
        coverage=StoreCoverage.INSPECTABLE,
        search_by_default=False,
        version_strategies=(
            VersionDetectionStrategy.SHAPE_INFERENCE,
            VersionDetectionStrategy.CATALOG_OBSERVATION,
        ),
        discovery=(
            DiscoverySpec(
                store="codex.project_skills",
                adapter_id="codex.project_skill_text.v1",
                data_version="codex.project_skills.markdown.v1",
                path_kind="store_file",
                source_kind="text",
                root_key="codex_project",
                home_subpath=(".codex", "skills"),
                glob="*.md",
                path_parts_excluded=(".git",),
            ),
        ),
    ),
    StoreDescriptor(
        agent="codex",
        store_id="codex.policy",
        role=StoreRole.APP_STATE,
        format=StoreFormat.OPAQUE,
        path_pattern="${CODEX_HOME or ${HOME}/.codex}/policy/",
        env_overrides=("CODEX_HOME",),
        observed_version=_CODEX_OBSERVED_VERSION,
        observed_at=_CODEX_OBSERVED_AT,
        schema_notes="Policy state and downloaded policy metadata.",
        coverage=StoreCoverage.PRIVATE,
        search_by_default=False,
    ),
    StoreDescriptor(
        agent="codex",
        store_id="codex.runtime_cache",
        role=StoreRole.CACHE,
        format=StoreFormat.OPAQUE,
        path_pattern="${CODEX_HOME or ${HOME}/.codex}/{cache,tmp,.tmp,sqlite}/",
        env_overrides=("CODEX_HOME",),
        observed_version=_CODEX_OBSERVED_VERSION,
        observed_at=_CODEX_OBSERVED_AT,
        schema_notes=(
            "Runtime cache and temporary files. The `sqlite/` subdir is a "
            "nested/alternate SQLite home (a candidate `CODEX_SQLITE_HOME` / "
            "config `sqlite_home` target) holding full same-schema DB copies, "
            "not `-wal`/`-shm` sidecars — those belong to codex.sqlite_sidecars."
        ),
        coverage=StoreCoverage.CATALOG_ONLY,
        search_by_default=False,
    ),
    StoreDescriptor(
        agent="codex",
        store_id="codex.arg0_runtime",
        role=StoreRole.APP_STATE,
        format=StoreFormat.JSON_OBJECT,
        path_pattern="${CODEX_HOME or ${HOME}/.codex}/tmp/arg0/",
        env_overrides=("CODEX_HOME",),
        observed_version=_CODEX_OBSERVED_VERSION,
        observed_at=_CODEX_OBSERVED_AT,
        schema_notes="Arg0 runtime coordination state, summarized without raw values.",
        coverage=StoreCoverage.CATALOG_ONLY,
        search_by_default=False,
        discovery=(
            DiscoverySpec(
                store="codex.arg0_runtime",
                adapter_id="codex.app_state_json_summary.v1",
                data_version="codex.arg0_runtime.json.v1",
                path_kind="store_file",
                source_kind="json",
                home_subpath=("tmp", "arg0"),
                glob="*.json",
            ),
        ),
    ),
    StoreDescriptor(
        agent="codex",
        store_id="codex.sqlite_sidecars",
        role=StoreRole.CACHE,
        format=StoreFormat.OPAQUE,
        path_pattern="${CODEX_SQLITE_HOME or ${CODEX_HOME or ${HOME}/.codex}}/*.sqlite-{wal,shm}",
        env_overrides=("CODEX_HOME", "CODEX_SQLITE_HOME"),
        observed_version=_CODEX_OBSERVED_VERSION,
        observed_at=_CODEX_OBSERVED_AT,
        schema_notes="SQLite WAL/SHM sidecars for Codex databases.",
        coverage=StoreCoverage.CATALOG_ONLY,
        search_by_default=False,
    ),
    StoreDescriptor(
        agent="codex",
        store_id="codex.log_files",
        role=StoreRole.APP_STATE,
        format=StoreFormat.TEXT,
        path_pattern="${CODEX_HOME or ${HOME}/.codex}/log/",
        env_overrides=("CODEX_HOME",),
        observed_version=_CODEX_OBSERVED_VERSION,
        observed_at=_CODEX_OBSERVED_AT,
        schema_notes=(
            "Runtime log files. Search the structured logs DB only by explicit inspection."
        ),
        coverage=StoreCoverage.CATALOG_ONLY,
        search_by_default=False,
        discovery=(
            DiscoverySpec(
                store="codex.log_files",
                adapter_id="codex.file_metadata_summary.v1",
                data_version="codex.log_file.text.v1",
                path_kind="store_file",
                source_kind="text",
                home_subpath=("log",),
                glob="*",
            ),
        ),
    ),
    StoreDescriptor(
        agent="codex",
        store_id="codex.process_manager",
        role=StoreRole.APP_STATE,
        format=StoreFormat.JSON_OBJECT,
        path_pattern="${CODEX_HOME or ${HOME}/.codex}/process_manager/",
        env_overrides=("CODEX_HOME",),
        observed_version=_CODEX_OBSERVED_VERSION,
        observed_at=_CODEX_OBSERVED_AT,
        schema_notes="Process-manager state for background jobs.",
        coverage=StoreCoverage.CATALOG_ONLY,
        search_by_default=False,
        discovery=(
            DiscoverySpec(
                store="codex.process_manager",
                adapter_id="codex.app_state_json_summary.v1",
                data_version="codex.process_manager.json.v1",
                path_kind="store_file",
                source_kind="json",
                home_subpath=("process_manager",),
                glob="*.json",
            ),
        ),
    ),
    StoreDescriptor(
        agent="codex",
        store_id="codex.shell_snapshots",
        role=StoreRole.APP_STATE,
        format=StoreFormat.OPAQUE,
        path_pattern="${CODEX_HOME or ${HOME}/.codex}/shell_snapshots/",
        env_overrides=("CODEX_HOME",),
        observed_version=_CODEX_OBSERVED_VERSION,
        observed_at=_CODEX_OBSERVED_AT,
        schema_notes="Shell/runtime snapshots, not prompt history.",
        coverage=StoreCoverage.CATALOG_ONLY,
        search_by_default=False,
        discovery=(
            DiscoverySpec(
                store="codex.shell_snapshots",
                adapter_id="codex.file_metadata_summary.v1",
                data_version="codex.shell_snapshot.text.v1",
                path_kind="store_file",
                source_kind="text",
                home_subpath=("shell_snapshots",),
                glob="*.sh",
            ),
        ),
    ),
    StoreDescriptor(
        agent="codex",
        store_id="codex.tui_thread_capabilities",
        role=StoreRole.APP_STATE,
        format=StoreFormat.OPAQUE,
        path_pattern=(
            "${CODEX_HOME or ${HOME}/.codex}/tui-thread-reference-capabilities/<thread_id>"
        ),
        env_overrides=("CODEX_HOME",),
        observed_version=_CODEX_OBSERVED_VERSION,
        observed_at=_CODEX_OBSERVED_AT,
        schema_notes=(
            "Empty marker files, one per thread and named by its id. The name is the only content."
        ),
        coverage=StoreCoverage.CATALOG_ONLY,
        search_by_default=False,
    ),
    StoreDescriptor(
        agent="codex",
        store_id="codex.sessions_zst",
        role=StoreRole.PRIMARY_CHAT,
        format=StoreFormat.OPAQUE,
        path_pattern=(
            "${CODEX_HOME or ${HOME}/.codex}/sessions/YYYY/MM/DD/"
            "rollout-YYYY-MM-DDThh-mm-ss-<uuid>.jsonl.zst"
        ),
        env_overrides=("CODEX_HOME",),
        platform_variants={
            "win32": (
                "%USERPROFILE%/.codex/sessions/YYYY/MM/DD/rollout-YYYY-MM-DDThh-mm-ss-<uuid>.jsonl.zst"
            ),
        },
        observed_version=_CODEX_OBSERVED_VERSION,
        observed_at=_CODEX_OBSERVED_AT,
        upstream_ref="github.com/openai/codex@6aaac694/codex-rs/rollout/src/compression.rs#L371",
        schema_notes=(
            "The `codex.sessions` rollout, compressed in place: the same "
            "`RolloutItem` lines in one zstd frame, with the extension "
            "`.jsonl.zst`. Codex writes it only while its "
            "`local_thread_store_compression` feature is on (under development and "
            "off by default since 0.137.0), for rollouts last written at least seven "
            "days ago. With the feature on here, 9,420 files were compressed and 170 "
            "still plain `.jsonl`, and the `codex.sessions` source count fell from "
            "6,256 (0.147.0) to 2,782 (0.154.0) to 397 (0.164.0). agentgrep discovers "
            "`*.jsonl` only, so these threads are not searched."
        ),
        distinguishes_from=("codex.sessions",),
        coverage=StoreCoverage.CATALOG_ONLY,
        search_by_default=False,
    ),
    StoreDescriptor(
        agent="codex",
        store_id="codex.hook_trust",
        role=StoreRole.APP_STATE,
        format=StoreFormat.TEXT,
        path_pattern="${CODEX_HOME or ${HOME}/.codex}/.hook-trust/<hook_hash>",
        env_overrides=("CODEX_HOME",),
        observed_version=_CODEX_OBSERVED_VERSION,
        observed_at=_CODEX_OBSERVED_AT,
        schema_notes=(
            "One file per trusted hook, named by its hash and holding a `sha256:` digest. Not "
            "conversation content."
        ),
        coverage=StoreCoverage.CATALOG_ONLY,
        search_by_default=False,
    ),
    StoreDescriptor(
        agent="codex",
        store_id="codex.app_server_control",
        role=StoreRole.APP_STATE,
        format=StoreFormat.OPAQUE,
        path_pattern="${CODEX_HOME or ${HOME}/.codex}/app-server-control/",
        env_overrides=("CODEX_HOME",),
        observed_version=_CODEX_OBSERVED_VERSION,
        observed_at=_CODEX_OBSERVED_AT,
        schema_notes=(
            "The app server's control socket and startup lock. Runtime state, not conversation "
            "content."
        ),
        coverage=StoreCoverage.CATALOG_ONLY,
        search_by_default=False,
    ),
    StoreDescriptor(
        agent="codex",
        store_id="codex.app_server_daemon",
        role=StoreRole.APP_STATE,
        format=StoreFormat.OPAQUE,
        path_pattern="${CODEX_HOME or ${HOME}/.codex}/app-server-daemon/",
        env_overrides=("CODEX_HOME",),
        observed_version=_CODEX_OBSERVED_VERSION,
        observed_at=_CODEX_OBSERVED_AT,
        schema_notes=(
            "Process files for the app-server daemon and its updater: pid files, lock files, a "
            "socket, and `.stderr.log` files with `.previous` copies. Runtime state, not "
            "conversation content."
        ),
        coverage=StoreCoverage.CATALOG_ONLY,
        search_by_default=False,
    ),
    StoreDescriptor(
        agent="codex",
        store_id="codex.packages",
        role=StoreRole.CACHE,
        format=StoreFormat.OPAQUE,
        path_pattern="${CODEX_HOME or ${HOME}/.codex}/packages/app-server-daemon/",
        env_overrides=("CODEX_HOME",),
        observed_version=_CODEX_OBSERVED_VERSION,
        observed_at=_CODEX_OBSERVED_AT,
        schema_notes=(
            "Installed app-server releases, one `releases/<version>-<target triple>` directory "
            "each, with `current`, `auto-update-version`, `selection-history`, and `install.lock`. "
            "Program files, not conversation content."
        ),
        coverage=StoreCoverage.CATALOG_ONLY,
        search_by_default=False,
    ),
    StoreDescriptor(
        agent="codex",
        store_id="codex.backups",
        role=StoreRole.APP_STATE,
        format=StoreFormat.OPAQUE,
        path_pattern="${CODEX_HOME or ${HOME}/.codex}/backups/<run>/",
        env_overrides=("CODEX_HOME",),
        observed_version=_CODEX_OBSERVED_VERSION,
        observed_at=_CODEX_OBSERVED_AT,
        schema_notes=(
            "A directory per install or reinstall run, holding `config.toml` copies and JSON "
            "reports of what the run saw. The config copies can carry MCP server `env` values. "
            "Catalogued apart from `codex.config_backups`, which is the loose `config.toml.bak*` "
            "files."
        ),
        distinguishes_from=("codex.config_backups",),
        coverage=StoreCoverage.CATALOG_ONLY,
        search_by_default=False,
    ),
    StoreDescriptor(
        agent="codex",
        store_id="codex.mention_usage",
        role=StoreRole.APP_STATE,
        format=StoreFormat.JSON_ARRAY,
        path_pattern="${CODEX_HOME or ${HOME}/.codex}/mention_usage.json",
        env_overrides=("CODEX_HOME",),
        observed_version=_CODEX_OBSERVED_VERSION,
        observed_at=_CODEX_OBSERVED_AT,
        schema_notes="A JSON array of strings. Usage state, not conversation content.",
        coverage=StoreCoverage.CATALOG_ONLY,
        search_by_default=False,
    ),
    StoreDescriptor(
        agent="codex",
        store_id="codex.tui_luna_reserve",
        role=StoreRole.APP_STATE,
        format=StoreFormat.JSON_OBJECT,
        path_pattern="${CODEX_HOME or ${HOME}/.codex}/tui-luna-reserve/<thread_id>.json",
        env_overrides=("CODEX_HOME",),
        observed_version=_CODEX_OBSERVED_VERSION,
        observed_at=_CODEX_OBSERVED_AT,
        schema_notes=(
            "One small object per thread with `account_id`, `effort`, and `model`. `model` is a "
            "slug, so a thread's model could be read here; agentgrep reads it from `turn_context` "
            "instead."
        ),
        coverage=StoreCoverage.CATALOG_ONLY,
        search_by_default=False,
    ),
    StoreDescriptor(
        agent="codex",
        store_id="codex.worktrees",
        role=StoreRole.SOURCE_TREE,
        format=StoreFormat.OPAQUE,
        path_pattern="${CODEX_HOME or ${HOME}/.codex}/worktrees/<id>/<repo>/",
        env_overrides=("CODEX_HOME",),
        observed_version=_CODEX_OBSERVED_VERSION,
        observed_at=_CODEX_OBSERVED_AT,
        schema_notes=(
            "Git worktrees Codex creates for its threads: a short directory, then a full checkout "
            "named after the repository. Source code, not history; over ten thousand files here."
        ),
        coverage=StoreCoverage.CATALOG_ONLY,
        search_by_default=False,
    ),
    StoreDescriptor(
        agent="codex",
        store_id="codex.archived_sessions",
        role=StoreRole.PRIMARY_CHAT,
        format=StoreFormat.OPAQUE,
        path_pattern=(
            "${CODEX_HOME or ${HOME}/.codex}/archived_sessions/rollout-<timestamp>-<uuid>.jsonl.zst"
        ),
        env_overrides=("CODEX_HOME",),
        upstream_ref="github.com/openai/codex@50c90d2e/codex-rs/rollout/src/lib.rs#L89",
        distinguishes_from=("codex.sessions", "codex.sessions_zst"),
        observed_version=_CODEX_OBSERVED_VERSION,
        observed_at=_CODEX_OBSERVED_AT,
        schema_notes=(
            "Archived threads: Codex moves a thread's rollout out of the date-sharded "
            "`sessions/` tree into this flat directory. All 7,423 files here were "
            "`codex.sessions_zst` rollouts, still zstd-compressed, written from 2025-09 to "
            "2026-11. agentgrep discovers `sessions/**/*.jsonl` only, so archived threads are "
            "not searched."
        ),
        coverage=StoreCoverage.CATALOG_ONLY,
        search_by_default=False,
    ),
    StoreDescriptor(
        agent="codex",
        store_id="codex.turn_metadata",
        role=StoreRole.SUPPLEMENTARY_CHAT,
        format=StoreFormat.SQLITE,
        path_pattern="${CODEX_HOME or ${HOME}/.codex}/turn_metadata_1.sqlite",
        env_overrides=("CODEX_HOME",),
        upstream_ref=(
            "github.com/openai/codex@50c90d2e/codex-rs/app-server/src/turn_metadata.rs#L18"
        ),
        distinguishes_from=("codex.sessions",),
        observed_version=_CODEX_OBSERVED_VERSION,
        observed_at=_CODEX_OBSERVED_AT,
        schema_notes=(
            "The app server's staging cache for per-turn facts. `turns` (`rollout`, `turn_id`, "
            "`position`, `final_agent_ordinal`) keys `facts` (`turn`, `ordinal`, `fact_index`, "
            "`item_id`, `payload`). Most payloads are null; the rest are JSON with a `type` of "
            "`webSearch`, `steer`, or `attachment`, and a `steer` fact carries the text a user "
            "sent mid-turn in `input`. The same turns are in the rollout."
        ),
        coverage=StoreCoverage.CATALOG_ONLY,
        search_by_default=False,
    ),
    StoreDescriptor(
        agent="codex",
        store_id="codex.generated_images",
        role=StoreRole.CACHE,
        format=StoreFormat.OPAQUE,
        path_pattern="${CODEX_HOME or ${HOME}/.codex}/generated_images/<id>/<file>.png",
        env_overrides=("CODEX_HOME",),
        observed_version=_CODEX_OBSERVED_VERSION,
        observed_at=_CODEX_OBSERVED_AT,
        schema_notes=(
            "PNG images the image tool generated, one directory per id. Model output files, not "
            "text."
        ),
        coverage=StoreCoverage.CATALOG_ONLY,
        search_by_default=False,
    ),
    StoreDescriptor(
        agent="codex",
        store_id="codex.visualizations",
        role=StoreRole.CACHE,
        format=StoreFormat.OPAQUE,
        path_pattern="${CODEX_HOME or ${HOME}/.codex}/visualizations/YYYY/MM/DD/<id>/<file>",
        env_overrides=("CODEX_HOME",),
        platform_variants={"win32": "%USERPROFILE%/.codex/visualizations/YYYY/MM/DD/<id>/<file>"},
        observed_version=_CODEX_OBSERVED_VERSION,
        observed_at=_CODEX_OBSERVED_AT,
        schema_notes=(
            "Rendered visualization output, sharded by date then id: PNG and JPEG images, HTML "
            "pages, and ZIP bundles. Model output files, not conversation text."
        ),
        coverage=StoreCoverage.CATALOG_ONLY,
        search_by_default=False,
    ),
    StoreDescriptor(
        agent="codex",
        store_id="codex.slash_command_usage",
        role=StoreRole.APP_STATE,
        format=StoreFormat.JSON_ARRAY,
        path_pattern="${CODEX_HOME or ${HOME}/.codex}/slash_command_usage.json",
        env_overrides=("CODEX_HOME",),
        observed_version=_CODEX_OBSERVED_VERSION,
        observed_at=_CODEX_OBSERVED_AT,
        schema_notes=(
            "A JSON array of slash-command names, most recent first, used to rank the command "
            "picker. Not conversation content."
        ),
        coverage=StoreCoverage.CATALOG_ONLY,
        search_by_default=False,
    ),
    StoreDescriptor(
        agent="codex",
        store_id="codex.credentials",
        role=StoreRole.APP_STATE,
        format=StoreFormat.JSON_OBJECT,
        path_pattern="${CODEX_HOME or ${HOME}/.codex}/.credentials.json",
        env_overrides=("CODEX_HOME",),
        observed_version=_CODEX_OBSERVED_VERSION,
        observed_at=_CODEX_OBSERVED_AT,
        schema_notes=("Credential material. Documented but never enumerated."),
        coverage=StoreCoverage.PRIVATE,
        search_by_default=False,
    ),
    StoreDescriptor(
        agent="codex",
        store_id="codex.desktop_state",
        role=StoreRole.APP_STATE,
        format=StoreFormat.JSON_OBJECT,
        path_pattern=(
            "${CODEX_HOME or %USERPROFILE%/.codex}/{.codex-global-state.json,"
            ".codex-global-state.sqlite,.codex-provisioning-<id>.guard}"
        ),
        platform_variants={
            "win32": (
                "${CODEX_HOME or %USERPROFILE%/.codex}/{.codex-global-state.json,"
                ".codex-global-state.sqlite,.codex-provisioning-<id>.guard}"
            )
        },
        env_overrides=("CODEX_HOME",),
        observed_version=_CODEX_OBSERVED_VERSION,
        observed_at=_CODEX_OBSERVED_AT,
        schema_notes=(
            "Codex desktop app state on Windows: `.codex-global-state.json`, keyed by "
            "settings such as `desktop-first-seen-at-ms` and per-account remote "
            "preferences, a SQLite copy with one `settings` table, and a "
            "`.codex-provisioning-<id>.guard` marker. Not searched."
        ),
        coverage=StoreCoverage.CATALOG_ONLY,
        search_by_default=False,
    ),
    StoreDescriptor(
        agent="codex",
        store_id="codex.sandbox_state",
        role=StoreRole.APP_STATE,
        format=StoreFormat.OPAQUE,
        path_pattern=("${CODEX_HOME or ${HOME}/.codex}/{.sandbox/,.sandbox_migration,cap_sid}"),
        env_overrides=("CODEX_HOME",),
        distinguishes_from=("codex.sandbox_secrets",),
        observed_version=_CODEX_OBSERVED_VERSION,
        observed_at=_CODEX_OBSERVED_AT,
        schema_notes=(
            "Sandbox bookkeeping. `.sandbox_migration` is a version marker on both "
            "systems; on Windows `.sandbox/` holds the read-deny ACL state and daily "
            "sandbox logs, and `cap_sid` the capability SIDs the sandbox runs under, "
            "keyed by workspace and writable root. "
            "Not searched."
        ),
        coverage=StoreCoverage.CATALOG_ONLY,
        search_by_default=False,
    ),
    StoreDescriptor(
        agent="codex",
        store_id="codex.sandbox_secrets",
        role=StoreRole.APP_STATE,
        format=StoreFormat.OPAQUE,
        path_pattern="${CODEX_HOME or %USERPROFILE%/.codex}/.sandbox-secrets/",
        platform_variants={"win32": "${CODEX_HOME or %USERPROFILE%/.codex}/.sandbox-secrets/"},
        env_overrides=("CODEX_HOME",),
        observed_version=_CODEX_OBSERVED_VERSION,
        observed_at=_CODEX_OBSERVED_AT,
        schema_notes="Secrets of the Windows sandbox. Documented but never enumerated.",
        coverage=StoreCoverage.PRIVATE,
        search_by_default=False,
    ),
    StoreDescriptor(
        agent="codex",
        store_id="codex.app_runtime",
        role=StoreRole.APP_STATE,
        format=StoreFormat.OPAQUE,
        path_pattern=(
            "${CODEX_HOME or ${HOME}/.codex}/{ambient-suggestions,computer-use,"
            "node_repl,pets,thread-writer-locks,vendor_imports}/"
        ),
        env_overrides=("CODEX_HOME",),
        observed_version=_CODEX_OBSERVED_VERSION,
        observed_at=_CODEX_OBSERVED_AT,
        schema_notes=(
            "Runtime folders. `thread-writer-locks` appears on both systems; the "
            "others, for ambient suggestions, computer use, the Node REPL tool, pets, "
            "and vendored imports, were seen on Windows only. Not searched."
        ),
        coverage=StoreCoverage.CATALOG_ONLY,
        search_by_default=False,
    ),
    StoreDescriptor(
        agent="codex",
        store_id="codex.store_package",
        role=StoreRole.APP_STATE,
        format=StoreFormat.OPAQUE,
        path_pattern=(
            "%LOCALAPPDATA%/Packages/OpenAI.Codex_2p2nqsd0c76g0/{AC,AppData,"
            "LocalState,RoamingState,Settings,SystemAppData,TempState,"
            "LocalCache/Local,LocalCache/LocalLow,LocalCache/Roaming/Microsoft,"
            "LocalCache/codex-windows-runtime-framework-<id>,"
            "LocalCache/primary-download}/"
        ),
        platform_variants={
            "win32": (
                "%LOCALAPPDATA%/Packages/OpenAI.Codex_2p2nqsd0c76g0/{AC,AppData,"
                "LocalState,RoamingState,Settings,SystemAppData,TempState,"
                "LocalCache/Local,LocalCache/LocalLow,LocalCache/Roaming/Microsoft,"
                "LocalCache/codex-windows-runtime-framework-<id>,"
                "LocalCache/primary-download}/"
            ),
        },
        observed_version=_CODEX_OBSERVED_VERSION,
        observed_at=_CODEX_OBSERVED_AT,
        schema_notes=(
            "The Codex desktop app's Microsoft Store package folder. Windows redirects the "
            "app's `%APPDATA%` and `%LOCALAPPDATA%` writes into `LocalCache/Roaming` and "
            "`LocalCache/Local`; `LocalCache/Local/Codex/Logs` holds its logs, and "
            "`LocalCache` also keeps the downloaded runtime package. Sessions stay in "
            "`%USERPROFILE%/.codex`. Not searched."
        ),
        distinguishes_from=("codex.desktop_web_profile",),
        coverage=StoreCoverage.CATALOG_ONLY,
        search_by_default=False,
    ),
    StoreDescriptor(
        agent="codex",
        store_id="codex.desktop_web_profile",
        role=StoreRole.CACHE,
        format=StoreFormat.OPAQUE,
        path_pattern=(
            "%LOCALAPPDATA%/Packages/OpenAI.Codex_2p2nqsd0c76g0/LocalCache/Roaming/Codex/web/"
        ),
        platform_variants={
            "win32": (
                "%LOCALAPPDATA%/Packages/OpenAI.Codex_2p2nqsd0c76g0/LocalCache/Roaming/Codex/web/"
            ),
        },
        observed_version=_CODEX_OBSERVED_VERSION,
        observed_at=_CODEX_OBSERVED_AT,
        schema_notes=(
            "The Codex desktop app's embedded Chromium profile, under its redirected "
            "`%APPDATA%`: cookies, saved logins, web data, history, web storage, and an "
            "installation id. Documented but never enumerated."
        ),
        coverage=StoreCoverage.PRIVATE,
        search_by_default=False,
    ),
)

# Codex resolves `CODEX_HOME` or `~/.codex` from the user's home on every platform:
# https://github.com/openai/codex/blob/57a808a3/codex-rs/utils/home-dir/src/lib.rs#L52-L59
_CODEX_STORES = with_windows_home_variants(_CODEX_STORES, under="${HOME}/.codex")
