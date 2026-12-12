import pytest
import respx
from arxiv_mcp_lite.server import ARXIV_API, _id, search_papers, server
from httpx import Response


def test_ids_preserve_explicit_version():
    assert _id("https://arxiv.org/abs/2401.12345v2") == "2401.12345v2"


def test_legacy_ids_are_supported():
    assert _id("hep-th/9901001") == "hep-th/9901001"


def test_invalid_id_rejected():
    with pytest.raises(ValueError):
        _id("../../secrets")


@pytest.mark.asyncio
async def test_search_rejects_invalid_limit_without_network():
    with pytest.raises(ValueError):
        await search_papers("test", limit=51)


@pytest.mark.asyncio
async def test_search_normalizes_atom_records():
    atom = """<?xml version="1.0"?><feed xmlns="http://www.w3.org/2005/Atom" xmlns:arxiv="http://arxiv.org/schemas/atom">
      <entry><id>https://arxiv.org/abs/2401.12345v2</id><title>Evidence MCP</title>
      <summary>Compact abstract.</summary><author><name>Alex Example</name></author>
      <published>2024-01-02T00:00:00Z</published><updated>2024-01-03T00:00:00Z</updated>
      <category term="cs.AI"/><link title="pdf" href="https://arxiv.org/pdf/2401.12345v2"/></entry></feed>"""
    with respx.mock() as router:
        router.get(ARXIV_API).mock(return_value=Response(200, text=atom))
        result = await search_papers("evidence", limit=1)
    assert result["data"][0]["arxiv_id"] == "2401.12345v2"
    assert result["data"][0]["authors"] == ["Alex Example"]


@pytest.mark.asyncio
async def test_server_registers_expected_tools():
    try:
        from mcp import Client
    except ImportError:
        names = {t.name for t in await server.list_tools()}
    else:
        async with Client(server) as client:
            names = {t.name for t in (await client.list_tools()).tools}
    assert {
        "search_papers",
        "get_paper",
        "read_paper_section",
        "compare_papers",
        "get_citations",
    } <= names
