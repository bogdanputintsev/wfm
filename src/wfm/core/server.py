"""The local web server for every project, only on 127.0.0.1.

Pages need the login cookie, /api/ calls the cookie and the page's own origin, /command/ calls the run file's key.
"""

from __future__ import annotations

import hmac
import json
import logging
import os
import socket
import threading
import urllib.parse
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import TYPE_CHECKING, Callable

from wfm import __version__
from wfm.core import pages, shell
from wfm.core.home import home_page
from wfm.core.paths import BUILTIN_PACKAGE_FOLDER, PAGE_RUNTIME_FOLDER
from wfm.core.projects import Project
from wfm.core.texts import text

if TYPE_CHECKING:
    from wfm.core.app import App

log = logging.getLogger(__name__)

BIND_HOST = "127.0.0.1"
LOCAL_HOST_NAMES = (BIND_HOST, "localhost")
MAX_REQUEST_BYTES = 1024 * 1024
STOP_AFTER_ANSWER_SECONDS = 0.3
COMMAND_KEY_HEADER = "X-Wfm-Key"
COOKIE_SEPARATOR = ";"

LOGIN_PATH = "/login"
PROJECTS_PREFIX = "/projects/"
CORE_STATIC_PREFIX = pages.CORE_STATIC_PREFIX
BUILTIN_STATIC_PREFIX = pages.BUILTIN_STATIC_PREFIX
API_ACTION_PATH = "/api/action"
COMMAND_PING_PATH = "/command/ping"
COMMAND_OPEN_PATH = "/command/open"

FORBIDDEN_PATH_PARTS = ("", ".", "..")
FORBIDDEN_PATH_CHARACTERS = ("\\", ":", "\x00")
CONTENT_TYPES = {
    ".html": "text/html; charset=utf-8",
    ".js": "text/javascript; charset=utf-8",
    ".css": "text/css; charset=utf-8",
    ".json": "application/json",
    ".svg": "image/svg+xml",
    ".ttf": "font/ttf",
    ".txt": "text/plain; charset=utf-8",
}
DEFAULT_CONTENT_TYPE = "application/octet-stream"
JSON_CONTENT_TYPE = "application/json"
HTML_CONTENT_TYPE = "text/html; charset=utf-8"
CONTENT_SECURITY_POLICY = "; ".join(
    [
        "default-src 'self'",
        "img-src 'self' data:",
        "font-src 'self'",
        "style-src 'self'",
        "script-src 'self'",
        "connect-src 'self'",
        "frame-ancestors 'none'",
        "base-uri 'none'",
        "form-action 'none'",
    ]
)


class ApiError(Exception):
    """A refused call; the message is a sentence for the user."""

    def __init__(self, status: int, message: str):
        super().__init__(message)
        self.status = status


class AppServer(ThreadingHTTPServer):
    daemon_threads = True
    # Workaround: on Windows a second socket can take a port opened for reuse, so there the port is taken alone.
    allow_reuse_address = os.name != "nt"

    def __init__(self, app: App, port: int):
        self.app = app
        super().__init__((BIND_HOST, port), RequestHandler)
        self.origin = f"http://{BIND_HOST}:{self.server_port}"
        self.allowed_hosts = {f"{name}:{self.server_port}" for name in LOCAL_HOST_NAMES}
        self.actions: dict[str, Callable[[Project | None, dict], dict]] = {
            shell.STOP_APP_ACTION: self._stop_app,
        }

    def server_bind(self):
        if os.name == "nt":
            self.socket.setsockopt(socket.SOL_SOCKET, socket.SO_EXCLUSIVEADDRUSE, 1)
        super().server_bind()

    def stop_soon(self) -> None:
        """Stops the server a moment later, so the page gets its answer first."""
        timer = threading.Timer(STOP_AFTER_ANSWER_SECONDS, self.shutdown)
        timer.daemon = True
        timer.start()

    def _stop_app(self, project: Project | None, data: dict) -> dict:
        log.info("Stop wfm was pressed on the page")
        self.stop_soon()

        return {"page": shell.message_page(shell.STOPPED), "title": text("page.stoppedTitle")}


def _static_file(root: Path, relative_path: str) -> Path | None:
    if any(character in relative_path for character in FORBIDDEN_PATH_CHARACTERS):
        return None
    if any(part in FORBIDDEN_PATH_PARTS for part in relative_path.split("/")):
        return None

    resolved_root = root.resolve()
    candidate = (resolved_root / relative_path).resolve()
    if not candidate.is_relative_to(resolved_root) or not candidate.is_file():
        return None

    return candidate


def _cookie_values(headers: list[str], name: str) -> list[str]:
    """Every value of the named cookie in the request's Cookie headers."""
    values = []
    for header in headers:
        for pair in header.split(COOKIE_SEPARATOR):
            cookie_name, has_value, value = pair.partition("=")
            if has_value and cookie_name.strip() == name:
                values.append(value.strip())

    return values


class RequestHandler(BaseHTTPRequestHandler):
    server: AppServer

    def log_request(self, code="-", size="-"):
        return

    def log_message(self, message_format, *arguments):
        log.warning("Bad request: %s", message_format % arguments)

    def do_GET(self):
        self._handle("GET")

    def do_POST(self):
        self._handle("POST")

    def _handle(self, method: str) -> None:
        parsed = urllib.parse.urlsplit(self.path)
        path, query = parsed.path, parsed.query
        try:
            if not self._is_own_host():
                log.warning("Refused %s %s: Host %r is not this server", method, path, self.headers.get("Host"))
                self._refuse(HTTPStatus.FORBIDDEN, "Forbidden.")
            elif path.startswith("/api/"):
                self._handle_api(method, path)
            elif path.startswith("/command/"):
                self._handle_command(method, path)
            elif method == "GET":
                self._handle_get(path, query)
            else:
                self._refuse(HTTPStatus.NOT_FOUND, "Not found.")
        except ConnectionError:
            return
        except Exception:
            log.exception("%s %s failed", method, path)
            self._send_json(HTTPStatus.INTERNAL_SERVER_ERROR, {"error": text("error.internal")})

    def _handle_get(self, path: str, query: str) -> None:
        if path.startswith(CORE_STATIC_PREFIX):
            relative = urllib.parse.unquote(path[len(CORE_STATIC_PREFIX):])
            self._send_file(_static_file(PAGE_RUNTIME_FOLDER, relative))
        elif path.startswith(BUILTIN_STATIC_PREFIX):
            relative = urllib.parse.unquote(path[len(BUILTIN_STATIC_PREFIX):])
            self._send_file(_static_file(BUILTIN_PACKAGE_FOLDER, relative))
        elif path == LOGIN_PATH:
            self._handle_login(query)
        elif not self._has_login():
            log.info("Asked a browser that isn't logged in to run wfm in a terminal")
            self._send_page(HTTPStatus.UNAUTHORIZED, shell.message_page(shell.NOT_LOGGED_IN))
        elif path == "/":
            self._handle_root()
        elif path.startswith(PROJECTS_PREFIX):
            self._handle_project_page(path)
        else:
            self._send_page(HTTPStatus.NOT_FOUND, shell.message_page(shell.NOT_FOUND))

    def _handle_login(self, query: str) -> None:
        parameters = urllib.parse.parse_qs(query)
        if not self.server.app.login.use_code(parameters.get("code", [""])[0]):
            log.info("A login link was opened twice or too late")
            self._send_page(HTTPStatus.FORBIDDEN, shell.message_page(shell.LINK_USED))
            return

        log.info("A browser logged in")
        project = self.server.app.projects.find(parameters.get("project", [""])[0])
        location = shell.project_url(project) if project else "/"
        self._redirect(location, {"Set-Cookie": self.server.app.login.cookie_header()})

    def _handle_root(self) -> None:
        projects = self.server.app.projects.all()
        if projects:
            self._redirect(shell.project_url(projects[0]))
        else:
            self._send_page(HTTPStatus.OK, shell.message_page(shell.NO_PROJECT))

    def _handle_project_page(self, path: str) -> None:
        project = self.server.app.projects.find(path[len(PROJECTS_PREFIX):].rstrip("/"))
        if not project:
            self._send_page(HTTPStatus.NOT_FOUND, shell.message_page(shell.PROJECT_NOT_OPEN))
            return

        self._send_page(HTTPStatus.OK, home_page(project, self.server.app.projects.all()), project)

    def _handle_api(self, method: str, path: str) -> None:
        if not self._has_login() or self.headers.get("Origin") != self.server.origin:
            log.warning("Refused %s %s: no login cookie or another origin", method, path)
            self._refuse(HTTPStatus.FORBIDDEN, text("error.notLoggedIn"))
            return
        if method != "POST" or path != API_ACTION_PATH:
            self._refuse(HTTPStatus.NOT_FOUND, "Not found.")
            return

        try:
            payload = self._run_action(self._read_json_body())
        except ApiError as error:
            log.warning("Action refused: %s", error)
            self._send_json(error.status, {"error": str(error)})
        else:
            self._send_json(HTTPStatus.OK, payload)

    def _run_action(self, body: dict) -> dict:
        name = body.get("name")
        handler = self.server.actions.get(name) if isinstance(name, str) else None
        if not handler:
            raise ApiError(HTTPStatus.NOT_FOUND, text("error.unknownAction", name=name))

        data = body.get("data") or {}
        if not isinstance(data, dict):
            raise ApiError(HTTPStatus.BAD_REQUEST, text("error.brokenRequest"))

        project_id = body.get("project")
        project = self.server.app.projects.find(project_id) if isinstance(project_id, str) else None
        log.info("Action %s", name)

        return handler(project, data)

    def _handle_command(self, method: str, path: str) -> None:
        if not self._has_command_key():
            log.warning("Refused %s %s: no command key", method, path)
            self._refuse(HTTPStatus.FORBIDDEN, "Forbidden.")
            return

        try:
            if method == "GET" and path == COMMAND_PING_PATH:
                payload = {"app": "wfm", "version": __version__}
            elif method == "POST" and path == COMMAND_OPEN_PATH:
                payload = self._open_project(self._read_json_body())
            else:
                self._discard_body()
                raise ApiError(HTTPStatus.NOT_FOUND, "Not found.")
        except ApiError as error:
            log.warning("Command %s %s refused: %s", method, path, error)
            self._send_json(error.status, {"error": str(error)})
        else:
            self._send_json(HTTPStatus.OK, payload)

    def _open_project(self, body: dict) -> dict:
        folder = body.get("folder")
        if not isinstance(folder, str) or not folder:
            raise ApiError(HTTPStatus.BAD_REQUEST, "The folder is missing.")
        try:
            project = self.server.app.projects.open(Path(folder))
        except OSError as error:
            raise ApiError(HTTPStatus.BAD_REQUEST, str(error)) from None

        log.info("Opened project %s in %s", project.name, project.folder)
        query = urllib.parse.urlencode({"code": self.server.app.login.new_code(), "project": project.id})

        return {"project": project.name, "url": f"{self.server.origin}{LOGIN_PATH}?{query}"}

    def _is_own_host(self) -> bool:
        return self.headers.get("Host", "") in self.server.allowed_hosts

    def _has_login(self) -> bool:
        login = self.server.app.login
        values = _cookie_values(self.headers.get_all("Cookie") or [], login.cookie_name)

        return any(login.is_valid_cookie(value) for value in values)

    def _has_command_key(self) -> bool:
        is_from_browser = self.headers.get("Origin") is not None
        key = self.headers.get(COMMAND_KEY_HEADER, "")

        return not is_from_browser and hmac.compare_digest(key.encode("utf-8"), self.server.app.command_key.encode("utf-8"))

    def _send(self, status: int, body: bytes, content_type: str, extra_headers: dict[str, str] | None = None) -> None:
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Referrer-Policy", "no-referrer")
        self.send_header("Content-Security-Policy", CONTENT_SECURITY_POLICY)
        self.send_header("X-Frame-Options", "DENY")
        for name, value in (extra_headers or {}).items():
            self.send_header(name, value)
        self.end_headers()
        self.wfile.write(body)

    def _send_json(self, status: int, payload: dict) -> None:
        self._send(status, json.dumps(payload, ensure_ascii=False).encode("utf-8"), JSON_CONTENT_TYPE)

    def _refuse(self, status: int, message: str) -> None:
        self._discard_body()
        self._send_json(status, {"error": message})

    def _send_page(self, status: int, page_data: dict, project: Project | None = None) -> None:
        title = text("page.projectTitle", project=project.name) if project else text("page.title")
        data = {"project": project.id if project else None, "page": page_data, "texts": shell.page_texts()}
        body = pages.render_page(self.server.app.assets, title, data)
        self._send(status, body.encode("utf-8"), HTML_CONTENT_TYPE)

    def _redirect(self, location: str, extra_headers: dict[str, str] | None = None) -> None:
        self._send(HTTPStatus.SEE_OTHER, b"", HTML_CONTENT_TYPE, {"Location": location, **(extra_headers or {})})

    def _send_file(self, file_path: Path | None) -> None:
        if not file_path:
            self._send_json(HTTPStatus.NOT_FOUND, {"error": "Not found."})
            return

        content_type = CONTENT_TYPES.get(file_path.suffix.lower(), DEFAULT_CONTENT_TYPE)
        self._send(HTTPStatus.OK, file_path.read_bytes(), content_type)

    def _body_length(self) -> int:
        try:
            return int(self.headers.get("Content-Length") or 0)
        except ValueError:
            raise ApiError(HTTPStatus.BAD_REQUEST, text("error.brokenRequest")) from None

    def _discard_body(self) -> None:
        """Reads the body of a refused request, so Windows doesn't reset the connection before the answer arrives."""
        try:
            length = self._body_length()
        except ApiError:
            return
        if 0 < length <= MAX_REQUEST_BYTES:
            self.rfile.read(length)

    def _read_json_body(self) -> dict:
        length = self._body_length()
        if length > MAX_REQUEST_BYTES:
            raise ApiError(HTTPStatus.REQUEST_ENTITY_TOO_LARGE, text("error.tooLarge"))

        raw = self.rfile.read(length) if length > 0 else b""
        if not raw:
            return {}
        try:
            body = json.loads(raw)
        except (json.JSONDecodeError, UnicodeDecodeError):
            raise ApiError(HTTPStatus.BAD_REQUEST, text("error.brokenRequest")) from None
        if not isinstance(body, dict):
            raise ApiError(HTTPStatus.BAD_REQUEST, text("error.brokenRequest"))

        return body
