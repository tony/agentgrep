"""antigravity_ide store descriptors for the agentgrep catalogue."""

from __future__ import annotations

from agentgrep.store_catalog._common import (
    _ANTIGRAVITY_IDE_OBSERVED_AT,
    with_windows_home_variants,
)
from agentgrep.stores import (
    DiscoverySpec,
    StoreCoverage,
    StoreDescriptor,
    StoreFormat,
    StoreRole,
)

_ANTIGRAVITY_IDE_OBSERVED_VERSION = "Antigravity 2.38.0"
"""App version the antigravity-ide rows below were verified against.

The observation date lives in ``observed_at`` alone. Repeating it here
is how one row drifted to a date its own module constant disagreed with.
``observations/`` records the store shapes seen at this version.

The version is the WSL remote-server build under
``~/.antigravity-server/bin/``, the build that last wrote the stores below.
Antigravity 2 is an Electron desktop app, not a VS Code fork: its server
keeps ``bin/<version>/language_server`` and no ``product.json``, so the
folder name is the version. Antigravity 1 kept ``bin/<commit>/product.json``
with the app version in ``ideVersion``. The Windows app installed beside it
is Antigravity 2.40.0; it keeps its own ``.gemini/antigravity`` tree in the
Windows profile, which the rows under that folder name in their ``win32``
variants, and its Electron profile under ``%APPDATA%/Antigravity``.
"""


_ANTIGRAVITY_IDE_STORES: tuple[StoreDescriptor, ...] = (
    StoreDescriptor(
        agent="antigravity-ide",
        store_id="antigravity-ide.conversations",
        role=StoreRole.PRIMARY_CHAT,
        format=StoreFormat.PROTOBUF,
        path_pattern="${HOME}/.gemini/antigravity/conversations/<conversation_uuid>.pb",
        observed_version=_ANTIGRAVITY_IDE_OBSERVED_VERSION,
        observed_at=_ANTIGRAVITY_IDE_OBSERVED_AT,
        schema_notes=(
            "Per-conversation transcripts as loose `.pb` files. The observed "
            "payloads are high-entropy with no extractable UTF-8 runs, no "
            "protobuf field framing, and are not gzip/zlib — they appear "
            "encrypted or custom-encoded, so agentgrep cannot read them. The "
            "encryption is on the loose `.pb` file, not on protobuf: the "
            "sibling `user_settings.pb` is plaintext protobuf, and the "
            "protobuf blobs inside `antigravity-cli.conversations` SQLite rows "
            "still decode. Documented location only; unsupported for search."
        ),
        coverage=StoreCoverage.CATALOG_ONLY,
        search_by_default=False,
    ),
    StoreDescriptor(
        agent="antigravity-ide",
        store_id="antigravity-ide.implicit",
        role=StoreRole.SUPPLEMENTARY_CHAT,
        format=StoreFormat.PROTOBUF,
        path_pattern="${HOME}/.gemini/antigravity/implicit/<conversation_uuid>.pb",
        observed_version=_ANTIGRAVITY_IDE_OBSERVED_VERSION,
        observed_at=_ANTIGRAVITY_IDE_OBSERVED_AT,
        schema_notes=(
            "Implicit/background conversation captures as loose `.pb` files, "
            "with the same high-entropy, apparently-encrypted payload shape as "
            "`antigravity-ide.conversations`. Documented location only; "
            "unsupported for search."
        ),
        distinguishes_from=("antigravity-ide.conversations",),
        coverage=StoreCoverage.CATALOG_ONLY,
        search_by_default=False,
    ),
    StoreDescriptor(
        agent="antigravity-ide",
        store_id="antigravity-ide.brain",
        role=StoreRole.PLAN,
        format=StoreFormat.TEXT,
        path_pattern="${HOME}/.gemini/antigravity/brain/**/*.md",
        observed_version=_ANTIGRAVITY_IDE_OBSERVED_VERSION,
        observed_at=_ANTIGRAVITY_IDE_OBSERVED_AT,
        schema_notes="Markdown planning and memory artifacts, not prompt recall.",
        search_by_default=False,
        search_notes="Inspectable only; not searched by default.",
        discovery=(
            DiscoverySpec(
                store="antigravity-ide.brain",
                adapter_id="antigravity_ide.brain_text.v1",
                data_version="antigravity_ide.brain_text.v1",
                path_kind="store_file",
                source_kind="text",
                home_subpath=("brain",),
                glob="**/*.md",
            ),
        ),
    ),
    StoreDescriptor(
        agent="antigravity-ide",
        store_id="antigravity-ide.brain_resolved",
        role=StoreRole.PLAN,
        format=StoreFormat.TEXT,
        path_pattern="${HOME}/.gemini/antigravity/brain/<uuid>/task.md.resolved",
        observed_version=_ANTIGRAVITY_IDE_OBSERVED_VERSION,
        observed_at=_ANTIGRAVITY_IDE_OBSERVED_AT,
        schema_notes=(
            "Expanded task Markdown (`task.md.resolved` plus numbered "
            "`.resolved.0..N` snapshots) that the `**/*.md` brain glob cannot "
            "reach because of the `.resolved` suffix. Readable plan text, "
            "inspectable opt-in."
        ),
        distinguishes_from=("antigravity-ide.brain",),
        search_by_default=False,
        discovery=(
            DiscoverySpec(
                store="antigravity-ide.brain_resolved",
                adapter_id="antigravity_ide.brain_resolved_text.v1",
                path_kind="store_file",
                source_kind="text",
                home_subpath=("brain",),
                glob="**/task.md.resolved*",
            ),
        ),
    ),
    StoreDescriptor(
        agent="antigravity-ide",
        store_id="antigravity-ide.skills",
        role=StoreRole.INSTRUCTION,
        format=StoreFormat.MARKDOWN_FRONTMATTER,
        path_pattern="${HOME}/.gemini/antigravity/skills/**/*.md",
        observed_version=_ANTIGRAVITY_IDE_OBSERVED_VERSION,
        observed_at=_ANTIGRAVITY_IDE_OBSERVED_AT,
        schema_notes="Markdown skill definitions and instructions, not conversation history.",
        search_by_default=False,
        search_notes="Inspectable only; not searched by default.",
        discovery=(
            DiscoverySpec(
                store="antigravity-ide.skills",
                adapter_id="antigravity_ide.skills_text.v1",
                data_version="antigravity_ide.skills_text.v1",
                path_kind="store_file",
                source_kind="text",
                home_subpath=("skills",),
                glob="**/*.md",
            ),
        ),
    ),
    StoreDescriptor(
        agent="antigravity-ide",
        store_id="antigravity-ide.user_settings",
        role=StoreRole.APP_STATE,
        format=StoreFormat.PROTOBUF,
        path_pattern="${HOME}/.gemini/antigravity/user_settings.pb",
        platform_variants={"win32": "%USERPROFILE%/.gemini/antigravity/user_settings.pb"},
        observed_version=_ANTIGRAVITY_IDE_OBSERVED_VERSION,
        observed_at=_ANTIGRAVITY_IDE_OBSERVED_AT,
        schema_notes="Protobuf user settings. Configuration, not chat content.",
        search_by_default=False,
    ),
    StoreDescriptor(
        agent="antigravity-ide",
        store_id="antigravity-ide.mcp_config",
        role=StoreRole.APP_STATE,
        format=StoreFormat.JSON_OBJECT,
        path_pattern="${HOME}/.gemini/antigravity/mcp_config.json",
        observed_version=_ANTIGRAVITY_IDE_OBSERVED_VERSION,
        observed_at=_ANTIGRAVITY_IDE_OBSERVED_AT,
        schema_notes="MCP server configuration. Configuration, not chat content.",
        search_by_default=False,
    ),
    StoreDescriptor(
        agent="antigravity-ide",
        store_id="antigravity-ide.server",
        role=StoreRole.SOURCE_TREE,
        format=StoreFormat.OPAQUE,
        path_pattern="${HOME}/.antigravity-server/",
        observed_version=_ANTIGRAVITY_IDE_OBSERVED_VERSION,
        observed_at=_ANTIGRAVITY_IDE_OBSERVED_AT,
        schema_notes="Local IDE server state and binaries. Not conversation history.",
        search_by_default=False,
    ),
    StoreDescriptor(
        agent="antigravity-ide",
        store_id="antigravity-ide.cache",
        role=StoreRole.CACHE,
        format=StoreFormat.OPAQUE,
        path_pattern="${HOME}/.cache/antigravity/staging/",
        observed_version=_ANTIGRAVITY_IDE_OBSERVED_VERSION,
        observed_at=_ANTIGRAVITY_IDE_OBSERVED_AT,
        schema_notes="Staging cache files. Cache state, not conversation history.",
        search_by_default=False,
    ),
    StoreDescriptor(
        agent="antigravity-ide",
        store_id="antigravity-ide.conversation_summaries",
        role=StoreRole.SUPPLEMENTARY_CHAT,
        format=StoreFormat.SQLITE,
        path_pattern="${HOME}/.gemini/antigravity/conversation_summaries.db",
        platform_variants={"win32": "%USERPROFILE%/.gemini/antigravity/conversation_summaries.db"},
        distinguishes_from=("antigravity-ide.conversations", "antigravity-ide.hub_summaries"),
        observed_version=_ANTIGRAVITY_IDE_OBSERVED_VERSION,
        observed_at=_ANTIGRAVITY_IDE_OBSERVED_AT,
        schema_notes=(
            "Plain SQLite that Antigravity 2 keeps beside its conversations. "
            "`conversation_summaries` has one row per conversation: `title` and `preview` as "
            "text, `raw_summary` as a blob, `step_count`, `last_modified_time`, "
            "`last_user_input_time`, `workspace_uris`, `project_id`, `agent_name`, `source`, "
            "`status`, and parent and battle links. `conversations_fts` is an FTS5 index over "
            "chunks of whole conversations, with `title`, `workspace`, `project`, `user_body`, "
            "and `agent_body` stored as text. Here 503 summaries and 8 indexed chunks; the "
            "Windows copy was empty. agentgrep does not read it."
        ),
        coverage=StoreCoverage.CATALOG_ONLY,
        search_by_default=False,
    ),
    StoreDescriptor(
        agent="antigravity-ide",
        store_id="antigravity-ide.hub_summaries",
        role=StoreRole.CACHE,
        format=StoreFormat.PROTOBUF,
        path_pattern="${HOME}/.gemini/antigravity/agyhub_summaries_proto.pb",
        distinguishes_from=("antigravity-ide.conversation_summaries",),
        observed_version=_ANTIGRAVITY_IDE_OBSERVED_VERSION,
        observed_at=_ANTIGRAVITY_IDE_OBSERVED_AT,
        schema_notes=(
            "An undecoded protobuf blob of conversation summaries, 765 KB here, with long "
            "readable UTF-8 runs. It is the desktop app's counterpart of agy's "
            "`jetbox_summaries_proto.pb`. agentgrep has not decoded it."
        ),
        coverage=StoreCoverage.CATALOG_ONLY,
        search_by_default=False,
    ),
    StoreDescriptor(
        agent="antigravity-ide",
        store_id="antigravity-ide.state",
        role=StoreRole.APP_STATE,
        format=StoreFormat.TEXT,
        path_pattern="${HOME}/.gemini/antigravity/antigravity_state.pbtxt",
        platform_variants={"win32": "%USERPROFILE%/.gemini/antigravity/antigravity_state.pbtxt"},
        observed_version=_ANTIGRAVITY_IDE_OBSERVED_VERSION,
        observed_at=_ANTIGRAVITY_IDE_OBSERVED_AT,
        schema_notes=(
            "Protobuf text format: onboarding progress, `seen_nuxs`, migration flags "
            "(`migrate_convos_into_projects`, `migrate_retroactive_projects`), `product_skin`, "
            "`installation_uuid`, and `last_selected_agent_model`. The desktop app's "
            "counterpart of agy's `jetski_state.pbtxt`. Not conversation content."
        ),
        coverage=StoreCoverage.CATALOG_ONLY,
        search_by_default=False,
    ),
    StoreDescriptor(
        agent="antigravity-ide",
        store_id="antigravity-ide.runtime",
        role=StoreRole.SOURCE_TREE,
        format=StoreFormat.OPAQUE,
        path_pattern="${HOME}/.gemini/antigravity/{bin,lib,builtin}/",
        platform_variants={"win32": "%USERPROFILE%/.gemini/antigravity/{bin,lib,builtin}/"},
        observed_version=_ANTIGRAVITY_IDE_OBSERVED_VERSION,
        observed_at=_ANTIGRAVITY_IDE_OBSERVED_AT,
        schema_notes=(
            "What Antigravity 2 unpacks on first run: `bin/agentapi` (`agentapi.bat` on "
            "Windows), `lib/node_modules/sidecar_sdk`, and `builtin/`, which holds bundled "
            "`skills/`, `plugins/`, and `contrib/` behind a `.manifest` and `.checksum`. "
            "Shipped code and instructions, not history."
        ),
        coverage=StoreCoverage.CATALOG_ONLY,
        search_by_default=False,
    ),
    StoreDescriptor(
        agent="antigravity-ide",
        store_id="antigravity-ide.runtime_state",
        role=StoreRole.APP_STATE,
        format=StoreFormat.OPAQUE,
        path_pattern="${HOME}/.gemini/antigravity/{crashes,daemon,sidecar_data}/",
        platform_variants={
            "win32": "%USERPROFILE%/.gemini/antigravity/{crashes,daemon,sidecar_data}/"
        },
        observed_version=_ANTIGRAVITY_IDE_OBSERVED_VERSION,
        observed_at=_ANTIGRAVITY_IDE_OBSERVED_AT,
        schema_notes=(
            "Runtime directories: crash dumps, daemon state, and a log directory per sidecar "
            "under `sidecar_data/`. `crashes/` and `daemon/` were empty when observed."
        ),
        coverage=StoreCoverage.CATALOG_ONLY,
        search_by_default=False,
    ),
    StoreDescriptor(
        agent="antigravity-ide",
        store_id="antigravity-ide.plugin_data",
        role=StoreRole.APP_STATE,
        format=StoreFormat.OPAQUE,
        path_pattern="${HOME}/.gemini/antigravity/plugin_data/<plugin>/",
        distinguishes_from=("antigravity-cli.plugin_data",),
        observed_version=_ANTIGRAVITY_IDE_OBSERVED_VERSION,
        observed_at=_ANTIGRAVITY_IDE_OBSERVED_AT,
        schema_notes=(
            "A directory per installed plugin for the plugin's own state, as in agy's "
            "`plugin_data/`."
        ),
        coverage=StoreCoverage.CATALOG_ONLY,
        search_by_default=False,
    ),
    StoreDescriptor(
        agent="antigravity-ide",
        store_id="antigravity-ide.marketplaces",
        role=StoreRole.CACHE,
        format=StoreFormat.JSON_OBJECT,
        path_pattern="${HOME}/.gemini/antigravity/cache/marketplaces/<marketplace>/",
        observed_version=_ANTIGRAVITY_IDE_OBSERVED_VERSION,
        observed_at=_ANTIGRAVITY_IDE_OBSERVED_AT,
        schema_notes=(
            "Cached plugin marketplace listings, one directory per marketplace, holding JSON. "
            "Cache state, not conversation history."
        ),
        coverage=StoreCoverage.CATALOG_ONLY,
        search_by_default=False,
    ),
    StoreDescriptor(
        agent="antigravity-ide",
        store_id="antigravity-ide.standalone_oauth",
        role=StoreRole.APP_STATE,
        format=StoreFormat.OPAQUE,
        path_pattern="${HOME}/.gemini/jetski-standalone-oauth-token",
        observed_version=_ANTIGRAVITY_IDE_OBSERVED_VERSION,
        observed_at=_ANTIGRAVITY_IDE_OBSERVED_AT,
        schema_notes=(
            "OAuth token material, written when Antigravity 2 was installed; `jetski` is "
            "Antigravity's internal name for its agent. Documented but never enumerated."
        ),
        coverage=StoreCoverage.PRIVATE,
        search_by_default=False,
    ),
    StoreDescriptor(
        agent="antigravity-ide",
        store_id="antigravity-ide.installation_id",
        role=StoreRole.APP_STATE,
        format=StoreFormat.TEXT,
        path_pattern="${HOME}/.gemini/antigravity/installation_id",
        observed_version=_ANTIGRAVITY_IDE_OBSERVED_VERSION,
        observed_at=_ANTIGRAVITY_IDE_OBSERVED_AT,
        schema_notes="Per-install identifier. Documented but never enumerated.",
        coverage=StoreCoverage.PRIVATE,
        search_by_default=False,
    ),
    StoreDescriptor(
        agent="antigravity-ide",
        store_id="antigravity-ide.desktop_profile",
        role=StoreRole.CACHE,
        format=StoreFormat.OPAQUE,
        path_pattern=(
            "%APPDATA%/Antigravity/{Cache,Code Cache,DawnGraphiteCache,"
            "DawnWebGPUCache,GPUCache,GPUPersistentCache,GrShaderCache,Local Storage,"
            "Network,Partitions,Session Storage,ShaderCache,Shared Dictionary,"
            "blob_storage,DIPS,Local State,Preferences}"
        ),
        platform_variants={
            "win32": (
                "%APPDATA%/Antigravity/{Cache,Code Cache,DawnGraphiteCache,"
                "DawnWebGPUCache,GPUCache,GPUPersistentCache,GrShaderCache,Local Storage,"
                "Network,Partitions,Session Storage,ShaderCache,Shared Dictionary,"
                "blob_storage,DIPS,Local State,Preferences}"
            )
        },
        observed_version=_ANTIGRAVITY_IDE_OBSERVED_VERSION,
        observed_at=_ANTIGRAVITY_IDE_OBSERVED_AT,
        schema_notes=(
            "Antigravity's Windows desktop app. Electron's Chromium profile: caches "
            "(`Cache`, `Code Cache`, `GPUCache`, and the Dawn and shader caches), "
            "`Local Storage`, `Session Storage`, `Network` (cookies), `Local State`, "
            "and `Preferences`. Cookies and web storage can hold sign-in tokens, so "
            "it is documented and never enumerated."
        ),
        coverage=StoreCoverage.PRIVATE,
        search_by_default=False,
    ),
    StoreDescriptor(
        agent="antigravity-ide",
        store_id="antigravity-ide.desktop_identity",
        role=StoreRole.APP_STATE,
        format=StoreFormat.OPAQUE,
        path_pattern="%APPDATA%/Antigravity/{.updaterId,credential-user-scope}",
        platform_variants={"win32": "%APPDATA%/Antigravity/{.updaterId,credential-user-scope}"},
        observed_version=_ANTIGRAVITY_IDE_OBSERVED_VERSION,
        observed_at=_ANTIGRAVITY_IDE_OBSERVED_AT,
        schema_notes=(
            "The updater's install id and the desktop app's credential scope. "
            "Documented but never enumerated."
        ),
        coverage=StoreCoverage.PRIVATE,
        search_by_default=False,
    ),
    StoreDescriptor(
        agent="antigravity-ide",
        store_id="antigravity-ide.desktop_state",
        role=StoreRole.APP_STATE,
        format=StoreFormat.JSON_OBJECT,
        path_pattern=(
            "%APPDATA%/Antigravity/{bin,logs,app_storage.json,window_state.json,"
            "wsl_state.json,declarative_performance_observer.db}"
        ),
        platform_variants={
            "win32": (
                "%APPDATA%/Antigravity/{bin,logs,app_storage.json,window_state.json,"
                "wsl_state.json,declarative_performance_observer.db}"
            )
        },
        observed_version=_ANTIGRAVITY_IDE_OBSERVED_VERSION,
        observed_at=_ANTIGRAVITY_IDE_OBSERVED_AT,
        schema_notes=(
            "Antigravity's Windows desktop app state: its `bin` and `logs` folders, "
            "app storage, window and WSL state, and a performance database. Not searched."
        ),
        coverage=StoreCoverage.CATALOG_ONLY,
        search_by_default=False,
    ),
)

# The Windows app keeps its own `.gemini/antigravity` tree in the user's profile;
# `~/.antigravity-server` and `~/.cache/antigravity` belong to the Linux remote
# server.
_ANTIGRAVITY_IDE_STORES = with_windows_home_variants(
    _ANTIGRAVITY_IDE_STORES,
    under="${HOME}/.gemini/antigravity/",
)
