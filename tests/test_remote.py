"""Run: uv run tests/test_remote.py"""

import http.client
import json
import queue
import tempfile
import threading
import time
from pathlib import Path

from cuefollow.remote import SHOWN, Phone

SEEN: list[dict] = []
STATUS = {name: None for name in SHOWN} | {
    "on": False,
    "settings": {"mic": "secret mic"},
}


def window(calls: queue.Queue) -> None:
    """Stands in for the Tk thread."""
    while True:
        request, reply = calls.get()
        SEEN.append(request)
        if request["command"] == "on":
            reply.put(
                {
                    "ok": False,
                    "reason": "failed",
                    "message": r"C:\secret",
                    "scripts": ["secret"],
                }
            )
        else:
            reply.put({"ok": True, **STATUS})


def until(true) -> None:
    deadline = time.monotonic() + 5
    while not true():
        assert time.monotonic() < deadline
        time.sleep(0.05)


def send(host: str, body, key: str | None, method="POST", path="/api", **headers) -> tuple[int, bytes]:
    head = {"Content-Type": "application/json"} | ({"X-Key": key} if key is not None else {})
    head |= {name.replace("_", "-"): value for name, value in headers.items()}
    connection = http.client.HTTPConnection(host, timeout=5)
    connection.request(method, path, body if isinstance(body, str) else json.dumps(body), head)
    reply = connection.getresponse()
    return reply.status, reply.read()


with tempfile.TemporaryDirectory() as folder:
    calls: queue.Queue = queue.Queue()
    threading.Thread(target=window, args=(calls,), daemon=True).start()
    file, page = Path(folder) / "phone-test.json", Path(folder) / "index.html"
    page.write_text("<p>page</p>")
    running = [True]

    def find_ip() -> str:
        if not running[0]:
            raise OSError("Tailscale is not running on this computer. Start it.")
        return "127.0.0.1"

    phone = Phone(calls, file, 0, page, find_ip)
    assert phone.look() == {"on": False, "problem": None, "link": None} and not file.exists()
    phone.on()
    until(lambda: phone.look()["link"])
    link = phone.look()["link"]
    host, key = link.removeprefix("http://").split("/phone#")
    assert len(key) >= 32 and json.loads(file.read_text())["key"] == key
    assert key not in json.dumps(phone.state())
    phone.on()
    assert phone.look()["link"] == link, "asking again keeps the key"

    status = {"command": "status"}
    for refused in (
        send(host, status, None),
        send(host, status, "wrong"),
        send(host, status, key + "x"),
        send(host, status, "é"),
        send(host, status, key, Host="evil.example"),
        send(host, status, key, Origin="http://evil.example"),
        send(host, status, key, Content_Type="text/plain"),
        send(host, status, key, path="/api?key=1"),
        send(host, "x" * 1001, key),
    ):
        assert refused == (403, b"{}"), refused
    for bad in (
        *(
            {"command": c}
            for c in (
                "read",
                "save",
                "delete",
                "set",
                "quit",
                "phone",
                "settings",
                "scripts",
            )
        ),
        {"command": "on", "script": "Other"},
        {"command": "status", "force": True},
        {"command": "move", "unit": "part", "by": 2},
        {"command": "move", "unit": "part", "by": True},
        {"command": "move", "unit": "part", "by": 1, "force": True},
        {"command": "move"},
        {},
        [],
        "not json",
        "[" * 900,
    ):
        assert send(host, bad, key) == (400, b"{}"), bad
    assert SEEN == [], "nothing refused reaches the prompter"

    code, body = send(host, status, key, Origin=f"http://{host}")
    assert code == 200 and set(json.loads(body)) == {"ok", *SHOWN}
    assert send(host, {"command": "move", "unit": "line", "by": -10_000}, key)[0] == 200
    assert SEEN[-1] == {"command": "move", "force": True, "unit": "line", "by": -10_000}
    body = send(host, {"command": "on"}, key)[1]
    assert b"secret" not in body and json.loads(body)["ok"] is False
    assert send(host, "", None, "GET", "/phone") == (200, b"<p>page</p>")
    assert send(host, "", None, "GET", "/")[0] == 404
    assert send(host, "", None, "GET", "/phone", Host="evil.example")[0] == 404

    # It stays on across restarts.
    again = Phone(calls, file, 0, page, find_ip)
    assert again.key == key

    # Tailscale stops and starts.
    running[0] = False
    phone.wake.set()
    until(lambda: not phone.look()["link"])
    assert "Tailscale" in phone.state()["problem"]
    running[0] = True
    phone.wake.set()
    until(lambda: phone.look()["link"])

    # Off: the file goes, the port closes, and the next key is new.
    host = phone.look()["link"].removeprefix("http://").split("/")[0]
    phone.off()
    assert not file.exists() and phone.state() == {"on": False, "problem": None}
    until(lambda: phone.server is None)
    try:
        send(host, status, key)
        raise AssertionError("still listening")
    except OSError:
        pass
    phone.on()
    until(lambda: phone.look()["link"])
    host, new = phone.look()["link"].removeprefix("http://").split("/phone#")
    assert new != key and send(host, status, key) == (403, b"{}")
    phone.off()

print("ok")
