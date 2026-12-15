"""claude store descriptors for the agentgrep catalogue."""

from __future__ import annotations

from agentgrep.store_catalog._common import _CLAUDE_OBSERVED_AT, with_windows_home_variants
from agentgrep.stores import (
    DiscoverySpec,
    StoreCoverage,
    StoreDescriptor,
    StoreFormat,
    StoreRole,
    VersionDetectionStrategy,
)

_CLAUDE_OBSERVED_VERSION = "claude-code v2.1.347"
"""App version the Claude Code rows below were verified against.

The observation date lives in ``observed_at`` alone. Repeating it here
is how one row drifted to a date its own module constant disagreed with.
``observations/`` records the store shapes seen at this version.
"""


_CLAUDE_STORES: tuple[StoreDescriptor, ...] = (
    StoreDescriptor(
        agent="claude",
        store_id="claude.global_config",
        role=StoreRole.APP_STATE,
        format=StoreFormat.JSON_OBJECT,
        path_pattern="${HOME}/.claude.json",
        observed_version=_CLAUDE_OBSERVED_VERSION,
        observed_at=_CLAUDE_OBSERVED_AT,
        schema_notes=(
            "Sibling *file* of the Claude home, not a member of it, so no "
            "path pattern rooted at `${CLAUDE_CONFIG_DIR or ${HOME}/.claude}` "
            "reaches it. A `projects` object keyed by absolute project root "
            "records per-project state including `lastSessionId`, "
            "`lastSessionFirstPrompt`, `lastSessionModified`, and per-project "
            "MCP server lists; the top level carries `oauthAccount`, `userID`, "
            "`machineID`, and usage counters. `lastSessionFirstPrompt` is the "
            "only prompt text, and it duplicates the transcript, so the row is "
            "an inventory of which projects Claude knows rather than a search "
            "surface. Older versions kept per-project `history` arrays here; "
            "those are now empty."
        ),
        distinguishes_from=("claude.history", "claude.settings"),
        coverage=StoreCoverage.CATALOG_ONLY,
        search_by_default=False,
        version_strategies=(VersionDetectionStrategy.SHAPE_INFERENCE,),
    ),
    StoreDescriptor(
        agent="claude",
        store_id="claude.projects.subagent_meta",
        role=StoreRole.APP_STATE,
        format=StoreFormat.JSON_OBJECT,
        path_pattern=(
            "${CLAUDE_CONFIG_DIR or ${HOME}/.claude}/projects/<encoded_project>/"
            "<session_uuid>/subagents/{<agent>.meta.json,workflows/<run_id>/<agent>.meta.json}"
        ),
        env_overrides=("CLAUDE_CONFIG_DIR",),
        observed_version=_CLAUDE_OBSERVED_VERSION,
        observed_at=_CLAUDE_OBSERVED_AT,
        schema_notes=(
            "Sidecar beside a sub-agent transcript. Every one carries "
            "`spawnDepth` and `agentType`. A dispatch from the `Agent` tool "
            "carries `toolUseId`; one from a Workflow-tool run, under "
            "`workflows/<run_id>/`, usually carries `workflowPhase` instead, and "
            "a few, such as a forked skill's, carry neither. Most carry "
            "`description`, the dispatch text and the only record of why a "
            "sub-agent was spawned; agentgrep reads it, else `name`, as the title "
            "of every record in the transcript beside it. `model`, when present, "
            "is the model as requested (`sonnet`, `inherit`, or a full id); the "
            "transcript's assistant turns carry the resolved model, which is what "
            "records report. Some carry `parentAgentId`, and worktree-scoped runs "
            "carry `spawnedWithWorktree` and usually `worktreePath`."
        ),
        distinguishes_from=("claude.projects.subagent",),
        coverage=StoreCoverage.CATALOG_ONLY,
        search_by_default=False,
        version_strategies=(VersionDetectionStrategy.SHAPE_INFERENCE,),
    ),
    StoreDescriptor(
        agent="claude",
        store_id="claude.worktrees",
        role=StoreRole.SOURCE_TREE,
        format=StoreFormat.OPAQUE,
        path_pattern="<project_root>/.claude/worktrees/<name>",
        observed_version=_CLAUDE_OBSERVED_VERSION,
        observed_at=_CLAUDE_OBSERVED_AT,
        schema_notes=(
            "Git worktrees Claude Code creates with `-w/--worktree`, checked out "
            "*inside* the repository on a branch named `worktree-<name>`. There "
            "is no index file: the record is git's own `.git/worktrees/` "
            "registry plus the `cwd` and `gitBranch` fields every transcript "
            "line repeats. Each worktree mints its own encoded directory under "
            "`projects/`, so one repository's history splits across several "
            "store keys — see the worktree section of the backends index. "
            "Catalogued so the adapter never indexes a working tree as chat, "
            "parity with `cursor-cli.worktrees`."
        ),
        distinguishes_from=("claude.projects.session",),
        coverage=StoreCoverage.CATALOG_ONLY,
        search_by_default=False,
        version_strategies=(VersionDetectionStrategy.CATALOG_OBSERVATION,),
    ),
    StoreDescriptor(
        agent="claude",
        store_id="claude.history",
        role=StoreRole.PROMPT_HISTORY,
        format=StoreFormat.JSONL,
        path_pattern="${CLAUDE_CONFIG_DIR or ${HOME}/.claude}/history.jsonl",
        env_overrides=("CLAUDE_CONFIG_DIR",),
        platform_variants={"win32": "%USERPROFILE%/.claude/history.jsonl"},
        observed_version=_CLAUDE_OBSERVED_VERSION,
        observed_at=_CLAUDE_OBSERVED_AT,
        schema_notes=(
            "Global prompt history JSONL. Each line carries `display`, "
            "`pastedContents`, `timestamp` (Unix milliseconds), `project`, and "
            "`sessionId`. Large text pastes may be content-addressed through "
            "`paste-cache/<contentHash>.txt`."
        ),
        sample_record=(
            '{"display":"<redacted>","pastedContents":{},'
            '"timestamp":1700000000000,"project":"<path>","sessionId":"..."}'
        ),
        distinguishes_from=("claude.projects.session",),
        search_by_default=True,
        version_strategies=(
            VersionDetectionStrategy.SHAPE_INFERENCE,
            VersionDetectionStrategy.CATALOG_OBSERVATION,
        ),
        search_notes=(
            "User-prompt audit log used by Claude Code prompt history; project "
            "transcripts remain the full conversation replay."
        ),
        discovery=(
            DiscoverySpec(
                store="claude.history",
                adapter_id="claude.history_jsonl.v1",
                data_version="claude.history_jsonl.log_entry.v1",
                path_kind="history_file",
                source_kind="jsonl",
                home_subpath=(),
                files=("history.jsonl",),
            ),
        ),
    ),
    StoreDescriptor(
        agent="claude",
        store_id="claude.projects.session",
        role=StoreRole.PRIMARY_CHAT,
        format=StoreFormat.JSONL,
        path_pattern=(
            "${CLAUDE_CONFIG_DIR or ${HOME}/.claude}/projects/"
            "<encoded_project>/<session_uuid>.jsonl"
        ),
        env_overrides=("CLAUDE_CONFIG_DIR",),
        platform_variants={
            "win32": "%USERPROFILE%/.claude/projects/<encoded_project>/<session_uuid>.jsonl"
        },
        observed_version=_CLAUDE_OBSERVED_VERSION,
        observed_at=_CLAUDE_OBSERVED_AT,
        upstream_ref="code.claude.com/docs/en/changelog",
        schema_notes=(
            "JSONL; stream fragments grouped by `uuid`, dedup across `/resume`, skip "
            "`isCompactSummary: true`. Keys: `type`, `uuid`, `parentUuid`, `timestamp`, "
            "`sessionId`, `cwd`, `gitBranch`, `version`, `message.role`, "
            "`message.content[]` (`text`/`thinking`/`tool_use`/`tool_result`), "
            "`message.usage`. Non-message record types also appear — "
            "`queue-operation` (queued prompt text in `content`, no `role`), "
            "`mode`, `permission-mode`, `ai-title`, `last-prompt`, `agent-name`, "
            "`pr-link`, `attachment`, `file-history-snapshot`, `system`, "
            "`bridge-session`, and the `api-request`, `api-request-shape`, and "
            "`api-request-blob` snapshots — only role-bearing message records "
            "are indexed, and `api-request-blob`, which copies each message "
            "sent to the API, is skipped. Each record takes the event's top-level "
            "`timestamp`; the nested `message` carries none. `custom-title` (set by "
            "`/rename`) and `ai-title` name the session: agentgrep reads the last "
            "of each from the file's final 64 KiB and titles every record with "
            "the custom name, else the AI one."
        ),
        sample_record='{"type":"user","uuid":"...","timestamp":"2026-05-17T...","message":{"role":"user","content":[{"type":"text","text":"<redacted>"}]}}',
        search_by_default=True,
        version_strategies=(
            VersionDetectionStrategy.EMBEDDED_METADATA,
            VersionDetectionStrategy.SHAPE_INFERENCE,
            VersionDetectionStrategy.CATALOG_OBSERVATION,
        ),
        discovery=(
            DiscoverySpec(
                store="claude.projects",
                adapter_id="claude.projects_jsonl.v1",
                data_version="claude.projects_jsonl.message.v1",
                path_kind="session_file",
                source_kind="jsonl",
                home_subpath=("projects",),
                glob="*.jsonl",
                path_parts_excluded=("subagents",),
            ),
        ),
    ),
    StoreDescriptor(
        agent="claude",
        store_id="claude.projects.subagent",
        role=StoreRole.SUPPLEMENTARY_CHAT,
        format=StoreFormat.JSONL,
        path_pattern=(
            "${CLAUDE_CONFIG_DIR or ${HOME}/.claude}/projects/<encoded_project>/"
            "<session_uuid>/subagents/{<agent>.jsonl,workflows/<run_id>/<agent>.jsonl,"
            "workflows/<run_id>/journal.jsonl}"
        ),
        env_overrides=("CLAUDE_CONFIG_DIR",),
        platform_variants={
            "win32": (
                "%USERPROFILE%/.claude/projects/<encoded_project>/<session_uuid>/"
                "subagents/{<agent>.jsonl,workflows/<run_id>/<agent>.jsonl,"
                "workflows/<run_id>/journal.jsonl}"
            ),
        },
        observed_version=_CLAUDE_OBSERVED_VERSION,
        observed_at=_CLAUDE_OBSERVED_AT,
        schema_notes=(
            "Each `<agent>.jsonl` has the same JSONL line format as the parent session "
            "and holds one sub-agent run: usually an `Agent`-tool dispatch or, under "
            "`workflows/<run_id>/`, one dispatched by a Workflow-tool run, and "
            "sometimes a forked skill. Each run folder also holds one `journal.jsonl` "
            "of run events typed `started`, `launched`, `result`, or `failed`; it has "
            "no sidecar and yields no records."
        ),
        distinguishes_from=("claude.projects.session",),
        search_by_default=True,
        version_strategies=(
            VersionDetectionStrategy.EMBEDDED_METADATA,
            VersionDetectionStrategy.SHAPE_INFERENCE,
            VersionDetectionStrategy.CATALOG_OBSERVATION,
        ),
        search_notes=(
            "Sub-agent transcripts are conversation content; de-duplicate with the "
            "parent session by `uuid`."
        ),
        discovery=(
            DiscoverySpec(
                store="claude.projects_subagents",
                adapter_id="claude.projects_jsonl.v1",
                data_version="claude.projects_jsonl.message.v1",
                path_kind="session_file",
                source_kind="jsonl",
                home_subpath=("projects",),
                glob="*.jsonl",
                path_parts_required=("subagents",),
            ),
        ),
    ),
    StoreDescriptor(
        agent="claude",
        store_id="claude.cowork.session",
        role=StoreRole.PRIMARY_CHAT,
        format=StoreFormat.JSONL,
        path_pattern=(
            "${HOME}/Library/Application Support/Claude/local-agent-mode-sessions/"
            "<account_uuid>/<org_uuid>/<session>/.claude/projects/<encoded_project>/"
            "<session_uuid>.jsonl"
        ),
        platform_variants={
            "darwin": (
                "${HOME}/Library/Application Support/Claude/local-agent-mode-sessions/"
                "<account_uuid>/<org_uuid>/<session>/.claude/projects/<encoded_project>/"
                "<session_uuid>.jsonl"
            ),
            "win32": (
                "%APPDATA%/Claude/local-agent-mode-sessions/<account_uuid>/<org_uuid>/"
                "<session>/.claude/projects/<encoded_project>/<session_uuid>.jsonl"
            ),
        },
        env_overrides=("AGENTGREP_WSL_USERS_ROOT",),
        observed_version=_CLAUDE_OBSERVED_VERSION,
        observed_at=_CLAUDE_OBSERVED_AT,
        schema_notes=(
            "Claude desktop local agent-mode (Cowork) transcript. Cowork runs "
            "Claude Code once per session with its own home at "
            "`local-agent-mode-sessions/<account>/<org>/<session>/.claude`, where "
            "`<session>` is `local_<uuid>` or eight hex characters, so the lines "
            "are the Claude Code project format read by `claude.projects.session`. "
            "The session's `audit.jsonl` (snake_case audit copy of the same turns) "
            "and `.audit-key` (key material) sit one level above the home and are "
            "never read; the sibling `local_<uuid>.json` metadata carries account "
            "fields (`accountName`, `emailAddress`) and is not indexed. On WSL the "
            "Windows-side `%APPDATA%/Claude` of every profile is searched."
        ),
        distinguishes_from=("claude.projects.session",),
        search_by_default=True,
        version_strategies=(
            VersionDetectionStrategy.EMBEDDED_METADATA,
            VersionDetectionStrategy.SHAPE_INFERENCE,
            VersionDetectionStrategy.CATALOG_OBSERVATION,
        ),
        search_notes=(
            "Searched as `claude.projects`, so Cowork prompts group and "
            "de-duplicate with Claude Code transcripts by session."
        ),
        discovery=(
            DiscoverySpec(
                store="claude.projects",
                adapter_id="claude.projects_jsonl.v1",
                data_version="claude.projects_jsonl.message.v1",
                path_kind="session_file",
                source_kind="jsonl",
                root_key="claude_cowork",
                home_subpath=("projects",),
                glob="*.jsonl",
                path_parts_excluded=("subagents",),
            ),
        ),
    ),
    StoreDescriptor(
        agent="claude",
        store_id="claude.cowork.subagent",
        role=StoreRole.SUPPLEMENTARY_CHAT,
        format=StoreFormat.JSONL,
        path_pattern=(
            "${HOME}/Library/Application Support/Claude/local-agent-mode-sessions/"
            "<account_uuid>/<org_uuid>/<session>/.claude/projects/<encoded_project>/"
            "<session_uuid>/subagents/<agent>.jsonl"
        ),
        platform_variants={
            "darwin": (
                "${HOME}/Library/Application Support/Claude/local-agent-mode-sessions/"
                "<account_uuid>/<org_uuid>/<session>/.claude/projects/<encoded_project>/"
                "<session_uuid>/subagents/<agent>.jsonl"
            ),
            "win32": (
                "%APPDATA%/Claude/local-agent-mode-sessions/<account_uuid>/<org_uuid>/"
                "<session>/.claude/projects/<encoded_project>/<session_uuid>/subagents/"
                "<agent>.jsonl"
            ),
        },
        env_overrides=("AGENTGREP_WSL_USERS_ROOT",),
        observed_version=_CLAUDE_OBSERVED_VERSION,
        observed_at=_CLAUDE_OBSERVED_AT,
        schema_notes=(
            "Sub-agent transcript of a Claude desktop Cowork session, in the same "
            "JSONL line format as the parent; older files also carry `progress` "
            "lines. A sibling `agent-<id>.meta.json` holds `agentType`, "
            "`description`, and `toolUseId`."
        ),
        distinguishes_from=("claude.cowork.session", "claude.projects.subagent"),
        search_by_default=True,
        version_strategies=(
            VersionDetectionStrategy.EMBEDDED_METADATA,
            VersionDetectionStrategy.SHAPE_INFERENCE,
            VersionDetectionStrategy.CATALOG_OBSERVATION,
        ),
        discovery=(
            DiscoverySpec(
                store="claude.projects_subagents",
                adapter_id="claude.projects_jsonl.v1",
                data_version="claude.projects_jsonl.message.v1",
                path_kind="session_file",
                source_kind="jsonl",
                root_key="claude_cowork",
                home_subpath=("projects",),
                glob="*.jsonl",
                path_parts_required=("subagents",),
            ),
        ),
    ),
    StoreDescriptor(
        agent="claude",
        store_id="claude.desktop_sessions",
        role=StoreRole.APP_STATE,
        format=StoreFormat.JSON_OBJECT,
        path_pattern=(
            "${HOME}/Library/Application Support/Claude/claude-code-sessions/"
            "<account_uuid>/<org_uuid>/local_<uuid>.json"
        ),
        platform_variants={
            "darwin": (
                "${HOME}/Library/Application Support/Claude/claude-code-sessions/"
                "<account_uuid>/<org_uuid>/local_<uuid>.json"
            ),
            "win32": (
                "%APPDATA%/Claude/claude-code-sessions/<account_uuid>/<org_uuid>/local_<uuid>.json"
            ),
        },
        env_overrides=("AGENTGREP_WSL_USERS_ROOT",),
        observed_version=_CLAUDE_OBSERVED_VERSION,
        observed_at=_CLAUDE_OBSERVED_AT,
        schema_notes=(
            "Claude desktop Code-tab session index, one JSON object per session: "
            "`sessionId` (`local_<uuid>`), `cliSessionId` (the Claude Code "
            "transcript's session id), `title`, `titleSource`, `cwd`, `originCwd`, "
            "`model`, `effort`, `permissionMode`, `createdAt` and `lastActivityAt` "
            "(Unix milliseconds), `completedTurns`, `isArchived`, and, when the "
            "transcript cannot be read, `transcriptUnavailable: true`. Sessions run "
            "inside a WSL distro add `wslConfig.distro` and "
            "`sshRemoteTranscriptPath`, the transcript's path inside that distro; "
            "Windows-side sessions write `<cliSessionId>.jsonl` under "
            "`%USERPROFILE%/.claude/projects`; in general the app writes a local "
            "session to `projects/<encoded_cwd>/<cliSessionId>.jsonl` under "
            "Claude Code's configuration directory, and sets "
            "`transcriptUnavailable` once Claude Code's `cleanupPeriodDays` sweep "
            "(30 days by default) has deleted it. Some 50 further keys vary by app "
            "version. `scheduled-tasks.json` and `archived-sessions.idx` in the "
            "same directory are not sessions."
        ),
        distinguishes_from=("claude.projects.session", "claude.cowork.session"),
        coverage=StoreCoverage.INSPECTABLE,
        search_by_default=False,
        version_strategies=(VersionDetectionStrategy.CATALOG_OBSERVATION,),
        search_notes=(
            "Indexed as one title record per session whose `session_id` is "
            "`cliSessionId`, so a title groups with its transcript. Only the "
            "keys above are read."
        ),
        discovery=(
            DiscoverySpec(
                store="claude.desktop_sessions",
                adapter_id="claude.desktop_session_json.v1",
                data_version="claude.desktop_session_json.v1",
                path_kind="store_file",
                source_kind="json",
                root_key="claude_desktop",
                home_subpath=("claude-code-sessions",),
                glob="local_*.json",
            ),
        ),
    ),
    StoreDescriptor(
        agent="claude",
        store_id="claude.cowork.metadata",
        role=StoreRole.APP_STATE,
        format=StoreFormat.JSON_OBJECT,
        path_pattern=(
            "${HOME}/Library/Application Support/Claude/local-agent-mode-sessions/"
            "<account_uuid>/<org_uuid>/local_<uuid>.json"
        ),
        platform_variants={
            "darwin": (
                "${HOME}/Library/Application Support/Claude/local-agent-mode-sessions/"
                "<account_uuid>/<org_uuid>/local_<uuid>.json"
            ),
            "win32": (
                "%APPDATA%/Claude/local-agent-mode-sessions/<account_uuid>/<org_uuid>/"
                "local_<uuid>.json"
            ),
        },
        env_overrides=("AGENTGREP_WSL_USERS_ROOT",),
        observed_version=_CLAUDE_OBSERVED_VERSION,
        observed_at=_CLAUDE_OBSERVED_AT,
        schema_notes=(
            "Claude desktop Cowork session records, one JSON file beside each "
            "session directory. `initialMessage` is the first message the user "
            "typed; `title`, `cliSessionId`, `cwd`, `model`, `createdAt`, and "
            "`lastActivityAt` describe the session. The file also carries "
            "`accountName`, `emailAddress`, and a long `systemPrompt`, which "
            "are never read."
        ),
        distinguishes_from=("claude.cowork.session", "claude.desktop_sessions"),
        coverage=StoreCoverage.INSPECTABLE,
        search_by_default=False,
        search_notes=(
            "Opt-in: a title record and a prompt record holding the first "
            "message, both keyed by `cliSessionId` so they group with the "
            "session's transcript."
        ),
        discovery=(
            DiscoverySpec(
                store="claude.cowork.metadata",
                adapter_id="claude.desktop_session_json.v1",
                data_version="claude.desktop_session_json.v1",
                path_kind="store_file",
                source_kind="json",
                root_key="claude_desktop",
                home_subpath=("local-agent-mode-sessions",),
                glob="*/*/local_*.json",
            ),
        ),
    ),
    StoreDescriptor(
        agent="claude",
        store_id="claude.desktop_logs",
        role=StoreRole.APP_STATE,
        format=StoreFormat.TEXT,
        path_pattern="%LOCALAPPDATA%/Claude/Logs/*.log",
        platform_variants={"win32": "%LOCALAPPDATA%/Claude/Logs/*.log"},
        observed_version=_CLAUDE_OBSERVED_VERSION,
        observed_at=_CLAUDE_OBSERVED_AT,
        schema_notes=(
            "Claude desktop app logs on Windows: `main.log`, `ssh.log`, `mcp.log`, "
            "`mcp-server-<name>.log`, `claude.ai-web.log`, `cowork_vm_node.log`, "
            "`coworkd.log`, and `remote-control.log`, with `main` and `ssh` "
            "rolled over at about 10 MiB into `*1.log` to `*4.log`; an older copy "
            "sits in `%APPDATA%/Claude/logs`. Lines are "
            "`YYYY-MM-DD HH:MM:SS [level][component] message`. They carry no "
            "prompt text: message sends are logged as lengths and counts, and "
            "the lines carry session ids, organization ids, and SSH details, so "
            "the logs are documented and never read."
        ),
        coverage=StoreCoverage.CATALOG_ONLY,
        search_by_default=False,
    ),
    StoreDescriptor(
        agent="claude",
        store_id="claude.desktop_chat_cache",
        role=StoreRole.CACHE,
        format=StoreFormat.LEVELDB,
        path_pattern="%APPDATA%/Claude/IndexedDB/https_claude.ai_0.indexeddb.{leveldb,blob}/",
        platform_variants={
            "win32": "%APPDATA%/Claude/IndexedDB/https_claude.ai_0.indexeddb.{leveldb,blob}/",
        },
        observed_version=_CLAUDE_OBSERVED_VERSION,
        observed_at=_CLAUDE_OBSERVED_AT,
        schema_notes=(
            "Claude desktop's claude.ai chat client, a Chromium IndexedDB. The "
            "`claude-conversation-store` database keeps message trees "
            "(`parent_message_uuid`, `human`/`assistant` messages with text, "
            "thinking, and tool blocks) for the few conversations opened "
            "recently, evicted by rule; the `keyval-store` database holds a "
            "Snappy-compressed React Query cache whose `chat_conversation_list` "
            "carries conversation names and summaries. Values are V8-serialized "
            "inside Blink envelopes, some in blob files in the `.blob` folder. "
            "The full chat history "
            "stays on Anthropic's servers; this rolling cache is documented, not "
            "searched."
        ),
        coverage=StoreCoverage.CATALOG_ONLY,
        search_by_default=False,
    ),
    StoreDescriptor(
        agent="claude",
        store_id="claude.projects.memory",
        role=StoreRole.PERSISTENT_MEMORY,
        format=StoreFormat.MARKDOWN_FRONTMATTER,
        path_pattern=(
            "${CLAUDE_CONFIG_DIR or ${HOME}/.claude}/projects/<encoded_project>/memory/*.md"
        ),
        env_overrides=("CLAUDE_CONFIG_DIR",),
        observed_version=_CLAUDE_OBSERVED_VERSION,
        observed_at=_CLAUDE_OBSERVED_AT,
        schema_notes=(
            "Markdown files with YAML frontmatter; the auto-memory feature. Each file "
            "holds one fact/feedback/project/reference memory."
        ),
        coverage=StoreCoverage.INSPECTABLE,
        search_by_default=False,
        version_strategies=(
            VersionDetectionStrategy.SHAPE_INFERENCE,
            VersionDetectionStrategy.CATALOG_OBSERVATION,
        ),
        discovery=(
            DiscoverySpec(
                store="claude.projects.memory",
                adapter_id="claude.projects_memory_text.v1",
                data_version="claude.projects.memory.markdown.v1",
                path_kind="store_file",
                source_kind="text",
                home_subpath=("projects",),
                glob="**/memory/**/*.md",
                path_parts_excluded=(".git",),
            ),
        ),
    ),
    StoreDescriptor(
        agent="claude",
        store_id="claude.memory_files",
        role=StoreRole.PERSISTENT_MEMORY,
        format=StoreFormat.TEXT,
        path_pattern=(
            "${CLAUDE_CONFIG_DIR or ${HOME}/.claude}/CLAUDE.md and known "
            "project roots/{CLAUDE.md,.claude.md}"
        ),
        env_overrides=("CLAUDE_CONFIG_DIR",),
        observed_version=_CLAUDE_OBSERVED_VERSION,
        observed_at=_CLAUDE_OBSERVED_AT,
        schema_notes=(
            "Persistent user and project memory Markdown loaded into Claude Code. "
            "Project-root files are discovered only from roots already referenced "
            "by local Claude project transcripts."
        ),
        coverage=StoreCoverage.INSPECTABLE,
        search_by_default=False,
        version_strategies=(
            VersionDetectionStrategy.SHAPE_INFERENCE,
            VersionDetectionStrategy.CATALOG_OBSERVATION,
        ),
        discovery=(
            DiscoverySpec(
                store="claude.memory_files",
                adapter_id="claude.memory_text.v1",
                data_version="claude.memory.markdown.v1",
                path_kind="store_file",
                source_kind="text",
                files=("CLAUDE.md",),
            ),
            DiscoverySpec(
                store="claude.memory_files",
                adapter_id="claude.memory_text.v1",
                data_version="claude.project_memory.markdown.v1",
                path_kind="store_file",
                source_kind="text",
                root_key="claude_project",
                files=("CLAUDE.md", ".claude.md"),
            ),
        ),
    ),
    StoreDescriptor(
        agent="claude",
        store_id="claude.tasks",
        role=StoreRole.TODO,
        format=StoreFormat.JSON_OBJECT,
        path_pattern="${CLAUDE_CONFIG_DIR or ${HOME}/.claude}/tasks/<task_list>/<task_id>.json",
        env_overrides=("CLAUDE_CONFIG_DIR",),
        observed_version=_CLAUDE_OBSERVED_VERSION,
        observed_at=_CLAUDE_OBSERVED_AT,
        schema_notes=(
            "Claude Code task JSON with `id`, `subject`, `description`, `status`, "
            "`blocks`, `blockedBy`, and optional `activeForm` / metadata fields."
        ),
        coverage=StoreCoverage.INSPECTABLE,
        search_by_default=False,
        version_strategies=(
            VersionDetectionStrategy.SHAPE_INFERENCE,
            VersionDetectionStrategy.CATALOG_OBSERVATION,
        ),
        discovery=(
            DiscoverySpec(
                store="claude.tasks",
                adapter_id="claude.tasks_json.v1",
                data_version="claude.tasks.json.v1",
                path_kind="store_file",
                source_kind="json",
                home_subpath=("tasks",),
                glob="*.json",
            ),
        ),
    ),
    StoreDescriptor(
        agent="claude",
        store_id="claude.todos",
        role=StoreRole.TODO,
        format=StoreFormat.JSON_OBJECT,
        path_pattern="${CLAUDE_CONFIG_DIR or ${HOME}/.claude}/todos/*.json",
        env_overrides=("CLAUDE_CONFIG_DIR",),
        observed_version=_CLAUDE_OBSERVED_VERSION,
        observed_at=_CLAUDE_OBSERVED_AT,
        schema_notes="Persistent todo lists keyed by agent UUID.",
        coverage=StoreCoverage.INSPECTABLE,
        search_by_default=False,
        version_strategies=(
            VersionDetectionStrategy.SHAPE_INFERENCE,
            VersionDetectionStrategy.CATALOG_OBSERVATION,
        ),
        discovery=(
            DiscoverySpec(
                store="claude.todos",
                adapter_id="claude.todos_json.v1",
                data_version="claude.todos.json.v1",
                path_kind="store_file",
                source_kind="json",
                home_subpath=("todos",),
                glob="*.json",
            ),
        ),
    ),
    StoreDescriptor(
        agent="claude",
        store_id="claude.sessions",
        role=StoreRole.APP_STATE,
        format=StoreFormat.JSON_OBJECT,
        path_pattern="${CLAUDE_CONFIG_DIR or ${HOME}/.claude}/sessions/",
        env_overrides=("CLAUDE_CONFIG_DIR",),
        observed_version=_CLAUDE_OBSERVED_VERSION,
        observed_at=_CLAUDE_OBSERVED_AT,
        schema_notes="Shell environment snapshots; rarely contains conversation text.",
        coverage=StoreCoverage.CATALOG_ONLY,
        search_by_default=False,
        discovery=(
            DiscoverySpec(
                store="claude.sessions",
                adapter_id="claude.app_state_json_summary.v1",
                data_version="claude.sessions.json.v1",
                path_kind="store_file",
                source_kind="json",
                home_subpath=("sessions",),
                glob="*.json",
            ),
        ),
    ),
    StoreDescriptor(
        agent="claude",
        store_id="claude.store_db",
        role=StoreRole.APP_STATE,
        format=StoreFormat.SQLITE,
        path_pattern="${CLAUDE_CONFIG_DIR or ${HOME}/.claude}/__store.db",
        env_overrides=("CLAUDE_CONFIG_DIR",),
        observed_version=_CLAUDE_OBSERVED_VERSION,
        observed_at=_CLAUDE_OBSERVED_AT,
        schema_notes=(
            "SQLite conversation/app state. Observed tables include "
            "`base_messages`, `user_messages`, `assistant_messages`, and "
            "`conversation_summaries`; message tables can duplicate JSONL "
            "transcript content, so this stays opt-in."
        ),
        coverage=StoreCoverage.INSPECTABLE,
        search_by_default=False,
        discovery=(
            DiscoverySpec(
                store="claude.store_db",
                adapter_id="claude.store_sqlite.v1",
                path_kind="sqlite_db",
                source_kind="sqlite",
                files=("__store.db",),
            ),
        ),
    ),
    StoreDescriptor(
        agent="claude",
        store_id="claude.plans",
        role=StoreRole.PLAN,
        format=StoreFormat.TEXT,
        path_pattern="${CLAUDE_CONFIG_DIR or ${HOME}/.claude}/plans/*.md",
        env_overrides=("CLAUDE_CONFIG_DIR",),
        observed_version=_CLAUDE_OBSERVED_VERSION,
        observed_at=_CLAUDE_OBSERVED_AT,
        schema_notes=(
            "Markdown plans stored under the configured Claude Code root. "
            "Project settings may redirect plan creation, but this root is the "
            "global default observed in current installs."
        ),
        coverage=StoreCoverage.INSPECTABLE,
        search_by_default=False,
        discovery=(
            DiscoverySpec(
                store="claude.plans",
                adapter_id="claude.plans_text.v1",
                path_kind="store_file",
                source_kind="text",
                home_subpath=("plans",),
                glob="*.md",
            ),
        ),
    ),
    StoreDescriptor(
        agent="claude",
        store_id="claude.projects.workflows",
        role=StoreRole.APP_STATE,
        format=StoreFormat.TEXT,
        path_pattern=(
            "${CLAUDE_CONFIG_DIR or ${HOME}/.claude}/projects/<encoded_project>/"
            "<session_uuid>/workflows/scripts/<name>.js"
        ),
        env_overrides=("CLAUDE_CONFIG_DIR",),
        observed_version=_CLAUDE_OBSERVED_VERSION,
        observed_at=_CLAUDE_OBSERVED_AT,
        schema_notes=(
            "Orchestration-workflow driver scripts emitted by the Workflow "
            "tool, each carrying an embedded `meta = {name, description}` that "
            "names the workflow intent. Machine-generated driver code; "
            "inspectable opt-in, not searched by default."
        ),
        coverage=StoreCoverage.INSPECTABLE,
        search_by_default=False,
        discovery=(
            DiscoverySpec(
                store="claude.projects.workflows",
                adapter_id="claude.workflow_scripts_text.v1",
                path_kind="store_file",
                source_kind="text",
                home_subpath=("projects",),
                glob="*.js",
                path_parts_required=("workflows", "scripts"),
            ),
        ),
    ),
    StoreDescriptor(
        agent="claude",
        store_id="claude.usage_data",
        role=StoreRole.APP_STATE,
        format=StoreFormat.JSON_OBJECT,
        path_pattern="${CLAUDE_CONFIG_DIR or ${HOME}/.claude}/usage-data/facets/<session>.json",
        env_overrides=("CLAUDE_CONFIG_DIR",),
        observed_version=_CLAUDE_OBSERVED_VERSION,
        observed_at=_CLAUDE_OBSERVED_AT,
        schema_notes=(
            "Claude Code's own derived per-session reflection summaries. The "
            "readable natural-language fields are `brief_summary`, "
            "`underlying_goal`, and `friction_detail`; counts and category "
            "fields are metadata. Derived state, not transcript — inspectable "
            "opt-in, not searched by default."
        ),
        coverage=StoreCoverage.INSPECTABLE,
        search_by_default=False,
        discovery=(
            DiscoverySpec(
                store="claude.usage_data",
                adapter_id="claude.usage_facets_json.v1",
                path_kind="store_file",
                source_kind="json",
                home_subpath=("usage-data", "facets"),
                glob="*.json",
            ),
        ),
    ),
    StoreDescriptor(
        agent="claude",
        store_id="claude.projects.session_memory",
        role=StoreRole.PERSISTENT_MEMORY,
        format=StoreFormat.TEXT,
        path_pattern=(
            "${CLAUDE_CONFIG_DIR or ${HOME}/.claude}/projects/<encoded_project>/"
            "<session_uuid>/session-memory/summary.md"
        ),
        env_overrides=("CLAUDE_CONFIG_DIR",),
        observed_version=_CLAUDE_OBSERVED_VERSION,
        observed_at=_CLAUDE_OBSERVED_AT,
        schema_notes=(
            "Per-session memory summary Markdown plus optional session-memory "
            "template/prompt configuration. It can contain prompt context but is "
            "not part of the default transcript search surface."
        ),
        coverage=StoreCoverage.INSPECTABLE,
        search_by_default=False,
        discovery=(
            DiscoverySpec(
                store="claude.projects_session_memory",
                adapter_id="claude.session_memory_text.v1",
                path_kind="store_file",
                source_kind="text",
                home_subpath=("projects",),
                glob="summary.md",
                path_parts_required=("session-memory",),
            ),
        ),
    ),
    StoreDescriptor(
        agent="claude",
        store_id="claude.settings",
        role=StoreRole.APP_STATE,
        format=StoreFormat.JSON_OBJECT,
        path_pattern="${CLAUDE_CONFIG_DIR or ${HOME}/.claude}/{settings*.json,keybindings.json}",
        env_overrides=("CLAUDE_CONFIG_DIR",),
        observed_version=_CLAUDE_OBSERVED_VERSION,
        observed_at=_CLAUDE_OBSERVED_AT,
        schema_notes=(
            "User configuration, local overrides, keybindings, policy limits, "
            "and update/auth cache state. Documented for inventory, not searched "
            "as prompt history."
        ),
        coverage=StoreCoverage.CATALOG_ONLY,
        search_by_default=False,
        version_strategies=(
            VersionDetectionStrategy.SHAPE_INFERENCE,
            VersionDetectionStrategy.CATALOG_OBSERVATION,
        ),
        discovery=(
            DiscoverySpec(
                store="claude.settings",
                adapter_id="claude.settings_json.v1",
                data_version="claude.settings.json.v1",
                path_kind="store_file",
                source_kind="json",
                files=(
                    "settings.json",
                    "settings.local.json",
                    "remote-settings.json",
                    "keybindings.json",
                    "policy-limits.json",
                    "mcp-needs-auth-cache.json",
                ),
            ),
        ),
    ),
    StoreDescriptor(
        agent="claude",
        store_id="claude.credentials",
        role=StoreRole.APP_STATE,
        format=StoreFormat.JSON_OBJECT,
        path_pattern="${CLAUDE_CONFIG_DIR or ${HOME}/.claude}/.credentials.json",
        env_overrides=("CLAUDE_CONFIG_DIR",),
        observed_version=_CLAUDE_OBSERVED_VERSION,
        observed_at=_CLAUDE_OBSERVED_AT,
        schema_notes="Authentication and account credentials. Documented but never enumerated.",
        coverage=StoreCoverage.PRIVATE,
        search_by_default=False,
    ),
    StoreDescriptor(
        agent="claude",
        store_id="claude.update_state",
        role=StoreRole.APP_STATE,
        format=StoreFormat.JSON_OBJECT,
        path_pattern="${CLAUDE_CONFIG_DIR or ${HOME}/.claude}/{.last-*,.last-update-result.json}",
        env_overrides=("CLAUDE_CONFIG_DIR",),
        observed_version=_CLAUDE_OBSERVED_VERSION,
        observed_at=_CLAUDE_OBSERVED_AT,
        schema_notes="Update and cleanup marker files; not prompt history.",
        coverage=StoreCoverage.CATALOG_ONLY,
        search_by_default=False,
        discovery=(
            DiscoverySpec(
                store="claude.update_state",
                adapter_id="claude.app_state_json_summary.v1",
                data_version="claude.update_state.json.v1",
                path_kind="store_file",
                source_kind="json",
                files=(".last-update-result.json",),
            ),
        ),
    ),
    StoreDescriptor(
        agent="claude",
        store_id="claude.stats_cache",
        role=StoreRole.CACHE,
        format=StoreFormat.JSON_OBJECT,
        path_pattern="${CLAUDE_CONFIG_DIR or ${HOME}/.claude}/stats-cache.json",
        env_overrides=("CLAUDE_CONFIG_DIR",),
        observed_version=_CLAUDE_OBSERVED_VERSION,
        observed_at=_CLAUDE_OBSERVED_AT,
        schema_notes="Cached usage and statistics state; not conversation content.",
        coverage=StoreCoverage.CATALOG_ONLY,
        search_by_default=False,
        discovery=(
            DiscoverySpec(
                store="claude.stats_cache",
                adapter_id="claude.app_state_json_summary.v1",
                data_version="claude.stats_cache.json.v3",
                path_kind="store_file",
                source_kind="json",
                files=("stats-cache.json",),
            ),
        ),
    ),
    StoreDescriptor(
        agent="claude",
        store_id="claude.debug_logs",
        role=StoreRole.APP_STATE,
        format=StoreFormat.TEXT,
        path_pattern="${CLAUDE_CONFIG_DIR or ${HOME}/.claude}/debug/",
        env_overrides=("CLAUDE_CONFIG_DIR",),
        observed_version=_CLAUDE_OBSERVED_VERSION,
        observed_at=_CLAUDE_OBSERVED_AT,
        schema_notes="Debug output and diagnostics. Catalogued separately from transcripts.",
        coverage=StoreCoverage.CATALOG_ONLY,
        search_by_default=False,
        discovery=(
            DiscoverySpec(
                store="claude.debug_logs",
                adapter_id="claude.file_metadata_summary.v1",
                data_version="claude.debug_logs.text.v1",
                path_kind="store_file",
                source_kind="text",
                home_subpath=("debug",),
                glob="*",
            ),
        ),
    ),
    StoreDescriptor(
        agent="claude",
        store_id="claude.backups",
        role=StoreRole.CACHE,
        format=StoreFormat.OPAQUE,
        path_pattern="${CLAUDE_CONFIG_DIR or ${HOME}/.claude}/backups/",
        env_overrides=("CLAUDE_CONFIG_DIR",),
        observed_version=_CLAUDE_OBSERVED_VERSION,
        observed_at=_CLAUDE_OBSERVED_AT,
        schema_notes="Backup files retained by Claude Code; opaque inventory only.",
        coverage=StoreCoverage.CATALOG_ONLY,
        search_by_default=False,
    ),
    StoreDescriptor(
        agent="claude",
        store_id="claude.generic_cache",
        role=StoreRole.CACHE,
        format=StoreFormat.OPAQUE,
        path_pattern="${CLAUDE_CONFIG_DIR or ${HOME}/.claude}/cache/",
        env_overrides=("CLAUDE_CONFIG_DIR",),
        observed_version=_CLAUDE_OBSERVED_VERSION,
        observed_at=_CLAUDE_OBSERVED_AT,
        schema_notes="General cache directory; not a prompt/history source.",
        coverage=StoreCoverage.CATALOG_ONLY,
        search_by_default=False,
    ),
    StoreDescriptor(
        agent="claude",
        store_id="claude.file_history",
        role=StoreRole.CACHE,
        format=StoreFormat.OPAQUE,
        path_pattern="${CLAUDE_CONFIG_DIR or ${HOME}/.claude}/file-history/",
        env_overrides=("CLAUDE_CONFIG_DIR",),
        observed_version=_CLAUDE_OBSERVED_VERSION,
        observed_at=_CLAUDE_OBSERVED_AT,
        schema_notes=(
            "Content-addressed file-history backups referenced by transcript "
            "snapshots. This can be large and is not conversation history."
        ),
        coverage=StoreCoverage.CATALOG_ONLY,
        search_by_default=False,
    ),
    StoreDescriptor(
        agent="claude",
        store_id="claude.shell_snapshots",
        role=StoreRole.APP_STATE,
        format=StoreFormat.TEXT,
        path_pattern="${CLAUDE_CONFIG_DIR or ${HOME}/.claude}/shell-snapshots/*.sh",
        env_overrides=("CLAUDE_CONFIG_DIR",),
        observed_version=_CLAUDE_OBSERVED_VERSION,
        observed_at=_CLAUDE_OBSERVED_AT,
        schema_notes="Shell integration snapshots; runtime state rather than prompt history.",
        coverage=StoreCoverage.CATALOG_ONLY,
        search_by_default=False,
        discovery=(
            DiscoverySpec(
                store="claude.shell_snapshots",
                adapter_id="claude.file_metadata_summary.v1",
                data_version="claude.shell_snapshot.text.v1",
                path_kind="store_file",
                source_kind="text",
                home_subpath=("shell-snapshots",),
                glob="*.sh",
            ),
        ),
    ),
    StoreDescriptor(
        agent="claude",
        store_id="claude.image_cache",
        role=StoreRole.CACHE,
        format=StoreFormat.OPAQUE,
        path_pattern="${CLAUDE_CONFIG_DIR or ${HOME}/.claude}/image-cache/<session>/<image>",
        env_overrides=("CLAUDE_CONFIG_DIR",),
        observed_version=_CLAUDE_OBSERVED_VERSION,
        observed_at=_CLAUDE_OBSERVED_AT,
        schema_notes="Base64/image payload cache for pasted image references.",
        coverage=StoreCoverage.CATALOG_ONLY,
        search_by_default=False,
    ),
    StoreDescriptor(
        agent="claude",
        store_id="claude.context_mode",
        role=StoreRole.APP_STATE,
        format=StoreFormat.JSON_OBJECT,
        path_pattern="${CLAUDE_CONFIG_DIR or ${HOME}/.claude}/context-mode/",
        env_overrides=("CLAUDE_CONFIG_DIR",),
        observed_version=_CLAUDE_OBSERVED_VERSION,
        observed_at=_CLAUDE_OBSERVED_AT,
        schema_notes="Context-mode counters and local app state, sometimes backed by SQLite.",
        coverage=StoreCoverage.CATALOG_ONLY,
        search_by_default=False,
        discovery=(
            DiscoverySpec(
                store="claude.context_mode",
                adapter_id="claude.app_state_json_summary.v1",
                data_version="claude.context_mode.json.v1",
                path_kind="store_file",
                source_kind="json",
                home_subpath=("context-mode",),
                glob="*.json",
            ),
        ),
    ),
    StoreDescriptor(
        agent="claude",
        store_id="claude.security_state",
        role=StoreRole.APP_STATE,
        format=StoreFormat.JSON_OBJECT,
        path_pattern=(
            "${CLAUDE_CONFIG_DIR or ${HOME}/.claude}/{security/,security_warnings_state_*.json}"
        ),
        env_overrides=("CLAUDE_CONFIG_DIR",),
        observed_version=_CLAUDE_OBSERVED_VERSION,
        observed_at=_CLAUDE_OBSERVED_AT,
        schema_notes="Security warning and repository baseline state.",
        coverage=StoreCoverage.PRIVATE,
        search_by_default=False,
    ),
    StoreDescriptor(
        agent="claude",
        store_id="claude.skills",
        role=StoreRole.INSTRUCTION,
        format=StoreFormat.TEXT,
        path_pattern="${CLAUDE_CONFIG_DIR or ${HOME}/.claude}/skills/",
        env_overrides=("CLAUDE_CONFIG_DIR",),
        observed_version=_CLAUDE_OBSERVED_VERSION,
        observed_at=_CLAUDE_OBSERVED_AT,
        schema_notes="User and managed skill instructions loaded into Claude Code behavior.",
        coverage=StoreCoverage.INSPECTABLE,
        search_by_default=False,
        version_strategies=(
            VersionDetectionStrategy.SHAPE_INFERENCE,
            VersionDetectionStrategy.CATALOG_OBSERVATION,
        ),
        discovery=(
            DiscoverySpec(
                store="claude.skills",
                adapter_id="claude.skills_text.v1",
                data_version="claude.skills.markdown.v1",
                path_kind="store_file",
                source_kind="text",
                home_subpath=("skills",),
                glob="*.md",
                path_parts_excluded=(".git",),
            ),
        ),
    ),
    StoreDescriptor(
        agent="claude",
        store_id="claude.commands",
        role=StoreRole.INSTRUCTION,
        format=StoreFormat.TEXT,
        path_pattern="${CLAUDE_CONFIG_DIR or ${HOME}/.claude}/commands/",
        env_overrides=("CLAUDE_CONFIG_DIR",),
        observed_version=_CLAUDE_OBSERVED_VERSION,
        observed_at=_CLAUDE_OBSERVED_AT,
        schema_notes="Legacy custom slash-command Markdown loaded through the skill loader.",
        coverage=StoreCoverage.INSPECTABLE,
        search_by_default=False,
        version_strategies=(
            VersionDetectionStrategy.SHAPE_INFERENCE,
            VersionDetectionStrategy.CATALOG_OBSERVATION,
        ),
        discovery=(
            DiscoverySpec(
                store="claude.commands",
                adapter_id="claude.commands_text.v1",
                data_version="claude.commands.markdown.v1",
                path_kind="store_file",
                source_kind="text",
                home_subpath=("commands",),
                glob="*.md",
                path_parts_excluded=(".git",),
            ),
        ),
    ),
    StoreDescriptor(
        agent="claude",
        store_id="claude.project_instructions",
        role=StoreRole.INSTRUCTION,
        format=StoreFormat.TEXT,
        path_pattern="${HOME}/<known_project_root>/.claude/{commands,agents,skills}/",
        env_overrides=("CLAUDE_CONFIG_DIR",),
        observed_version=_CLAUDE_OBSERVED_VERSION,
        observed_at=_CLAUDE_OBSERVED_AT,
        schema_notes=(
            "Project-local commands, agents, and skills. Roots are bounded to "
            "projects already observed in local Claude transcript metadata."
        ),
        coverage=StoreCoverage.INSPECTABLE,
        search_by_default=False,
        version_strategies=(
            VersionDetectionStrategy.SHAPE_INFERENCE,
            VersionDetectionStrategy.CATALOG_OBSERVATION,
        ),
        discovery=(
            DiscoverySpec(
                store="claude.project_instructions",
                adapter_id="claude.project_instruction_text.v1",
                data_version="claude.project_commands.markdown.v1",
                path_kind="store_file",
                source_kind="text",
                root_key="claude_project",
                home_subpath=(".claude", "commands"),
                glob="*.md",
                path_parts_excluded=(".git",),
            ),
            DiscoverySpec(
                store="claude.project_instructions",
                adapter_id="claude.project_instruction_text.v1",
                data_version="claude.project_agents.markdown.v1",
                path_kind="store_file",
                source_kind="text",
                root_key="claude_project",
                home_subpath=(".claude", "agents"),
                glob="*.md",
                path_parts_excluded=(".git",),
            ),
            DiscoverySpec(
                store="claude.project_instructions",
                adapter_id="claude.project_instruction_text.v1",
                data_version="claude.project_skills.markdown.v1",
                path_kind="store_file",
                source_kind="text",
                root_key="claude_project",
                home_subpath=(".claude", "skills"),
                glob="*.md",
                path_parts_excluded=(".git",),
            ),
        ),
    ),
    StoreDescriptor(
        agent="claude",
        store_id="claude.teams",
        role=StoreRole.INSTRUCTION,
        format=StoreFormat.JSON_OBJECT,
        path_pattern="${CLAUDE_CONFIG_DIR or ${HOME}/.claude}/teams/",
        env_overrides=("CLAUDE_CONFIG_DIR",),
        observed_version=_CLAUDE_OBSERVED_VERSION,
        observed_at=_CLAUDE_OBSERVED_AT,
        schema_notes="Team config JSON with member prompts and coordination metadata.",
        coverage=StoreCoverage.INSPECTABLE,
        search_by_default=False,
        version_strategies=(
            VersionDetectionStrategy.SHAPE_INFERENCE,
            VersionDetectionStrategy.CATALOG_OBSERVATION,
        ),
        discovery=(
            DiscoverySpec(
                store="claude.teams",
                adapter_id="claude.teams_json.v1",
                data_version="claude.teams.config_json.v1",
                path_kind="store_file",
                source_kind="json",
                home_subpath=("teams",),
                glob="config.json",
            ),
        ),
    ),
    StoreDescriptor(
        agent="claude",
        store_id="claude.session_env",
        role=StoreRole.APP_STATE,
        format=StoreFormat.OPAQUE,
        path_pattern="${CLAUDE_CONFIG_DIR or ${HOME}/.claude}/session-env/",
        env_overrides=("CLAUDE_CONFIG_DIR",),
        observed_version=_CLAUDE_OBSERVED_VERSION,
        observed_at=_CLAUDE_OBSERVED_AT,
        schema_notes="Environment state captured for active or resumed sessions.",
        coverage=StoreCoverage.PRIVATE,
        search_by_default=False,
    ),
    StoreDescriptor(
        agent="claude",
        store_id="claude.ide",
        role=StoreRole.APP_STATE,
        format=StoreFormat.JSON_OBJECT,
        path_pattern="${CLAUDE_CONFIG_DIR or ${HOME}/.claude}/ide/",
        env_overrides=("CLAUDE_CONFIG_DIR",),
        observed_version=_CLAUDE_OBSERVED_VERSION,
        observed_at=_CLAUDE_OBSERVED_AT,
        schema_notes="IDE integration state and bridge metadata.",
        coverage=StoreCoverage.CATALOG_ONLY,
        search_by_default=False,
        discovery=(
            DiscoverySpec(
                store="claude.ide",
                adapter_id="claude.app_state_json_summary.v1",
                data_version="claude.ide.json.v1",
                path_kind="store_file",
                source_kind="json",
                home_subpath=("ide",),
                glob="*.json",
            ),
        ),
    ),
    StoreDescriptor(
        agent="claude",
        store_id="claude.chrome",
        role=StoreRole.APP_STATE,
        format=StoreFormat.JSON_OBJECT,
        path_pattern="${CLAUDE_CONFIG_DIR or ${HOME}/.claude}/chrome/",
        env_overrides=("CLAUDE_CONFIG_DIR",),
        observed_version=_CLAUDE_OBSERVED_VERSION,
        observed_at=_CLAUDE_OBSERVED_AT,
        schema_notes="Claude-in-Chrome native-host and browser bridge state.",
        coverage=StoreCoverage.CATALOG_ONLY,
        search_by_default=False,
        discovery=(
            DiscoverySpec(
                store="claude.chrome",
                adapter_id="claude.app_state_json_summary.v1",
                data_version="claude.chrome.json.v1",
                path_kind="store_file",
                source_kind="json",
                home_subpath=("chrome",),
                glob="*.json",
            ),
        ),
    ),
    StoreDescriptor(
        agent="claude",
        store_id="claude.native_install",
        role=StoreRole.APP_STATE,
        format=StoreFormat.JSON_OBJECT,
        path_pattern="${CLAUDE_CONFIG_DIR or ${HOME}/.claude}/local/",
        env_overrides=("CLAUDE_CONFIG_DIR",),
        observed_version=_CLAUDE_OBSERVED_VERSION,
        observed_at=_CLAUDE_OBSERVED_AT,
        schema_notes="Native installer and local binary-management state.",
        coverage=StoreCoverage.CATALOG_ONLY,
        search_by_default=False,
        discovery=(
            DiscoverySpec(
                store="claude.native_install",
                adapter_id="claude.app_state_json_summary.v1",
                data_version="claude.native_install.json.v1",
                path_kind="store_file",
                source_kind="json",
                home_subpath=("local",),
                glob="*.json",
            ),
        ),
    ),
    StoreDescriptor(
        agent="claude",
        store_id="claude.jobs",
        role=StoreRole.APP_STATE,
        format=StoreFormat.JSON_OBJECT,
        path_pattern="${CLAUDE_CONFIG_DIR or ${HOME}/.claude}/jobs/",
        env_overrides=("CLAUDE_CONFIG_DIR",),
        observed_version=_CLAUDE_OBSERVED_VERSION,
        observed_at=_CLAUDE_OBSERVED_AT,
        schema_notes="Background job state and metadata, summarized without raw values.",
        coverage=StoreCoverage.CATALOG_ONLY,
        search_by_default=False,
        discovery=(
            DiscoverySpec(
                store="claude.jobs",
                adapter_id="claude.app_state_json_summary.v1",
                data_version="claude.jobs.json.v1",
                path_kind="store_file",
                source_kind="json",
                home_subpath=("jobs",),
                glob="*.json",
            ),
        ),
    ),
    StoreDescriptor(
        agent="claude",
        store_id="claude.uploads",
        role=StoreRole.CACHE,
        format=StoreFormat.OPAQUE,
        path_pattern="${CLAUDE_CONFIG_DIR or ${HOME}/.claude}/uploads/",
        env_overrides=("CLAUDE_CONFIG_DIR",),
        observed_version=_CLAUDE_OBSERVED_VERSION,
        observed_at=_CLAUDE_OBSERVED_AT,
        schema_notes="Attachment upload staging; documented as opaque cache inventory.",
        coverage=StoreCoverage.CATALOG_ONLY,
        search_by_default=False,
    ),
    StoreDescriptor(
        agent="claude",
        store_id="claude.paste_cache",
        role=StoreRole.CACHE,
        format=StoreFormat.OPAQUE,
        path_pattern="${CLAUDE_CONFIG_DIR or ${HOME}/.claude}/paste-cache/",
        env_overrides=("CLAUDE_CONFIG_DIR",),
        observed_version=_CLAUDE_OBSERVED_VERSION,
        observed_at=_CLAUDE_OBSERVED_AT,
        schema_notes="Transient clipboard staging.",
        search_by_default=False,
    ),
    StoreDescriptor(
        agent="claude",
        store_id="claude.plugins_cache",
        role=StoreRole.CACHE,
        format=StoreFormat.OPAQUE,
        path_pattern="${CLAUDE_CONFIG_DIR or ${HOME}/.claude}/plugins/cache/",
        env_overrides=("CLAUDE_CONFIG_DIR",),
        observed_version=_CLAUDE_OBSERVED_VERSION,
        observed_at=_CLAUDE_OBSERVED_AT,
        schema_notes=(
            "Installed plugin bundles. Manifest, command, agent, skill, and hook "
            "instruction surfaces are inspectable; runtime/cache payloads remain opaque."
        ),
        coverage=StoreCoverage.INSPECTABLE,
        search_by_default=False,
        version_strategies=(
            VersionDetectionStrategy.SHAPE_INFERENCE,
            VersionDetectionStrategy.CATALOG_OBSERVATION,
        ),
        discovery=(
            DiscoverySpec(
                store="claude.plugins_cache",
                adapter_id="claude.plugin_manifest_json.v1",
                data_version="claude.plugin_manifest.json.v1",
                path_kind="store_file",
                source_kind="json",
                home_subpath=("plugins", "cache"),
                glob="plugin.json",
                path_parts_required=(".claude-plugin",),
                path_parts_excluded=(".git",),
            ),
            DiscoverySpec(
                store="claude.plugins_cache",
                adapter_id="claude.plugin_instruction_text.v1",
                data_version="claude.plugin_instruction.markdown.v1",
                path_kind="store_file",
                source_kind="text",
                home_subpath=("plugins", "cache"),
                glob="*.md",
                path_parts_required=("commands",),
                path_parts_excluded=(".git",),
            ),
            DiscoverySpec(
                store="claude.plugins_cache",
                adapter_id="claude.plugin_instruction_text.v1",
                data_version="claude.plugin_instruction.markdown.v1",
                path_kind="store_file",
                source_kind="text",
                home_subpath=("plugins", "cache"),
                glob="*.md",
                path_parts_required=("agents",),
                path_parts_excluded=(".git",),
            ),
            DiscoverySpec(
                store="claude.plugins_cache",
                adapter_id="claude.plugin_instruction_text.v1",
                data_version="claude.plugin_instruction.markdown.v1",
                path_kind="store_file",
                source_kind="text",
                home_subpath=("plugins", "cache"),
                glob="*.md",
                path_parts_required=("skills",),
                path_parts_excluded=(".git",),
            ),
            DiscoverySpec(
                store="claude.plugins_cache",
                adapter_id="claude.plugin_hooks_json.v1",
                data_version="claude.plugin_hooks.json.v1",
                path_kind="store_file",
                source_kind="json",
                home_subpath=("plugins", "cache"),
                glob="hooks.json",
                path_parts_required=("hooks",),
                path_parts_excluded=(".git",),
            ),
        ),
    ),
    StoreDescriptor(
        agent="claude",
        store_id="claude.plugins_marketplaces",
        role=StoreRole.INSTRUCTION,
        format=StoreFormat.MARKDOWN_FRONTMATTER,
        path_pattern=(
            "${CLAUDE_CONFIG_DIR or ${HOME}/.claude}/plugins/marketplaces/"
            "<repo>/<plugin>/{agents,commands,skills}/<name>.md"
        ),
        env_overrides=("CLAUDE_CONFIG_DIR",),
        observed_version=_CLAUDE_OBSERVED_VERSION,
        observed_at=_CLAUDE_OBSERVED_AT,
        schema_notes=(
            "Cloned plugin-marketplace repos under "
            "`plugins/marketplaces/<repo>/` holding agent/command/skill "
            "instruction Markdown, including plugins not installed; installed "
            "plugins also resolve under `plugins/cache/` (inspected by "
            "`claude.plugins_cache`)."
        ),
        distinguishes_from=("claude.plugins_cache",),
        coverage=StoreCoverage.CATALOG_ONLY,
        search_by_default=False,
    ),
    StoreDescriptor(
        agent="claude",
        store_id="claude.telemetry",
        role=StoreRole.APP_STATE,
        format=StoreFormat.JSON_OBJECT,
        path_pattern=(
            "${CLAUDE_CONFIG_DIR or ${HOME}/.claude}/telemetry/"
            "1p_failed_events.<session_uuid>.<event_uuid>.json"
        ),
        env_overrides=("CLAUDE_CONFIG_DIR",),
        observed_version=_CLAUDE_OBSERVED_VERSION,
        observed_at=_CLAUDE_OBSERVED_AT,
        schema_notes=(
            "First-party analytics events Claude Code failed to send, kept for a "
            "later retry. Usage telemetry, not conversation content."
        ),
        coverage=StoreCoverage.CATALOG_ONLY,
        search_by_default=False,
    ),
    StoreDescriptor(
        agent="claude",
        store_id="claude.daemon_status",
        role=StoreRole.APP_STATE,
        format=StoreFormat.JSON_OBJECT,
        path_pattern="${CLAUDE_CONFIG_DIR or ${HOME}/.claude}/daemon.status.json",
        env_overrides=("CLAUDE_CONFIG_DIR",),
        observed_version=_CLAUDE_OBSERVED_VERSION,
        observed_at=_CLAUDE_OBSERVED_AT,
        schema_notes=(
            "State of the background daemon: `supervisorPid`, "
            "`supervisorProcStart`, `workers`, and `writtenAt`. Runtime state, not "
            "conversation content."
        ),
        coverage=StoreCoverage.CATALOG_ONLY,
        search_by_default=False,
    ),
    StoreDescriptor(
        agent="claude",
        store_id="claude.mcp_auth_cache",
        role=StoreRole.CACHE,
        format=StoreFormat.JSON_OBJECT,
        path_pattern="${CLAUDE_CONFIG_DIR or ${HOME}/.claude}/mcp-needs-auth-cache.json",
        env_overrides=("CLAUDE_CONFIG_DIR",),
        observed_version=_CLAUDE_OBSERVED_VERSION,
        observed_at=_CLAUDE_OBSERVED_AT,
        schema_notes=(
            "MCP servers waiting for authentication, each server name mapped to "
            "`{id, timestamp}`. Names and times only; no tokens."
        ),
        coverage=StoreCoverage.CATALOG_ONLY,
        search_by_default=False,
    ),
    StoreDescriptor(
        agent="claude",
        store_id="claude.daemon",
        role=StoreRole.APP_STATE,
        format=StoreFormat.OPAQUE,
        path_pattern="${CLAUDE_CONFIG_DIR or ${HOME}/.claude}/daemon/",
        env_overrides=("CLAUDE_CONFIG_DIR",),
        observed_version=_CLAUDE_OBSERVED_VERSION,
        observed_at=_CLAUDE_OBSERVED_AT,
        schema_notes=(
            "Working directory of the background daemon whose state "
            "`claude.daemon_status` records: `attach-journal/`, `dispatch/`, a "
            "`roster.json`, and a `control.key`. The key makes it private: "
            "documented, never enumerated."
        ),
        distinguishes_from=("claude.daemon_status",),
        coverage=StoreCoverage.PRIVATE,
        search_by_default=False,
    ),
    StoreDescriptor(
        agent="claude",
        store_id="claude.rm_guard",
        role=StoreRole.APP_STATE,
        format=StoreFormat.OPAQUE,
        path_pattern="${CLAUDE_CONFIG_DIR or ${HOME}/.claude}/rm-guard/<session_folder>/",
        env_overrides=("CLAUDE_CONFIG_DIR",),
        observed_version=_CLAUDE_OBSERVED_VERSION,
        observed_at=_CLAUDE_OBSERVED_AT,
        schema_notes=(
            "Folders Claude Code puts on `PATH` for shell commands, one per session. A "
            "script there can run in place of `rm`, so Claude Code's file tools refuse to "
            "write into the folder or through a link into it. Executable state, not "
            "conversation content."
        ),
        coverage=StoreCoverage.CATALOG_ONLY,
        search_by_default=False,
    ),
    StoreDescriptor(
        agent="claude",
        store_id="claude.hooks",
        role=StoreRole.APP_STATE,
        format=StoreFormat.TEXT,
        path_pattern="${CLAUDE_CONFIG_DIR or ${HOME}/.claude}/hooks/<hook_script>",
        env_overrides=("CLAUDE_CONFIG_DIR",),
        observed_version=_CLAUDE_OBSERVED_VERSION,
        observed_at=_CLAUDE_OBSERVED_AT,
        schema_notes=(
            "User-written hook scripts that the settings point at. Code, not conversation content."
        ),
        coverage=StoreCoverage.CATALOG_ONLY,
        search_by_default=False,
    ),
    StoreDescriptor(
        agent="claude",
        store_id="claude.policy_limits",
        role=StoreRole.APP_STATE,
        format=StoreFormat.JSON_OBJECT,
        path_pattern=(
            "${CLAUDE_CONFIG_DIR or "
            "${HOME}/.claude}/{policy-limits.json,policy-limits.json.signature.json,policy-limits.json.stamp.json}"
        ),
        env_overrides=("CLAUDE_CONFIG_DIR",),
        observed_version=_CLAUDE_OBSERVED_VERSION,
        observed_at=_CLAUDE_OBSERVED_AT,
        schema_notes=(
            "Organisation policy synced from the server. `policy-limits.json` has "
            "`compliance_taints`, `defaults`, `monitoring_notice`, and `restrictions`; the "
            "`.signature.json` copy has `jws` and `receivedAt`; the `.stamp.json` copy has "
            "`confirmed_at`, `hipaa_seen`, `identity`, `kind`, `sha`, and `v`. Not conversation "
            "content."
        ),
        coverage=StoreCoverage.CATALOG_ONLY,
        search_by_default=False,
    ),
    StoreDescriptor(
        agent="claude",
        store_id="claude.remote_settings",
        role=StoreRole.APP_STATE,
        format=StoreFormat.JSON_OBJECT,
        path_pattern=(
            "${CLAUDE_CONFIG_DIR or ${HOME}/.claude}/"
            "{remote-settings.json,remote-settings.json.synced-at}"
        ),
        env_overrides=("CLAUDE_CONFIG_DIR",),
        observed_version=_CLAUDE_OBSERVED_VERSION,
        observed_at=_CLAUDE_OBSERVED_AT,
        schema_notes=(
            "Remote settings synced from the server: `remote-settings.json`, an "
            "object that was empty when observed, and `remote-settings.json.synced-at`, "
            "a bare number for when it last synced. Not conversation content."
        ),
        coverage=StoreCoverage.CATALOG_ONLY,
        search_by_default=False,
    ),
    StoreDescriptor(
        agent="claude",
        store_id="claude.remote",
        role=StoreRole.CACHE,
        format=StoreFormat.OPAQUE,
        path_pattern="${CLAUDE_CONFIG_DIR or ${HOME}/.claude}/remote/<component>/",
        env_overrides=("CLAUDE_CONFIG_DIR",),
        observed_version=_CLAUDE_OBSERVED_VERSION,
        observed_at=_CLAUDE_OBSERVED_AT,
        schema_notes=(
            "Program and runtime files for remote sessions: `ccd-cli/` holds one "
            "build per version, named `<version>-<hash>`; `run/` and `srv/` hold "
            "runtime files named by hash; `plugins/` was empty when observed. "
            "Not conversation content."
        ),
        coverage=StoreCoverage.CATALOG_ONLY,
        search_by_default=False,
    ),
    StoreDescriptor(
        agent="claude",
        store_id="claude.plugin_directory_cache",
        role=StoreRole.CACHE,
        format=StoreFormat.JSON_OBJECT,
        path_pattern=(
            "${CLAUDE_CONFIG_DIR or ${HOME}/.claude}/plugins/plugin-directory-cache-v2.json"
        ),
        env_overrides=("CLAUDE_CONFIG_DIR",),
        observed_version=_CLAUDE_OBSERVED_VERSION,
        observed_at=_CLAUDE_OBSERVED_AT,
        schema_notes=(
            "The plugin directory fetched from the marketplace: `entryNameClaims`, `entryNames`, "
            "`fetchedAt`, `listings`, and `schemaVersion`. Several megabytes, rebuilt on fetch, "
            "and not conversation content."
        ),
        coverage=StoreCoverage.CATALOG_ONLY,
        search_by_default=False,
    ),
    StoreDescriptor(
        agent="claude",
        store_id="claude.plugins_synced",
        role=StoreRole.CACHE,
        format=StoreFormat.JSON_OBJECT,
        path_pattern=(
            "${CLAUDE_CONFIG_DIR or "
            "${HOME}/.claude}/plugins/synced/<account_org>/{.marketplaces.json,.last-complete-round}"
        ),
        env_overrides=("CLAUDE_CONFIG_DIR",),
        observed_version=_CLAUDE_OBSERVED_VERSION,
        observed_at=_CLAUDE_OBSERVED_AT,
        schema_notes=(
            "Server-synced marketplace state, one directory per account and organisation pair (two "
            "UUIDs joined by an underscore), each with a matching `.bucket-<account_org>` "
            "directory. The names identify an account, so the observer lists the directory once. "
            "Not conversation content."
        ),
        coverage=StoreCoverage.CATALOG_ONLY,
        search_by_default=False,
    ),
    StoreDescriptor(
        agent="claude",
        store_id="claude.mcp_discover_verdicts",
        role=StoreRole.CACHE,
        format=StoreFormat.JSON_OBJECT,
        path_pattern="${CLAUDE_CONFIG_DIR or ${HOME}/.claude}/state/mcp-discover-verdicts.json",
        env_overrides=("CLAUDE_CONFIG_DIR",),
        observed_version=_CLAUDE_OBSERVED_VERSION,
        observed_at=_CLAUDE_OBSERVED_AT,
        schema_notes=(
            "A map from an MCP server id to `{modernProtocolVersion, observedAt}`: what discovery "
            "learned about each server. Not conversation content."
        ),
        coverage=StoreCoverage.CATALOG_ONLY,
        search_by_default=False,
    ),
    StoreDescriptor(
        agent="claude",
        store_id="claude.scratch_dirs",
        role=StoreRole.APP_STATE,
        format=StoreFormat.OPAQUE,
        path_pattern=(
            "${CLAUDE_CONFIG_DIR or ${HOME}/.claude}/"
            "{.cc-writes,bridge-spawn,dev-mods,seed-admin,ssh}/"
        ),
        env_overrides=("CLAUDE_CONFIG_DIR",),
        observed_version=_CLAUDE_OBSERVED_VERSION,
        observed_at=_CLAUDE_OBSERVED_AT,
        schema_notes=(
            "Five directories that appear as Claude Code runs and were empty when "
            "observed: `.cc-writes`, `bridge-spawn`, `dev-mods`, `seed-admin`, "
            "and `ssh`. Their names suggest the features that fill them, which "
            "agentgrep has not seen in use."
        ),
        coverage=StoreCoverage.CATALOG_ONLY,
        search_by_default=False,
    ),
    StoreDescriptor(
        agent="claude",
        store_id="claude.plugins_pins",
        role=StoreRole.CACHE,
        format=StoreFormat.JSON_OBJECT,
        path_pattern="${CLAUDE_CONFIG_DIR or ${HOME}/.claude}/plugins/up-to-date-pins.json",
        env_overrides=("CLAUDE_CONFIG_DIR",),
        observed_version=_CLAUDE_OBSERVED_VERSION,
        observed_at=_CLAUDE_OBSERVED_AT,
        schema_notes=(
            "The plugin update check's record of what it last saw: a `day` and per-plugin "
            "`digests`. Not conversation content."
        ),
        coverage=StoreCoverage.CATALOG_ONLY,
        search_by_default=False,
    ),
    StoreDescriptor(
        agent="claude",
        store_id="claude.plugins_data",
        role=StoreRole.APP_STATE,
        format=StoreFormat.OPAQUE,
        path_pattern="${CLAUDE_CONFIG_DIR or ${HOME}/.claude}/plugins/data/<plugin>/",
        env_overrides=("CLAUDE_CONFIG_DIR",),
        observed_version=_CLAUDE_OBSERVED_VERSION,
        observed_at=_CLAUDE_OBSERVED_AT,
        schema_notes=(
            "One data folder per installed plugin, named after it, for the plugin's "
            "own state. Not searched."
        ),
        coverage=StoreCoverage.CATALOG_ONLY,
        search_by_default=False,
    ),
    StoreDescriptor(
        agent="claude",
        store_id="claude.plugins_store",
        role=StoreRole.APP_STATE,
        format=StoreFormat.JSON_OBJECT,
        path_pattern="${CLAUDE_CONFIG_DIR or ${HOME}/.claude}/plugins/store/<plugin>.json",
        env_overrides=("CLAUDE_CONFIG_DIR",),
        observed_version=_CLAUDE_OBSERVED_VERSION,
        observed_at=_CLAUDE_OBSERVED_AT,
        schema_notes=(
            "One JSON file per built-in plugin, named "
            "`cc-plugin-<name>_builtin-<hash>.json`. Not searched."
        ),
        coverage=StoreCoverage.CATALOG_ONLY,
        search_by_default=False,
    ),
    StoreDescriptor(
        agent="claude",
        store_id="claude.desktop_profile",
        role=StoreRole.CACHE,
        format=StoreFormat.OPAQUE,
        path_pattern=(
            "%APPDATA%/Claude/{Cache,Code Cache,Crashpad,DawnGraphiteCache,"
            "DawnWebGPUCache,Extension State,File System,GPUCache,GPUPersistentCache,"
            "GrShaderCache,Local Storage,Network,Session Storage,ShaderCache,"
            "Shared Dictionary,VideoDecodeStats,WebStorage,blob_storage,"
            "shared_proto_db,DIPS,Local State,Preferences}"
        ),
        platform_variants={
            "win32": (
                "%APPDATA%/Claude/{Cache,Code Cache,Crashpad,DawnGraphiteCache,"
                "DawnWebGPUCache,Extension State,File System,GPUCache,GPUPersistentCache,"
                "GrShaderCache,Local Storage,Network,Session Storage,ShaderCache,"
                "Shared Dictionary,VideoDecodeStats,WebStorage,blob_storage,"
                "shared_proto_db,DIPS,Local State,Preferences}"
            )
        },
        distinguishes_from=("claude.desktop_chat_cache",),
        observed_version=_CLAUDE_OBSERVED_VERSION,
        observed_at=_CLAUDE_OBSERVED_AT,
        schema_notes=(
            "Claude desktop on Windows. Electron's Chromium profile: caches (`Cache`, "
            "`Code Cache`, `GPUCache`, and the Dawn and shader caches), `Local "
            "Storage`, `Session Storage`, `Network` (cookies), `Local State`, and "
            "`Preferences`. Cookies and web storage can hold sign-in tokens, so it is "
            "documented and never enumerated. Its claude.ai IndexedDB is "
            "`claude.desktop_chat_cache`."
        ),
        coverage=StoreCoverage.PRIVATE,
        search_by_default=False,
    ),
    StoreDescriptor(
        agent="claude",
        store_id="claude.desktop_secrets",
        role=StoreRole.APP_STATE,
        format=StoreFormat.JSON_OBJECT,
        path_pattern=(
            "%APPDATA%/Claude/{config.json,ssh-remote-server-state.json,"
            "remote-control-state.json,ccd-ids.json,ant-did,ant-device-registry.json}"
        ),
        platform_variants={
            "win32": (
                "%APPDATA%/Claude/{config.json,ssh-remote-server-state.json,"
                "remote-control-state.json,ccd-ids.json,ant-did,ant-device-registry.json}"
            )
        },
        observed_version=_CLAUDE_OBSERVED_VERSION,
        observed_at=_CLAUDE_OBSERVED_AT,
        schema_notes=(
            "Claude desktop state on Windows that carries secrets or device identity: "
            "`config.json` holds an OAuth token cache beside its window and boot "
            "layout, `ssh-remote-server-state.json` remote-server tokens, "
            "`remote-control-state.json` identities and a telemetry salt, "
            "`ccd-ids.json` a salt, and `ant-did` and `ant-device-registry.json` "
            "device identifiers keyed by account. Documented but never enumerated."
        ),
        coverage=StoreCoverage.PRIVATE,
        search_by_default=False,
    ),
    StoreDescriptor(
        agent="claude",
        store_id="claude.desktop_state",
        role=StoreRole.APP_STATE,
        format=StoreFormat.JSON_OBJECT,
        path_pattern=(
            "%APPDATA%/Claude/{artifact-apps-installed-win32.json,buddy-tokens.json,"
            "ccd-session-presets.json,claude-code-image-pages.json,"
            "claude_desktop_config.json,cowork-enabled-cli-ops.json,"
            "cowork-memory-resets.json,declarative_performance_observer.db,fcache,"
            "git-worktrees.json,last-good-load.json,last-run-marks.json,"
            "launch-image-pages.json,lockfile,mark-launch_in_progress,"
            "mcp-user-tool-toggles.json,plan-usage-history.json,"
            "ready-for-second-start,remote-file-download-parts.json,"
            "window-state.json}"
        ),
        platform_variants={
            "win32": (
                "%APPDATA%/Claude/{artifact-apps-installed-win32.json,buddy-tokens.json,"
                "ccd-session-presets.json,claude-code-image-pages.json,"
                "claude_desktop_config.json,cowork-enabled-cli-ops.json,"
                "cowork-memory-resets.json,declarative_performance_observer.db,fcache,"
                "git-worktrees.json,last-good-load.json,last-run-marks.json,"
                "launch-image-pages.json,lockfile,mark-launch_in_progress,"
                "mcp-user-tool-toggles.json,plan-usage-history.json,"
                "ready-for-second-start,remote-file-download-parts.json,"
                "window-state.json}"
            )
        },
        observed_version=_CLAUDE_OBSERVED_VERSION,
        observed_at=_CLAUDE_OBSERVED_AT,
        schema_notes=(
            "Claude desktop app state on Windows: `claude_desktop_config.json` "
            "(preferences and the Cowork files folder), per-account session presets "
            "and MCP tool toggles, plan usage samples, a daily token count in "
            "`buddy-tokens.json`, git worktree bookkeeping, window and launch state, "
            "a performance database, and the launch markers `lockfile`, "
            "`mark-launch_in_progress`, and `ready-for-second-start`. Not searched."
        ),
        coverage=StoreCoverage.CATALOG_ONLY,
        search_by_default=False,
    ),
    StoreDescriptor(
        agent="claude",
        store_id="claude.desktop_runtime",
        role=StoreRole.APP_STATE,
        format=StoreFormat.OPAQUE,
        path_pattern=(
            "%APPDATA%/Claude/{ChromeNativeHost,claude-code,claude-ssh-remote,"
            "downloads-under-way,git-shadow,logs,plugin-list,rpm,"
            "scheduled-task-grants,scratch-workspaces,sentry,spaces-present,"
            "ssh-cli-cache}/"
        ),
        platform_variants={
            "win32": (
                "%APPDATA%/Claude/{ChromeNativeHost,claude-code,claude-ssh-remote,"
                "downloads-under-way,git-shadow,logs,plugin-list,rpm,"
                "scheduled-task-grants,scratch-workspaces,sentry,spaces-present,"
                "ssh-cli-cache}/"
            )
        },
        distinguishes_from=("claude.desktop_logs",),
        observed_version=_CLAUDE_OBSERVED_VERSION,
        observed_at=_CLAUDE_OBSERVED_AT,
        schema_notes=(
            "Claude desktop working folders on Windows: `claude-code/<version>/` "
            "holds the bundled Claude Code builds, `ChromeNativeHost` the browser "
            "extension's native-messaging manifest, `ssh-cli-cache` a compressed Linux "
            "Claude Code build, `claude-ssh-remote` the Linux SSH helper, `logs` the "
            "older log copy `claude.desktop_logs` names, and "
            "`sentry` crash reports, beside download, plugin-list, scheduled-task "
            "grant, and scratch workspace folders. Not searched."
        ),
        coverage=StoreCoverage.CATALOG_ONLY,
        search_by_default=False,
    ),
)

# Claude Code keeps `~/.claude` and `~/.claude.json` in the user's home on Windows
# too, as a walked Windows profile shows.
_CLAUDE_STORES = with_windows_home_variants(_CLAUDE_STORES, under="${HOME}/.claude")
