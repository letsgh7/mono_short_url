import logging
import re
import sqlite3
from contextlib import closing

import main


def test_create_and_redirect(client):
    r = client.post("/links", json={"url": "https://example.com/dluga/sciezka"})
    assert r.status_code == 201
    code = r.json()["code"]
    assert len(code) == 4

    r = client.get(f"/r/{code}", follow_redirects=False)
    assert r.status_code == 307
    assert r.headers["location"] == "https://example.com/dluga/sciezka"


def test_unknown_code_returns_404(client):
    assert client.get("/r/nope", follow_redirects=False).status_code == 404
    assert client.get("/links/nope/stats").status_code == 404


def test_invalid_url_returns_422(client):
    assert client.post("/links", json={"url": "to nie jest url"}).status_code == 422


def test_click_counter(client):
    code = client.post("/links", json={"url": "https://example.com"}).json()["code"]
    assert client.get(f"/links/{code}/stats").json()["clicks"] == 0
    client.get(f"/r/{code}", follow_redirects=False)
    client.get(f"/r/{code}", follow_redirects=False)
    assert client.get(f"/links/{code}/stats").json()["clicks"] == 2


def test_link_is_persisted_in_sqlite(client, db_path):
    code = client.post("/links", json={"url": "https://example.com/"}).json()["code"]
    with closing(sqlite3.connect(db_path)) as conn:
        row = conn.execute("SELECT url, clicks FROM links WHERE code = ?", (code,)).fetchone()
    assert row == ("https://example.com/", 0)


def test_code_collision_is_retried(client, monkeypatch):
    codes = iter(["aaaa", "aaaa", "bbbb"])
    monkeypatch.setattr(main, "generate_code", lambda length: next(codes))
    first = client.post("/links", json={"url": "https://example.com/1"}).json()["code"]
    second = client.post("/links", json={"url": "https://example.com/2"}).json()["code"]
    assert (first, second) == ("aaaa", "bbbb")


def test_gives_up_after_too_many_collisions(client, monkeypatch):
    monkeypatch.setattr(main, "generate_code", lambda length: "zzzz")
    assert client.post("/links", json={"url": "https://example.com/1"}).status_code == 201
    assert client.post("/links", json={"url": "https://example.com/2"}).status_code == 503


TIMING_LINE = re.compile(
    r"^request method=(?P<method>[A-Z]+) route=(?P<route>\S+) "
    r"status=(?P<status>\d{3}) duration_ms=(?P<duration>\d+\.\d{2})$"
)


def timing_lines(caplog):
    return [
        m.groupdict()
        for r in caplog.records
        if r.name == "uvicorn.error" and (m := TIMING_LINE.match(r.getMessage()))
    ]


def test_request_timing_is_logged_with_route_template(client, caplog):
    caplog.set_level(logging.INFO, logger="uvicorn.error")
    code = client.post("/links", json={"url": "https://example.com"}).json()["code"]
    client.get(f"/r/{code}", follow_redirects=False)
    client.get("/links/nope/stats")

    lines = timing_lines(caplog)
    assert [(x["method"], x["route"], x["status"]) for x in lines] == [
        ("POST", "/links", "201"),
        ("GET", "/r/{code}", "307"),
        ("GET", "/links/{code}/stats", "404"),
    ]
    assert all(float(x["duration"]) >= 0 for x in lines)


def test_request_timing_skips_docs_and_unknown_paths(client, caplog):
    caplog.set_level(logging.INFO, logger="uvicorn.error")
    assert client.get("/openapi.json").status_code == 200
    assert client.get("/docs").status_code == 200
    assert client.get("/nie-ma-takiej-sciezki").status_code == 404
    assert timing_lines(caplog) == []
