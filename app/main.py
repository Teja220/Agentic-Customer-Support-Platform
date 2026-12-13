from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api import approval, chat, conversations, customers, health
from app.database.connection import engine
from app.database.models import Base


@asynccontextmanager
async def lifespan(_: FastAPI):
    # Convenience for local/dev use — safe to call repeatedly. Requires the
    # `vector` extension to already exist (created by the Postgres init
    # script in docker-compose.yml) before the policy_chunks table can be
    # created.
    Base.metadata.create_all(engine)
    yield


app = FastAPI(
    lifespan=lifespan,
    title="Customer Support Resolution Agent",
    description=(
        "LangGraph-orchestrated customer support platform combining LLM "
        "reasoning, enterprise data, RAG policy retrieval, deterministic "
        "risk controls and human-in-the-loop approval."
    ),
    version="0.1.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(health.router)
app.include_router(chat.router)
app.include_router(approval.router)
app.include_router(conversations.router)
app.include_router(customers.router)
