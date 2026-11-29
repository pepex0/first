"""robots.txt-Handling und Rate-Limiting."""

import asyncio
import time

import httpx
import respx

from leadagent.net.http import DomainRateLimiter, Fetcher

UA = "WebsMejorablesBot/0.1 (+https://example.com/bot)"


def run(coro):
    return asyncio.run(coro)


@respx.mock
def test_robots_disallow_blocks_request():
    respx.get("https://a.es/robots.txt").mock(return_value=httpx.Response(200, text="User-agent: *\nDisallow: /privado/\n"))
    page = respx.get("https://a.es/privado/x").mock(return_value=httpx.Response(200, text="hi"))
    respx.get("https://a.es/ok").mock(return_value=httpx.Response(200, text="ok"))

    async def go():
        f = Fetcher(UA, interval=1.0)
        try:
            blocked = await f.request("https://a.es/privado/x")
            ok = await f.request("https://a.es/ok")
            return blocked, ok
        finally:
            await f.aclose()

    blocked, ok = run(go())
    assert blocked is None and not page.called
    assert ok.status_code == 200


@respx.mock
def test_robots_specific_user_agent_rule():
    respx.get("https://b.es/robots.txt").mock(return_value=httpx.Response(
        200, text="User-agent: WebsMejorablesBot\nDisallow: /\n\nUser-agent: *\nAllow: /\n"))

    async def go():
        f = Fetcher(UA)
        try:
            return await f.robots.allowed("https://b.es/")
        finally:
            await f.aclose()

    assert run(go()) is False


@respx.mock
def test_robots_404_allows_and_500_blocks():
    respx.get("https://c.es/robots.txt").mock(return_value=httpx.Response(404))
    respx.get("https://d.es/robots.txt").mock(return_value=httpx.Response(503))

    async def go():
        f = Fetcher(UA)
        try:
            return await f.robots.allowed("https://c.es/x"), await f.robots.allowed("https://d.es/x")
        finally:
            await f.aclose()

    assert run(go()) == (True, False)


@respx.mock
def test_robots_network_error_is_retryable_not_blocked():
    import pytest
    from leadagent.net.http import RobotsUnavailable
    respx.get("https://e.es/robots.txt").mock(side_effect=httpx.ConnectError("down"))

    async def go():
        f = Fetcher(UA)
        try:
            await f.robots.allowed("https://e.es/")
        finally:
            await f.aclose()

    with pytest.raises(RobotsUnavailable):
        run(go())


def test_rate_limiter_spaces_requests_per_domain():
    async def go():
        lim = DomainRateLimiter(0.3)
        t0 = time.monotonic()
        await lim.wait("https://a.es/1")
        await lim.wait("https://www.a.es/2")   # gleiche Domain -> wartet
        t_same = time.monotonic() - t0
        t1 = time.monotonic()
        await lim.wait("https://other.es/")     # andere Domain -> sofort
        return t_same, time.monotonic() - t1

    same, other = run(go())
    assert same >= 0.28
    assert other < 0.1


def test_settings_never_faster_than_one_request_per_second():
    from leadagent.config import Settings
    assert Settings(request_interval_seconds=0.1).request_interval_seconds == 1.0


@respx.mock
def test_robots_http_falls_back_to_https():
    respx.get("http://f.es/robots.txt").mock(side_effect=httpx.ConnectError("[Errno -2] Name or service not known"))
    respx.get("https://f.es/robots.txt").mock(return_value=httpx.Response(200, text="User-agent: *\nDisallow: /x\n"))

    async def go():
        f = Fetcher(UA)
        try:
            return await f.robots.allowed("http://f.es/"), await f.robots.allowed("http://f.es/x")
        finally:
            await f.aclose()

    assert run(go()) == (True, False)
