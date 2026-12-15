# /// script
# requires-python = ">=3.14"
# dependencies = [
#     "pydantic>=2.11.3",
#     "rich>=13.0",
#     "tomli-w>=1.0",
# ]
# ///
"""Record what an agent's on-disk stores actually look like, per app version.

The store catalogue stamps every descriptor with a scalar ``observed_version``
and ``observed_at``. Those two fields say *when someone last looked*; they do
not say *what was seen*, so bumping a stamp destroys the previous observation
and drift stays invisible until a human re-audits by hand.

This script writes the observation down instead. One TOML manifest per
``(agent, app version)`` pair records, for every catalogued store, whether it
was present, how many sources discovery found, which record discriminator the
store uses, the key set observed for each discriminator value, and the table
and column names of any SQLite file. It also records the paths under the agent
home that no ``store_id`` claims, which is the drift signal itself.

Two manifests for the same agent at different versions diff mechanically, so
"did Grok stop writing ``timestamp``?" is answered by a text diff rather than
by re-reading the store.

Privacy
-------
Manifests carry **schema only**: key names, discriminator values, table and
column names, counts, and path patterns spelled from ``${HOME}`` or a
Windows variable. They never carry record values, prompt text, credentials,
or local absolute paths. :func:`_tokenize_path` and
:func:`agentgrep.wsl.display_host_path` spell paths, :func:`_sample_key_sets`
reads key names without retaining any value, and :func:`_unclaimed_entries`
stops at an unclaimed directory so the session and plugin names inside it stay
out, and lists any path segment that names a user account as
``<encoded_project>``.

Examples
--------
Observe one agent and write its manifest::

    uv run scripts/observe_stores.py observe --agent grok

Observe every installed agent::

    uv run scripts/observe_stores.py observe --agent all

Diff live disk against the newest recorded manifest::

    uv run scripts/observe_stores.py check --agent all
"""

from __future__ import annotations

import argparse
import collections
import dataclasses
import datetime
import functools
import json
import os
import pathlib
import re
import shutil
import sqlite3
import subprocess
import sys
import tomllib
import typing as t

import rich.console
import rich.table
import rich.text

REPO_ROOT = pathlib.Path(__file__).resolve().parent.parent
SRC_ROOT = REPO_ROOT / "src"
if str(SRC_ROOT) not in sys.path:
    sys.path.insert(0, str(SRC_ROOT))

from agentgrep import discover_sources, select_backends, wsl  # noqa: E402  (standalone script bootstraps src/ above)
from agentgrep.records import AgentName  # noqa: E402  (standalone script bootstraps src/ above)
from agentgrep.store_catalog import CATALOG  # noqa: E402  (standalone script bootstraps src/ above)

if t.TYPE_CHECKING:
    from agentgrep.stores import StoreDescriptor

MANIFEST_VERSION = 1
"""Schema version of the emitted TOML manifest.

Bump when a field changes meaning or is removed, so a reader can tell an old
manifest from a new one without guessing.
"""

OBSERVATIONS_ROOT = REPO_ROOT / "docs" / "_observations"

SAMPLE_FILE_LIMIT = 40
"""Number of source files sampled per store when collecting key sets.

Key-set collection is the expensive part of an observation: it opens files.
Sampling the newest N sources keeps a full-machine run bounded while still
catching a discriminator that only recent app versions write.
"""

SAMPLE_LINE_LIMIT = 400
"""Number of JSONL lines read per sampled file."""

UNCLAIMED_DEPTH = 2
"""Directory depth walked under an agent home when reconciling unclaimed paths."""

_UNCLAIMED_NOISE = re.compile(
    r"""
    (\.lock$)              # advisory locks, recreated every run
    | (\.(bak|backup|orig|tmp)([.-].*)?$)   # editor and tooling backups
    | (\.bak\.)            # scripts/mcp_swap.py writes config.toml.bak.<tag>
    | (\.[^./]*-backup$)   # backup copies, e.g. mcp.json.mcp-swap-backup
    | (-(wal|shm|journal)$)  # SQLite sidecars of an already-claimed database
    | (^\.DS_Store$)
    """,
    re.VERBOSE,
)
"""File names that are never a real coverage gap.

An unclaimed list is only useful if a human reads it, so churn that no
catalogue row would ever want — lock files, tooling backups, SQLite
sidecars — is filtered out. This repo's own ``scripts/mcp_swap.py`` writes
``config.toml.bak.mcp-swap-<stamp>`` into several agent homes, which would
otherwise dominate the list. Directories are never filtered: a store such as
Claude's ``attach-journal/`` ends the way a sidecar does.
"""

_VERSION_RE = re.compile(r"\d+\.\d+[.\w-]*")

_SCHEMA_NAME_RE = re.compile(r"[$A-Za-z_][\w$.:-]{0,63}")
"""A key or discriminator value short and plain enough to be a schema name, not data."""

_USER_NAMED_KEY_STORES: frozenset[str] = frozenset({"claude.settings", "claude.jobs"})
"""Stores counted but never key-sampled: their top-level keys are names a user chose.

A settings file can key an MCP server by its name, and a job file's options
are named by whoever wrote the job; both read as schema names to
``_SCHEMA_NAME_RE``.
"""

WINDOWS_MOUNT = pathlib.Path("/mnt")
"""Where WSL mounts the Windows drives.

A probe command that resolves under it is a Windows launcher, and is read
rather than run: VS Code's ``code`` routes through Remote-WSL, which downloads
a server into the home directory before it looks at ``--version``.
"""


@dataclasses.dataclass(frozen=True)
class AgentProbe:
    """How to identify one agent's installed version and home directory.

    Attributes
    ----------
    agent : str
        agentgrep agent id, matching :class:`~agentgrep.records.AgentName`.
    command : tuple[str, ...]
        Argv used to read the installed version. Read-only by contract: only
        ``--version``-style invocations belong here, never a subcommand that
        can mutate agent state. A command under :data:`WINDOWS_MOUNT` is never
        run; the version is read from the ``product.json`` beside it.
    homes : tuple[str, ...]
        ``${HOME}``-relative directories that hold the agent's data, walked
        when reconciling unclaimed paths.
    windows_homes : tuple[str, ...]
        Windows-variable directories (``%USERPROFILE%/.codex``) that hold the
        agent's data on the Windows host, walked in every Windows profile when
        the observer runs on WSL.
    version_file : str
        ``${HOME}``-relative JSON file carrying a version, used when the CLI
        is absent. A glob picks the most recently modified match, since an
        IDE's remote server keeps one build directory per commit. ``""`` when
        the agent ships none.
    version_key : str
        Top-level key read from ``version_file``.
    version_dir : str
        ``${HOME}``-relative glob of directories each named for a version,
        tried before ``version_file``. The newest whose whole name is a
        version wins; a per-commit build folder never matches. ``""`` when
        the agent keeps none.
    """

    agent: str
    command: tuple[str, ...] = ()
    homes: tuple[str, ...] = ()
    windows_homes: tuple[str, ...] = ()
    version_file: str = ""
    version_key: str = "version"
    version_dir: str = ""


AGENT_PROBES: tuple[AgentProbe, ...] = (
    AgentProbe(
        "claude",
        ("claude", "--version"),
        (".claude",),
        windows_homes=("%USERPROFILE%/.claude", "%APPDATA%/Claude", "%LOCALAPPDATA%/Claude"),
    ),
    AgentProbe(
        "codex",
        ("codex", "--version"),
        (".codex",),
        windows_homes=(
            "%USERPROFILE%/.codex",
            "%LOCALAPPDATA%/Packages/OpenAI.Codex_2p2nqsd0c76g0",
        ),
    ),
    AgentProbe(
        "cursor-cli",
        ("cursor-agent", "--version"),
        (".cursor", ".config/cursor"),
        # ``%APPDATA%/cursor`` is Cursor IDE's ``%APPDATA%/Cursor``: Windows
        # paths ignore case.
        windows_homes=("%USERPROFILE%/.cursor",),
    ),
    AgentProbe(
        "cursor-ide",
        (),
        (".cursor-server",),
        windows_homes=("%APPDATA%/Cursor",),
        version_file=".cursor-server/bin/*/product.json",
    ),
    AgentProbe(
        "gemini",
        ("gemini", "--version"),
        (".gemini",),
        windows_homes=("%USERPROFILE%/.gemini",),
    ),
    AgentProbe(
        "antigravity-cli",
        ("agy", "--version"),
        (".gemini/antigravity-cli", ".gemini/config"),
        windows_homes=("%USERPROFILE%/.gemini/antigravity-cli", "%USERPROFILE%/.gemini/config"),
    ),
    AgentProbe(
        "antigravity-ide",
        (),
        (".gemini/antigravity",),
        windows_homes=("%USERPROFILE%/.gemini/antigravity", "%APPDATA%/Antigravity"),
        version_file=".antigravity-server/bin/*/product.json",
        # ``version`` there is the VS Code release Antigravity 1 forks.
        version_key="ideVersion",
        # Antigravity 2 is no VS Code fork: ``bin/<version>/language_server``.
        version_dir=".antigravity-server/bin/*",
    ),
    AgentProbe(
        "grok",
        ("grok", "--version"),
        (".grok",),
        windows_homes=("%USERPROFILE%/.grok", "%USERPROFILE%/.grokbot", "%APPDATA%/Grok Bot"),
        version_file=".grok/version.json",
    ),
    AgentProbe("pi", ("pi", "--version"), (".pi",), windows_homes=("%USERPROFILE%/.pi",)),
    AgentProbe(
        "opencode",
        ("opencode", "--version"),
        (".local/share/opencode", ".config/opencode", ".local/state/opencode"),
    ),
    AgentProbe(
        "vscode",
        ("code", "--version"),
        (".config/Code",),
        windows_homes=("%APPDATA%/Code", "%USERPROFILE%/.vscode", "%USERPROFILE%/.vscode-shared"),
    ),
    AgentProbe(
        "windsurf",
        (),
        (".codeium/windsurf",),
        # Devin Desktop replaced the Windsurf IDE and keeps its folders beside the IDE's.
        windows_homes=(
            "%USERPROFILE%/.codeium/windsurf",
            "%USERPROFILE%/.windsurf",
            "%USERPROFILE%/.devin",
            "%APPDATA%/Windsurf",
            "%APPDATA%/Devin",
        ),
    ),
)
"""Per-agent version and home probes, in catalogue order."""


def _tokenize_path(path: pathlib.Path | str) -> str:
    """Replace the real home directory with a ``${HOME}`` token.

    Manifests are committed, so a local absolute path in one is a privacy leak
    and a portability bug at once. Home-relative paths reach a manifest through
    here; Windows-side paths are spelled by
    :func:`agentgrep.wsl.display_host_path` (see :func:`_path_token`).

    Parameters
    ----------
    path : pathlib.Path or str
        Path to tokenize.

    Returns
    -------
    str
        Path text with the home prefix replaced by ``${HOME}``.

    Examples
    --------
    >>> import os, pathlib
    >>> home = pathlib.Path(os.path.expanduser("~"))
    >>> _tokenize_path(home / ".grok" / "sessions")
    '${HOME}/.grok/sessions'
    >>> _tokenize_path("/etc/hosts")
    '/etc/hosts'
    """
    text = str(path)
    home = str(pathlib.Path.home())
    if text == home:
        return "${HOME}"
    if text.startswith(home + os.sep):
        return "${HOME}/" + text[len(home) + 1 :].replace(os.sep, "/")
    return text.replace(os.sep, "/")


def _launcher_product_version(executable: pathlib.Path) -> str:
    """Read the version an Electron install records beside its launcher.

    The launcher lives in ``<install>/bin/``; the install keeps its
    ``product.json`` under ``resources/app/``, inside a per-commit folder in
    current builds.

    Parameters
    ----------
    executable : pathlib.Path
        Resolved path of the launcher.

    Returns
    -------
    str
        The ``version`` of the most recently modified ``product.json``, or
        ``""`` when none is readable.
    """
    install = executable.parent.parent
    products = [*install.glob("*/resources/app/product.json")]
    products += install.glob("resources/app/product.json")
    candidates = sorted(products, key=_mtime, reverse=True)
    for candidate in candidates:
        try:
            payload = json.loads(candidate.read_text(encoding="utf-8"))
        except OSError, ValueError:
            continue
        value = payload.get("version") if isinstance(payload, dict) else None
        if isinstance(value, str) and value:
            return value
    return ""


def _read_installed_version(probe: AgentProbe) -> tuple[str, str]:
    """Read an agent's installed version without mutating its state.

    Tries the CLI first because it is authoritative, then a shipped version
    file, then gives up. A missing agent is a normal answer, not an error: a
    manifest is only written for what this machine actually has.

    Parameters
    ----------
    probe : AgentProbe
        Agent probe describing the command and fallback file.

    Returns
    -------
    tuple[str, str]
        ``(version, source)`` where source is ``cli``, ``version_dir``,
        ``version_file``, or ``unknown``.
    """
    executable = shutil.which(probe.command[0]) if probe.command else None
    if executable is not None and pathlib.Path(executable).is_relative_to(WINDOWS_MOUNT):
        version = _launcher_product_version(pathlib.Path(executable))
        if version:
            return version, "version_file"
    elif probe.command:
        try:
            completed = subprocess.run(
                probe.command,
                capture_output=True,
                text=True,
                timeout=60,
                check=False,
            )
        except OSError, subprocess.SubprocessError:
            completed = None
        if completed is not None and completed.returncode == 0:
            match = _VERSION_RE.search(completed.stdout)
            if match is not None:
                return match.group(0), "cli"

    if probe.version_dir:
        builds = [
            build
            for build in pathlib.Path.home().glob(probe.version_dir)
            if build.is_dir() and _VERSION_RE.fullmatch(build.name)
        ]
        if builds:
            # Not by mtime: a log written into an older build folder would win.
            newest = max(builds, key=lambda build: [int(n) for n in re.findall(r"\d+", build.name)])
            return newest.name, "version_dir"

    if probe.version_file:
        matches = sorted(pathlib.Path.home().glob(probe.version_file), key=_mtime)
        candidate = matches[-1] if matches else None
        if candidate is not None and candidate.is_file():
            try:
                payload = json.loads(candidate.read_text(encoding="utf-8"))
            except OSError, ValueError:
                payload = None
            if isinstance(payload, dict):
                value = payload.get(probe.version_key)
                if isinstance(value, str) and value:
                    return value, "version_file"

    return "", "unknown"


def _discovered_sources(agent: str) -> dict[str, list[pathlib.Path]]:
    """Group discovered source paths by runtime store key.

    Uses agentgrep's own discovery rather than a private walk, so the manifest
    records what the shipped code actually finds. A store the catalogue names
    but discovery never reaches therefore shows ``source_count = 0`` — which is
    exactly the gap worth recording. Discovery also covers stores default
    search skips, except ``private`` ones, which it never enumerates.

    Parameters
    ----------
    agent : str
        agentgrep agent id.

    Returns
    -------
    dict[str, list[pathlib.Path]]
        Mapping of runtime store key to discovered paths, newest first.
    """
    try:
        handles = discover_sources(
            pathlib.Path.home(),
            (t.cast("AgentName", agent),),
            select_backends(),
            include_non_default=True,
            version_detail="none",
        )
    except ValueError:
        return {}

    grouped: dict[str, list[pathlib.Path]] = collections.defaultdict(list)
    for handle in handles:
        grouped[handle.store].append(handle.path)
    for paths in grouped.values():
        paths.sort(key=_mtime, reverse=True)
    return dict(grouped)


def _mtime(path: pathlib.Path) -> float:
    """Return a path's modification time, or ``0.0`` when it cannot be read.

    Discovery can name a source that vanishes before the observation reads it
    — a live agent rotates logs mid-run — so a missing file sorts last rather
    than aborting the whole manifest.

    Parameters
    ----------
    path : pathlib.Path
        Path to stat.

    Returns
    -------
    float
        Unix mtime, or ``0.0``.
    """
    try:
        return path.stat().st_mtime
    except OSError:
        return 0.0


def _iter_json_records(path: pathlib.Path) -> t.Iterator[dict[str, object]]:
    """Yield mapping records from a JSON or JSONL source.

    Values are never retained by callers; only key names leave this function.

    Parameters
    ----------
    path : pathlib.Path
        Source file to read.

    Yields
    ------
    dict[str, object]
        One decoded mapping per record.
    """
    suffix = path.suffix.lower()
    try:
        if suffix == ".jsonl":
            with path.open(encoding="utf-8", errors="replace") as handle:
                for index, line in enumerate(handle):
                    if index >= SAMPLE_LINE_LIMIT:
                        return
                    stripped = line.strip()
                    if not stripped:
                        continue
                    try:
                        payload = json.loads(stripped)
                    except ValueError:
                        continue
                    if isinstance(payload, dict):
                        yield t.cast("dict[str, object]", payload)
            return
        payload = json.loads(path.read_text(encoding="utf-8", errors="replace"))
    except OSError, ValueError, RecursionError:
        return
    if isinstance(payload, dict):
        yield t.cast("dict[str, object]", payload)
    elif isinstance(payload, list):
        for item in t.cast("list[object]", payload)[:SAMPLE_LINE_LIMIT]:
            if isinstance(item, dict):
                yield t.cast("dict[str, object]", item)


def _discriminator_key(records: list[dict[str, object]]) -> str:
    """Pick the key that discriminates record kinds within a store.

    Agents disagree on the name — Codex and Claude use ``type``, Pi and
    OpenCode use ``role``, Antigravity CLI uses ``type`` with a different
    vocabulary — so the key is inferred rather than assumed: the first
    candidate present on most records with more than one distinct string value.

    Parameters
    ----------
    records : list[dict[str, object]]
        Sampled records.

    Returns
    -------
    str
        Discriminator key name, or ``""`` when the store has no discriminator.

    Examples
    --------
    >>> _discriminator_key([{"type": "user"}, {"type": "assistant"}])
    'type'
    >>> _discriminator_key([{"role": "user"}, {"role": "tool"}])
    'role'
    >>> _discriminator_key([{"text": "a"}, {"text": "b"}])
    ''
    """
    for candidate in ("type", "role", "kind", "sessionUpdate"):
        values = {record[candidate] for record in records if isinstance(record.get(candidate), str)}
        if len(values) > 1:
            return candidate
    for candidate in ("type", "role", "kind"):
        if any(isinstance(record.get(candidate), str) for record in records):
            return candidate
    return ""


def _sample_key_sets(paths: list[pathlib.Path]) -> tuple[str, dict[str, list[str]], int]:
    """Collect per-discriminator key sets from a store's sources.

    Only key *names* are retained. Values are inspected solely to read the
    discriminator. A key or discriminator value that does not read as a schema
    name (see :data:`_SCHEMA_NAME_RE`) is left out, so a store that keys an
    object by path or puts free text where a type would be cannot write that
    text into a committed manifest.

    Parameters
    ----------
    paths : list[pathlib.Path]
        Discovered source paths, newest first.

    Returns
    -------
    tuple[str, dict[str, list[str]], int]
        ``(discriminator_key, {discriminator_value: sorted key names}, records_sampled)``.
    """
    records: list[dict[str, object]] = []
    for path in paths[:SAMPLE_FILE_LIMIT]:
        if path.suffix.lower() not in {".json", ".jsonl"}:
            continue
        records.extend(_iter_json_records(path))

    if not records:
        return "", {}, 0

    discriminator = _discriminator_key(records)
    grouped: dict[str, set[str]] = collections.defaultdict(set)
    for record in records:
        value = record.get(discriminator) if discriminator else None
        bucket = value if isinstance(value, str) and _SCHEMA_NAME_RE.fullmatch(value) else "*"
        grouped[bucket].update(key for key in record if _SCHEMA_NAME_RE.fullmatch(key))
    return (
        discriminator,
        {key: sorted(value) for key, value in sorted(grouped.items())},
        len(records),
    )


def _sqlite_schema(path: pathlib.Path) -> dict[str, list[str]]:
    """Read table and column names from a SQLite file, read-only.

    Opened through a ``file:`` URI with ``mode=ro`` and ``immutable=1``.
    ``immutable=1`` keeps an observation from writing the ``-wal`` and
    ``-shm`` files a plain ``mode=ro`` open creates beside a WAL database;
    ``mode=ro`` keeps a path that vanished since discovery from being created
    empty. The schema comes from the main file alone, so a table or column
    still in a live writer's WAL is missed until the writer checkpoints it.

    Parameters
    ----------
    path : pathlib.Path
        SQLite database path.

    Returns
    -------
    dict[str, list[str]]
        Mapping of table name to column names. Empty when unreadable.
    """
    uri = f"{path.absolute().as_uri()}?mode=ro&immutable=1"
    schema: dict[str, list[str]] = {}
    try:
        with sqlite3.connect(uri, uri=True, timeout=5.0) as connection:
            tables = connection.execute(
                "SELECT name FROM sqlite_master WHERE type IN ('table','view') ORDER BY name"
            ).fetchall()
            for (name,) in tables:
                if not isinstance(name, str) or name.startswith("sqlite_"):
                    continue
                columns = connection.execute(f"PRAGMA table_info('{name}')").fetchall()
                schema[name] = [str(row[1]) for row in columns]
    except sqlite3.Error:
        return {}
    return schema


def _claimed_prefixes(agent: str) -> list[str]:
    """Return every path pattern the catalogue gives an agent's stores.

    Parameters
    ----------
    agent : str
        agentgrep agent id.

    Returns
    -------
    list[str]
        Each descriptor's pattern and its platform variants, so a Windows-side
        path is claimed by the ``%USERPROFILE%`` form that names it.
    """
    return [
        pattern
        for descriptor in CATALOG.stores
        if str(descriptor.agent) == agent
        for pattern in (descriptor.path_pattern, *descriptor.platform_variants.values())
    ]


def _encoded_home_re() -> re.Pattern[str]:
    """Match a directory name that encodes a path under the home directory.

    Agents name per-project directories after the project's absolute path:
    ``-home-user-work-repo`` for Claude Code, ``home-user-work-repo`` and
    ``%2Fhome%2Fuser%2Fwork%2Frepo`` for Grok. Such a name carries the
    username even after :func:`_tokenize_path` has replaced the home prefix.
    A Windows-side app that reaches the home through the ``wsl.localhost``
    share would quote it with ``%5C`` instead.

    Returns
    -------
    re.Pattern[str]
        Pattern matching the dashed and URL-encoded forms of the home path, in
        any letter case.
    """
    home = str(pathlib.Path.home()).strip("/")
    dashed = re.escape(home.replace("/", "-"))
    url = re.escape("%2F" + home.replace("/", "%2F"))
    backslash_url = re.escape("%5C" + home.replace("/", "%5C"))
    return re.compile(
        rf"(?:^|-){dashed}(?:-|$)|{url}(?:%2F|$)|{backslash_url}(?:%5C|$)",
        re.IGNORECASE,
    )


def _account_re() -> re.Pattern[str]:
    """Match a segment that names the Linux home or a Windows profile.

    The Linux home matches in the encodings :func:`_encoded_home_re` covers.
    A Windows profile name matches as written, dashed, or URL-quoted, either
    after ``Users-``, ``Users%5C`` or ``Users%2F`` or as the whole segment, so
    ``C--Users-<name>-work``, ``C%3A%5CUsers%5C<name>`` and a folder named
    ``<name>`` all match, for every profile, not only the one being walked.
    Letter case is ignored throughout.

    Returns
    -------
    re.Pattern[str]
        Pattern to search each path segment with.
    """
    forms = sorted(
        {
            form
            for name in wsl.known_profile_names()
            for form in (name, *wsl.encoded_account_forms(name))
            if form
        },
        key=len,
        reverse=True,
    )
    alternatives = [_encoded_home_re().pattern, re.escape(wsl.USERNAME)]
    if forms:
        names = "|".join(re.escape(form) for form in forms)
        alternatives.append(
            rf"(?:(?<=Users-)|(?<=Users%5C)|(?<=Users%2F))(?:{names})(?![A-Za-z0-9])"
            rf"|^(?:{names})$",
        )
    return re.compile(
        "|".join(f"(?:{alternative})" for alternative in alternatives),
        re.IGNORECASE,
    )


def _redact_accounts(token: str, accounts: re.Pattern[str]) -> str:
    """Replace each segment after the root that names an account.

    Parameters
    ----------
    token : str
        Path spelled from ``${HOME}`` or a Windows variable.
    accounts : re.Pattern[str]
        Pattern from :func:`_account_re`.

    Returns
    -------
    str
        The path with each such segment as ``<encoded_project>``.

    Examples
    --------
    >>> import re
    >>> _redact_accounts("${HOME}/.agent/C--Users-bob-work", re.compile("bob"))
    '${HOME}/.agent/<encoded_project>'
    """
    root, *rest = token.split("/")
    return "/".join(
        [root, *("<encoded_project>" if accounts.search(part) else part for part in rest)],
    )


def _unclaimed_entries(probe: AgentProbe, claimed: list[str]) -> list[dict[str, object]]:
    """List paths under an agent home that no descriptor pattern claims.

    An entry is claimed when a descriptor pattern accounts for it segment by
    segment (see :func:`_segments_claim`), or starts with the literal head a
    pattern has before its first wildcard. A pattern with no wildcard claims
    through its segments alone, so it never claims a longer name. A pattern
    that joins two paths with the word "and" claims through each.
    Project-local rows (``<project_root>/...``) claim nothing here, since their
    first segments match any directory.

    An unclaimed directory is listed once and never descended into. The names
    inside it — session ids, plugin names, telemetry files — identify
    instances on this machine rather than further gaps, and a committed
    manifest must not carry them. For the same reason a directory named after
    an encoded project path is listed as ``<encoded_project>``.

    On WSL the agent's Windows-side homes are walked too, in every Windows
    profile, and their entries print in ``%USERPROFILE%``, ``%APPDATA%`` or
    ``%LOCALAPPDATA%`` form. A segment that names a Windows profile (dashed,
    URL-quoted, or bare) or the Linux home prints as ``<encoded_project>``. A directory
    that is another agent's home is left to that agent's walk.

    Parameters
    ----------
    probe : AgentProbe
        Agent probe naming the home directories to walk.
    claimed : list[str]
        Descriptor path patterns for this agent.

    Returns
    -------
    list[dict[str, object]]
        Sorted unclaimed entries carrying tokenized path and kind.
    """
    claimed = [part for pattern in claimed for part in pattern.split(" and ")]
    spellings = [
        segments
        for pattern in claimed
        for segments in _pattern_segments(pattern)
        if not segments[0].startswith("<")
        and not (len(segments) > 1 and _PROJECT_ROOT_RE.fullmatch(segments[1]))
    ]
    # Expand ``{a,b}`` alternation before taking prefixes. Truncating at the
    # brace instead collapses a row like ``.../{settings*.json,keybindings.json}``
    # to the bare agent home, which then claims every entry underneath it and
    # silently reports zero gaps for the agent with the most stores.
    # A prefix is usable only if it reaches *inside* an agent home. Two kinds of
    # row otherwise produce one that swallows everything: a brace row whose
    # widest alternative truncates to the home itself, and a project-local row
    # like "${HOME}/<known_project_root>/.claude/..." that truncates to
    # "${HOME}/" and would claim every file the user owns.
    homes = [pathlib.Path.home() / home for home in probe.homes]
    if wsl.is_wsl():
        homes += [
            path for home in probe.windows_homes for path in wsl.host_display_candidates(home)
        ]
    roots = {_path_token(home).rstrip("/") for home in homes}
    other_homes = {
        _path_token(path)
        for other in AGENT_PROBES
        if other.agent != probe.agent
        for path in (
            *(pathlib.Path.home() / home for home in other.homes),
            *(
                path
                for home in (other.windows_homes if wsl.is_wsl() else ())
                for path in wsl.host_display_candidates(home)
            ),
        )
    }
    prefixes = [
        prefix
        for pattern in claimed
        for expanded in _expand_braces(_root_alternatives(pattern)[0])
        if (prefix := _strip_pattern(expanded)) not in {"\x00", expanded}
        and any(prefix.startswith(f"{root}/") and prefix.rstrip("/") != root for root in roots)
    ]

    accounts = _account_re()
    entries: list[dict[str, object]] = []
    for root in homes:
        if not root.is_dir():
            continue
        unclaimed_dirs: list[pathlib.Path] = []
        for depth in range(1, UNCLAIMED_DEPTH + 1):
            pattern = "/".join(["*"] * depth)
            for candidate in sorted(root.glob(pattern)):
                if any(candidate.is_relative_to(parent) for parent in unclaimed_dirs):
                    continue
                token = _path_token(candidate)
                leaf = candidate.name
                if _UNCLAIMED_NOISE.search(leaf) and not candidate.is_dir():
                    continue
                if token in other_homes:
                    unclaimed_dirs.append(candidate)
                    continue
                is_dir = candidate.is_dir()
                if any(_segments_claim(token, segments, is_dir=is_dir) for segments in spellings):
                    continue
                if any(token.startswith(prefix) for prefix in prefixes):
                    continue
                if is_dir:
                    unclaimed_dirs.append(candidate)
                entries.append(
                    {
                        "path_pattern": _redact_accounts(token, accounts),
                        "kind": "dir" if is_dir else "file",
                    },
                )
    seen: set[str] = set()
    unique: list[dict[str, object]] = []
    for entry in entries:
        key = str(entry["path_pattern"])
        if key in seen:
            continue
        seen.add(key)
        unique.append(entry)
    return unique


_BRACE_GROUP_RE = re.compile(r"(?<!\$)\{([^{}]*)\}")
_DATE_PLACEHOLDER = r"(?:YYYY|MM|DD|hh|mm|ss)"
_DATE_RUN_RE = re.compile(
    rf"(?<![A-Za-z]){_DATE_PLACEHOLDER}(?:[-T:_.]?{_DATE_PLACEHOLDER})*(?![A-Za-z])"
)
"""A run of date and time placeholders, alone in a segment or inside a name.

Bounded by non-letters on purpose: a bare ``ss`` matches inside ``sessions``.
"""
_PROJECT_ROOT_RE = re.compile(r"<[^>]*>")


def _expand_braces(pattern: str) -> list[str]:
    """Expand every ``{a,b}`` alternation group into separate patterns.

    Descriptor rows fold sibling files into one row with brace alternation.
    Each alternative is a distinct claim, so the prefix test has to see them
    individually. The ``${HOME}`` substitution token is left alone via the
    negative lookbehind on ``$``.

    Parameters
    ----------
    pattern : str
        Descriptor path pattern.

    Returns
    -------
    list[str]
        One pattern per combination of alternatives, or the input unchanged
        when it has none.

    Examples
    --------
    >>> _expand_braces("${HOME}/.codex/{config.toml,*.toml}")
    ['${HOME}/.codex/config.toml', '${HOME}/.codex/*.toml']
    >>> _expand_braces("${HOME}/{a,b}/{c,d}")
    ['${HOME}/a/c', '${HOME}/a/d', '${HOME}/b/c', '${HOME}/b/d']
    >>> _expand_braces("${HOME}/.claude/history.jsonl")
    ['${HOME}/.claude/history.jsonl']
    """
    match = _BRACE_GROUP_RE.search(pattern)
    if match is None:
        return [pattern]
    head, tail = pattern[: match.start()], pattern[match.end() :]
    return [
        expanded
        for option in match.group(1).split(",")
        for expanded in _expand_braces(f"{head}{option}{tail}")
    ]


def _strip_pattern(pattern: str) -> str:
    r"""Return the literal prefix of a descriptor pattern, from ``${HOME}`` or a Windows variable.

    Descriptor patterns carry an ``${ENV or ${HOME}/x}`` head that names the
    environment override before the default root, then a ``<token>`` or glob
    tail. Only the literal head is usable as a prefix test, and the override
    form has to be reduced to its default root first — most Claude, Codex and
    Grok rows use it, so failing to reduce it makes every one of their stores
    look unclaimed.

    Parameters
    ----------
    pattern : str
        Descriptor ``path_pattern``.

    Returns
    -------
    str
        Literal prefix rooted at ``${HOME}``, ``%USERPROFILE%``, ``%APPDATA%``
        or ``%LOCALAPPDATA%``, or a sentinel matching nothing.

    Examples
    --------
    >>> _strip_pattern("${HOME}/.grok/sessions/<project>/x.jsonl")
    '${HOME}/.grok/sessions/'
    >>> _strip_pattern("${GROK_HOME or ${HOME}/.grok}/logs/unified.jsonl")
    '${HOME}/.grok/logs/unified.jsonl'
    >>> _strip_pattern("${HOME}/.codex/sessions/rollout-YYYY-MM-DDThh-mm-ss-<uuid>.jsonl")
    '${HOME}/.codex/sessions/rollout-'
    >>> _strip_pattern("%APPDATA%/Code/User/workspaceStorage/<hash>/state.vscdb")
    '%APPDATA%/Code/User/workspaceStorage/'
    >>> _strip_pattern("<project_root>/.codex/config.toml")
    '\x00'
    """
    pattern = _root_alternatives(pattern)[0]
    # Date placeholders (``YYYY``, ``MM-DD``) are a wildcard too, as a whole
    # segment or inside a name.
    date_stop = _DATE_RUN_RE.search(pattern)
    stops = [
        pattern.find("<"),
        pattern.find("*"),
        _brace_group_index(pattern),
        date_stop.start() if date_stop else -1,
    ]
    cuts = [index for index in stops if index != -1]
    if cuts:
        pattern = pattern[: min(cuts)]
    if not pattern.startswith(("${HOME}", "%USERPROFILE%", "%APPDATA%", "%LOCALAPPDATA%")):
        return "\x00"
    return pattern


def _brace_group_index(pattern: str) -> int:
    """Return the index of the first brace *glob* group, ignoring ``${...}``.

    A descriptor pattern uses braces for two unrelated things: the ``${HOME}``
    and ``${ENV}`` substitution tokens, and ``{json,jsonc}`` alternation globs.
    Only the second terminates the literal prefix, so a naive search for ``{``
    truncates the pattern to ``"$"`` and makes every store look unclaimed.

    Parameters
    ----------
    pattern : str
        Descriptor path pattern.

    Returns
    -------
    int
        Index of the first glob brace, or ``-1``.

    Examples
    --------
    >>> _brace_group_index("${HOME}/.codex/config.{toml,json}")
    22
    >>> _brace_group_index("${HOME}/.claude/history.jsonl")
    -1
    """
    for index, char in enumerate(pattern):
        if char == "{" and (index == 0 or pattern[index - 1] != "$"):
            return index
    return -1


_SEGMENT_WILDCARD_RE = re.compile(rf"<[^>]*>|\*+|\?|{_DATE_RUN_RE.pattern}")
_ENV_HEAD_ROOT_RE = re.compile(r"\$\{([A-Z_]+) or ((?:\$\{HOME\}|%[A-Z]+%|/)[^{}]*)\}")
"""An innermost ``${VAR or <root>}`` head whose default is a home, Windows, or absolute root."""


@functools.cache
def _segment_regex(segment: str) -> re.Pattern[str]:
    """Compile one descriptor path segment into a regex for one real path segment.

    Parameters
    ----------
    segment : str
        One ``/``-separated piece of a descriptor pattern.

    Returns
    -------
    re.Pattern[str]
        Regex to ``fullmatch`` against one real path segment. ``<token>``
        matches one or more characters, ``*`` zero or more, ``?`` exactly
        one, and a run of ``YYYY``, ``MM``, ``DD``, ``hh``, ``mm`` and ``ss``
        placeholders matches digits, alone or inside a name. Everything else
        is literal.

    Examples
    --------
    >>> bool(_segment_regex("<session_uuid>.jsonl").fullmatch("a1b2.jsonl"))
    True
    >>> bool(_segment_regex("<session_uuid>.jsonl").fullmatch(".jsonl"))
    False
    >>> bool(_segment_regex("YYYY").fullmatch("2026"))
    True
    >>> bool(_segment_regex("rollout-YYYY-MM-DDThh-mm-ss-<id>.jsonl").fullmatch(
    ...     "rollout-2026-12-13T09-30-00-a1.jsonl"))
    True
    >>> bool(_segment_regex("sessions").fullmatch("sessions"))
    True
    >>> [bool(_segment_regex("a?c").fullmatch(name)) for name in ("abc", "ac", "abbc")]
    [True, False, False]
    >>> bool(_segment_regex("*.json").fullmatch(".json"))
    True
    """
    parts: list[str] = []
    last = 0
    for match in _SEGMENT_WILDCARD_RE.finditer(segment):
        parts.append(re.escape(segment[last : match.start()]))
        wildcard = match.group(0)
        if wildcard == "?":
            parts.append(".")
        elif wildcard[0] == "<":
            parts.append(".+")
        elif wildcard[0] == "*":
            parts.append(".*")
        else:
            parts.append(
                re.sub(
                    _DATE_PLACEHOLDER,
                    lambda shard: r"\d{4}" if shard.group(0) == "YYYY" else r"\d{2}",
                    re.escape(wildcard),
                )
            )
        last = match.end()
    parts.append(re.escape(segment[last:]))
    return re.compile("".join(parts))


def _root_alternatives(pattern: str) -> list[str]:
    """Spell a pattern once for every root its ``${VAR or <root>}`` head can name.

    A head resolves to its default root, or to the variable's value when the
    variable is set, so both spellings are kept. Nested heads such as
    ``${CODEX_SQLITE_HOME or ${CODEX_HOME or ${HOME}/.codex}}`` are reduced
    innermost first, so an outer head's default can be an inner override.

    Parameters
    ----------
    pattern : str
        Descriptor path pattern.

    Returns
    -------
    list[str]
        Distinct spellings, the all-defaults one first.

    Examples
    --------
    >>> import os
    >>> from unittest import mock
    >>> nested = "${CODEX_SQLITE_HOME or ${CODEX_HOME or ${HOME}/.codex}}/state_5.sqlite"
    >>> with mock.patch.dict(os.environ, {}, clear=True):
    ...     _root_alternatives(nested)
    ['${HOME}/.codex/state_5.sqlite']
    >>> with mock.patch.dict(os.environ, {"CODEX_HOME": "/srv/codex"}, clear=True):
    ...     _root_alternatives(nested)
    ['${HOME}/.codex/state_5.sqlite', '/srv/codex/state_5.sqlite']
    >>> both = {"CODEX_HOME": "/srv/codex", "CODEX_SQLITE_HOME": "/srv/sqlite"}
    >>> with mock.patch.dict(os.environ, both, clear=True):
    ...     _root_alternatives(nested)
    ['${HOME}/.codex/state_5.sqlite', '/srv/sqlite/state_5.sqlite', '/srv/codex/state_5.sqlite']
    >>> with mock.patch.dict(os.environ, {"GROK_HOME": "/srv/grok"}, clear=True):
    ...     _root_alternatives("${GROK_HOME or %USERPROFILE%/.grok}/config.toml")
    ['%USERPROFILE%/.grok/config.toml', '/srv/grok/config.toml']
    """
    match = _ENV_HEAD_ROOT_RE.search(pattern)
    if match is None:
        return [pattern]
    head, tail = pattern[: match.start()], pattern[match.end() :]
    roots = [match.group(2)]
    if override := os.environ.get(match.group(1)):
        roots.append(_path_token(pathlib.Path(override)))
    return list(
        dict.fromkeys(
            spelling for root in roots for spelling in _root_alternatives(f"{head}{root}{tail}")
        )
    )


def _pattern_segments(pattern: str) -> list[tuple[str, ...]]:
    """Split a descriptor pattern into path segments, once per spelling.

    Parameters
    ----------
    pattern : str
        Descriptor path pattern.

    Returns
    -------
    list[tuple[str, ...]]
        One segment tuple for every root spelling (see
        :func:`_root_alternatives`) and every brace alternative.

    Examples
    --------
    >>> import os
    >>> from unittest import mock
    >>> with mock.patch.dict(os.environ, {}, clear=True):
    ...     _pattern_segments("${CODEX_HOME or ${HOME}/.codex}/{config,auth}.json")
    [('${HOME}', '.codex', 'config.json'), ('${HOME}', '.codex', 'auth.json')]
    """
    return [
        tuple(part for part in expanded.split("/") if part)
        for spelling in _root_alternatives(pattern)
        for expanded in _expand_braces(spelling)
    ]


def _segments_match(token: str, segments: tuple[str, ...]) -> bool:
    """Return whether a path is the one a pattern names, segment for segment.

    Parameters
    ----------
    token : str
        Path spelled by :func:`_path_token`.
    segments : tuple[str, ...]
        One spelling of a pattern from :func:`_pattern_segments`.

    Returns
    -------
    bool
        ``True`` when every segment matches and the depths agree. A ``**``
        segment matches whatever lies below it.

    Examples
    --------
    >>> _segments_match("${HOME}/.claude/projects/-w/s.jsonl",
    ...                 ("${HOME}", ".claude", "projects", "<p>", "<s>.jsonl"))
    True
    >>> _segments_match("${HOME}/.claude/projects/-w/s/subagents/a.jsonl",
    ...                 ("${HOME}", ".claude", "projects", "<p>", "<s>.jsonl"))
    False
    >>> _segments_match("${HOME}/.claude/projects/s.jsonl",
    ...                 ("${HOME}", ".claude", "projects", "<p>", "<s>.jsonl"))
    False
    >>> _segments_match("${HOME}/a/b/c", ("${HOME}", "a", "**"))
    True
    """
    parts = [part for part in token.split("/") if part]
    for index, part in enumerate(parts):
        if index >= len(segments):
            return False
        if segments[index] == "**":
            return True
        if not _segment_regex(segments[index]).fullmatch(part):
            return False
    return len(parts) == len(segments)


def _segments_claim(token: str, segments: tuple[str, ...], *, is_dir: bool) -> bool:
    """Return whether a pattern accounts for a path found under an agent home.

    Parameters
    ----------
    token : str
        Path spelled by :func:`_path_token`.
    segments : tuple[str, ...]
        One spelling of a pattern from :func:`_pattern_segments`.
    is_dir : bool
        Whether the path is a directory.

    Returns
    -------
    bool
        ``True`` when the pattern names the path, names a directory the path
        lies under, or, for a directory, names a path inside it. Each segment
        must match whole: ``logs/mcp-extra.json`` does not account for
        ``logs/mcp``.

    Examples
    --------
    >>> spelling = ("${HOME}", ".a", "logs", "mcp-extra.json")
    >>> _segments_claim("${HOME}/.a/logs", spelling, is_dir=True)
    True
    >>> _segments_claim("${HOME}/.a/logs/mcp", spelling, is_dir=True)
    False
    >>> _segments_claim("${HOME}/.a/logs", spelling, is_dir=False)
    False
    """
    parts = [part for part in token.split("/") if part]
    for index, part in enumerate(parts):
        if index >= len(segments) or segments[index] == "**":
            return True
        if not _segment_regex(segments[index]).fullmatch(part):
            return False
    return is_dir or len(parts) == len(segments)


def _path_token(path: pathlib.Path) -> str:
    """Spell a real path the way descriptor patterns do.

    :func:`_unclaimed_entries` writes the result into a manifest after
    :func:`_redact_accounts` hides any segment that names a user account.

    Parameters
    ----------
    path : pathlib.Path
        Real path.

    Returns
    -------
    str
        ``%USERPROFILE%``, ``%APPDATA%`` or ``%LOCALAPPDATA%`` form for a
        path in a Windows profile, the ``${HOME}`` form for one under the
        home directory, and the path unchanged otherwise.
    """
    return wsl.display_host_path(path) or _tokenize_path(path)


def _row_names(descriptor: StoreDescriptor, path: pathlib.Path) -> bool:
    """Return whether a row's pattern or a platform variant names a discovered path.

    Parameters
    ----------
    descriptor : StoreDescriptor
        Catalogue row.
    path : pathlib.Path
        Discovered source path.

    Returns
    -------
    bool
        ``True`` when any spelling of any of the row's patterns matches the
        whole path.
    """
    token = _path_token(path)
    return any(
        _segments_match(token, segments)
        for pattern in (descriptor.path_pattern, *descriptor.platform_variants.values())
        for segments in _pattern_segments(pattern)
    )


def observe_agent(probe: AgentProbe) -> dict[str, object] | None:
    """Build one agent's manifest payload from live disk.

    Parameters
    ----------
    probe : AgentProbe
        Agent probe to observe.

    Returns
    -------
    dict[str, object] or None
        Manifest payload ready for TOML emission, or ``None`` when the agent
        has neither a readable version nor any store on this machine.
    """
    version, version_source = _read_installed_version(probe)
    discovered = _discovered_sources(probe.agent)
    descriptors = [d for d in CATALOG.stores if str(d.agent) == probe.agent]
    on_disk = any((pathlib.Path.home() / home).exists() for home in probe.homes)
    if not version and not discovered and not on_disk:
        return None

    # A source no sharing row names is counted as unattributed, never dropped.
    rows_per_key = collections.Counter(
        key for descriptor in descriptors for key in {spec.store for spec in descriptor.discovery}
    )
    named: dict[tuple[str, str], list[pathlib.Path]] = {}
    unattributed: dict[str, int] = {}
    for key, rows in rows_per_key.items():
        if rows == 1:
            continue
        attributed: set[pathlib.Path] = set()
        for descriptor in descriptors:
            if key in {spec.store for spec in descriptor.discovery}:
                own = [path for path in discovered.get(key, []) if _row_names(descriptor, path)]
                named[descriptor.store_id, key] = own
                attributed.update(own)
        unattributed[key] = sum(path not in attributed for path in discovered.get(key, []))
    stores: list[dict[str, object]] = []
    for descriptor in descriptors:
        # A descriptor's ``store_id`` is the catalogue name; discovery emits an
        # underscore-flattened runtime key declared on each DiscoverySpec. They
        # are different namespaces (``gemini.tmp.chats`` vs ``gemini.tmp_chats``),
        # so the join has to go through the specs or every such store reads as
        # absent.
        runtime_keys = sorted({spec.store for spec in descriptor.discovery})
        paths = [
            path
            for key in runtime_keys
            for path in named.get((descriptor.store_id, key), discovered.get(key, []))
        ]
        entry: dict[str, object] = {
            "id": descriptor.store_id,
            "path_pattern": descriptor.path_pattern,
            "role": str(descriptor.role),
            "format": str(descriptor.format),
            # Distinguish "the catalogue never tries" from "the catalogue tried
            # and found nothing". Only the second is drift; the first is the
            # coverage decision recorded in the row itself.
            "has_discovery": bool(runtime_keys),
            "source_count": len(paths),
        }
        if runtime_keys:
            entry["discovers_as"] = runtime_keys
        if leftover := sum(unattributed.get(key, 0) for key in runtime_keys):
            entry["unattributed_sources"] = leftover
        if paths and descriptor.store_id not in _USER_NAMED_KEY_STORES:
            discriminator, key_sets, sampled = _sample_key_sets(paths)
            if discriminator:
                entry["discriminator"] = discriminator
            if key_sets:
                entry["records_sampled"] = sampled
                entry["record_keys"] = key_sets
        if paths:
            sqlite_paths = [p for p in paths if p.suffix.lower() in {".db", ".sqlite", ".vscdb"}]
            if sqlite_paths:
                schema = _sqlite_schema(sqlite_paths[0])
                if schema:
                    entry["tables"] = schema
        stores.append(entry)

    return {
        "manifest_version": MANIFEST_VERSION,
        "agent": {
            "id": probe.agent,
            "app_version": version or "unknown",
            "version_source": version_source,
        },
        "observation": {
            # Local date, not UTC: an observation is stamped with the day the
            # operator ran it, and a UTC date reads a day ahead for evening
            # runs in western timezones.
            "observed_at": datetime.datetime.now().astimezone().date(),
            "platform": sys.platform,
            "catalog_version": CATALOG.catalog_version,
            "generator": "scripts/observe_stores.py",
        },
        "store": stores,
        "unclaimed": _unclaimed_entries(probe, _claimed_prefixes(probe.agent)),
    }


def manifest_path(agent: str, version: str) -> pathlib.Path:
    """Return the on-disk location of one agent-version manifest.

    Parameters
    ----------
    agent : str
        agentgrep agent id.
    version : str
        Installed app version.

    Returns
    -------
    pathlib.Path
        ``observations/<agent>/<version>.toml``.

    Examples
    --------
    >>> manifest_path("grok", "1.0.0").name
    '1.0.0.toml'
    >>> manifest_path("grok", "2026.08.04-aaa8809").name
    '2026.08.04-aaa8809.toml'
    """
    safe = re.sub(r"[^A-Za-z0-9._-]", "-", version or "unknown")
    return OBSERVATIONS_ROOT / agent / f"{safe}.toml"


def _would_shadow(agent: str, app_version: str) -> bool:
    """Whether writing this observation would hide a versioned manifest.

    A run that cannot read the CLI version records ``unknown`` and stamps it
    with today's date, so it becomes the newest manifest and hides the real
    one. Readers select by date, so nothing downstream would notice.
    """
    if app_version != "unknown":
        return False
    directory = OBSERVATIONS_ROOT / agent
    return any(path.stem != "unknown" for path in directory.glob("*.toml"))


def write_manifest(payload: dict[str, object]) -> pathlib.Path:
    """Write one manifest to ``observations/`` and return its path.

    Parameters
    ----------
    payload : dict[str, object]
        Manifest payload from :func:`observe_agent`.

    Returns
    -------
    pathlib.Path
        Path written.
    """
    agent = t.cast("dict[str, str]", payload["agent"])
    target = manifest_path(agent["id"], agent["app_version"])
    import tomli_w  # only the writer needs it; check/read paths do not

    target.parent.mkdir(parents=True, exist_ok=True)
    with target.open("wb") as handle:
        tomli_w.dump(payload, handle, multiline_strings=False)
    return target


def newest_manifest(agent: str) -> pathlib.Path | None:
    """Return the most recently observed manifest for one agent.

    Parameters
    ----------
    agent : str
        agentgrep agent id.

    Returns
    -------
    pathlib.Path or None
        Newest readable manifest by ``observed_at``, or ``None`` when none
        exists. Dates have day granularity, so the file name breaks a
        same-day tie. Skips schema versions the docs extension refuses, so
        ``check`` cannot pass on a manifest the build rejects.
    """
    best: tuple[datetime.date, str, pathlib.Path] | None = None
    for candidate in sorted((OBSERVATIONS_ROOT / agent).glob("*.toml")):
        try:
            payload = tomllib.loads(candidate.read_text(encoding="utf-8"))
        except OSError, UnicodeDecodeError, tomllib.TOMLDecodeError:
            continue
        observed = _observation_date(payload)
        if observed is None or payload.get("manifest_version") != MANIFEST_VERSION:
            continue
        key = (observed, candidate.name)
        if best is None or key > best[:2]:
            best = (observed, candidate.name, candidate)
    return None if best is None else best[2]


def _observation_date(payload: dict[str, object]) -> datetime.date | None:
    """Return ``observation.observed_at`` as a date.

    TOML yields ``datetime`` for a timestamped value and ``date`` for a bare
    one, and ``datetime`` subclasses ``date`` — so an isinstance guard admits
    both and the later comparison raises.
    """
    observation = payload.get("observation")
    if not isinstance(observation, dict):
        return None
    value = t.cast("dict[str, object]", observation).get("observed_at")
    if isinstance(value, datetime.datetime):
        return value.date()
    return value if isinstance(value, datetime.date) else None


def diff_manifest(previous: dict[str, object], current: dict[str, object]) -> list[str]:
    """Describe how a stored manifest differs from a fresh observation.

    Parameters
    ----------
    previous : dict[str, object]
        Manifest loaded from ``observations/``.
    current : dict[str, object]
        Freshly observed manifest payload.

    Returns
    -------
    list[str]
        Human-readable drift lines, empty when the two agree.
    """
    lines: list[str] = []
    old_agent = t.cast("dict[str, str]", previous.get("agent", {}))
    new_agent = t.cast("dict[str, str]", current.get("agent", {}))
    if old_agent.get("app_version") != new_agent.get("app_version"):
        lines.append(
            f"app version {old_agent.get('app_version')} -> {new_agent.get('app_version')}"
        )

    old_stores = {
        str(item["id"]): item
        for item in t.cast("list[dict[str, object]]", previous.get("store", []))
    }
    new_stores = {
        str(item["id"]): item
        for item in t.cast("list[dict[str, object]]", current.get("store", []))
    }
    for store_id in sorted(set(old_stores) | set(new_stores)):
        old = old_stores.get(store_id)
        new = new_stores.get(store_id)
        if old is None:
            lines.append(f"{store_id}: new store row")
            continue
        if new is None:
            lines.append(f"{store_id}: store row removed from catalogue")
            continue
        old_disc = old.get("has_discovery")
        new_disc = new.get("has_discovery")
        if bool(old_disc) != bool(new_disc):
            lines.append(f"{store_id}: has_discovery {old_disc} -> {new_disc}")
        old_count = int(t.cast("int", old.get("source_count", 0)))
        new_count = int(t.cast("int", new.get("source_count", 0)))
        if (old_count == 0) != (new_count == 0):
            lines.append(f"{store_id}: source_count {old_count} -> {new_count}")
        elif new_count * 2 < old_count:
            # Files that move or are recompressed leave search with no schema change.
            lines.append(f"{store_id}: source_count {old_count} -> {new_count}, under half")
        old_lost = int(t.cast("int", old.get("unattributed_sources", 0)))
        new_lost = int(t.cast("int", new.get("unattributed_sources", 0)))
        if old_lost != new_lost:
            lines.append(f"{store_id}: unattributed_sources {old_lost} -> {new_lost}")
        old_key = old.get("discriminator")
        new_key = new.get("discriminator")
        if old_key != new_key:
            lines.append(f"{store_id}: discriminator {old_key!r} -> {new_key!r}")
        old_keys = t.cast("dict[str, list[str]]", old.get("record_keys", {}))
        new_keys = t.cast("dict[str, list[str]]", new.get("record_keys", {}))
        for value in sorted(set(old_keys) | set(new_keys)):
            gone = sorted(set(old_keys.get(value, [])) - set(new_keys.get(value, [])))
            added = sorted(set(new_keys.get(value, [])) - set(old_keys.get(value, [])))
            if gone:
                lines.append(f"{store_id}[{value}]: keys removed {gone}")
            if added:
                lines.append(f"{store_id}[{value}]: keys added {added}")

    # A client can add or drop a directory without a version bump, and only
    # the unclaimed list records it.
    old_unclaimed, new_unclaimed = (
        {
            str(entry["path_pattern"])
            for entry in t.cast("list[dict[str, object]]", m.get("unclaimed", []))
        }
        for m in (previous, current)
    )
    lines.extend(f"{path}: newly unclaimed" for path in sorted(new_unclaimed - old_unclaimed))
    lines.extend(f"{path}: no longer unclaimed" for path in sorted(old_unclaimed - new_unclaimed))
    return lines


def _selected_probes(agent: str) -> list[AgentProbe]:
    """Resolve the ``--agent`` argument to probes."""
    if agent == "all":
        return list(AGENT_PROBES)
    return [probe for probe in AGENT_PROBES if probe.agent == agent]


def main(argv: list[str] | None = None) -> int:
    """Run the observation CLI.

    Parameters
    ----------
    argv : list[str] or None
        Argument vector, defaulting to :data:`sys.argv`.

    Returns
    -------
    int
        ``0`` on success, ``1`` when ``check`` found drift.
    """
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument("command", choices=("observe", "check"))
    choices = ["all", *(probe.agent for probe in AGENT_PROBES)]
    parser.add_argument("--agent", default="all", choices=choices)
    args = parser.parse_args(argv)

    console = rich.console.Console()
    drifted = False

    for probe in _selected_probes(args.agent):
        payload = observe_agent(probe)
        if payload is None:
            console.print(f"[dim]{probe.agent}: not installed, skipped[/dim]")
            continue

        agent_meta = t.cast("dict[str, str]", payload["agent"])
        if args.command == "observe":
            if _would_shadow(probe.agent, agent_meta["app_version"]):
                console.print(
                    f"[yellow]{probe.agent}: version unreadable; refusing to write "
                    f"unknown.toml over a versioned manifest[/yellow]"
                )
                drifted = True
                continue
            target = write_manifest(payload)
            console.print(
                f"{probe.agent} {agent_meta['app_version']} -> {target.relative_to(REPO_ROOT)}"
            )
            continue

        stored = newest_manifest(probe.agent)
        if stored is None:
            console.print(f"[yellow]{probe.agent}: no manifest recorded[/yellow]")
            drifted = True
            continue
        previous = tomllib.loads(stored.read_text(encoding="utf-8"))
        lines = diff_manifest(previous, payload)
        if not lines:
            console.print(f"[green]{probe.agent}: matches {stored.name}[/green]")
            continue
        drifted = True
        table = rich.table.Table(title=f"{probe.agent}: drift vs {stored.name}")
        table.add_column("change")
        for line in lines:
            # Bucket names arrive bracketed; rich would read them as markup.
            table.add_row(rich.text.Text(line))
        console.print(table)

    return 1 if drifted else 0


if __name__ == "__main__":
    raise SystemExit(main())
