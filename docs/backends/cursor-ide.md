(backend-cursor-ide)=

# Cursor IDE

The Cursor desktop application, modelled as its own backend
(`cursor-ide`) separate from {doc}`the terminal CLI <cursor-cli>`. It
stores chat history in VS Code-style `state.vscdb` SQLite databases
under the platform user-data directory.

Cursor IDE has no dedicated fast prompt-history backend. Pass `--exhaustive`
to project prompt records from these databases. Targeted effort cannot route
this backend.

## Stores

```{storage:agent} cursor-ide
```

## Record schemas

### Global state database

{storage:storeref}`cursor-ide.state_vscdb` is the platform-specific global SQLite
database (`state.vscdb`). agentgrep reads known prompt and chat keys in
`ItemTable`/`cursorDiskKV`; it does not scan arbitrary state values.
Global records may not carry project origin because the database is
shared across workspaces.

| Platform | Path |
|----------|------|
| Linux | `~/.config/Cursor/User/globalStorage/state.vscdb` |
| macOS | `~/Library/Application Support/Cursor/User/globalStorage/state.vscdb` |
| Windows | `%APPDATA%/Cursor/User/globalStorage/state.vscdb` |

### Workspace state databases

{storage:storeref}`cursor-ide.workspace_state` covers one `state.vscdb` per opened
project under `workspaceStorage/<hash>/`. These share the global store's
`ItemTable` shape; the `aiService.prompts` key holds that workspace's typed
prompt history. agentgrep enumerates them through the platform
`workspaceStorage` directory and parses them with the same adapter as the
global store.

## Project context

| Store | `model` | `cwd` | `branch` |
|-------|---------|-------|----------|
| {storage:storeref}`cursor-ide.state_vscdb` | `composerData` `modelConfig.modelName`, `bubbleId` `modelInfo.modelName` | `composerData` `gitWorktree.worktreePath`, else `composerHeaders` `workspaceIdentifier.uri` | `composerData` `gitWorktree.branchName` |
| {storage:storeref}`cursor-ide.workspace_state` | same composer keys | sibling `workspace.json` folder URI | `composerData` `gitWorktree.branchName` |

Cursor keeps the interesting metadata in `cursorDiskKV`, not in the
prompt keys: `composerData:<uuid>` is the session document, carrying the
model it ran under and a `gitWorktree` block with the worktree path and
branch name, and `bubbleId:<uuid>:<uuid>` is one turn of that session,
naming its own model. Both are read, and both are
{ref}`lossless <backend-cwd-tiers>` — Cursor writes the path, so `--cwd`,
`cwd:`, and `branch:` answer with the real values. A turn that ran in its
own worktree keeps its own origin rather than inheriting the session's.

Per-workspace stores also contribute `origin.cwd_hash` from the
`workspaceStorage/<hash>` directory, and agentgrep resolves the sibling
`workspace.json` folder URI to `origin.cwd`. That pair lets `--cwd`,
`cwd:`, MCP `cwd`, and `cwd_hash:` target one Cursor workspace without
opening unrelated workspace databases. The workspace `cwd` is a fact
about the database, not a promise about every record in it, so a
composer bubble that names a different worktree still wins for its own
record.

Where a composer has no `gitWorktree` block, its row in the
{storage:storeref}`cursor-ide.composer_headers` table fills in: the
`workspaceIdentifier.uri` folder becomes `origin.cwd` (a
`vscode-remote://wsl+<distro>` URI maps to its Linux path) and `workspaceId`
becomes `origin.cwd_hash`, the same digest the per-workspace databases are
filed under. Every turn of a composer also takes the session's `name` as its
title, from `composerData`, else from `composerHeaders`. A title is searchable
text, so a term in it matches every turn of that composer.

Global `state.vscdb` records stay conservative when no composer origin is
known. They remain searchable by text, agent, scope, and other non-origin
fields, but they do not satisfy a hard current-project filter unless the
stored record itself carries project metadata.

```{note}
Cursor publishes no schema for the `composerData` and `bubbleId` keys.
Every read is guarded, so a schema change degrades to an absent field
rather than a wrong one.
```

## Cross-host discovery on WSL

Cursor is a VS Code fork, so when its UI runs on a Windows host and edits
a project inside WSL, the IDE chat is written client-side on Windows under
`/mnt/c/Users/<user>/AppData/Roaming/Cursor/User`, not inside the distro.
On WSL, agentgrep detects this and also probes the Windows users mount so
both the global and per-workspace `state.vscdb` databases are searchable
from Linux. `AGENTGREP_WSL_USERS_ROOT` overrides the mount root (default
`/mnt/c/Users`) for non-default drive letters. See
{doc}`../dev/adr/0009-cross-host-discovery` for the design.

## Changes by version

Each entry brackets a change between the observation that first saw it and
the last one that did not; see {ref}`storage-observations`.

### 3.33.34

Seen in 3.33.34 (2026-12-13); absent in 3.26.13 (2026-10-25). Both are the
WSL remote-server build.

- The global and workspace `state.vscdb` add a `remoteAgentHeaders` table
  (`sessionId`, `hostKey`, `updatedAtMs`, `value`), empty when observed.
  Search does not read it.
- A first walk of the Windows-side app data found `%APPDATA%/Cursor/molten/`,
  the agent window's store, catalogued as {storage:storeref}`cursor-ide.molten`. Its search
  index holds sessions, turns, and FTS5 tables of message bodies and titles,
  and agentgrep does not read it. The Windows side was not walked before, so
  this does not date when Cursor added it.

### Observed 2026-10-25

The observer now reads a version for the WSL remote-server build, 3.26.13
(3.17.8 on 2026-09-11), so this entry is bracketed by date: seen 2026-10-25,
absent 2026-09-11. The Windows install directory still has no `product.json`,
so the desktop app's own version is unread.

- No store changed shape: the global and workspace `state.vscdb` tables and
  columns match the last observation.
- The remote server keeps a `.<commit>.log` and a `.<commit>.token` file per
  build beside `bin/`. They are catalogued since as {storage:storeref}`cursor-ide.server_log`
  and {storage:storeref}`cursor-ide.server_token`; the token is private.

### Observed 2026-09-11

The observer reads no version for the desktop app, so this entry is bracketed
by date: seen 2026-09-11, absent 2026-08-08. The WSL remote-server build
present at the later date reports Cursor 3.17.8. The Windows install
directory has no `product.json`, so the desktop app's own version could not
be read.

- `composerHeaders`, in both the global and per-workspace `state.vscdb`, adds
  a `subagentTypeName` column. agentgrep reads the table for workspace origin
  and titles, not for that column.
