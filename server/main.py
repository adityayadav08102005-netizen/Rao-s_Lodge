# server/main.py
import logging
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles

from database import create_indexes
from routes import auth, billing, chat, maintenance, property, safety
from services import chat_service
from services.scheduler_service import create_scheduler

CLIENT_DIR = Path(__file__).resolve().parent.parent / "client"


@asynccontextmanager
async def lifespan(app):
    create_indexes()
    try:
        chat_service.build_index()
    except Exception:  # the site must still start without the AI part
        logging.exception("Could not build the document index")
    scheduler = create_scheduler()
    scheduler.start()
    yield
    scheduler.shutdown()


app = FastAPI(title="Aman Lodge", lifespan=lifespan)

for router in (auth.router, billing.router, property.listing, property.tenancy,
               safety.access, safety.safety, maintenance.router, chat.router):
    app.include_router(router)


def error_handler(status):
    async def handle(request, exc):
        return JSONResponse({"detail": str(exc)}, status_code=status)
    return handle


app.add_exception_handler(ValueError, error_handler(400))
app.add_exception_handler(PermissionError, error_handler(403))
app.add_exception_handler(LookupError, error_handler(404))

# Keep this last, otherwise it hides the API routes
app.mount("/", StaticFiles(directory=CLIENT_DIR, html=True), name="client")


if __name__ == "__main__":
    import uvicorn

    uvicorn.run("main:app", reload=True)