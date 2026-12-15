"""Contracts for the storage observation manifests: the docs reader and the observer."""

from __future__ import annotations

import collections
import importlib.util
import json
import os
import pathlib
import sqlite3
import sys
import typing as t

import pytest

from agentgrep.store_catalog import CATALOG
from docs._ext.storages._observations import (
    MANIFEST_VERSION,
    AgentObservation,
    ObservationIndex,
    detect_version_drift,
    load_observation_index,
)

if t.TYPE_CHECKING:
    import types

_MANIFEST = """\
manifest_version = {version}

[agent]
id = "grok"
app_version = "{app_version}"

[observation]
observed_at = {observed_at}

[[store]]
id = "grok.sessions"
discriminator = "type"

[store.record_keys]
user = ["content", "type"]
"""


def _write(root: pathlib.Path, name: str, **fields: object) -> pathlib.Path:
    """Write one manifest, defaulting every field to a valid value."""
    payload = {"version": MANIFEST_VERSION, "app_version": "1.0.0", "observed_at": "2026-08-08"}
    payload.update(fields)
    path = root / "grok" / name
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(_MANIFEST.format(**payload), encoding="utf-8")
    return path


def _load_observer() -> types.ModuleType:
    """Import ``scripts/observe_stores.py``, a standalone script outside the package."""
    spec = importlib.util.spec_from_file_location("_observe", "scripts/observe_stores.py")
    assert spec is not None and spec.loader is not None
    script = importlib.util.module_from_spec(spec)
    sys.modules["_observe"] = script
    spec.loader.exec_module(script)
    return script


@pytest.fixture(autouse=True)
def _no_host_windows_profiles(tmp_path: pathlib.Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """Keep this host's Windows profiles out of every walk, and out of the shared cache."""
    import threading

    from agentgrep import wsl

    monkeypatch.setenv(wsl.USERS_ROOT_ENV, str(tmp_path / "no-windows-host"))
    monkeypatch.setattr(wsl, "_KNOWN_PROFILE_NAMES", set())
    monkeypatch.setattr(wsl, "_known_profile_names_sorted", ())
    monkeypatch.setattr(wsl, "_profiles_listed", threading.Event())
    monkeypatch.setattr(wsl, "_other_drives_read", threading.Event())


def test_missing_root_is_silence(tmp_path: pathlib.Path) -> None:
    """An absent tree yields an empty index and no problems."""
    index = load_observation_index(tmp_path / "nope")
    assert index.agents == {}
    assert index.problems == ()


def test_newest_manifest_wins_by_date(tmp_path: pathlib.Path) -> None:
    """Selection is by observed date, not by filename order."""
    _write(tmp_path, "9.0.0.toml", app_version="9.0.0", observed_at="2026-01-01")
    _write(tmp_path, "1.0.0.toml", app_version="1.0.0", observed_at="2026-08-08")
    assert load_observation_index(tmp_path).agents["grok"].app_version == "1.0.0"


def test_future_manifest_version_is_refused(tmp_path: pathlib.Path) -> None:
    """A newer schema is skipped rather than parsed under old assumptions."""
    _write(tmp_path, "1.0.0.toml", version=MANIFEST_VERSION + 1)
    index = load_observation_index(tmp_path)
    assert index.agents == {}
    assert any("manifest_version" in problem for problem in index.problems)


@pytest.mark.parametrize(
    ("name", "body"),
    [("bad.toml", "this is not toml ["), ("empty.toml", "")],
    ids=["malformed", "empty"],
)
def test_unreadable_manifest_is_reported(tmp_path: pathlib.Path, name: str, body: str) -> None:
    """A damaged manifest produces a problem message, never a silent gap."""
    path = tmp_path / "grok" / name
    path.parent.mkdir(parents=True)
    path.write_text(body, encoding="utf-8")
    assert load_observation_index(tmp_path).problems


def test_paths_lists_every_manifest(tmp_path: pathlib.Path) -> None:
    """All manifests are tracked, not just selected ones, so pages can depend on them."""
    _write(tmp_path, "1.0.0.toml")
    _write(tmp_path, "0.9.0.toml", app_version="0.9.0", observed_at="2026-01-01")
    assert len(load_observation_index(tmp_path).paths) == 2


def test_unknown_app_version_is_not_drift() -> None:
    """Three backends expose no version; warning about them is unfixable noise."""
    index = ObservationIndex({"x": AgentObservation("x", "unknown", "2026-08-08", {})}, ())
    assert detect_version_drift(index, {"x": ("Whatever 1.2.3",)}) == ()


def test_drift_message_names_both_repairs() -> None:
    """Either side may be stale, so the warning cannot prescribe only one fix."""
    index = ObservationIndex({"grok": AgentObservation("grok", "1.1.0", "2026-08-08", {})}, ())
    (drift,) = detect_version_drift(index, {"grok": ("grok 1.0.0",)})
    assert "observe --agent grok" in drift.message
    assert "store_catalog/grok.py" in drift.message


def test_script_and_extension_pick_the_same_manifest(
    tmp_path: pathlib.Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """The observer and the docs reader must agree on which manifest is newest.

    Two implementations of one selection rule drifted once already: the script
    globbed unsorted, so a same-day tie fell to filesystem order.
    """
    script = _load_observer()
    monkeypatch.setattr(script, "OBSERVATIONS_ROOT", tmp_path)

    for name, version in (
        ("1.0.0.toml", "1.0.0"),
        ("9.0.0.toml", "9.0.0"),
        ("2.0.0.toml", "2.0.0"),
    ):
        _write(tmp_path, name, app_version=version)

    picked = script.newest_manifest("grok")
    assert picked is not None
    observed = load_observation_index(tmp_path).agents["grok"]
    assert picked.stem == observed.app_version


class UnclaimedCase(t.NamedTuple):
    """One path under a synthetic agent home and whether the observer lists it."""

    test_id: str
    path: str
    listed: bool


UNCLAIMED_CASES: tuple[UnclaimedCase, ...] = (
    UnclaimedCase("unclaimed-directory", ".agent/plugins", listed=True),
    UnclaimedCase("inside-unclaimed-directory", ".agent/plugins/someone-1a2b3c4d", listed=False),
    UnclaimedCase("inside-claimed-directory", ".agent/sessions/new.log", listed=True),
)


@pytest.mark.parametrize(
    list(UnclaimedCase._fields),
    UNCLAIMED_CASES,
    ids=[case.test_id for case in UNCLAIMED_CASES],
)
def test_unclaimed_listing_stops_at_an_unclaimed_directory(
    tmp_path: pathlib.Path,
    monkeypatch: pytest.MonkeyPatch,
    test_id: str,
    path: str,
    listed: bool,
) -> None:
    """Names inside an unclaimed directory identify instances, not coverage gaps."""
    (tmp_path / ".agent" / "plugins" / "someone-1a2b3c4d").mkdir(parents=True)
    (tmp_path / ".agent" / "sessions").mkdir()
    (tmp_path / ".agent" / "sessions" / "new.log").touch()
    monkeypatch.setattr(pathlib.Path, "home", lambda: tmp_path)
    script = _load_observer()
    probe = script.AgentProbe("agent", homes=(".agent",))
    entries = script._unclaimed_entries(probe, ["${HOME}/.agent/sessions/index.json"])
    reported = {entry["path_pattern"] for entry in entries}
    assert (f"${{HOME}}/{path}" in reported) is listed


class ClaimCase(t.NamedTuple):
    """A row pattern, a path under a synthetic agent home, and whether it is listed."""

    test_id: str
    pattern: str
    path: str
    listed: bool


CLAIM_CASES: tuple[ClaimCase, ...] = (
    ClaimCase(
        "name-inside-a-longer-name",
        "${HOME}/.agent/logs/mcp-extra.json",
        ".agent/logs/mcp",
        listed=True,
    ),
    ClaimCase(
        "longer-name-claims-no-shorter",
        "${HOME}/.agent/data/history.jsonl",
        ".agent/data/history.json",
        listed=True,
    ),
    ClaimCase(
        "literal-name-claims-only-itself",
        "${HOME}/.agent/history.json",
        ".agent/history.jsonl",
        listed=True,
    ),
    ClaimCase(
        "literal-name-under-an-env-head",
        "${AGENT_HOME or ${HOME}/.agent}/history.json",
        ".agent/history.jsonl",
        listed=True,
    ),
    ClaimCase(
        "literal-name-under-a-nested-head",
        "${AGENT_SQL or ${AGENT_HOME or ${HOME}/.agent}}/state.sqlite",
        ".agent/state.sqlite3",
        listed=True,
    ),
    ClaimCase(
        "file-under-a-wildcard-head",
        "${HOME}/.agent/projects/<id>/repo.json",
        ".agent/projects/a-1b2c.json",
        listed=False,
    ),
    ClaimCase(
        "wildcard-head-behind-nested-env-heads",
        "${AGENT_SQL or ${AGENT_HOME or ${HOME}/.agent}}/projects/<id>/repo.json",
        ".agent/projects/a-1b2c.json",
        listed=False,
    ),
    ClaimCase(
        "path-under-a-named-directory",
        "${HOME}/.agent/cache/",
        ".agent/cache/a-1b2c.log",
        listed=False,
    ),
    ClaimCase(
        "each-path-of-a-joined-pattern",
        "${HOME}/.agent/NOTES.md and known project roots/{NOTES.md,.notes.md}",
        ".agent/NOTES.md",
        listed=False,
    ),
    ClaimCase(
        "project-local-row",
        "<project_root>/.agent/local.json",
        ".agent/local.json",
        listed=True,
    ),
    ClaimCase(
        "known-project-root-row",
        "${HOME}/<known_project_root>/NOTES.md",
        ".agent/NOTES.md",
        listed=True,
    ),
    ClaimCase(
        "backup-copy-is-noise",
        "${HOME}/.agent/x.json",
        ".agent/x.json.mcp-swap-backup",
        listed=False,
    ),
    ClaimCase(
        "backup-named-directory-is-listed",
        "${HOME}/.agent/x.json",
        ".agent/agent-backup",
        listed=True,
    ),
    ClaimCase(
        "sqlite-journal-is-noise",
        "${HOME}/.agent/state.sqlite",
        ".agent/state.sqlite-journal",
        listed=False,
    ),
    ClaimCase(
        "journal-named-directory-is-listed",
        "${HOME}/.agent/state.sqlite",
        ".agent/dispatch-journal",
        listed=True,
    ),
    ClaimCase(
        "date-run-inside-a-name",
        "${HOME}/.agent/YYYY-MM-DD.log",
        ".agent/2026-12-13.log",
        listed=False,
    ),
    ClaimCase(
        "date-run-is-only-digits",
        "${HOME}/.agent/YYYY-MM-DD.log",
        ".agent/notes.log",
        listed=True,
    ),
)


@pytest.mark.parametrize(
    list(ClaimCase._fields),
    CLAIM_CASES,
    ids=[case.test_id for case in CLAIM_CASES],
)
def test_claims_match_whole_path_segments(
    tmp_path: pathlib.Path,
    monkeypatch: pytest.MonkeyPatch,
    test_id: str,
    pattern: str,
    path: str,
    listed: bool,
) -> None:
    """A row claims what its pattern names segment by segment, never a substring.

    Date and time placeholders stand for digits wherever they sit in a
    segment. The literal head before a pattern's first wildcard claims what
    starts with it, behind an environment override too, and a pattern that
    joins two paths with the word "and" claims through each. A project-local row
    claims nothing under an agent home, and another tool's ``-backup`` copy
    or a SQLite journal is never listed.
    """
    target = tmp_path / path
    if target.suffix:
        target.parent.mkdir(parents=True, exist_ok=True)
        target.touch()
    else:
        (target / "entry.log").parent.mkdir(parents=True)
        (target / "entry.log").touch()
    monkeypatch.setattr(pathlib.Path, "home", lambda: tmp_path)
    script = _load_observer()
    probe = script.AgentProbe("agent", homes=(".agent",))
    reported = {entry["path_pattern"] for entry in script._unclaimed_entries(probe, [pattern])}
    assert (f"${{HOME}}/{path}" in reported) is listed


def _fake_windows_profiles(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: pathlib.Path,
    *names: str,
) -> pathlib.Path:
    """Pretend to run on WSL with these Windows profiles under ``tmp_path``.

    The Linux home moves to ``tmp_path/home`` and the profile list is read
    afresh, so no real profile reaches the test.
    """
    import threading

    from agentgrep import wsl

    users = tmp_path / "Users"
    for name in names:
        (users / name).mkdir(parents=True, exist_ok=True)
    monkeypatch.setenv(wsl.USERS_ROOT_ENV, str(users))
    monkeypatch.setattr(wsl, "is_wsl", lambda proc_version=None: True)
    monkeypatch.setattr(wsl, "_KNOWN_PROFILE_NAMES", set())
    monkeypatch.setattr(wsl, "_known_profile_names_sorted", ())
    monkeypatch.setattr(wsl, "_profiles_listed", threading.Event())
    monkeypatch.setattr(wsl, "_other_drives_read", threading.Event())
    monkeypatch.setattr(pathlib.Path, "home", lambda: tmp_path / "home")
    return users


def test_windows_side_homes_are_walked(
    tmp_path: pathlib.Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """On WSL, the agent's folders in every Windows profile are reconciled too.

    A gap there prints in its Windows-variable form, and a row's Windows
    variant claims what it names, its literal head included.
    """
    users = _fake_windows_profiles(monkeypatch, tmp_path, "someone", "other")
    agent_home = users / "someone" / ".agent"
    agent_home.mkdir()
    (agent_home / "known.json").touch()
    (agent_home / "unknown.db").touch()
    (agent_home / "log-2026.txt.gz").touch()
    (users / "other" / ".agent").mkdir()
    (users / "other" / ".agent" / "other-only.db").touch()
    script = _load_observer()
    probe = script.AgentProbe("agent", homes=(".agent",), windows_homes=("%USERPROFILE%/.agent",))
    claimed = [
        "${HOME}/.agent/known.json",
        "%USERPROFILE%/.agent/known.json",
        "%USERPROFILE%/.agent/log-<date>.txt",
    ]
    reported = {entry["path_pattern"] for entry in script._unclaimed_entries(probe, claimed)}
    assert reported == {"%USERPROFILE%/.agent/unknown.db", "%USERPROFILE%/.agent/other-only.db"}


class AccountPathCase(t.NamedTuple):
    """A path under a Windows-side agent home with an account in a folder name."""

    test_id: str
    path: str
    claimed: tuple[str, ...]
    expected: str


ACCOUNT_PATH_CASES: tuple[AccountPathCase, ...] = (
    AccountPathCase(
        "walked-profile-dashed",
        "C--Users-someone-work/",
        (),
        "%USERPROFILE%/.agent/<encoded_project>",
    ),
    AccountPathCase(
        "other-profile-dashed",
        "C--Users-other-work/",
        (),
        "%USERPROFILE%/.agent/<encoded_project>",
    ),
    AccountPathCase(
        "url-quoted",
        "C%3A%5CUsers%5Csomeone%5Cwork/",
        (),
        "%USERPROFILE%/.agent/<encoded_project>",
    ),
    AccountPathCase("bare-name", "Other/", (), "%USERPROFILE%/.agent/<encoded_project>"),
    AccountPathCase(
        "folder-above-the-entry",
        "C--Users-someone-work/stray.json",
        ("%USERPROFILE%/.agent/<project>/<session>.jsonl",),
        "%USERPROFILE%/.agent/<encoded_project>/stray.json",
    ),
)


@pytest.mark.parametrize(
    list(AccountPathCase._fields),
    ACCOUNT_PATH_CASES,
    ids=[case.test_id for case in ACCOUNT_PATH_CASES],
)
def test_windows_side_account_names_are_redacted(
    tmp_path: pathlib.Path,
    monkeypatch: pytest.MonkeyPatch,
    test_id: str,
    path: str,
    claimed: tuple[str, ...],
    expected: str,
) -> None:
    """A folder naming a Windows profile, dashed, URL-quoted, or bare, prints as a placeholder.

    That holds for every profile, not only the walked one, and for a folder
    above the listed entry as well as for the entry itself.
    """
    users = _fake_windows_profiles(monkeypatch, tmp_path, "someone", "other")
    target = users / "someone" / ".agent" / path
    if path.endswith("/"):
        target.mkdir(parents=True)
    else:
        target.parent.mkdir(parents=True)
        target.touch()
    script = _load_observer()
    probe = script.AgentProbe("agent", windows_homes=("%USERPROFILE%/.agent",))
    reported = [entry["path_pattern"] for entry in script._unclaimed_entries(probe, list(claimed))]
    assert reported == [expected]


class NestedHomeCase(t.NamedTuple):
    """An agent home with another agent's home inside it, on one side of WSL."""

    test_id: str
    base: str
    windows: bool
    expected: str


NESTED_HOME_CASES: tuple[NestedHomeCase, ...] = (
    NestedHomeCase("linux-home", "home", False, "${HOME}/.agent/stray.json"),
    NestedHomeCase("windows-profile", "Users/someone", True, "%USERPROFILE%/.agent/stray.json"),
)


@pytest.mark.parametrize(
    list(NestedHomeCase._fields),
    NESTED_HOME_CASES,
    ids=[case.test_id for case in NESTED_HOME_CASES],
)
def test_other_agents_homes_are_left_to_them(
    tmp_path: pathlib.Path,
    monkeypatch: pytest.MonkeyPatch,
    test_id: str,
    base: str,
    windows: bool,
    expected: str,
) -> None:
    """A directory that is another agent's home is not reported as a gap."""
    _fake_windows_profiles(monkeypatch, tmp_path, "someone")
    agent_home = tmp_path / base / ".agent"
    (agent_home / "nested").mkdir(parents=True)
    (agent_home / "nested" / "data.json").touch()
    (agent_home / "stray.json").touch()
    script = _load_observer()
    if windows:
        outer = script.AgentProbe("outer", windows_homes=("%USERPROFILE%/.agent",))
        inner = script.AgentProbe("inner", windows_homes=("%USERPROFILE%/.agent/nested",))
    else:
        outer = script.AgentProbe("outer", homes=(".agent",))
        inner = script.AgentProbe("inner", homes=(".agent/nested",))
    monkeypatch.setattr(script, "AGENT_PROBES", (outer, inner))
    reported = {entry["path_pattern"] for entry in script._unclaimed_entries(outer, [])}
    assert reported == {expected}


def test_claimed_patterns_include_platform_variants() -> None:
    """A row's Windows variant is among the patterns that claim paths."""
    script = _load_observer()
    variant = CATALOG.by_id("grok.session_search").platform_variants["win32"]
    assert variant in script._claimed_prefixes("grok")


class EncodedHomeCase(t.NamedTuple):
    """One way an agent encodes a project path under the home into a directory name."""

    test_id: str
    template: str


ENCODED_HOME_CASES: tuple[EncodedHomeCase, ...] = (
    EncodedHomeCase("dashed", "{dashed}-work-repo"),
    EncodedHomeCase("leading-dash", "-{dashed}-work-repo"),
    EncodedHomeCase("url-encoded", "{url}%2Fwork%2Frepo"),
    EncodedHomeCase("lowercase-url-encoded", "{url_lower}%2fwork%2frepo"),
    EncodedHomeCase("backslash-url-encoded", "{backslash_url}%5Cwork%5Crepo"),
)


@pytest.mark.parametrize(
    list(EncodedHomeCase._fields),
    ENCODED_HOME_CASES,
    ids=[case.test_id for case in ENCODED_HOME_CASES],
)
def test_unclaimed_listing_hides_encoded_home_paths(
    tmp_path: pathlib.Path,
    monkeypatch: pytest.MonkeyPatch,
    test_id: str,
    template: str,
) -> None:
    """A project directory named after its encoded path must not name the user.

    A row that mentions ``projects`` by name makes the walk descend into it, and
    the project directories there encode the home path, username included.
    """
    name = template.format(
        dashed=str(tmp_path).strip("/").replace("/", "-"),
        url="%2F".join(str(tmp_path).split("/")),
        url_lower="%2f".join(str(tmp_path).split("/")),
        backslash_url="%5C".join(str(tmp_path).split("/")),
    )
    (tmp_path / ".agent" / "projects" / name).mkdir(parents=True)
    monkeypatch.setattr(pathlib.Path, "home", lambda: tmp_path)
    script = _load_observer()
    probe = script.AgentProbe("agent", homes=(".agent",))
    entries = script._unclaimed_entries(probe, ["${HOME}/.agent/projects/index.json"])
    reported = {str(entry["path_pattern"]) for entry in entries}
    assert "${HOME}/.agent/projects/<encoded_project>" in reported
    assert not any(name in pattern for pattern in reported)


def test_version_file_glob_reads_the_newest_match(
    tmp_path: pathlib.Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """An IDE keeps one remote-server build per commit; the newest one is installed."""
    for build, version, mtime in (("aaa", "2.0.0", 2_000_000_000), ("bbb", "1.0.0", 1_000_000_000)):
        product = tmp_path / ".ide-server" / "bin" / build / "product.json"
        product.parent.mkdir(parents=True)
        product.write_text(json.dumps({"version": version}), encoding="utf-8")
        os.utime(product, (mtime, mtime))
    monkeypatch.setattr(pathlib.Path, "home", lambda: tmp_path)
    script = _load_observer()
    probe = script.AgentProbe("ide", version_file=".ide-server/bin/*/product.json")
    assert script._read_installed_version(probe) == ("2.0.0", "version_file")


def test_antigravity_ide_reads_its_own_version(
    tmp_path: pathlib.Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Antigravity's ``version`` is the VS Code release it forks; its own is ``ideVersion``."""
    product = tmp_path / ".antigravity-server" / "bin" / "abc" / "product.json"
    product.parent.mkdir(parents=True)
    product.write_text(json.dumps({"version": "1.104.0", "ideVersion": "1.13.3"}), encoding="utf-8")
    monkeypatch.setattr(pathlib.Path, "home", lambda: tmp_path)
    script = _load_observer()
    (probe,) = (probe for probe in script.AGENT_PROBES if probe.agent == "antigravity-ide")
    assert script._read_installed_version(probe) == ("1.13.3", "version_file")


def test_antigravity_2_reads_its_version_from_the_build_directory(
    tmp_path: pathlib.Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Antigravity 2's remote server keeps ``bin/<version>/`` and ships no ``product.json``.

    The highest version wins even when an older build folder changed last.
    """
    bin_dir = tmp_path / ".antigravity-server" / "bin"
    stale = bin_dir / ("f" * 40) / "product.json"
    stale.parent.mkdir(parents=True)
    stale.write_text(json.dumps({"ideVersion": "1.13.3"}), encoding="utf-8")
    for build, mtime in (("2.38.0", 1_000_000_000), ("2.37.0", 2_000_000_000)):
        build_dir = bin_dir / build
        build_dir.mkdir()
        (build_dir / "language_server").write_bytes(b"")
        os.utime(build_dir, (mtime, mtime))
    monkeypatch.setattr(pathlib.Path, "home", lambda: tmp_path)
    script = _load_observer()
    (probe,) = (probe for probe in script.AGENT_PROBES if probe.agent == "antigravity-ide")
    assert script._read_installed_version(probe) == ("2.38.0", "version_dir")


def test_windows_launcher_is_read_not_run(
    tmp_path: pathlib.Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Under WSL, ``code --version`` downloads a server into the home before reading its flags."""
    install = tmp_path / "mnt" / "c" / "VS Code"
    launcher = install / "bin" / "code"
    launcher.parent.mkdir(parents=True)
    ran = tmp_path / "launcher-ran"
    launcher.write_text(f"#!/bin/sh\ntouch {ran}\necho 9.9.9\n", encoding="utf-8")
    launcher.chmod(0o755)
    product = install / "abc1234567" / "resources" / "app" / "product.json"
    product.parent.mkdir(parents=True)
    product.write_text(json.dumps({"version": "1.143.0"}), encoding="utf-8")
    monkeypatch.setenv("PATH", str(launcher.parent))
    script = _load_observer()
    monkeypatch.setattr(script, "WINDOWS_MOUNT", tmp_path / "mnt", raising=False)
    probe = script.AgentProbe("vscode", ("code", "--version"))
    assert script._read_installed_version(probe) == ("1.143.0", "version_file")
    assert not ran.exists()


def test_check_reports_unclaimed_path_changes() -> None:
    """A client can add a directory without a version bump; ``check`` must still say so."""
    script = _load_observer()
    previous = {
        "agent": {"app_version": "1.0.0"},
        "unclaimed": [{"path_pattern": "${HOME}/.agent/old", "kind": "dir"}],
    }
    current = {
        "agent": {"app_version": "1.0.0"},
        "unclaimed": [{"path_pattern": "${HOME}/.agent/new", "kind": "dir"}],
    }
    assert script.diff_manifest(previous, current) == [
        "${HOME}/.agent/new: newly unclaimed",
        "${HOME}/.agent/old: no longer unclaimed",
    ]


class SourceDropCase(t.NamedTuple):
    """A store's source count at two observations and whether ``check`` reports it."""

    test_id: str
    previous: int
    current: int
    reported: bool


SOURCE_DROP_CASES: tuple[SourceDropCase, ...] = (
    SourceDropCase("most-sources-gone", 2782, 400, reported=True),
    SourceDropCase("old-sessions-pruned", 3470, 3373, reported=False),
)


@pytest.mark.parametrize(
    list(SourceDropCase._fields),
    SOURCE_DROP_CASES,
    ids=[case.test_id for case in SOURCE_DROP_CASES],
)
def test_check_reports_a_store_that_lost_most_of_its_sources(
    test_id: str,
    previous: int,
    current: int,
    reported: bool,
) -> None:
    """Files that move or are recompressed drop out of search with no schema change.

    Codex began compressing older rollouts to ``.jsonl.zst``, which discovery
    does not glob, and only the source count showed it.
    """
    script = _load_observer()

    def manifest(count: int) -> dict[str, object]:
        return {"store": [{"id": "agent.sessions", "source_count": count}]}

    lines = script.diff_manifest(manifest(previous), manifest(current))
    assert any(line.startswith("agent.sessions: source_count") for line in lines) is reported


def test_check_reports_unattributed_source_changes() -> None:
    """Sources no sharing row names point at a pattern to correct."""
    script = _load_observer()

    def manifest(unattributed: int) -> dict[str, object]:
        store: dict[str, object] = {"id": "agent.sessions", "source_count": 4}
        if unattributed:
            store["unattributed_sources"] = unattributed
        return {"store": [store]}

    assert "agent.sessions: unattributed_sources 0 -> 3" in script.diff_manifest(
        manifest(0), manifest(3)
    )
    assert "agent.sessions: unattributed_sources 3 -> 0" in script.diff_manifest(
        manifest(3), manifest(0)
    )
    assert not any(
        "unattributed" in line for line in script.diff_manifest(manifest(3), manifest(3))
    )


def test_opt_in_stores_count_their_sources(
    tmp_path: pathlib.Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """A store default search skips is still observed, not reported absent.

    ``codex.session_index`` is opt-in, so discovery for search leaves it out;
    the observer has to ask for every store a reader could open.
    """
    index = tmp_path / ".codex" / "session_index.jsonl"
    index.parent.mkdir()
    index.write_text('{"id": "a"}\n', encoding="utf-8")
    monkeypatch.setattr(pathlib.Path, "home", lambda: tmp_path)
    monkeypatch.delenv("CODEX_HOME", raising=False)
    monkeypatch.delenv("CODEX_SQLITE_HOME", raising=False)
    script = _load_observer()
    assert script._discovered_sources("codex").get("codex.session_index") == [index]


def test_sampled_names_exclude_values(tmp_path: pathlib.Path) -> None:
    """A manifest keeps key names and discriminator values that read as schema names.

    A path used as a key or free text in ``type`` would otherwise reach a
    committed manifest.
    """
    source = tmp_path / "records.jsonl"
    record = {"type": "a sentence a user typed", "C:/work/repo": 1, "id": 2}
    source.write_text(json.dumps(record) + "\n", encoding="utf-8")
    script = _load_observer()
    assert script._sample_key_sets([source]) == ("type", {"*": ["id", "type"]}, 1)


def test_sqlite_schema_leaves_no_side_files(tmp_path: pathlib.Path) -> None:
    """Reading a WAL database's schema leaves nothing beside it in an agent home."""
    database = tmp_path / "state.sqlite"
    with sqlite3.connect(database) as connection:
        connection.execute("PRAGMA journal_mode=WAL")
        connection.execute("CREATE TABLE threads (id TEXT)")
    connection.close()
    assert sorted(path.name for path in tmp_path.iterdir()) == ["state.sqlite"]
    script = _load_observer()
    assert script._sqlite_schema(database) == {"threads": ["id"]}
    assert sorted(path.name for path in tmp_path.iterdir()) == ["state.sqlite"]


def test_sqlite_schema_creates_nothing_for_a_missing_path(tmp_path: pathlib.Path) -> None:
    """A database that vanished since discovery is not recreated in an agent home."""
    script = _load_observer()
    assert script._sqlite_schema(tmp_path / "gone.sqlite") == {}
    assert list(tmp_path.iterdir()) == []


def test_sqlite_schema_reads_a_relative_path(
    tmp_path: pathlib.Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """A relative ``CODEX_HOME`` makes discovery return relative database paths."""
    with sqlite3.connect(tmp_path / "state.sqlite") as connection:
        connection.execute("CREATE TABLE threads (id TEXT)")
    connection.close()
    script = _load_observer()
    monkeypatch.chdir(tmp_path)
    assert script._sqlite_schema(pathlib.Path("state.sqlite")) == {"threads": ["id"]}


_COWORK = "AppData/Roaming/Claude/local-agent-mode-sessions/account/org/session/.claude"


class SharedStoreCase(t.NamedTuple):
    """Sources on Claude's shared runtime stores and what each sharing row counts."""

    test_id: str
    sources: tuple[tuple[str, str], ...]
    config_dir: str
    counts: dict[str, int]
    unattributed: int


SHARED_STORE_CASES: tuple[SharedStoreCase, ...] = (
    SharedStoreCase(
        "home-layout",
        (
            ("claude.projects", "home/.claude/projects/-w/local.jsonl"),
            ("claude.projects_subagents", "home/.claude/projects/-w/s/subagents/a.jsonl"),
            (
                "claude.projects_subagents",
                "home/.claude/projects/-w/s/subagents/workflows/run/a.jsonl",
            ),
            (
                "claude.projects",
                (
                    "home/Library/Application Support/Claude/local-agent-mode-sessions"
                    "/account/org/session/.claude/projects/-w/cowork.jsonl"
                ),
            ),
        ),
        config_dir="",
        counts={
            "claude.projects.session": 1,
            "claude.projects.subagent": 2,
            "claude.cowork.session": 1,
            "claude.cowork.subagent": 0,
        },
        unattributed=0,
    ),
    SharedStoreCase(
        "windows-host",
        (
            ("claude.projects", "Users/someone/.claude/projects/C--Users-someone-w/a.jsonl"),
            ("claude.projects", f"Users/someone/{_COWORK}/projects/-w/b.jsonl"),
            (
                "claude.projects_subagents",
                f"Users/someone/{_COWORK}/projects/-w/s/subagents/c.jsonl",
            ),
        ),
        config_dir="",
        counts={
            "claude.projects.session": 1,
            "claude.projects.subagent": 0,
            "claude.cowork.session": 1,
            "claude.cowork.subagent": 1,
        },
        unattributed=0,
    ),
    SharedStoreCase(
        "config-dir-outside-home",
        (("claude.projects", "cfg/projects/-w/a.jsonl"),),
        config_dir="cfg",
        counts={"claude.projects.session": 1, "claude.cowork.session": 0},
        unattributed=0,
    ),
    SharedStoreCase(
        "config-dir-under-home",
        (("claude.projects", "home/cfg/projects/-w/a.jsonl"),),
        config_dir="home/cfg",
        counts={"claude.projects.session": 1, "claude.cowork.session": 0},
        unattributed=0,
    ),
    SharedStoreCase(
        "named-by-no-row",
        (("claude.projects", "home/elsewhere/projects/-w/a.jsonl"),),
        config_dir="",
        counts={"claude.projects.session": 0, "claude.cowork.session": 0},
        unattributed=1,
    ),
)


@pytest.mark.parametrize(
    list(SharedStoreCase._fields),
    SHARED_STORE_CASES,
    ids=[case.test_id for case in SHARED_STORE_CASES],
)
def test_rows_sharing_a_runtime_store_split_its_sources(
    tmp_path: pathlib.Path,
    monkeypatch: pytest.MonkeyPatch,
    test_id: str,
    sources: tuple[tuple[str, str], ...],
    config_dir: str,
    counts: dict[str, int],
    unattributed: int,
) -> None:
    """Rows sharing a runtime store each count only the sources they name.

    Claude Code and Cowork transcripts both discover as ``claude.projects``.
    Each row counts the sources its own pattern names, on Linux and Windows
    alike, and a source no row names is counted as unattributed on every row
    that shares the store.
    """
    from agentgrep import wsl

    discovered: dict[str, list[pathlib.Path]] = collections.defaultdict(list)
    for key, relative in sources:
        path = tmp_path / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text('{"type": "user"}\n', encoding="utf-8")
        discovered[key].append(path)
    monkeypatch.setattr(pathlib.Path, "home", lambda: tmp_path / "home")
    monkeypatch.setenv(wsl.USERS_ROOT_ENV, str(tmp_path / "Users"))
    if config_dir:
        monkeypatch.setenv("CLAUDE_CONFIG_DIR", str(tmp_path / config_dir))
    else:
        monkeypatch.delenv("CLAUDE_CONFIG_DIR", raising=False)
    script = _load_observer()
    monkeypatch.setattr(script, "_read_installed_version", lambda probe: ("1.0.0", "cli"))
    monkeypatch.setattr(script, "_discovered_sources", lambda agent: dict(discovered))
    payload = script.observe_agent(script.AgentProbe("claude", homes=(".claude",)))
    assert payload is not None
    rows = {
        str(store["id"]): store for store in t.cast("list[dict[str, object]]", payload["store"])
    }
    assert {store_id: rows[store_id]["source_count"] for store_id in counts} == counts
    assert {store_id: rows[store_id].get("unattributed_sources", 0) for store_id in counts} == (
        dict.fromkeys(counts, unattributed)
    )


def test_user_named_keys_stay_out_of_manifests(
    tmp_path: pathlib.Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Settings and job files are counted, but their top-level keys are not sampled.

    Those keys are names a user chose, such as an MCP server or a job option.
    """
    home = tmp_path / "home"
    settings = home / ".claude" / "settings.json"
    job = home / ".claude" / "jobs" / "job.json"
    for path, record in ((settings, {"my-server": {}}), (job, {"kind": "a", "my-option": 1})):
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(record), encoding="utf-8")
    monkeypatch.setattr(pathlib.Path, "home", lambda: home)
    monkeypatch.delenv("CLAUDE_CONFIG_DIR", raising=False)
    script = _load_observer()
    monkeypatch.setattr(script, "_read_installed_version", lambda probe: ("1.0.0", "cli"))
    discovered = {"claude.settings": [settings], "claude.jobs": [job]}
    monkeypatch.setattr(script, "_discovered_sources", lambda agent: discovered)
    payload = script.observe_agent(script.AgentProbe("claude", homes=(".claude",)))
    assert payload is not None
    rows = {
        str(store["id"]): store for store in t.cast("list[dict[str, object]]", payload["store"])
    }
    assert {store_id: rows[store_id]["source_count"] for store_id in discovered} == dict.fromkeys(
        discovered, 1
    )
    assert [store_id for store_id in discovered if "record_keys" in rows[store_id]] == []


def test_catalogue_rows_share_their_agent_observation_date() -> None:
    """A row with its own ``observed_at`` claims a check its module never made.

    Restamping moves one constant per agent; a row that pins a literal date
    keeps it, and then claims the module's version on a day it was not checked.
    """
    dates: dict[str, set[object]] = collections.defaultdict(set)
    for store in CATALOG.stores:
        dates[str(store.agent)].add(store.observed_at)
    assert {agent: found for agent, found in dates.items() if len(found) > 1} == {}
