"""The page program's server, over real requests: `docs/contracts/page-server.md`."""

from __future__ import annotations

import http.client
import io
import json
import socket
import subprocess
import sys
import threading
import time

import pytest

from test_page_store import LAB, config_text, picture, settings, step, table
from wl_xspectator import pagemsg as m
from wl_xspectator.page.__main__ import main
from wl_xspectator.page.server import BODY_MAX, QUEUE_MAX, PageServer
from wl_xspectator.page.source import write_folder
from wl_xspectator.page.store import Store

ORIGIN = "http://console.test"


def until(condition, what: str, seconds: float = 5.0) -> None:
    deadline = time.monotonic() + seconds
    while not condition():
        assert time.monotonic() < deadline, f"not within {seconds} s: {what}"
        time.sleep(0.005)


@pytest.fixture
def serve(tmp_path):
    started = []

    def start(**kw):
        config = settings(tmp_path, **kw)
        store = Store(config)
        server = PageServer(config, store)
        thread = threading.Thread(target=server.serve_forever, args=(0.02,), daemon=True)
        thread.start()
        started.append(server)
        return server, store

    yield start
    for server in started:
        server.stop()


def request(server, path, method="GET", headers=None, host=None, body=None):
    connection = http.client.HTTPConnection("127.0.0.1", server.server_port, timeout=5)
    try:
        connection.putrequest(method, path, skip_host=True, skip_accept_encoding=True)
        if host is not False:
            connection.putheader("Host", host or f"127.0.0.1:{server.server_port}")
        for key, value in (headers or {}).items():
            connection.putheader(key, value)
        if body is not None:
            connection.putheader("Content-Length", str(len(body)))
        connection.endheaders(body)
        response = connection.getresponse()
        return response.status, dict(response.getheaders()), response.read()
    finally:
        connection.close()


def get_json(server, path):
    status, _, body = request(server, path)
    assert status == 200, (status, body)
    return json.loads(body)


class Live:
    """A browser reading /live, its events gathered by a thread."""

    def __init__(self, server, headers=None):
        self.connection = http.client.HTTPConnection("127.0.0.1", server.server_port, timeout=10)
        self.connection.request("GET", "/live", headers=headers or {})
        self.sock = self.connection.sock
        self.response = self.connection.getresponse()
        self.events: list[tuple[str, bytes]] = []
        self.ended = False
        self.thread = threading.Thread(target=self._read, daemon=True)
        self.thread.start()

    def _read(self):
        kind = None
        try:
            while line := self.response.readline():
                if line.startswith(b"event: "):
                    kind = line[7:].strip().decode()
                elif line.startswith(b"data: "):
                    self.events.append((kind, line[6:].rstrip(b"\n")))
        except (OSError, ValueError, AttributeError, http.client.HTTPException):  # the last two: closed under it
            pass
        self.ended = True

    def of(self, kind):
        return [data for k, data in self.events if k == kind]


def test_table_gives_labels_groups_and_the_pages_settings(serve):
    server, store = serve(more='[signal.licking]\nlabel = "Licking"\ngroup = "Mouth"\n')
    empty = get_json(server, "/table")
    assert empty == {"table": None, "signals": [], "gap_s": 2, "live_after_s": 60, "display_floor": 0.6,
                     "keep_s": 2}
    store.add_message(m.pack_table(table()))
    got = get_json(server, "/table")
    assert got["table"] == json.loads(m.pack_table(table()))
    assert got["signals"] == [{"name": "licking", "label": "Licking", "group": "Mouth"},
                              {"name": "voice", "label": "voice", "group": None}]


def test_a_page_opened_late_gets_the_last_minute(serve):
    server, store = serve()
    assert get_json(server, "/steps") == []
    store.add_message(m.pack_table(table()))
    for n in range(100, 1500):
        if n != 1000:
            store.add_message(m.pack_step(step(n)))
    rows = get_json(server, "/steps")
    assert [r["step"] for r in rows] == list(range(300, 1500))  # oldest first
    assert rows[700]["step"] == 1000 and rows[700]["signals"][0] == [2, 8, None, None]
    assert rows[-1] == json.loads(m.pack_step(step(1499)))


def test_the_minute_before_has_the_bodys_rates_and_no_data_where_a_step_is_missing(serve):
    server, store = serve()
    body = m.PageBody(m.PageRate(0, 0, 124.0, 1.3), m.PageRate(2, m.BodyWhy.UNSTEADY, None, None))
    store.add_message(m.pack_table(table()))
    for number in (100, 102):
        store.add_message(m.pack_step(step(number, body=body)))
    held, lost = {"heart": {"state": 0, "why": 0, "rate": 124.0, "rate_error": 1.3},
                  "breath": {"state": 2, "why": 6, "rate": None, "rate_error": None}}, {"state": 2, "why": 8, "rate": None, "rate_error": None}
    assert [s["body"] for s in get_json(server, "/steps")] == [held, {"heart": lost, "breath": lost}, held]


def test_live_sends_the_table_then_steps_as_they_came_and_pictures(serve):
    server, store = serve()
    store.add_message(m.pack_table(table()))
    live = Live(server)
    assert live.response.status == 200
    assert live.response.getheader("Content-Type") == "text/event-stream"
    until(lambda: live.of("table"), "the table on connecting")
    store.add_message(m.pack_step(step(1)))
    store.add_message(m.pack_step(step(4)))  # a gap: /live does not fill it
    store.add_message(m.pack_table(table()))  # unchanged: not sent again
    store.add_picture(picture(number=9))
    store.add_message(m.pack_table(table(run=8)))
    until(lambda: len(live.events) >= 5, "five events")
    assert [k for k, _ in live.events] == ["table", "step", "step", "picture", "table"]
    assert live.of("step") == [m.pack_step(step(1)), m.pack_step(step(4))]
    assert json.loads(live.of("picture")[0]) == {
        "slot": 0, "set": 9, "lab_us": LAB, "scale": 0.25, "keypoints": [[10.0, 20.0, 0.9]] * 2}
    assert json.loads(live.of("table")[1])["table"]["run"] == 8
    assert json.loads(live.of("table")[1])["signals"][0]["name"] == "licking"


def test_a_picture_and_the_past_over_http(serve):
    server, store = serve()
    store.add_message(m.pack_table(table()))
    store.add_picture(picture(number=12, lab_us=LAB))
    status, headers, body = request(server, "/picture/0/12.jpg")
    assert status == 200 and headers["Content-Type"] == "image/jpeg" and body == store.picture(0, 12)
    assert headers["Cache-Control"] == "no-store"
    past = get_json(server, f"/past?lab_us={LAB + 1000}")
    assert past[0]["set"] == 12 and past[0]["lab_us"] == LAB and past[1:] == [None] * 4
    assert get_json(server, f"/past?lab_us={LAB + 10_000_000}") == [None] * 5
    for path in ("/past", "/past?lab_us=", "/past?lab_us=1.5", "/past?lab_us=-1", "/past?lab_us=1&lab_us=2",
                 "/past?at=1"):
        assert request(server, path)[0] == 400, path
    for path in ("/picture/0/13.jpg", "/picture/1/12.jpg", "/picture/5/12.jpg", "/picture/0/12.png", "/", "/table/",
                 "/pictures", "/picture/0/../0/12.jpg"):
        assert request(server, path)[0] == 404, path


def test_every_cameras_picture_is_served(serve):
    server, store = serve()
    store.add_message(m.pack_table(table()))
    for slot in range(5):
        store.add_picture(picture(slot=slot, number=12))
        assert request(server, f"/picture/{slot}/12.jpg")[0] == 200, slot


def test_nothing_but_get(serve):
    server, store = serve()
    for method in ("POST", "PUT", "DELETE", "PATCH", "HEAD", "OPTIONS", "BREW"):
        for path in ("/table", "/steps", "/live", "/past?lab_us=1", "/nothing"):
            body = b"x=1" if method in ("POST", "PUT", "PATCH") else None
            status, headers, _ = request(server, path, method=method, body=body)
            assert (status, headers.get("Allow")) == (405, "GET"), (method, path)
    assert store.table() is None


def raw(server, data: bytes, seconds: float = 5.0) -> bytes:
    """Everything the server says to these bytes until it closes the connection."""
    with socket.create_connection(("127.0.0.1", server.server_port), timeout=seconds) as connection:
        connection.sendall(data)
        got = b""
        while more := connection.recv(65536):
            got += more
    return got


@pytest.mark.parametrize("length", [b"\xb2", b"-1", b"9" * 5000, b"3 "])
def test_a_length_that_is_no_number_still_gets_its_answer(serve, capfd, length):
    server, _ = serve()
    got = raw(server, b"POST /table HTTP/1.1\r\nHost: 127.0.0.1\r\nContent-Length: " + length + b"\r\n\r\nx=1")
    assert got.startswith(b"HTTP/1.1 405 ")
    assert capfd.readouterr().err == ""


def test_what_comes_with_a_get_is_not_a_second_request(serve):
    server, _ = serve()
    second = b"GET /steps HTTP/1.1\r\nHost: 127.0.0.1\r\n\r\n"
    for more in (b"Content-Length: %d" % len(second), b"Transfer-Encoding: chunked"):
        got = raw(server, b"GET /table HTTP/1.1\r\nHost: 127.0.0.1\r\n" + more + b"\r\n\r\n" + second)
        assert got.startswith(b"HTTP/1.1 200 ") and got.count(b"HTTP/1.1 ") == 1, more
        assert b"Connection: close" in got


def test_connections_past_the_most_are_refused_plainly(serve):
    server, store = serve(changes={"most_connections": "3"})
    store.add_message(m.pack_table(table()))
    live = [Live(server) for _ in range(3)]
    until(lambda: server.browsers() == 3, "three connected")
    for _ in range(3):
        status, headers, body = request(server, "/table")
        assert status == 503 and headers["Connection"] == "close" and b"connections" in body
    assert server.browsers() == 3 and not any(one.ended for one in live)
    live[0].sock.shutdown(socket.SHUT_RDWR)
    live[0].response.close()

    def again() -> bool:
        store.add_message(m.pack_step(step(next(numbers))))  # writing finds the one that left
        return request(server, "/table")[0] == 200

    numbers = iter(range(1, 10_000))
    until(again, "room again")
    # One that ended gives its place back each time: many more than the most, one after another.
    for _ in range(12):
        until(lambda: request(server, "/table")[0] == 200, "its place given back")


def test_a_refused_connection_that_says_nothing_does_not_hold_up_the_rest(serve):
    server, _ = serve(changes={"most_connections": "1"})
    live = Live(server)
    silent = [socket.create_connection(("127.0.0.1", server.server_port)) for _ in range(3)]
    start = time.monotonic()
    assert request(server, "/table")[0] == 503 and time.monotonic() - start < 4
    assert not live.ended
    for one in silent:
        one.close()


def test_only_the_named_origins(serve):
    server, _ = serve()
    for path, method in (("/table", "GET"), ("/nothing", "GET"), ("/table", "POST")):
        _, headers, _ = request(server, path, method, {"Origin": ORIGIN})
        assert headers["Access-Control-Allow-Origin"] == ORIGIN and headers["Vary"] == "Origin"
        for other in ("http://other.test", "null", ORIGIN + ".evil", "*"):
            _, headers, _ = request(server, path, method, {"Origin": other})
            assert "Access-Control-Allow-Origin" not in headers, other
        _, headers, _ = request(server, path, method)
        assert "Access-Control-Allow-Origin" not in headers
    live = Live(server, {"Origin": ORIGIN})
    assert live.response.getheader("Access-Control-Allow-Origin") == ORIGIN


def test_only_its_own_host_name(serve):
    server, _ = serve()
    for host in ("127.0.0.1", "127.0.0.1:9", "rig.test", "RIG.test:8000"):
        assert request(server, "/table", host=host)[0] == 200, host
    for host in ("localhost", "other.test", "rig.test.evil", "rig.test:x", "127.0.0.1@" "other.test", ""):
        for method in ("GET", "POST"):
            assert request(server, "/table", method, host=host or " ")[0] == 421, (host, method)
    assert request(server, "/table", host=False)[0] == 421
    assert request(server, "/table", headers={"Host": "rig.test"})[0] == 421  # two Host headers
    assert request(server, "/live", host="other.test")[0] == 421


def test_a_stuck_browser_costs_the_others_nothing(serve):
    server, store = serve()
    store.add_message(m.pack_table(table(names=tuple(f"s{i}" for i in range(64)))))
    of = store.table()
    stuck = socket.socket()
    stuck.setsockopt(socket.SOL_SOCKET, socket.SO_RCVBUF, 2048)
    stuck.connect(("127.0.0.1", server.server_port))
    stuck.sendall(f"GET /live HTTP/1.1\r\nHost: 127.0.0.1\r\n\r\n".encode())  # and reads nothing
    good = Live(server)
    until(lambda: server.browsers() == 2, "both connected")
    sent = 0
    while server.browsers() == 2:
        assert sent < 20_000, "the stuck browser was never disconnected"
        for _ in range(QUEUE_MAX // 4):
            start = time.monotonic()
            store.add_message(m.pack_step(step(sent, of=of)))
            assert time.monotonic() - start < 1.0, "the feed waited for a browser"
            sent += 1
        until(lambda: len(good.of("step")) == sent, "the other browser keeps up")
    assert [json.loads(d)["step"] for d in good.of("step")] == list(range(sent))
    assert not good.ended
    assert server.browsers() == 1
    stuck.close()
    again = Live(server)  # reconnecting: the minute comes from /steps
    until(lambda: again.of("table"), "connected again")
    assert get_json(server, "/steps")[-1]["step"] == sent - 1


def test_a_browser_that_is_dropped_gives_its_thread_back(serve, monkeypatch):
    """Its thread waits in a write that never ends: being dropped wakes it. Else each stuck browser keeps a connection."""
    server, store = serve()
    monkeypatch.setattr(server.RequestHandlerClass, "timeout", 60.0)  # which would end it as well, but late
    store.add_message(m.pack_table(table(names=tuple(f"s{i}" for i in range(64)))))
    of, before = store.table(), set(threading.enumerate())
    stuck = socket.socket()
    stuck.setsockopt(socket.SOL_SOCKET, socket.SO_RCVBUF, 2048)
    stuck.connect(("127.0.0.1", server.server_port))
    stuck.sendall(b"GET /live HTTP/1.1\r\nHost: 127.0.0.1\r\n\r\n")  # and reads nothing
    until(lambda: server.browsers() == 1, "connected")
    (browser,) = server._browsers
    (writer,) = set(threading.enumerate()) - before
    number = 0

    def feed(count):
        nonlocal number
        for _ in range(count):
            store.add_message(m.pack_step(step(number, of=of)))
            number += 1

    def taken() -> bool:  # whether the thread still empties the queue, so is not stuck yet
        end = time.monotonic() + 0.5
        while browser._queue and time.monotonic() < end:
            time.sleep(0.005)
        return not browser._queue

    while taken():
        assert number < 20_000, "the connection never filled"
        feed(QUEUE_MAX // 4)
    feed(QUEUE_MAX + 1)
    assert browser._closed, "it was never dropped"
    until(lambda: not writer.is_alive(), "its thread ended at once", 2.0)  # by itself it ends seconds later
    stuck.close()


@pytest.mark.parametrize("fault, said", [(ValueError("a real fault"), True), (ConnectionResetError("it left"), False)])
def test_a_fault_is_told_and_a_browser_that_left_is_not(serve, capfd, fault, said):
    server, _ = serve()
    try:
        raise fault
    except Exception:
        server.handle_error(None, ("127.0.0.1", 1))
    assert (str(fault) in capfd.readouterr().err) is said


def test_what_came_with_a_request_is_read_before_the_answer(serve):
    """An answer sent over unread bytes can be lost when the connection closes."""
    server, _ = serve()
    handler = object.__new__(server.RequestHandlerClass)
    for length, left in (("5", b"more"), (str(BODY_MAX + 7), b"x" * 7), ("no", b"hello")):
        body = b"hellomore" if length == "5" else b"x" * (BODY_MAX + 7) if length != "no" else b"hello"
        handler.headers, handler.rfile = {"Content-Length": length}, io.BytesIO(body)
        handler._throw_away()
        assert handler.rfile.read() == left


def test_a_full_queue_loses_pictures_first_then_the_browser():
    from wl_xspectator.page.server import Browser

    closed = []
    browser = Browser(lambda: closed.append(True))
    for n in range(QUEUE_MAX - 2):
        browser.put("step", b"s%d" % n)
    browser.put("picture", b"p1")
    browser.put("picture", b"p2")
    browser.put("step", b"one more")  # full: the pictures go
    assert not closed
    browser.put("picture", b"p3")
    browser.put("step", b"and one")  # full again: p3 goes
    assert not closed
    browser.put("picture", b"p4")  # full of steps: the picture is not taken
    assert not closed
    held = [browser.take(0) for _ in range(QUEUE_MAX)]
    assert [k for k, _ in held] == ["step"] * QUEUE_MAX and held[-1][1] == b"and one"
    assert browser.take(0) == ()
    for n in range(QUEUE_MAX + 1):
        browser.put("step", b"s")
    assert closed == [True] and browser.take(0) is None
    browser.put("step", b"after")
    assert closed == [True] and browser.take(0) is None


def test_a_browser_that_left_is_forgotten(serve, monkeypatch):
    monkeypatch.setattr("wl_xspectator.page.server.KEEPALIVE_S", 0.05)
    server, _ = serve()
    live = Live(server)
    until(lambda: server.browsers() == 1, "connected")
    live.sock.shutdown(socket.SHUT_RDWR)
    live.response.close()
    until(lambda: server.browsers() == 0, "forgotten")


def test_stopping_ends_the_streams(serve):
    server, _ = serve()
    live = Live(server)
    until(lambda: server.browsers() == 1, "connected")
    server.stop()
    until(lambda: live.ended, "the stream ended")


def test_the_program_serves_a_folder(tmp_path):
    write_folder(tmp_path / "run", [m.pack_table(table()), m.pack_step(step(1))], [picture(number=3)])
    (tmp_path / "page.toml").write_text(config_text())
    program = subprocess.Popen(
        [sys.executable, "-m", "wl_xspectator.page", "--config", str(tmp_path / "page.toml"),
         "--folder", str(tmp_path / "run")], stdout=subprocess.PIPE, text=True)
    try:
        watchdog = threading.Timer(10, program.kill)
        watchdog.start()
        line = program.stdout.readline()
        watchdog.cancel()
        assert line.startswith("serving http://127.0.0.1:"), line

        class Running:
            server_port = int(line.rsplit(":", 1)[1])

        until(lambda: get_json(Running, "/steps") != [], "the folder's step")
        until(lambda: request(Running, "/picture/0/3.jpg")[0] == 200, "the folder's picture")
        assert program.poll() is None  # it goes on serving after the folder's end
    finally:
        program.kill()
        program.wait(timeout=5)


@pytest.mark.parametrize("more, folder, says", [
    ('[signal.lickin]\nlabel = "L"\ngroup = "M"\n', "run", "signal.lickin"),
    ("surprise = 1\n", "run", "unknown: surprise"),
    ("", "nowhere", "messages.jsonl"),
])
def test_the_program_refuses_to_start_and_says_why(tmp_path, more, folder, says):
    write_folder(tmp_path / "run", [m.pack_table(table())], [])
    (tmp_path / "page.toml").write_text(config_text(more=more))
    done = subprocess.run(
        [sys.executable, "-m", "wl_xspectator.page", "--config", str(tmp_path / "page.toml"),
         "--folder", str(tmp_path / folder)], capture_output=True, text=True, timeout=10)
    assert done.returncode != 0 and says in done.stderr and "serving" not in done.stdout
    assert "Traceback" not in done.stderr


def test_a_folder_that_fails_part_way_stops_the_program_and_says_why(tmp_path):
    write_folder(tmp_path / "run", [m.pack_table(table())], [picture(number=1)])
    (tmp_path / "run" / "pictures.gray").write_bytes(b"cut")
    (tmp_path / "page.toml").write_text(config_text())
    done = subprocess.run(
        [sys.executable, "-m", "wl_xspectator.page", "--config", str(tmp_path / "page.toml"),
         "--folder", str(tmp_path / "run")], capture_output=True, text=True, timeout=10)
    assert done.returncode == 1 and "pictures.jsonl: line 1" in done.stderr and "Traceback" not in done.stderr


def test_a_feed_that_fails_for_any_reason_ends_the_program(tmp_path, monkeypatch, capsys):
    write_folder(tmp_path / "run", [m.pack_table(table())], [])
    (tmp_path / "page.toml").write_text(config_text())

    def broken(self, data):
        raise RuntimeError("the feed broke")

    monkeypatch.setattr(Store, "add_message", broken)
    assert main(["--config", str(tmp_path / "page.toml"), "--folder", str(tmp_path / "run")]) == 1
    assert "the feed broke" in capsys.readouterr().err
