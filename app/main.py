"""ClassCap HTTP app: HTML pages plus the JSON API."""

from __future__ import annotations

import logging
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from sqlalchemy import text

from app.config import database_url
from app.database import make_engine
from app.models import Base
from app.schemas import CapacityIn, ClassIn, ClassOut, SignupIn
from app.seed import seed_if_empty
from app.service import AppError, add_signup, create_class, drop_signup, get_class, list_classes, update_capacity

STATIC_DIR = Path(__file__).resolve().parent / "static"
logger = logging.getLogger("classcap")


def create_app(database: str | None = None) -> FastAPI:
    url = database or database_url()
    engine = make_engine(url)
    Base.metadata.create_all(engine)
    seeded = seed_if_empty(engine)
    if not logging.getLogger().handlers:
        logging.basicConfig(level=logging.INFO, format="%(levelname)s %(name)s %(message)s")
    logger.info("database %s%s", url, " (seeded sample classes)" if seeded else "")

    app = FastAPI(title="ClassCap", version="1.0.0")
    app.state.engine = engine

    @app.exception_handler(AppError)
    async def handle_app_error(_request: Request, exc: AppError) -> JSONResponse:
        return JSONResponse(status_code=exc.status_code, content={"detail": exc.message})

    @app.get("/health")
    def health() -> dict[str, str]:
        with engine.connect() as connection:
            connection.execute(text("SELECT 1"))
        return {"status": "ok"}

    @app.get("/api/classes", response_model=list[ClassOut], response_model_exclude_none=True)
    def api_list_classes() -> list[dict]:
        return list_classes(engine)

    @app.get("/api/classes/{class_id}", response_model=ClassOut)
    def api_get_class(class_id: int) -> dict:
        return get_class(engine, class_id)

    @app.post("/api/classes", response_model=ClassOut, status_code=201)
    def api_create_class(body: ClassIn) -> dict:
        return create_class(engine, body.model_dump())

    @app.patch("/api/classes/{class_id}", response_model=ClassOut)
    def api_update_capacity(class_id: int, body: CapacityIn) -> dict:
        return update_capacity(engine, class_id, body.capacity)

    @app.post("/api/classes/{class_id}/signups", response_model=ClassOut, status_code=201)
    def api_add_signup(class_id: int, body: SignupIn) -> dict:
        return add_signup(engine, class_id, body.student_name, body.email)

    @app.delete("/api/signups/{signup_id}", response_model=ClassOut)
    def api_drop_signup(signup_id: int) -> dict:
        return drop_signup(engine, signup_id)

    @app.get("/")
    def index() -> FileResponse:
        return FileResponse(STATIC_DIR / "index.html")

    app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")
    return app


app = create_app()
