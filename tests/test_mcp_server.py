"""MCP server tests: tool functions run without the optional `mcp` package; server tests skip without it."""

import asyncio
from pathlib import Path
from types import SimpleNamespace

import pytest

from newsfetch import mcp_server

HTML = (Path(__file__).parent / "fixtures" / "html" / "rich_article.html").read_text(encoding="utf-8")
URL = "https://www.example.com/news/x"


def test_extract_tool_payload_is_compact():
    data = mcp_server.extract_article_from_html(HTML, url=URL)
    assert data["title"] == "City Council Approves Transit Plan"
    assert data["markdown"] and "text" not in data
    assert data["confidence"]["overall"] > 0
    for key in ("html", "extraction", "trace", "metadata", "sources"):
        assert key not in data


def test_extract_tool_without_body():
    data = mcp_server.extract_article_from_html(HTML, url=URL, include_body=False)
    assert "markdown" not in data and "text" not in data
    assert data["title"]


def test_fetch_articles_reports_per_url_errors(monkeypatch):
    article = mcp_server.extract(HTML, url=URL)
    results = [
        SimpleNamespace(ok=True, url=URL, article=article),
        SimpleNamespace(ok=False, url="https://bad.example", error_dict=lambda: {"type": "FetchError"}),
    ]
    monkeypatch.setattr(mcp_server, "fetch_results", lambda urls: results)
    rows = mcp_server.fetch_articles([URL, "https://bad.example"])
    assert rows[0]["title"] and "markdown" not in rows[0]
    assert rows[1] == {"url": "https://bad.example", "error": {"type": "FetchError"}}


def test_fetch_articles_caps_batch_size():
    with pytest.raises(ValueError, match="at most"):
        mcp_server.fetch_articles(["https://example.com/a"] * (mcp_server.MAX_BATCH + 1))


def test_server_lists_and_calls_tools():
    pytest.importorskip("mcp")
    server = mcp_server.build_server()

    async def run():
        names = {tool.name for tool in await server.list_tools()}
        result = await server.call_tool("extract_article_from_html", {"html": HTML, "url": URL})
        return names, str(result)

    names, result = asyncio.run(run())
    assert names == {f.__name__ for f in mcp_server.TOOLS}
    assert "City Council Approves Transit Plan" in result
