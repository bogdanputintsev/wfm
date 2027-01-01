"""The basic git every part needs: is it a repository, where it is at, its remote, which host it is on.

Every command runs without password prompts and without taking git's optional locks. Run only in trusted projects:
a repository's own git config can run commands.
"""

from __future__ import annotations

import logging
import re
import urllib.parse
from dataclasses import dataclass
from pathlib import Path

from wfm.core import processes

log = logging.getLogger(__name__)

GIT_TIMEOUT_SECONDS = 20
NETWORK_TIMEOUT_SECONDS = 30
ENVIRONMENT = {"GIT_TERMINAL_PROMPT": "0", "GCM_INTERACTIVE": "never", "LC_ALL": "C"}
"""No password prompts, and messages in English."""
NOT_INSTALLED = "notInstalled"
NOT_REPOSITORY = "notRepository"
FAILED = "failed"
NOT_REPOSITORY_MESSAGE = "not a git repository"
DEFAULT_REMOTE = "origin"
SCP_LIKE_REMOTE = re.compile(r"^(?:[^@/]+@)?(?P<server>[^:/]+):(?!//)")
SERVER_NAME = re.compile(r"[a-z0-9]([a-z0-9.-]*[a-z0-9])?")
HOST_NAME_HINTS = (("github", "github"), ("gitlab", "gitlab"), ("azure", "azure-devops"),
                   ("visualstudio.com", "azure-devops"))
SERVER_OF_SSH_SERVER = {"ssh.github.com": "github.com", "altssh.gitlab.com": "gitlab.com"}
UNSUPPORTED_HOSTS = {"bitbucket.org": "Bitbucket", "codeberg.org": "Codeberg"}


def run(folder: Path, *arguments: str, timeout_seconds: float = GIT_TIMEOUT_SECONDS) -> processes.Result | None:
    """Runs git in the folder; None when git isn't installed."""
    command = ["git", "-c", "core.longpaths=true", "--no-optional-locks", *arguments]

    return processes.run(command, folder, timeout_seconds, ENVIRONMENT)


def repository_problem(folder: Path) -> str | None:
    """Why git can't work in the folder (NOT_INSTALLED, NOT_REPOSITORY or FAILED), None when it can."""
    result = run(folder, "rev-parse", "--git-dir")
    if result is None:
        return NOT_INSTALLED
    if result.worked:
        return None
    if NOT_REPOSITORY_MESSAGE in result.errors:
        return NOT_REPOSITORY
    log.warning("git can't open %s: %s", folder, result.errors.strip())

    return FAILED


def _line(folder: Path, *arguments: str) -> str | None:
    """The one line git prints; None when it can't."""
    result = run(folder, *arguments)

    return result.output.strip() if result and result.worked else None


def head(folder: Path) -> str | None:
    """The commit the folder is at; None without one, or outside a repository."""
    return _line(folder, "rev-parse", "--verify", "--quiet", "HEAD^{commit}") or None


def top_folder(folder: Path) -> Path | None:
    """The repository's top folder there; None outside a repository."""
    top = _line(folder, "rev-parse", "--show-toplevel")

    return Path(top) if top else None


def empty_tree(folder: Path) -> str | None:
    """What a repository without a commit is compared with."""
    return _line(folder, "hash-object", "-t", "tree", "--stdin")


def create_repository(folder: Path) -> bool:
    result = run(folder, "init")
    if not result or not result.worked:
        log.error("git init failed in %s: %s", folder, result.errors if result else "git is not installed")
        return False

    log.info("Created a git repository in %s", folder)

    return True


def remote_url(folder: Path, remote: str = DEFAULT_REMOTE) -> str | None:
    result = run(folder, "remote", "get-url", remote)
    if not result or not result.worked:
        return None

    return result.output.strip() or None


def can_reach_remote(folder: Path, remote: str = DEFAULT_REMOTE) -> bool:
    """Real git access to the remote with the user's own git login (on Azure DevOps a CLI login is not enough)."""
    result = run(folder, "ls-remote", "--heads", remote, timeout_seconds=NETWORK_TIMEOUT_SECONDS)

    return bool(result and result.worked)


def server_of(url: str) -> str | None:
    """The server name of a remote URL: https://, ssh:// and git@server:path. None when it isn't a plain server name:
    the name ends up in commands the user copies into a terminal."""
    if "://" in url:
        try:
            server = urllib.parse.urlsplit(url).hostname
        except ValueError:
            server = None
    else:
        scp_like = SCP_LIKE_REMOTE.match(url)
        server = scp_like.group("server").lower() if scp_like else None
    if not server or not SERVER_NAME.fullmatch(server):
        return None

    return SERVER_OF_SSH_SERVER.get(server, server)


@dataclass(frozen=True)
class HostGuess:
    """What a remote's server says: a host wfm supports, a known host it doesn't support, or nothing."""

    server: str | None
    host: str | None
    unsupported_name: str | None


def guess_host(url: str | None) -> HostGuess:
    server = server_of(url) if url else None
    if not server:
        return HostGuess(None, None, None)
    for known_server, name in UNSUPPORTED_HOSTS.items():
        if server == known_server or server.endswith("." + known_server):
            return HostGuess(server, None, name)
    for hint, host in HOST_NAME_HINTS:
        if hint in server:
            return HostGuess(server, host, None)

    return HostGuess(server, None, None)
