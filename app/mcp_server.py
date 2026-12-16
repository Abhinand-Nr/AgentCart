from mcp.server.mcpserver import MCPServer
from mcp.server.mcpserver.exceptions import ToolError

from app.database import SessionLocal
from app.errors import AppError
from app.services import products as product_service

mcp = MCPServer(
    name="AgentCart",
    instructions="An online shop. Search products, then ask for details by id.",
)


def open_db():
    return SessionLocal()


def product_json(p) -> dict:
    return {
        "id": p.id,
        "name": p.name,
        "price": str(p.price),
        "category": p.category,
        "stock": p.stock,
        "description": p.description,
    }


@mcp.tool()
def search_products(query: str = "", category: str | None = None, limit: int = 10) -> list[dict]:
    """Search the shop. `query` matches product names (e.g. "shoes").
    `category` is an exact category like "Footwear" or "Sports".
    Returns up to `limit` products with id, name, price in rupees, category and stock."""
    with open_db() as db:
        items, _ = product_service.list_products(
            db, q=query or None, category=category, min_price=None, max_price=None,
            sort="price", order="asc", page=1, size=max(1, min(limit, 50)),
        )
        return [product_json(p) for p in items]


@mcp.tool()
def get_product(product_id: int) -> dict:
    """Get one product by its id, including its full description."""
    with open_db() as db:
        try:
            return product_json(product_service.get_product(db, product_id))
        except AppError as error:
            raise ToolError(error.message)
