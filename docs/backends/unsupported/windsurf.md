(backend-windsurf)=

# Windsurf (unsupported)

Windsurf is catalogued so readers can see that agentgrep looked for the
backend and why it does not appear in normal search. Its Cascade transcript
files are opaque encrypted protobuf blobs, so the backend remains documented
but unsupported.

Base path: `~/.codeium/windsurf` (Codeium's Windsurf "Cascade" agent).

`observed_version`: Windsurf Cascade (observed 2026-08-08).

```{warning}
Windsurf is **documented but unsupported**. Its per-session Cascade
conversation transcripts (`cascade/`, `implicit/`, `chat_state/`,
`memories/` as `.pb`) are high-entropy, apparently-encrypted binary:
the payloads are not gzip/zlib and yield no extractable UTF-8 text, so
agentgrep cannot read them without Codeium's format and key. agentgrep
catalogues the storage locations for inventory completeness but does
**not** cover Windsurf — it is excluded from `--agent` selection and
default search.
```

## Stores

```{storage:agent} windsurf
```

All rows are catalog-only or private: agentgrep documents *where* the data
lives but does not parse it.

## Record schemas

### Cascade transcripts

{storage:storeref}`windsurf.cascade` covers per-session Cascade conversation
transcripts at `cascade/<session_uuid>.pb`. They are opaque encrypted binary
(often multi-megabyte). No readable text is recoverable; the row documents the
transcript location only. The top-level `~/.codeium/cascade/` directory mirrors
this for the non-Windsurf Codeium install.

### Implicit, chat-state, and memory blobs

{storage:storeref}`windsurf.implicit`, {storage:storeref}`windsurf.chat_state`, and
{storage:storeref}`windsurf.memories` cover `implicit/<uuid>.pb` (background context
capture), `chat_state/<name>.pb` (per-file legacy chat state), and
`memories/<uuid>.pb` (Cascade memory). They are all opaque encrypted binary,
documented by location only.

### Brain plans and global rules

{storage:storeref}`windsurf.brain` and {storage:storeref}`windsurf.global_rules` cover
`brain/<uuid>/plan.md` (agent-authored plans) and `memories/global_rules.md`
(user-authored global rules — the Windsurf analogue of `CLAUDE.md`). They are
readable Markdown, but documented by location only because Windsurf as a whole
is unsupported.

## Changes by version

Each entry brackets a change between the observation that first saw it and
the last one that did not; see {ref}`storage-observations`.

### Observed 2026-12-13

The observer reads no version for Windsurf, so this entry is bracketed by
date: seen 2026-12-13, absent 2026-10-25. Neither WSL remote-server folder
holds a `bin/` build, so no build version could be read. Nothing in the
catalogued `cascade/`, `implicit/`, `brain/`, and `memories/` directories was
written after 2026-10-25: their newest file is dated 2026-02-19 under
`~/.codeium/windsurf` and 2026-06-21 in the Windows profile's copy.

- Devin Desktop's `.devin` folder holds a `.devin-argv-precopy`, dated
  2026-06-21, beside its `argv.json`; the 2026-10-25 listing missed it. The
  catalogue names it, the IDE's `.windsurf` folder, the two apps' Electron
  profiles and editor state under `%APPDATA%`, and the Cascade working folders
  in `.codeium/windsurf`. None of it is searched.

### Observed 2026-10-25

The observer reads no version for Windsurf, so this entry is bracketed by
date: seen 2026-10-25, absent 2026-08-08. The WSL remote-server builds report
Windsurf 2.3.15 (`.windsurf-server`) and 3.2.23 (`.devin-server`). No store
changed: the newest file in the catalogued `cascade/`, `implicit/`, `brain/`,
and `memories/` directories under `~/.codeium/windsurf` is dated 2026-02-19,
before either build was installed, so no build is stamped.

- The Windows install directory now holds Devin Desktop, whose `product.json`
  reports Windsurf 3.2.23 and the data folder `.devin`. That folder holds an
  `argv.json` and a `.devin-argv-precopy`, and its Electron data directory
  holds browser caches and web storage, with no conversation store found. A
  `.devin-migration-failed-Devin` marker sits beside it. agentgrep has no
  Devin backend, so nothing there is searched.
- The manifest is rewritten at the same unversioned name, so it lists each
  unclaimed directory once instead of the names inside it.
