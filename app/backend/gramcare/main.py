"""
The starting point of the backend. Run it with:

    uvicorn gramcare.main:app --reload

This file creates the FastAPI app, plugs in all the routers (groups of URLs),
adds security headers, and serves the built website from app/web/dist.

Open http://localhost:8000/docs to see and try every API endpoint.
"""

from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from . import config
from .db import SessionLocal, create_tables
from .routers import admin, auth, consult, doctor, patient
from .seed import seed_demo

WEB_DIST = Path(__file__).resolve().parents[2] / "web" / "dist"


@asynccontextmanager
async def lifespan(app: FastAPI):
    # Runs once when the server starts.
    create_tables()
    if config.SEED_DEMO:
        with SessionLocal() as db:
            seed_demo(db)
    modes = {
        "claude": f"Claude ({config.CLAUDE_MODEL}), rules as fallback",
        "local": f"local model ({config.LOCAL_MODEL}), rules as fallback",
    }
    mode = modes.get(config.AI_MODE, "rules only")
    print(f"GramCare is running. AI: {mode}")
    yield


app = FastAPI(title="GramCare API", description="AI-assisted rural telemedicine", lifespan=lifespan)


@app.middleware("http")
async def security_headers(request: Request, call_next):
    response = await call_next(request)
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["Referrer-Policy"] = "no-referrer"
    response.headers["X-Frame-Options"] = "DENY"
    return response


@app.get("/api/health")
def health():
    return {"ok": True, "public_demo": config.PUBLIC_DEMO}


app.include_router(auth.router)
app.include_router(patient.router)
app.include_router(doctor.router)
app.include_router(consult.router)
app.include_router(admin.router)

# Serve the React website (after `npm run build` in app/web).
if WEB_DIST.exists():
    app.mount("/assets", StaticFiles(directory=WEB_DIST / "assets"), name="assets")

    @app.get("/{path:path}", include_in_schema=False)
    def website(path: str):
        file = WEB_DIST / path
        if path and file.is_file() and WEB_DIST in file.resolve().parents:
            return FileResponse(file)
        return FileResponse(WEB_DIST / "index.html")
