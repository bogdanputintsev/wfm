"""The local web server for every project, only on 127.0.0.1.

Pages need the login cookie, /api/ calls the cookie and the page's own origin, /command/ calls the run file's key.
"""

from __future__ import annotations

import errno
import hmac
import json
import logging
import os
import socket
import socketserver
import threading
import urllib.parse
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import TYPE_CHECKING, Iterator

from wfm import __version__
from wfm.core import changes_page, live, pages, routes, shell, suggestions, task_pages, texts
from wfm.core.api import ApiError
from wfm.core.paths import BUILTIN_PACKAGE_FOLDER, PAGE_RUNTIME_FOLDER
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
CORE_STATIC_PREFIX = pages.CORE_STATIC_PREFIX
BUILTIN_STATIC_PREFIX = pages.BUILTIN_STATIC_PREFIX
NO_CACHE = "no-store"
KEEP_A_DAY = "private, max-age=86400"
KEEP_UNTIL_RESTART = "private, max-age=31536000, immutable"
STATIC_PREFIX = "/static/"
API_PREFIX = "/api/"
COMMAND_PREFIX = "/command/"
API_ACTION_PATH = "/api/action"
API_PARTS_PATH = "/api/parts"
API_EVENTS_PATH = "/api/events"
API_CHAT_PATH = "/api/chat"
API_SUGGESTIONS_PATH = "/api/suggestions"
API_CHANGES_PATH = "/api/changes"
COMMAND_PING_PATH = "/command/ping"
COMMAND_OPEN_PATH = "/command/open"

NOT_PAGE_PREFIXES = (STATIC_PREFIX, API_PREFIX, COMMAND_PREFIX)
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
FONT_SUFFIX = ".ttf"
DEFAULT_CONTENT_TYPE = "application/octet-stream"
JSON_CONTENT_TYPE = "application/json"
EVENTS_CONTENT_TYPE = "application/x-ndjson"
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


PORT_BUSY_ERRORS = {
    code
    for code in (errno.EADDRINUSE, errno.EACCES, getattr(errno, "WSAEADDRINUSE", None), getattr(errno, "WSAEACCES", None))
    if code is not None
}


class PortBusyError(OSError):
    """Another program uses the port."""


class AppServer(ThreadingHTTPServer):
    daemon_threads = True
    # Workaround: on Windows a second socket can take a port opened for reuse, so there the port is taken alone.
    allow_reuse_address = os.name != "nt"

    def __init__(self, app: App, port: int):
        self.app = app
        try:
            super().__init__((BIND_HOST, port), RequestHandler)
        except OSError as error:
            if error.errno in PORT_BUSY_ERRORS:
                raise PortBusyError(*error.args) from error
            raise
        self.origin = f"http://{BIND_HOST}:{self.server_port}"
        self.allowed_hosts = {f"{name}:{self.server_port}" for name in LOCAL_HOST_NAMES}

    def server_bind(self):
        if os.name == "nt":
            self.socket.setsockopt(socket.SOL_SOCKET, socket.SO_EXCLUSIVEADDRUSE, 1)
        # Workaround: HTTPServer looks up the computer's name here, which takes about 30 seconds on macOS.
        socketserver.TCPServer.server_bind(self)
        self.server_name, self.server_port = self.server_address

    def stop_soon(self) -> None:
        """Stops the server a moment later, so the page gets its answer first."""
        timer = threading.Timer(STOP_AFTER_ANSWER_SECONDS, self.shutdown)
        timer.daemon = True
        timer.start()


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
            if not path.startswith(STATIC_PREFIX):
                texts.use_language(self.server.app.config.user_value("language"))
            if not self._is_own_host():
                log.warning("Refused %s %s: Host %r is not this server", method, path, self.headers.get("Host"))
                self._refuse(HTTPStatus.FORBIDDEN, text("error.otherHost"))
            elif path.startswith(API_PREFIX):
                self._handle_api(method, path)
            elif path.startswith(COMMAND_PREFIX):
                self._handle_command(method, path)
            elif method == "GET":
                self._handle_get(path, query)
            else:
                self._refuse(HTTPStatus.NOT_FOUND, text("error.noAddress"))
        except ConnectionError:
            return
        except Exception:
            log.exception("%s %s failed", method, path)
            self._send_failure(is_page=method == "GET" and not path.startswith(NOT_PAGE_PREFIXES))

    def _send_failure(self, is_page: bool) -> None:
        if is_page:
            self._send_page(HTTPStatus.INTERNAL_SERVER_ERROR, shell.message_page(shell.FAILED), text("page.title"))
        else:
            self._send_json(HTTPStatus.INTERNAL_SERVER_ERROR, {"error": text("error.internal")})

    def _handle_get(self, path: str, query: str) -> None:
        if path.startswith(CORE_STATIC_PREFIX):
            relative = urllib.parse.unquote(path[len(CORE_STATIC_PREFIX):])
            self._send_file(_static_file(PAGE_RUNTIME_FOLDER, relative), query)
        elif path.startswith(BUILTIN_STATIC_PREFIX):
            relative = urllib.parse.unquote(path[len(BUILTIN_STATIC_PREFIX):])
            self._send_file(_static_file(BUILTIN_PACKAGE_FOLDER, relative), query)
        elif path == LOGIN_PATH:
            self._handle_login(query)
        elif not self._has_login():
            log.info("Asked a browser that isn't logged in to run wfm in a terminal")
            self._send_page(HTTPStatus.UNAUTHORIZED, shell.message_page(shell.NOT_LOGGED_IN), text("page.title"))
        else:
            page = routes.page(self.server.app, path)
            self._send_page(page.status, page.data, page.title)

    def _handle_login(self, query: str) -> None:
        parameters = urllib.parse.parse_qs(query)
        target = self.server.app.login.use_code(parameters.get("code", [""])[0])
        if not target:
            log.info("A login link was opened twice or too late")
            self._send_page(HTTPStatus.FORBIDDEN, shell.message_page(shell.LINK_USED), text("page.title"))
            return

        log.info("A browser logged in")
        self._redirect(target, {"Set-Cookie": self.server.app.login.cookie_header()})

    def _handle_api(self, method: str, path: str) -> None:
        if not self._has_login() or self.headers.get("Origin") != self.server.origin:
            log.warning("Refused %s %s: no login cookie or another origin", method, path)
            self._refuse(HTTPStatus.FORBIDDEN, text("error.notLoggedIn"))
            return
        if method != "POST":
            self._refuse(HTTPStatus.NOT_FOUND, text("error.noAddress"))
            return

        try:
            if path == API_EVENTS_PATH:
                self._send_events(live.event_lines(self.server.app, self._read_json_body()))
                return
            if path == API_ACTION_PATH:
                payload = self._run_action(self._read_json_body())
            elif path == API_PARTS_PATH:
                payload = live.page_parts(self.server.app, self._read_json_body())
            elif path == API_CHAT_PATH:
                payload = task_pages.changes(self.server.app, self._read_json_body())
            elif path == API_CHANGES_PATH:
                payload = changes_page.panel(self.server.app, self._read_json_body())
            elif path == API_SUGGESTIONS_PATH:
                payload = suggestions.suggestions(self.server.app, self._read_json_body())
            else:
                self._discard_body()
                raise ApiError(HTTPStatus.NOT_FOUND, text("error.noAddress"))
        except ApiError as error:
            log.warning("Refused: %s", error)
            self._send_json(error.status, {"error": str(error), "aboutText": error.is_about_text})
        else:
            self._send_json(HTTPStatus.OK, payload)

    def _send_events(self, lines: Iterator[bytes]) -> None:
        """Keeps the connection open and sends each line as it comes. It ends with the last line or a closed browser."""
        self.send_response(HTTPStatus.OK)
        self.send_header("Content-Type", EVENTS_CONTENT_TYPE)
        self.send_header("Cache-Control", NO_CACHE)
        self.send_header("X-Content-Type-Options", "nosniff")
        self.end_headers()
        for line in lines:
            self.wfile.write(line)

    def _run_action(self, body: dict) -> dict:
        name = body.get("name")
        handler = routes.ACTIONS.get(name) if isinstance(name, str) else None
        if not handler:
            raise ApiError(HTTPStatus.NOT_FOUND, text("error.unknownAction", name=name))

        data = body.get("data") or {}
        if not isinstance(data, dict):
            raise ApiError(HTTPStatus.BAD_REQUEST, text("error.brokenRequest"))
        log.info("Action %s", name)

        return handler(self.server.app, data)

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
        name, target = routes.open_folder(self.server.app, folder)
        log.info("The wfm command opened %s for %s", target, folder)
        query = urllib.parse.urlencode({"code": self.server.app.login.new_code(target)})

        return {"project": name, "url": f"{self.server.origin}{LOGIN_PATH}?{query}"}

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

    def _send(self, status: int, body: bytes, content_type: str, extra_headers: dict[str, str] | None = None,
              cache_control: str = NO_CACHE) -> None:
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", cache_control)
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

    def _send_page(self, status: int, page_data: dict, title: str) -> None:
        data = {"page": page_data, "texts": shell.page_texts()}
        theme = self.server.app.config.user_value("theme")
        body = pages.render_page(self.server.app.assets, title, data, theme)
        self._send(status, body.encode("utf-8"), HTML_CONTENT_TYPE)

    def _redirect(self, location: str, extra_headers: dict[str, str] | None = None) -> None:
        self._send(HTTPStatus.SEE_OTHER, b"", HTML_CONTENT_TYPE, {"Location": location, **(extra_headers or {})})

    def _send_file(self, file_path: Path | None, query: str) -> None:
        if not file_path:
            self._send_json(HTTPStatus.NOT_FOUND, {"error": text("error.noAddress")})
            return

        content_type = CONTENT_TYPES.get(file_path.suffix.lower(), DEFAULT_CONTENT_TYPE)
        self._send(HTTPStatus.OK, file_path.read_bytes(), content_type, cache_control=self._cache_control(file_path, query))

    def _cache_control(self, file_path: Path, query: str) -> str:
        """How long the browser keeps a static file. The styles link to the fonts without this start's version."""
        if query == self.server.app.assets.version_query():
            return KEEP_UNTIL_RESTART

        return KEEP_A_DAY if file_path.suffix.lower() == FONT_SUFFIX else NO_CACHE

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
