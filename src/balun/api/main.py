from __future__ import annotations

from dotenv import load_dotenv
load_dotenv()

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from balun.api.routers import auth, constraints, data, runs

app = FastAPI(
    title="Balun API",
    version="0.1.0",
    description="Carrier allocation optimizer — SaaS B2B",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(auth.router,        prefix="/auth",        tags=["auth"])
app.include_router(data.router,        prefix="/data",        tags=["data"])
app.include_router(constraints.router, prefix="/constraints", tags=["constraints"])
app.include_router(runs.router,        prefix="/runs",        tags=["runs"])


@app.get("/health")
async def health():
    return {"status": "ok"}
