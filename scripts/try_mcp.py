import asyncio

from mcp.client.client import Client


async def main():
    async with Client("http://127.0.0.1:8001/agent/mcp") as client:
        tools = await client.list_tools()
        print("Menu:", [t.name for t in tools.tools])
        result = await client.call_tool("search_products", {"query": "shoes"})
        print(result.content[0].text)


asyncio.run(main())

