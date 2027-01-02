"""The phone remote: a second small server on this PC's Tailscale address, off until the owner asks.

Other people's devices are on that network too, so every request needs the secret key. The key file
exists exactly while the remote is on. It takes a few commands only; `Prompter.do` still runs them.
"""

import contextlib
import hmac
import json
import queue
import secrets
import shutil
import subprocess
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

# Every request the phone may make, without its `command`.
ALLOWED: dict[str, list[dict]] = {
    "status": [{}],
    "on": [{}],
    "off": [{}],
    "pause": [{}],
    "resume": [{}],
    "move": [
        {"unit": "paragraph", "by": -1},
        {"unit": "part", "by": -1},
        {"unit": "part", "by": 1},
        {"unit": "line", "by": -10_000},
    ],
    "speed": [{"to": "faster"}, {"to": "slower"}],
}
SHOWN = (
    *("on", "script", "part", "word", "words", "next_words", "left_words", "paused", "problem"),
    *("countdown", "seconds_read", "speed"),
)
MOST = 1000  # Bytes in a request.


def tailscale_ip() -> str:
    """This PC's Tailscale address, or OSError with a sentence for the owner."""
    program = shutil.which("tailscale")
    if not program:
        raise OSError("Tailscale is not installed on this computer.")
    try:
        done = subprocess.run(
            [program, "ip", "-4"],
            check=False,
            capture_output=True,
            text=True,
            timeout=5,
            stdin=subprocess.DEVNULL,
            creationflags=subprocess.CREATE_NO_WINDOW,
        )
    except subprocess.TimeoutExpired as e:
        raise OSError("Tailscale did not answer.") from e
    if done.returncode or not done.stdout.strip():
        raise OSError("Tailscale is not running on this computer. Start it.")
    return done.stdout.split()[0]


class Phone:
    """Owns the key and the server. `on`, `off` and `look` never wait for Tailscale."""

    def __init__(
        self,
        calls: queue.Queue,
        file: Path,
        port: int,
        page: Path,
        find_ip=tailscale_ip,
    ) -> None:
        self.calls, self.file, self.port, self.page, self.find_ip = (
            calls,
            file,
            port,
            page,
            find_ip,
        )
        self.server: Server | None = None
        self.problem = "Getting ready…"
        self.key: str | None = None
        with contextlib.suppress(OSError, ValueError, KeyError, TypeError):
            self.key = str(json.loads(file.read_text(encoding="utf-8"))["key"]) or None
        self.wake = threading.Event()
        threading.Thread(target=self.keep, daemon=True).start()

    def on(self) -> None:
        if not self.key:
            key = secrets.token_urlsafe(24)  # 192 bits.
            self.file.write_text(json.dumps({"key": key}), encoding="utf-8")
            self.key, self.problem = key, "Getting ready…"
            self.wake.set()

    def off(self) -> None:
        self.file.unlink(missing_ok=True)
        self.key = None  # Old links stop here, before the server closes.
        self.wake.set()

    def state(self) -> dict:
        """For `status`: never the key."""
        return {
            "on": bool(self.key),
            "problem": (self.problem or None) if self.key else None,
        }

    def look(self) -> dict:
        """The state and the link. The key sits after #, which browsers do not send."""
        server, key = self.server, self.key
        link = f"http://{server.host}/phone#{key}" if server and key else None
        return self.state() | {"link": link}

    def keep(self) -> None:
        """Thread: listen while on, and follow Tailscale being stopped, started or renumbered."""
        while True:
            self.wake.clear()
            ip, problem = None, ""
            if self.key:
                try:
                    ip = self.find_ip()
                except OSError as e:
                    problem = str(e)
            if self.server and self.server.server_address[0] != ip:
                self.server.shutdown()
                self.server.server_close()
                self.server = None
            if ip and not self.server:
                try:
                    self.server = Server((ip, self.port), self)
                    threading.Thread(target=self.server.serve_forever, daemon=True).start()
                except OSError:
                    problem = f"Cannot open port {self.port} on {ip}. Trying again."
            self.problem = problem
            self.wake.wait(10)


class Server(ThreadingHTTPServer):
    allow_reuse_address = False
    daemon_threads = True

    def __init__(self, address: tuple[str, int], phone: Phone) -> None:
        super().__init__(address, Gate)
        self.phone = phone
        self.host = f"{address[0]}:{self.server_address[1]}"


class Gate(BaseHTTPRequestHandler):
    server: Server  # ty: ignore[incompatible-mutable-override]
    timeout = 10

    def answer(self, code: int, body: dict | bytes, kind: str = "application/json") -> None:
        data = body if isinstance(body, bytes) else json.dumps(body).encode()
        self.send_response(code)
        self.send_header("Content-Type", kind)
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Frame-Options", "DENY")
        self.send_header("Referrer-Policy", "no-referrer")
        self.end_headers()
        self.wfile.write(data)

    def here(self) -> bool:
        """Asked by this address, not by another site or a name that points here."""
        host = self.server.host
        return self.headers.get("Host") == host and self.headers.get("Origin") in (
            None,
            f"http://{host}",
        )

    def do_GET(self) -> None:
        phone = self.server.phone
        if not phone.key or not self.here() or self.path != "/phone":
            return self.answer(404, b"Not found", "text/plain")
        if not phone.page.is_file():
            return self.answer(500, b"The page is not built. Run pnpm build in page/.", "text/plain")
        return self.answer(200, phone.page.read_bytes(), "text/html; charset=utf-8")

    def do_POST(self) -> None:
        length = self.headers.get("Content-Length") or ""
        if not (length.isascii() and length.isdigit() and int(length) <= MOST):
            if length.isascii() and length.isdigit():
                self.rfile.read(min(int(length), 100_000))  # See below.
            return self.answer(403, {})
        body = self.rfile.read(int(length))  # Read first: unread bytes can reset the connection.
        key = self.server.phone.key
        given = (self.headers.get("X-Key") or "").encode()
        if (
            not key
            or not hmac.compare_digest(given, key.encode())
            or not self.here()
            or self.path != "/api"
            or self.headers.get("Content-Type") != "application/json"
        ):
            return self.answer(403, {})
        try:
            request = json.loads(body)
            command = request.pop("command")
            # Compared as text, so that -1.0 or true cannot pass for a number.
            wanted = json.dumps(request, sort_keys=True)
            if wanted not in [json.dumps(a, sort_keys=True) for a in ALLOWED[command]]:
                raise ValueError
        except ValueError, KeyError, TypeError, AttributeError, RecursionError:
            return self.answer(400, {})
        reply: queue.Queue = queue.Queue()
        self.server.phone.calls.put(({"command": command, "force": True, **request}, reply))
        try:
            answer = reply.get(timeout=20)
        except queue.Empty:
            return self.answer(503, {})
        if answer["ok"]:
            return self.answer(200, {"ok": True} | {name: answer[name] for name in SHOWN})
        # A refusal's facts and sentence can hold file paths and script names, so send neither.
        message = (
            "Choose a script on the computer first."
            if answer.get("reason") == "no_script"
            else "That did not work. Look at the computer."
        )
        return self.answer(200, {"ok": False, "message": message})

    def log_message(self, format: str, *args) -> None:
        pass
