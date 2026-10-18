from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from controller import scan_controller, ws_controller
from repository import scan_repository
from repository.database import init_db
from service import scan_service
from util.errors import register_error_handlers


@asynccontextmanager
async def lifespan(app: FastAPI):
    print("Starting up server")
    init_db()
    scan_repository.fail_stuck()
    scan_service.seed()
    yield
    print("Shutting down server")


app = FastAPI(lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173", "http://127.0.0.1:5173"],   # vite dev server
    allow_methods=["*"], allow_headers=["*"], allow_credentials=True,
)

register_error_handlers(app)
app.include_router(scan_controller.router)
app.include_router(ws_controller.router)