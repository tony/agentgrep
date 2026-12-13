"""cursor_ide store descriptors for the agentgrep catalogue."""

from __future__ import annotations

from agentgrep.store_catalog._common import _CURSOR_IDE_OBSERVED_AT
from agentgrep.stores import (
    DiscoverySpec,
    StoreCoverage,
    StoreDescriptor,
    StoreFormat,
    StoreRole,
    VersionDetectionStrategy,
)

_CURSOR_IDE_OBSERVED_VERSION = "Cursor IDE 3.33.34"
"""App version the Cursor IDE rows below were verified against.

The observation date lives in ``observed_at`` alone. Repeating it here
is how one row drifted to a date its own module constant disagreed with.
``observations/`` records the store shapes seen at this version.

The observer reads no version for the desktop app, so its manifest is
``unknown.toml``. This one comes from the ``product.json`` of the WSL
remote-server build the app installed under ``~/.cursor-server/bin/``.
The Windows install directory has no ``product.json`` to read instead:
its ``resources/app`` holds only ``extensions/`` and ``node_modules/``.
"""


_CURSOR_IDE_STORES: tuple[StoreDescriptor, ...] = (
    StoreDescriptor(
        agent="cursor-ide",
        store_id="cursor-ide.state_vscdb",
        role=StoreRole.PRIMARY_CHAT,
        format=StoreFormat.SQLITE,
        path_pattern="${HOME}/.config/Cursor/User/globalStorage/state.vscdb",
        platform_variants={
            "darwin": "${HOME}/Library/Application Support/Cursor/User/globalStorage/state.vscdb",
            "win32": "%APPDATA%/Cursor/User/globalStorage/state.vscdb",
        },
        env_overrides=("AGENTGREP_WSL_USERS_ROOT",),
        observed_version=_CURSOR_IDE_OBSERVED_VERSION,
        observed_at=_CURSOR_IDE_OBSERVED_AT,
        upstream_ref=("agentgrep.parse_cursor_state_db / Cursor state key selectors"),
        schema_notes=(
            "Cursor IDE chat storage; known prompt/chat keys in "
            "`ItemTable`/`cursorDiskKV` hold conversation JSON. agentgrep does "
            "not scan arbitrary state values. Cursor does not publish a formal "
            "schema — agentgrep's parser is the reference implementation. On "
            "WSL the store is discovered under the Windows-host mount too (see "
            "ADR 0009)."
        ),
        sample_record=(
            "ItemTable row: key='workbench.panel.aichat.view...prompts', "
            'value=\'{"prompts":[{"text":"<redacted>","commandType":1}]}\''
        ),
        distinguishes_from=("cursor-cli.transcripts", "cursor-ide.workspace_state"),
        search_notes=(
            "Cursor IDE store, parsed by the current `cursor_ide.state_vscdb_modern.v1` "
            "adapter. Not the same as the Cursor CLI agent transcripts."
        ),
        search_by_default=True,
        discovery=(
            DiscoverySpec(
                store="cursor-ide.state_vscdb",
                adapter_id="cursor_ide.state_vscdb_modern.v1",
                path_kind="sqlite_db",
                source_kind="sqlite",
                root_key="ide_global",
                files=("state.vscdb",),
            ),
            DiscoverySpec(
                store="cursor-ide.state_vscdb",
                adapter_id="cursor_ide.state_vscdb_legacy.v1",
                path_kind="sqlite_db",
                source_kind="sqlite",
                home_subpath=(".cursor",),
                files=("state.vscdb",),
            ),
        ),
    ),
    StoreDescriptor(
        agent="cursor-ide",
        store_id="cursor-ide.workspace_state",
        role=StoreRole.PRIMARY_CHAT,
        format=StoreFormat.SQLITE,
        path_pattern="${HOME}/.config/Cursor/User/workspaceStorage/<hash>/state.vscdb",
        platform_variants={
            "darwin": (
                "${HOME}/Library/Application Support/Cursor/User/workspaceStorage/"
                "<hash>/state.vscdb"
            ),
            "win32": "%APPDATA%/Cursor/User/workspaceStorage/<hash>/state.vscdb",
        },
        env_overrides=("AGENTGREP_WSL_USERS_ROOT",),
        observed_version=_CURSOR_IDE_OBSERVED_VERSION,
        observed_at=_CURSOR_IDE_OBSERVED_AT,
        upstream_ref=("agentgrep.parse_cursor_state_db / Cursor state key selectors"),
        schema_notes=(
            "Per-workspace `state.vscdb`, one per opened project under "
            "`workspaceStorage/<hash>/`. Same `ItemTable` shape as the global "
            "store; the `aiService.prompts` key holds that workspace's prompt "
            "history. The directory hash contributes `origin.cwd_hash`; sibling "
            "`workspace.json` can contribute `origin.cwd`. Reuses the "
            "`cursor_ide.state_vscdb_modern.v1` adapter."
        ),
        distinguishes_from=("cursor-ide.state_vscdb",),
        search_notes=(
            "Per-workspace IDE history, complementing the global "
            "`cursor-ide.state_vscdb`. Parsed by the shared "
            "`cursor_ide.state_vscdb_modern.v1` adapter."
        ),
        search_by_default=True,
        discovery=(
            DiscoverySpec(
                store="cursor-ide.workspace_state",
                adapter_id="cursor_ide.state_vscdb_modern.v1",
                path_kind="sqlite_db",
                source_kind="sqlite",
                glob="*/state.vscdb",
                root_key="ide_workspace",
            ),
        ),
    ),
    StoreDescriptor(
        agent="cursor-ide",
        store_id="cursor-ide.composer_headers",
        role=StoreRole.APP_STATE,
        format=StoreFormat.SQLITE,
        path_pattern="${HOME}/.config/Cursor/User/globalStorage/state.vscdb",
        platform_variants={
            "darwin": "${HOME}/Library/Application Support/Cursor/User/globalStorage/state.vscdb",
            "win32": "%APPDATA%/Cursor/User/globalStorage/state.vscdb",
        },
        observed_version=_CURSOR_IDE_OBSERVED_VERSION,
        observed_at=_CURSOR_IDE_OBSERVED_AT,
        schema_notes=(
            "A third table in the same `state.vscdb` as `ItemTable` and "
            "`cursorDiskKV`, holding one row per session: `composerHeaders("
            "composerId, workspaceId, createdAt, lastUpdatedAt, isArchived, "
            "isSubagent, recency, checkpointAt, value, subagentTypeName)`. The "
            "`value` JSON carries "
            "session identity and origin — `name`, `isWorktree`, `trackedGitRepos`, "
            "`agentLocation`, `workspaceIdentifier`, `referencedPlans`. Notably it "
            "lists sessions that have neither a `composerData:` nor a `bubbleId:` "
            "row, which no other store can see at all. agentgrep reads it as a "
            "lookup: `workspaceIdentifier.uri` gives a composer's working "
            "directory, `workspaceId` its `cwd_hash`, and `name` backs up the "
            "`composerData` title. Sessions only this table knows have no "
            "turns, so they yield no records."
        ),
        distinguishes_from=("cursor-ide.state_vscdb",),
        coverage=StoreCoverage.CATALOG_ONLY,
        search_by_default=False,
        version_strategies=(VersionDetectionStrategy.SHAPE_INFERENCE,),
    ),
    StoreDescriptor(
        agent="cursor-ide",
        store_id="cursor-ide.conversation_search",
        role=StoreRole.CACHE,
        format=StoreFormat.SQLITE,
        path_pattern="${HOME}/.config/Cursor/User/globalStorage/conversation-search.db",
        platform_variants={
            "darwin": (
                "${HOME}/Library/Application Support/Cursor/User/globalStorage/"
                "conversation-search.db"
            ),
            "win32": "%APPDATA%/Cursor/User/globalStorage/conversation-search.db",
        },
        observed_version=_CURSOR_IDE_OBSERVED_VERSION,
        observed_at=_CURSOR_IDE_OBSERVED_AT,
        schema_notes=(
            "Cursor's own FTS5 index over conversation bodies, beside "
            "`state.vscdb`. `conversations(fts_rowid, source, scope, id, title, "
            "updated_at, is_archived, root_fingerprint, cache_fingerprint)` with "
            "`source` constrained to `local` or `cloud-cache`, plus a virtual "
            "`conversation_fts(title, body)` using unicode61. Derived data — the "
            "bodies also live in `cursorDiskKV` — so it is catalogued as a cache "
            "rather than a transcript, and searching it would duplicate hits."
        ),
        distinguishes_from=("cursor-ide.state_vscdb",),
        coverage=StoreCoverage.CATALOG_ONLY,
        search_by_default=False,
        version_strategies=(VersionDetectionStrategy.SHAPE_INFERENCE,),
    ),
    StoreDescriptor(
        agent="cursor-ide",
        store_id="cursor-ide.server_log",
        role=StoreRole.APP_STATE,
        format=StoreFormat.TEXT,
        path_pattern="${HOME}/.cursor-server/.<commit>.log",
        observed_version=_CURSOR_IDE_OBSERVED_VERSION,
        observed_at=_CURSOR_IDE_OBSERVED_AT,
        schema_notes=(
            "The remote server's startup log for one build, named by the build's commit: the "
            "address it bound and the extension host's port. Runtime state, not conversation "
            "content."
        ),
        coverage=StoreCoverage.CATALOG_ONLY,
        search_by_default=False,
    ),
    StoreDescriptor(
        agent="cursor-ide",
        store_id="cursor-ide.server_token",
        role=StoreRole.APP_STATE,
        format=StoreFormat.TEXT,
        path_pattern="${HOME}/.cursor-server/.<commit>.token",
        observed_version=_CURSOR_IDE_OBSERVED_VERSION,
        observed_at=_CURSOR_IDE_OBSERVED_AT,
        schema_notes=(
            "The connection token for one remote-server build, named by its commit. A credential, "
            "so it is documented and never enumerated."
        ),
        coverage=StoreCoverage.PRIVATE,
        search_by_default=False,
    ),
    StoreDescriptor(
        agent="cursor-ide",
        store_id="cursor-ide.molten",
        role=StoreRole.PRIMARY_CHAT,
        format=StoreFormat.SQLITE,
        path_pattern="${HOME}/.config/Cursor/molten/molten-search-index.sqlite",
        platform_variants={
            "darwin": (
                "${HOME}/Library/Application Support/Cursor/molten/molten-search-index.sqlite"
            ),
            "win32": "%APPDATA%/Cursor/molten/molten-search-index.sqlite",
        },
        distinguishes_from=("cursor-ide.state_vscdb",),
        observed_version=_CURSOR_IDE_OBSERVED_VERSION,
        observed_at=_CURSOR_IDE_OBSERVED_AT,
        schema_notes=(
            "The search index of Cursor's agent window. `sessions` (`session_id`, `host`, "
            "`root`, `title`, `updated_at`, `workspace`, `project`, `pr_url`, `side_chat`, "
            "`branches`) and `turns` (`session`, `turn`, `blob`, `user`, `steps`), with "
            "`messages` linking them and FTS5 tables `bodies` and `titles`. Beside it, "
            "`molten-store-index.sqlite` and `scm-metadata.sqlite` index cloud stores and pull "
            "requests, and JSON files hold preferences and window state. One session on the "
            "Windows side; the Linux path is inferred from Cursor's other rows. agentgrep does "
            "not read it."
        ),
        coverage=StoreCoverage.CATALOG_ONLY,
        search_by_default=False,
    ),
    StoreDescriptor(
        agent="cursor-ide",
        store_id="cursor-ide.desktop_profile",
        role=StoreRole.CACHE,
        format=StoreFormat.OPAQUE,
        path_pattern=(
            "${HOME}/.config/Cursor/{Cache,Code Cache,Crashpad,DawnGraphiteCache,"
            "DawnWebGPUCache,GPUCache,IndexedDB,Local Storage,Network,Partitions,"
            "Service Worker,Session Storage,Shared Dictionary,WebStorage,"
            "blob_storage,DIPS,Local State,Preferences,SharedStorage}"
        ),
        platform_variants={
            "win32": (
                "%APPDATA%/Cursor/{Cache,Code Cache,Crashpad,DawnGraphiteCache,"
                "DawnWebGPUCache,GPUCache,IndexedDB,Local Storage,Network,Partitions,"
                "Service Worker,Session Storage,Shared Dictionary,WebStorage,"
                "blob_storage,DIPS,Local State,Preferences,SharedStorage}"
            )
        },
        observed_version=_CURSOR_IDE_OBSERVED_VERSION,
        observed_at=_CURSOR_IDE_OBSERVED_AT,
        schema_notes=(
            "Cursor IDE's desktop app. Electron's Chromium profile: caches (`Cache`, "
            "`Code Cache`, `GPUCache`, and the Dawn and shader caches), `Local "
            "Storage`, `Session Storage`, `Network` (cookies), `Local State`, and "
            "`Preferences`. Cookies and web storage can hold sign-in tokens, so it is "
            "documented and never enumerated."
        ),
        coverage=StoreCoverage.PRIVATE,
        search_by_default=False,
    ),
    StoreDescriptor(
        agent="cursor-ide",
        store_id="cursor-ide.workbench_state",
        role=StoreRole.APP_STATE,
        format=StoreFormat.OPAQUE,
        path_pattern=(
            "${HOME}/.config/Cursor/{Backups,CachedConfigurations,CachedData,"
            "CachedExtensionVSIXs,CachedProfilesData,Workspaces,logs,User/History,"
            "User/snippets,User/settings.json,User/keybindings.json,"
            "languagepacks.json,agent-harness,anysphereVerifiedExtensionBundles,"
            "dune-reliability,process-monitor,sentry,"
            "cursor-update-pending-events.json}"
        ),
        platform_variants={
            "win32": (
                "%APPDATA%/Cursor/{Backups,CachedConfigurations,CachedData,"
                "CachedExtensionVSIXs,CachedProfilesData,Workspaces,logs,User/History,"
                "User/snippets,User/settings.json,User/keybindings.json,"
                "languagepacks.json,agent-harness,anysphereVerifiedExtensionBundles,"
                "dune-reliability,process-monitor,sentry,"
                "cursor-update-pending-events.json}"
            )
        },
        observed_version=_CURSOR_IDE_OBSERVED_VERSION,
        observed_at=_CURSOR_IDE_OBSERVED_AT,
        schema_notes=(
            "The editor's own state, as VS Code keeps it: unsaved-file backups, "
            "cached configurations, extension packages and profile data, workspaces, "
            "logs, snippets, user settings and key bindings, and `User/History`, the "
            "editor's local history of file edits rather than chat. Cursor adds "
            "agent-harness, verified extension bundle, reliability, process-monitor, "
            "crash report, and update-event files. Not searched."
        ),
        coverage=StoreCoverage.CATALOG_ONLY,
        search_by_default=False,
    ),
    StoreDescriptor(
        agent="cursor-ide",
        store_id="cursor-ide.install_ids",
        role=StoreRole.APP_STATE,
        format=StoreFormat.TEXT,
        path_pattern="${HOME}/.config/Cursor/{machineid,.updaterId}",
        platform_variants={"win32": "%APPDATA%/Cursor/{machineid,.updaterId}"},
        observed_version=_CURSOR_IDE_OBSERVED_VERSION,
        observed_at=_CURSOR_IDE_OBSERVED_AT,
        schema_notes=(
            "Per-install identifiers: `machineid` and the updater's `.updaterId`. "
            "Documented but never enumerated."
        ),
        coverage=StoreCoverage.PRIVATE,
        search_by_default=False,
    ),
    StoreDescriptor(
        agent="cursor-ide",
        store_id="cursor-ide.molten_state",
        role=StoreRole.APP_STATE,
        format=StoreFormat.JSON_OBJECT,
        path_pattern=(
            "${HOME}/.config/Cursor/molten/{compile-cache,logs,media-cache,"
            "cloud-recents.json,daemon-workspaces-sync.json,"
            "molten-store-index.sqlite,prefs.json,proxy-routes.json,"
            "remote-agents.json,run-modes.json,scm-metadata.sqlite,"
            "sidebar-state.json,storage-copied-to-cursor-file-origin,"
            "synced-settings.json,telemetry-pending.json,"
            "vscode-db-import-appearance-backfill.json,"
            "vscode-db-import-milestone.json,"
            "vscode-db-import-multi-root-regroup.json,vscode-db-import-pending.json,"
            "window-session.json,window-state.json,worktree-limits.json}"
        ),
        platform_variants={
            "win32": (
                "%APPDATA%/Cursor/molten/{compile-cache,logs,media-cache,"
                "cloud-recents.json,daemon-workspaces-sync.json,"
                "molten-store-index.sqlite,prefs.json,proxy-routes.json,"
                "remote-agents.json,run-modes.json,scm-metadata.sqlite,"
                "sidebar-state.json,storage-copied-to-cursor-file-origin,"
                "synced-settings.json,telemetry-pending.json,"
                "vscode-db-import-appearance-backfill.json,"
                "vscode-db-import-milestone.json,"
                "vscode-db-import-multi-root-regroup.json,vscode-db-import-pending.json,"
                "window-session.json,window-state.json,worktree-limits.json}"
            )
        },
        distinguishes_from=("cursor-ide.molten",),
        observed_version=_CURSOR_IDE_OBSERVED_VERSION,
        observed_at=_CURSOR_IDE_OBSERVED_AT,
        schema_notes=(
            "State of Cursor's agent window beside its search index: preferences and "
            "run modes, `sidebar-state.json` (pinned, archived, and muted sessions, "
            "PR links, and unsent `drafts`), cloud recents and remote agents keyed by "
            "account, synced settings, worktree limits, window state, markers from "
            "importing the editor's chat database, `molten-store-index.sqlite` "
            "(`files`, `seen`, `stores`), `scm-metadata.sqlite` (pull requests and "
            "their agent links), and compile, media, and log folders. Not searched."
        ),
        coverage=StoreCoverage.CATALOG_ONLY,
        search_by_default=False,
    ),
    StoreDescriptor(
        agent="cursor-ide",
        store_id="cursor-ide.molten_account",
        role=StoreRole.APP_STATE,
        format=StoreFormat.JSON_OBJECT,
        path_pattern=(
            "${HOME}/.config/Cursor/molten/{account-plan.json,hosted-account.json,"
            "client-instance-id}"
        ),
        platform_variants={
            "win32": (
                "%APPDATA%/Cursor/molten/{account-plan.json,hosted-account.json,client-instance-id}"
            )
        },
        observed_version=_CURSOR_IDE_OBSERVED_VERSION,
        observed_at=_CURSOR_IDE_OBSERVED_AT,
        schema_notes=(
            "Account identity for Cursor's agent window: `authId`, plan type, "
            "enterprise and team ids, and a client instance id. Documented but never "
            "enumerated."
        ),
        coverage=StoreCoverage.PRIVATE,
        search_by_default=False,
    ),
)
