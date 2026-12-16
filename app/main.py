from contextlib import asynccontextmanager

from fastapi import FastAPI

from app.handlers import register_handlers
from app.mcp_server import mcp
from app.routers import agent, audit, auth, cart, mandates, orders, products

# The MCP door, served at http://127.0.0.1:8001/agent/mcp
mcp_app = mcp.streamable_http_app(streamable_http_path="/mcp", stateless_http=True)


@asynccontextmanager
async def lifespan(app: FastAPI):
    async with mcp.session_manager.run():
        yield


app = FastAPI(title="AgentCart", lifespan=lifespan)
register_handlers(app)

app.include_router(products.router)
app.include_router(cart.router)
app.include_router(auth.router)
app.include_router(orders.router)
app.include_router(mandates.router)
app.include_router(audit.router)
app.include_router(agent.router)
app.mount("/agent", mcp_app)


@app.get("/api/hello")
def hello() -> dict:
    return {"message": "hello from AgentCart"}


@app.get("/api/square/{n}")
def square(n: int) -> dict:
    return {"n": n, "square": n * n}
