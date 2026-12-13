"""windsurf store descriptors for the agentgrep catalogue."""

from __future__ import annotations

from agentgrep.store_catalog._common import _WINDSURF_OBSERVED_AT, with_windows_home_variants
from agentgrep.stores import (
    StoreCoverage,
    StoreDescriptor,
    StoreFormat,
    StoreRole,
)

_WINDSURF_OBSERVED_VERSION = "Windsurf Cascade"
"""App version the Windsurf rows below were verified against.

The observation date lives in ``observed_at`` alone. Repeating it here
is how one row drifted to a date its own module constant disagreed with.
``observations/`` records the store shapes seen at this version.
"""


_WINDSURF_STORES: tuple[StoreDescriptor, ...] = (
    StoreDescriptor(
        agent="windsurf",
        store_id="windsurf.cascade",
        role=StoreRole.PRIMARY_CHAT,
        format=StoreFormat.PROTOBUF,
        path_pattern="${HOME}/.codeium/windsurf/cascade/<session_uuid>.pb",
        platform_variants={"win32": "%USERPROFILE%/.codeium/windsurf/cascade/<session_uuid>.pb"},
        observed_version=_WINDSURF_OBSERVED_VERSION,
        observed_at=_WINDSURF_OBSERVED_AT,
        schema_notes=(
            "Per-session Cascade conversation transcript as opaque binary "
            "(`cascade/<uuid>.pb`, often multi-megabyte). The observed payloads "
            "are high-entropy with no extractable UTF-8 runs and are not "
            "gzip/zlib — they appear encrypted or custom-encoded, so agentgrep "
            "cannot read them. Documented location only; Windsurf is "
            "unsupported. The top-level `~/.codeium/cascade/` directory mirrors "
            "this for the non-Windsurf Codeium install."
        ),
        coverage=StoreCoverage.CATALOG_ONLY,
        search_by_default=False,
    ),
    StoreDescriptor(
        agent="windsurf",
        store_id="windsurf.implicit",
        role=StoreRole.SUPPLEMENTARY_CHAT,
        format=StoreFormat.PROTOBUF,
        path_pattern="${HOME}/.codeium/windsurf/implicit/<uuid>.pb",
        platform_variants={"win32": "%USERPROFILE%/.codeium/windsurf/implicit/<uuid>.pb"},
        observed_version=_WINDSURF_OBSERVED_VERSION,
        observed_at=_WINDSURF_OBSERVED_AT,
        schema_notes=(
            "Implicit/background Cascade context-capture records as opaque, "
            "apparently-encrypted binary. Documented location only; unsupported."
        ),
        distinguishes_from=("windsurf.cascade",),
        coverage=StoreCoverage.CATALOG_ONLY,
        search_by_default=False,
    ),
    StoreDescriptor(
        agent="windsurf",
        store_id="windsurf.chat_state",
        role=StoreRole.SUPPLEMENTARY_CHAT,
        format=StoreFormat.PROTOBUF,
        path_pattern="${HOME}/.codeium/windsurf/chat_state/<name>.pb",
        platform_variants={"win32": "%USERPROFILE%/.codeium/windsurf/chat_state/<name>.pb"},
        observed_version=_WINDSURF_OBSERVED_VERSION,
        observed_at=_WINDSURF_OBSERVED_AT,
        schema_notes=(
            "Per-file chat state for legacy Codeium chat, opaque "
            "apparently-encrypted binary keyed by source file path. Documented "
            "location only; unsupported."
        ),
        distinguishes_from=("windsurf.cascade",),
        coverage=StoreCoverage.CATALOG_ONLY,
        search_by_default=False,
    ),
    StoreDescriptor(
        agent="windsurf",
        store_id="windsurf.memories",
        role=StoreRole.PERSISTENT_MEMORY,
        format=StoreFormat.PROTOBUF,
        path_pattern="${HOME}/.codeium/windsurf/memories/<uuid>.pb",
        platform_variants={"win32": "%USERPROFILE%/.codeium/windsurf/memories/<uuid>.pb"},
        observed_version=_WINDSURF_OBSERVED_VERSION,
        observed_at=_WINDSURF_OBSERVED_AT,
        schema_notes=(
            "Cascade memory entries as opaque, apparently-encrypted binary, one "
            "per uuid. Documented location only; unsupported. The companion "
            "`memories/global_rules.md` is readable Markdown (see "
            "`windsurf.global_rules`)."
        ),
        coverage=StoreCoverage.CATALOG_ONLY,
        search_by_default=False,
    ),
    StoreDescriptor(
        agent="windsurf",
        store_id="windsurf.brain",
        role=StoreRole.PLAN,
        format=StoreFormat.MARKDOWN_FRONTMATTER,
        path_pattern="${HOME}/.codeium/windsurf/brain/<uuid>/plan.md",
        platform_variants={"win32": "%USERPROFILE%/.codeium/windsurf/brain/<uuid>/plan.md"},
        observed_version=_WINDSURF_OBSERVED_VERSION,
        observed_at=_WINDSURF_OBSERVED_AT,
        schema_notes=(
            "Cascade agent-authored implementation plans as Markdown "
            "(`brain/<uuid>/plan.md`). Readable, but documented location only "
            "because Windsurf's conversation transcripts are encrypted and the "
            "agent is unsupported; the companion `plan_metadata.pbtxt` is "
            "protobuf-text metadata."
        ),
        coverage=StoreCoverage.CATALOG_ONLY,
        search_by_default=False,
    ),
    StoreDescriptor(
        agent="windsurf",
        store_id="windsurf.global_rules",
        role=StoreRole.INSTRUCTION,
        format=StoreFormat.TEXT,
        path_pattern="${HOME}/.codeium/windsurf/memories/global_rules.md",
        platform_variants={"win32": "%USERPROFILE%/.codeium/windsurf/memories/global_rules.md"},
        observed_version=_WINDSURF_OBSERVED_VERSION,
        observed_at=_WINDSURF_OBSERVED_AT,
        schema_notes=(
            "User-authored global rules Markdown injected into Cascade "
            "sessions — the Windsurf analogue of Claude's CLAUDE.md. Readable, "
            "but documented location only because the agent is unsupported."
        ),
        coverage=StoreCoverage.CATALOG_ONLY,
        search_by_default=False,
    ),
    StoreDescriptor(
        agent="windsurf",
        store_id="windsurf.app_state",
        role=StoreRole.APP_STATE,
        format=StoreFormat.OPAQUE,
        path_pattern=(
            "${HOME}/.codeium/windsurf/{code_tracker/,codemaps/,context_state/,"
            "database/,recipes/,windsurf/,user_settings.pb}"
        ),
        observed_version=_WINDSURF_OBSERVED_VERSION,
        observed_at=_WINDSURF_OBSERVED_AT,
        schema_notes=(
            "Cascade working folders (code tracker, code maps, context state, a "
            "database folder, recipes, and an inner `windsurf` folder holding "
            "workflows) and protobuf user settings. Not searched."
        ),
        coverage=StoreCoverage.CATALOG_ONLY,
        search_by_default=False,
    ),
    StoreDescriptor(
        agent="windsurf",
        store_id="windsurf.browser",
        role=StoreRole.APP_STATE,
        format=StoreFormat.OPAQUE,
        path_pattern="${HOME}/.codeium/windsurf/{ws-browser,ws-browser-extension}/",
        distinguishes_from=("windsurf.browser_profile",),
        observed_version=_WINDSURF_OBSERVED_VERSION,
        observed_at=_WINDSURF_OBSERVED_AT,
        schema_notes=("Windsurf's built-in browser and its extension. Not searched."),
        coverage=StoreCoverage.CATALOG_ONLY,
        search_by_default=False,
    ),
    StoreDescriptor(
        agent="windsurf",
        store_id="windsurf.browser_profile",
        role=StoreRole.CACHE,
        format=StoreFormat.OPAQUE,
        path_pattern="${HOME}/.codeium/windsurf/ws-browser-profile/",
        observed_version=_WINDSURF_OBSERVED_VERSION,
        observed_at=_WINDSURF_OBSERVED_AT,
        schema_notes=(
            "The built-in browser's profile, with cookies and web storage that can "
            "hold sign-in tokens. Documented but never enumerated."
        ),
        coverage=StoreCoverage.PRIVATE,
        search_by_default=False,
    ),
    StoreDescriptor(
        agent="windsurf",
        store_id="windsurf.installation_id",
        role=StoreRole.APP_STATE,
        format=StoreFormat.TEXT,
        path_pattern="${HOME}/.codeium/windsurf/installation_id",
        observed_version=_WINDSURF_OBSERVED_VERSION,
        observed_at=_WINDSURF_OBSERVED_AT,
        schema_notes="Per-install identifier. Documented but never enumerated.",
        coverage=StoreCoverage.PRIVATE,
        search_by_default=False,
    ),
    StoreDescriptor(
        agent="windsurf",
        store_id="windsurf.desktop_profile",
        role=StoreRole.CACHE,
        format=StoreFormat.OPAQUE,
        path_pattern=(
            "%APPDATA%/{Windsurf,Devin}/{Cache,Code Cache,Crashpad,DawnGraphiteCache,"
            "DawnWebGPUCache,GPUCache,IndexedDB,Local Storage,Network,Service Worker,"
            "Session Storage,Shared Dictionary,WebStorage,blob_storage,DIPS,"
            "Local State,Preferences,SharedStorage}"
        ),
        platform_variants={
            "win32": (
                "%APPDATA%/{Windsurf,Devin}/{Cache,Code Cache,Crashpad,DawnGraphiteCache,"
                "DawnWebGPUCache,GPUCache,IndexedDB,Local Storage,Network,Service Worker,"
                "Session Storage,Shared Dictionary,WebStorage,blob_storage,DIPS,"
                "Local State,Preferences,SharedStorage}"
            )
        },
        observed_version=_WINDSURF_OBSERVED_VERSION,
        observed_at=_WINDSURF_OBSERVED_AT,
        schema_notes=(
            "The Windsurf IDE's and Devin Desktop's Windows apps; Devin Desktop "
            "replaced the IDE and keeps a sibling folder with fewer of these. "
            "Electron's Chromium profile: caches (`Cache`, `Code Cache`, `GPUCache`, "
            "and the Dawn and shader caches), `Local Storage`, `Session Storage`, "
            "`Network` (cookies), `Local State`, and `Preferences`. Cookies and web "
            "storage can hold sign-in tokens, so it is documented and never "
            "enumerated."
        ),
        coverage=StoreCoverage.PRIVATE,
        search_by_default=False,
    ),
    StoreDescriptor(
        agent="windsurf",
        store_id="windsurf.workbench_state",
        role=StoreRole.APP_STATE,
        format=StoreFormat.OPAQUE,
        path_pattern=(
            "%APPDATA%/{Windsurf,Devin}/{Backups,CachedConfigurations,CachedData,"
            "CachedExtensionVSIXs,CachedProfilesData,Workspaces,logs,"
            "languagepacks.json,User/History,User/snippets,User/settings.json,"
            "User/keybindings.json,User/chatLanguageModels.json}"
        ),
        platform_variants={
            "win32": (
                "%APPDATA%/{Windsurf,Devin}/{Backups,CachedConfigurations,CachedData,"
                "CachedExtensionVSIXs,CachedProfilesData,Workspaces,logs,"
                "languagepacks.json,User/History,User/snippets,User/settings.json,"
                "User/keybindings.json,User/chatLanguageModels.json}"
            ),
        },
        observed_version=_WINDSURF_OBSERVED_VERSION,
        observed_at=_WINDSURF_OBSERVED_AT,
        schema_notes=(
            "The editor's own state, as VS Code keeps it: unsaved-file backups, cached "
            "configurations and extension packages, workspaces, logs, language packs, "
            "snippets, user settings and key bindings, chat language model settings, and "
            "`User/History`, the editor's local history of file edits rather than chat. "
            "Devin Desktop's folder had only `languagepacks.json`. Not searched."
        ),
        distinguishes_from=("windsurf.editor_state",),
        coverage=StoreCoverage.CATALOG_ONLY,
        search_by_default=False,
    ),
    StoreDescriptor(
        agent="windsurf",
        store_id="windsurf.editor_state",
        role=StoreRole.APP_STATE,
        format=StoreFormat.SQLITE,
        path_pattern="%APPDATA%/{Windsurf,Devin}/User/{globalStorage,workspaceStorage}/",
        platform_variants={
            "win32": "%APPDATA%/{Windsurf,Devin}/User/{globalStorage,workspaceStorage}/"
        },
        observed_version=_WINDSURF_OBSERVED_VERSION,
        observed_at=_WINDSURF_OBSERVED_AT,
        schema_notes=(
            "The editor's global and per-workspace `state.vscdb` databases and "
            "`storage.json`, which hold sign-in keys named after the account and "
            "telemetry machine ids. Documented but never enumerated."
        ),
        coverage=StoreCoverage.PRIVATE,
        search_by_default=False,
    ),
    StoreDescriptor(
        agent="windsurf",
        store_id="windsurf.machine_id",
        role=StoreRole.APP_STATE,
        format=StoreFormat.TEXT,
        path_pattern="%APPDATA%/{Windsurf,Devin}/machineid",
        platform_variants={"win32": "%APPDATA%/{Windsurf,Devin}/machineid"},
        observed_version=_WINDSURF_OBSERVED_VERSION,
        observed_at=_WINDSURF_OBSERVED_AT,
        schema_notes="Per-install identifier of each app. Documented but never enumerated.",
        coverage=StoreCoverage.PRIVATE,
        search_by_default=False,
    ),
    StoreDescriptor(
        agent="windsurf",
        store_id="windsurf.user_folders",
        role=StoreRole.APP_STATE,
        format=StoreFormat.OPAQUE,
        path_pattern="%USERPROFILE%/{.windsurf,.devin}/{argv.json,.devin-argv-precopy,extensions/}",
        platform_variants={
            "win32": "%USERPROFILE%/{.windsurf,.devin}/{argv.json,.devin-argv-precopy,extensions/}",
        },
        observed_version=_WINDSURF_OBSERVED_VERSION,
        observed_at=_WINDSURF_OBSERVED_AT,
        schema_notes=(
            "The Windsurf IDE's and Devin Desktop's own folders in the Windows profile: "
            "Electron launch flags and the crash reporter's install id in `argv.json`, "
            "with a `.devin-argv-precopy` beside Devin's, and the IDE's installed "
            "`extensions`. Not searched."
        ),
        coverage=StoreCoverage.CATALOG_ONLY,
        search_by_default=False,
    ),
)

# Windsurf keeps `~/.codeium/windsurf` in the user's profile on Windows, as the
# walked Windows profile shows.
_WINDSURF_STORES = with_windows_home_variants(_WINDSURF_STORES)
