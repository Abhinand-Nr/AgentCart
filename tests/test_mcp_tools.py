import pytest
from mcp.server.mcpserver.exceptions import ToolError

from app import mcp_server


@pytest.fixture(autouse=True)
def use_test_db(monkeypatch, session_factory):
    # The tools normally open the real database; point them at the test one.
    monkeypatch.setattr(mcp_server, "open_db", session_factory)


def test_search_finds_by_name(products):
    results = mcp_server.search_products(query="shoes")
    assert [p["name"] for p in results] == ["Running Shoes"]
    assert results[0]["price"] == "2399.00"


def test_search_by_category(products):
    names = {p["name"] for p in mcp_server.search_products(category="Electronics")}
    assert names == {"Smartwatch"}


def test_search_limit(products):
    assert len(mcp_server.search_products(limit=2)) == 2


def test_get_product(products):
    assert mcp_server.get_product(products[1].id)["name"] == "Cotton Socks"


def test_get_missing_product(products):
    with pytest.raises(ToolError):
        mcp_server.get_product(9999)


@pytest.mark.anyio
async def test_tools_are_listed():
    tools = {t.name for t in await mcp_server.mcp.list_tools()}
    assert {"search_products", "get_product"} <= tools
