import anyio
import pytest

from app.middleware import request_body_limit as limits


def run_request(chunks, headers=(), path="/api/v1/cases/example/evidence"):
    route_calls = []
    replies = []
    messages = iter(chunks)

    async def receive():
        return next(messages)

    async def send(message):
        replies.append(message)

    async def app(_scope, receive_body, send_response):
        route_calls.append(True)
        while True:
            body = await receive_body()
            assert body["type"] == "http.request"
            if not body["more_body"]:
                break
        await send_response({"type": "http.response.start", "status": 204})

    scope = {"type": "http", "method": "POST", "path": path, "headers": list(headers)}
    anyio.run(limits.RequestBodyLimitMiddleware(app), scope, receive, send)
    return route_calls, [message["status"] for message in replies if message["type"] == "http.response.start"]


@pytest.mark.parametrize(
    "headers, chunks, expected",
    [
        ([(b"content-length", b"9")], [], 413),
        ([], [b"abcd", b"efghi"], 413),
        ([(b"content-length", b"4")], [b"abcd", b"efghi"], 413),
        ([(b"content-length", b"4")], [b"abcde"], 400),
        ([(b"content-length", b"7")], [b"abcd"], 400),
        ([(b"content-length", b"4"), (b"content-length", b"4")], [], 400),
        ([(b"content-length", b"4"), (b"transfer-encoding", b"chunked")], [], 400),
        ([(b"content-length", b"-1")], [], 400),
        ([], [b"abcd", b"efgh"], 204),
        ([(b"content-length", b"8")], [b"abcd", b"efgh"], 204),
    ],
)
def test_aggregate_body_is_checked_before_the_route(monkeypatch, headers, chunks, expected):
    monkeypatch.setattr(limits, "MIB", 4)
    monkeypatch.setattr(limits.settings, "MAX_UPLOAD_MB", 1)
    monkeypatch.setattr(limits, "UPLOAD_ENVELOPE_ALLOWANCE", 4)
    monkeypatch.setattr(limits, "REPLAY_CHUNK_SIZE", 3)
    frames = [
        {"type": "http.request", "body": chunk, "more_body": i + 1 < len(chunks)}
        for i, chunk in enumerate(chunks)
    ]
    calls, statuses = run_request(frames, headers)
    assert statuses == [expected]
    assert bool(calls) is (expected == 204)


def test_non_upload_requests_have_their_own_limit(monkeypatch):
    monkeypatch.setattr(limits, "DEFAULT_BODY_LIMIT", 4)
    calls, statuses = run_request(
        [{"type": "http.request", "body": b"abcde"}], path="/api/v1/auth/login",
    )
    assert not calls and statuses == [413]


def test_disconnected_request_is_not_forwarded():
    assert run_request([{"type": "http.disconnect"}]) == ([], [])


def test_slow_body_times_out_before_parser(monkeypatch):
    monkeypatch.setattr(limits, "BODY_READ_TIMEOUT", 0.01)
    replies = []

    async def receive():
        await anyio.sleep_forever()

    async def send(message):
        replies.append(message)

    async def app(*_args):
        pytest.fail("Timed-out body reached the route")

    scope = {"type": "http", "method": "POST", "path": "/api/v1/auth/login", "headers": []}
    anyio.run(limits.RequestBodyLimitMiddleware(app), scope, receive, send)
    assert replies[0]["status"] == 408
