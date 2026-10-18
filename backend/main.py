from fastapi import FastAPI
from fastapi.concurrency import asynccontextmanager
from fastapi.middleware.cors import CORSMiddleware

@asynccontextmanager
async def lifespan(app: FastAPI):
    print('Starting up server')
    yield
    print('Shutting down server')

app = FastAPI(
    lifespan=lifespan
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        'http://localhost:5173',   # vite dev server
    ],
    allow_methods=['*'],
    allow_headers=['*'],
    allow_credentials=True
)

app.root_path = '/api'

@app.get("/health")
async def health_check():
    return {"status": "ok"}