from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles

from ..limits import SignalError
from ..playback import PlaybackError
from .routes import router

WEB_DIR = Path(__file__).resolve().parent.parent / "web"


def create_app() -> FastAPI:
    app = FastAPI(title="signalgen", version="0.1.0")
    app.include_router(router)

    @app.exception_handler(SignalError)
    async def _signal_error(_: Request, exc: SignalError) -> JSONResponse:
        return JSONResponse(status_code=422, content={"detail": str(exc)})

    @app.exception_handler(PlaybackError)
    async def _playback_error(_: Request, exc: PlaybackError) -> JSONResponse:
        return JSONResponse(status_code=503, content={"detail": str(exc)})

    app.mount("/static", StaticFiles(directory=WEB_DIR), name="static")

    @app.get("/", include_in_schema=False)
    def index() -> FileResponse:
        return FileResponse(WEB_DIR / "index.html")

    return app


app = create_app()
