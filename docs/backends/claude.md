(backend-claude)=

# Claude Code

Claude Code stores a small global prompt history and per-project transcript
logs. agentgrep searches the global prompt history by default and adds
selected transcripts under targeted effort when a history `sessionId` resolves
uniquely inside the projects tree. `--exhaustive` adds transcript-backed
prompts from every eligible project transcript. Memory, todo, and plugin/skill
stores may join explicit broad-scope search. Settings and shell snapshots
remain inventory-only.

Base path: `~/.claude` (env override: `CLAUDE_CONFIG_DIR`). On WSL, each
Windows profile's `%USERPROFILE%/.claude` is searched too; see
{doc}`windows`. The Claude desktop app adds its own directory, covered under
{ref}`backend-claude-desktop`.

`observed_version`: `claude-code v2.1.347` (observed 2026-12-14).

## Stores

Default-search coverage marks eligibility, not an unconditional read.
Fast prompt effort opens only prompt-history roles; exhaustive effort and
broad scopes may add searchable chat stores. Catalog-only stores remain
outside search, and private stores are not enumerated. Some catalog stores
expose safe structural samples for explicit inspection.

```{storage:agent} claude
```

## Version detection

Claude Code source discovery reports data-shape versions from concrete
record evidence. Global history records with `display`, `timestamp`,
and `project` are reported as `claude.history_jsonl.log_entry.v1`.
Project and sub-agent transcripts use embedded transcript `version`
metadata when present; otherwise their `type`, `sessionId`, and
`message` keys identify the JSONL message shape.
Task files with `id`, `subject`, `description`, and `status` are
reported as `claude.tasks.json.v1`. Todo, team, app-state, skill,
command, plugin, project instruction, user/project memory, and
auto-memory stores use path and key-shape inference for their
non-default adapters. Settings and app-state files use
medium-confidence key/type summaries because their values are
deliberately not indexed. Debug logs and shell snapshots expose
metadata-only summaries, not raw file content.

Catalog observation stamps remain the fallback for discovered stores
whose concrete shape cannot be sampled safely.

## Record schemas

### Global prompt history

{storage:storeref}`claude.history` is the global JSONL prompt-history audit log at
`${CLAUDE_CONFIG_DIR or ~/.claude}/history.jsonl`. Each line carries
`display`, `pastedContents`, `timestamp` as Unix milliseconds, `project`, and
`sessionId`. `display` is the user-facing prompt text; when it contains
`[Pasted text #N]` placeholders, agentgrep expands inline text from
`pastedContents` or the external `paste-cache/<contentHash>.txt` file when
present. Missing or non-text paste entries keep their original placeholder
text.

```json
{"display": "Review [Pasted text #1]",
 "pastedContents": {"1": {"type": "text", "content": "..."}},
 "timestamp": 1700000000000,
 "project": "/repo",
 "sessionId": "..."}
```

### Project transcripts

{storage:storeref}`claude.projects.session` is JSONL with stream fragments grouped by
`uuid`. Keys: `type`, `uuid`, `parentUuid`, `timestamp`, `sessionId`, `cwd`,
`gitBranch`, `version`, `message.role`, `message.content[]`
(`text`/`thinking`/`tool_use`/`tool_result`), `message.usage`.

```json
{"type": "user", "uuid": "...", "timestamp": "2026-05-17T...",
 "message": {"role": "user", "content": [{"type": "text", "text": "..."}]}}
```

Each record takes the `timestamp` of the event around its message; the
nested `message` carries none.

A session's records take their title from the transcript's own title
records: the last `custom-title` (the name given with `/rename`), else the
last `ai-title` Claude Code generated. agentgrep looks for them only in the
file's final 64 KiB, where Claude Code keeps re-appending them; a session
renamed once and never re-titled after a long stretch would carry no title.
A title is searchable text, so a term in it matches every record of the
session.

Sub-agent dispatches nest under `<session_uuid>/subagents/`. A Workflow-tool
run keeps its sub-agents under `subagents/workflows/<run_id>/`, which is not the
`workflows/scripts/` folder beside `subagents/`. Each run folder also holds a
`journal.jsonl` of run events, which yields no records. All of them go through
the same record parser, and agentgrep reports them as the distinct runtime store
`claude.projects_subagents` so main session files and nested sub-agent files do
not collapse into one source. A sub-agent transcript titles its records from
the {storage:storeref}`claude.projects.subagent_meta` sidecar beside it, when it
has one that names the run: the dispatch `description`, else its `name`. A
title is searchable text, so a term in it matches every record of that
transcript.

### Store database

{storage:storeref}`claude.store_db` is Claude Code's `__store.db` under the config
root. Observed tables include `base_messages`, `user_messages`,
`assistant_messages`, and `conversation_summaries`. The message tables can
duplicate JSONL transcript content, so agentgrep catalogs and discovers the DB
for explicit inventory but does not search it by default.

### Session memory

{storage:storeref}`claude.projects.session_memory` summaries live under
`projects/<encoded_project>/<session_uuid>/session-memory/summary.md`. They
can contain prompt context and summaries, but they are derived state rather
than the primary transcript.

(backend-claude-desktop)=

### Claude desktop

The Claude desktop app keeps two Claude Code stores in its app-data
directory: `~/Library/Application Support/Claude` on macOS, `%APPDATA%/Claude`
on Windows (reached from WSL through each Windows profile), and
`$XDG_CONFIG_HOME/Claude` (normally `~/.config/Claude`) on Linux. The Linux app
is Anthropic's official beta for Debian and Ubuntu
([Claude Desktop on Linux](https://code.claude.com/docs/en/desktop-linux));
Anthropic does not document its data directory, so the Linux path is
Electron's default for an app named `Claude`.

{storage:storeref}`claude.cowork.session` and
{storage:storeref}`claude.cowork.subagent` are the transcripts of local
agent-mode ("Cowork") sessions. Cowork runs Claude Code once per session with
its own home at `local-agent-mode-sessions/<account>/<org>/<session>/.claude`,
so the files use the project transcript format above and are searched as
`claude.projects`. The session's `audit.jsonl` and `.audit-key` sit outside
that home and are never read.

{storage:storeref}`claude.cowork.metadata` is the `local_<uuid>.json` file
beside each Cowork session directory. It is opt-in (`--scope all`): the
file's `initialMessage`, the first message the user typed, becomes a user
prompt record, and its `title` a title record, both keyed by `cliSessionId`
so they group with the session's transcript. The file's account fields and
system prompt are never read.

{storage:storeref}`claude.desktop_sessions` is the Code tab's session index,
one `claude-code-sessions/<account>/<org>/local_<uuid>.json` per session. It
is opt-in (`--scope all`): each file becomes one title record whose
`session_id` is the file's `cliSessionId`, the transcript's session id, so a
title groups with its transcript. The record keeps `model`, the working directory as origin,
`completedTurns`, and, for sessions that ran in a WSL distro, the distro name
and the transcript path inside it. The record text also
carries the session's earlier titles (`previousTitles`), so a session the app
or the user renamed is found by either name; the Code tab's other text keys
(turn summaries, wrap-ups, suggestions) are written by the model and are not
read. Code-tab transcripts themselves are ordinary Claude Code transcripts,
on every platform: Anthropic documents that they live in Claude Code's own
store, not in the app directory or the Cowork VM images
([user identity and local data](https://claude.com/docs/third-party/claude-desktop/data-storage)).
The app (checked against Claude desktop 5.11492.5) writes a local session's
transcript to `projects/<encoded_cwd>/<cliSessionId>.jsonl` under Claude
Code's configuration directory, `CLAUDE_CONFIG_DIR` or `~/.claude`, so on
Windows that is `%USERPROFILE%/.claude`. A session run in a WSL distro or over SSH
writes on that host, at the path the file records as
`sshRemoteTranscriptPath`, and the app keeps a copy under
`projects/ssh-<id>/`. Claude Code before 2.1.248 deleted desktop
transcripts older than `cleanupPeriodDays` (30 days by default); later
versions keep the transcript of a session started or last continued in the
desktop app
([`.claude` directory](https://code.claude.com/docs/en/claude-directory)).
When a transcript is gone the app sets `transcriptUnavailable`, and only the
title record remains.

```console
$ agentgrep find --agent claude
```

### Tasks, Plans, And Configuration

Tasks are JSON files under `tasks/<task_list>/<task_id>.json` with
`id`, `subject`, `description`, `status`, `blocks`, `blockedBy`, and
optional metadata fields. agentgrep emits one inspectable task sample
from the subject and description plus status/blocking metadata. Plans
are Markdown files under `plans/*.md`. Orchestration-workflow driver
scripts written by the Workflow tool live under
`projects/<encoded_project>/<session_uuid>/workflows/scripts/*.js`,
each carrying an embedded `meta = {name, description}`; they are
inspectable (opt-in), not searched by default.

Settings and keybindings expose only top-level key summaries for
explicit inspection, so raw values such as environment variables are
not indexed. Auto-memory Markdown, `CLAUDE.md` memory files,
persistent todos, user skills, legacy commands, project-local
commands/agents/skills, plugin instructions, and team member prompts
are inspectable because they can steer future Claude Code behavior.
Project-local files are discovered only from roots already referenced
by local Claude transcript metadata; agentgrep does not recursively
scan `$HOME` for every possible project.

Claude's own derived per-session reflection summaries under
`usage-data/facets/*.json` are inspectable: agentgrep emits the
natural-language `brief_summary`, `underlying_goal`, and
`friction_detail` fields and leaves the count/category metadata aside.
This is derived state, not transcript, so it is opt-in.

Context-mode files, IDE bridge state, Chrome/native integration state,
native installer metadata, jobs, stats/update cache, and session state
expose only key/type summaries. Debug logs and shell snapshots expose
file metadata such as name, suffix, byte size, and line count. Security
state, session environment, uploads, file history, backups, generic
cache, credentials, and image/paste caches stay catalogued or private
so storage audits can identify them without treating them as default
prompt history.

## Changes by version

Each entry brackets a change between the observation that first saw it and
the last one that did not; see {ref}`storage-observations`.

### 2.1.347

Seen in 2.1.347 (2026-12-14); absent in 2.1.346 (2026-12-13).

- `rm-guard/` appears: one folder per session that Claude Code puts on
  `PATH`, where a script can run in place of `rm`. It is catalogued as
  {storage:storeref}`claude.rm_guard` and is not searched.
- Records under `sessions/` whose `kind` is `interactive` add `sessionSince`.
  Search does not read this store.
- The manifest has no key sample for `claude.settings` or `claude.jobs`. The
  observer stopped sampling them because their top-level keys are names a
  user chose; Claude did not change them.
- `attributionSkill`, `isMeta`, and `renderedInHumanTurn` are back in the
  subagent sample. The 2.1.268 through 2.1.310 manifests list them there
  too, so their return is sample turnover.

### 2.1.346

Seen in 2.1.346 (2026-12-13); absent in 2.1.310 (2026-10-25).

- Session transcripts add nine record types: `api-request-route`,
  `artifact-autoreact-ledger`, `artifact-comment-monitor`,
  `data-flow-incomplete`, `data-flow-records`, `derived-from`,
  `history-suppression`, `session-owner`, and `tools-used`. Subagent
  transcripts add `data-flow-records`. None carries a role-tagged message,
  and across every transcript on the observed machine none yielded a
  result.
- User records add `earlierMessages`, a list of `kind` and `text` items with
  no role; search does not read it, so the messages it repeats are not
  returned twice. They also add `clientPlatform`, `dataFlowOn`,
  `invokedSkill`, `mcpCallNotReadOnly`, `mcpMeta`, `queueTranscriptOnly`,
  `rowSource`, `sentAtMs`, `serverClassifierContext`,
  `summarizedTurnPromptUuids`, `toolDenialBeforeRun`,
  `toolResultFileRefusal`, `toolResultScreened`, `toolResultTypedCommand`,
  `turnAttributionKey`, and `turnPromptId`.
- Assistant records add `apiErrorType`, `dataFlowOn`,
  `failedResponseHadNoToolCall`, `madeBy`, `promptCacheRequested`,
  `requestSessionId`, `serverClassifierRequest`, `staysIfReplyIsCut`,
  `supersedesLimitRefusals`, and `toolInputStreamMs`. System records add
  `failedHookErrorIndexes` and `url`. Subagent records add `brief`,
  `toolCallEnded`, and `toolLimits`. `api-request` records add `account`,
  `echoWireToolInputs`, and `thread`; `bridge-session` records add
  `noHistoryBackfill`. Search reads none of these keys.
- `~/.claude/plugins/up-to-date-pins.json` appears, catalogued as
  {storage:storeref}`claude.plugins_pins`.

### 2.1.310

Seen in 2.1.310 (2026-10-25); absent in 2.1.269 (2026-09-11).

- Session and subagent transcripts add three request-snapshot record types:
  `api-request`, `api-request-shape`, and `api-request-blob`. A blob's
  `message` copies a message the request sent, the system prompt and the
  injected context among them. Search had read blobs as turns, so it returned
  each message twice and returned the system prompt; it now skips them.
- Session transcripts add `bridge-session` records, carrying a
  `bridgeSessionId`, a `lastSequenceNum`, and the owning account and
  organization ids. None holds message text.
- Assistant records add `requestRef`, `requestedModel`, `resendCannotCure`,
  `thinkingDisplay`, `thinkingDurationMs`, `wireIngestContext`, and
  `wireToolInputs`. User records add `interruptedMessageId`,
  `permissionDecision`, `queueSkipSlashCommands`, `sandboxed`, `turnOrigin`,
  and `turnPosition`. Search reads none of them.
- Session records in the sample carry no `slug`, which the 2.1.226 through
  2.1.269 manifests list on assistant, attachment, system, and user records.
  Subagent records still carry it, and the 2.1.346 manifest lists it on
  session records again, so its absence is sample turnover.
- The rest of the diff is sample turnover: `pr-link`, `compactMetadata`,
  `logicalParentUuid`, `isCompactSummary`, and `isVisibleInTranscriptOnly`
  still occur in recent transcripts.
- Paths appear that no row covered, catalogued since as {storage:storeref}`claude.hooks`,
  {storage:storeref}`claude.policy_limits`, {storage:storeref}`claude.remote_settings`,
  {storage:storeref}`claude.remote`, {storage:storeref}`claude.plugin_directory_cache`,
  {storage:storeref}`claude.plugins_synced`, and {storage:storeref}`claude.mcp_discover_verdicts`. Five
  directories, `.cc-writes`, `bridge-spawn`, `dev-mods`, `seed-admin`, and
  `ssh`, were empty when observed and are {storage:storeref}`claude.scratch_dirs`.

### 2.1.269

Observed 2026-09-11, the same day as 2.1.268; no storage change.

- The sample adds four keys that mark a compacted session:
  `compactMetadata` and `logicalParentUuid` on system records, and
  `isCompactSummary` and `isVisibleInTranscriptOnly` on user records.
  Transcripts written by 2.1.259 through 2.1.268 carry them as well; the
  2.1.268 sample simply held no compacted session. Search skips
  `isCompactSummary` recaps, which restate a conversation rather than
  record a turn.
- The rest is sample turnover rather than a schema change, because a
  manifest reads each store's newest files. `pendingBackgroundAgentCount`,
  `slug`, `attributionPlugin`, and `toolEndsTurn` appear in the 2.1.226
  manifest; `turnCompanion` stays on session records, where 2.1.268 first
  saw it; and the subagent `result` and `started` record types this sample
  misses appear in the 2.1.268 one.

### 2.1.268

Seen in 2.1.268 (2026-09-11); absent in 2.1.226 (2026-08-08).

- Session transcripts add three record types: `custom-title` holds the name
  you give a session with `/rename`, `cost-state` holds cost, duration, and
  line-count totals, and `atis-latch` holds an `atis` object. None carries
  message text, so none becomes a result; `custom-title` titles the
  session's records instead (see Project transcripts).
- Assistant records add `advisorModel`, `perTurnEffort`, and `apiBlockIndex`;
  user records add `turnCompanion` and `queueSkipAttachments`. Search reads
  none of them.
- Three paths appear, catalogued since as {storage:storeref}`claude.telemetry`,
  {storage:storeref}`claude.daemon_status`, and
  {storage:storeref}`claude.mcp_auth_cache`: `telemetry/` holds
  `1p_failed_events.*.json` analytics payloads, `daemon.status.json` records
  the background daemon's supervisor and workers, and
  `mcp-needs-auth-cache.json` names MCP servers waiting for authentication.
  None holds conversation text.
