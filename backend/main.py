import os
import uuid
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import APIRouter, FastAPI, File, Request, UploadFile, WebSocket
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse, Response

import pipeline
import store
from stomp import publish, stomp_endpoint

STORAGE = Path(__file__).parent / "storage"
STORAGE.mkdir(exist_ok=True)
MAX_BYTES = 500 * 1024 * 1024
FORMATS = {".nii.gz": "nifti", ".nii": "nifti", ".nrrd": "nrrd", ".dcm": "dicom"}


class ApiError(Exception):
    def __init__(self, status, code, message, details=None):
        self.status, self.code, self.message, self.details = status, code, message, details


def detect_format(name):
    lower = name.lower()
    for ext, fmt in FORMATS.items():
        if lower.endswith(ext):
            return ext, fmt
    return None


def seed():
    if store.list_scans():       # DB persists, so seed only once
        return
    for name, status in (("DOLCHID_AME_seed.nii.gz", "SUCCEEDED"),
                         ("DOLCHID_KCOT_seed.nii.gz", "FAILED")):
        scan = store.create_scan(name, "nifti", 96_400_000, None, str(uuid.uuid4()))
        if status == "SUCCEEDED":
            scan.update(status="SUCCEEDED", progress=100)
            store.set_result(scan["id"], pipeline.fake_result(scan))
        else:
            scan.update(status="FAILED",
                        error={"code": "INTERNAL", "message": "Fake segmentation failure"})
        store.save_scan(scan)


@asynccontextmanager
async def lifespan(app: FastAPI):
    print("Starting up server")
    store.init_db()
    store.fail_stuck()
    seed()
    yield
    print("Shutting down server")


app = FastAPI(lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173", "http://127.0.0.1:5173"],
    allow_methods=["*"], allow_headers=["*"], allow_credentials=True,
)


def jsonable(errors):
    return [{"loc": list(e.get("loc", [])), "msg": e.get("msg")} for e in errors]


@app.exception_handler(ApiError)
async def api_error_handler(request: Request, exc: ApiError):
    return JSONResponse(status_code=exc.status, content={
        "error": {"code": exc.code, "message": exc.message, "details": exc.details}})


@app.exception_handler(RequestValidationError)
async def validation_handler(request: Request, exc: RequestValidationError):
    return JSONResponse(status_code=400, content={
        "error": {"code": "INVALID_REQUEST", "message": "Invalid request",
                  "details": jsonable(exc.errors())}})


router = APIRouter(prefix="/api/v1")


def must_get(scan_id):
    scan = store.get_scan(scan_id)
    if scan is None:
        raise ApiError(404, "NOT_FOUND", f"Scan {scan_id} not found")
    return scan


@router.get("/health")
async def health():
    return {"status": "ok"}


@router.post("/scans", status_code=202)
async def upload_scans(files: list[UploadFile] = File(...)):
    batch_id = str(uuid.uuid4())
    accepted, rejected = [], []
    for f in files:
        name = os.path.basename(f.filename or "")
        found = detect_format(name)
        if not found:
            rejected.append({"filename": name, "code": "UNSUPPORTED_FORMAT",
                             "message": "Allowed: .nii, .nii.gz, .nrrd, .dcm"})
            continue
        ext, fmt = found
        path = STORAGE / f"{uuid.uuid4()}{ext}"
        size, too_large = 0, False
        with open(path, "wb") as out:
            while chunk := await f.read(1024 * 1024):
                size += len(chunk)
                if size > MAX_BYTES:
                    too_large = True
                    break
                out.write(chunk)
        if too_large:
            path.unlink(missing_ok=True)
            rejected.append({"filename": name, "code": "FILE_TOO_LARGE",
                             "message": f"Max {MAX_BYTES // (1024 * 1024)} MB"})
            continue
        accepted.append(store.create_scan(name, fmt, size, str(path), batch_id))
    for scan in accepted:
        await pipeline.enqueue(scan)
    return {"batch_id": batch_id, "accepted": accepted, "rejected": rejected}


@router.get("/scans")
async def list_scans(status: str | None = None, batch_id: str | None = None,
                     page: int = 1, page_size: int = 20):
    page, page_size = max(page, 1), min(max(page_size, 1), 200)
    items = store.list_scans(status, batch_id)
    start = (page - 1) * page_size
    return {"items": items[start:start + page_size], "total": len(items),
            "page": page, "page_size": page_size}


@router.get("/scans/{scan_id}")
async def get_scan(scan_id: str):
    return must_get(scan_id)


@router.get("/batches/{batch_id}")
async def get_batch(batch_id: str):
    scans = store.list_scans(batch_id=batch_id)
    if not scans:
        raise ApiError(404, "NOT_FOUND", f"Batch {batch_id} not found")
    counts = {}
    for s in scans:
        counts[s["status"]] = counts.get(s["status"], 0) + 1
    return {"id": batch_id, "total": len(scans), "counts": counts, "scans": scans}


@router.get("/scans/{scan_id}/result")
async def get_result(scan_id: str):
    scan = must_get(scan_id)
    if scan["status"] != "SUCCEEDED":
        raise ApiError(409, "NOT_READY", "Result is not ready", {"status": scan["status"]})
    return store.get_result(scan_id)


@router.get("/scans/{scan_id}/file")
async def get_file(scan_id: str):
    scan = must_get(scan_id)
    path = store.get_path(scan_id)
    if not path or not os.path.exists(path):
        raise ApiError(404, "NOT_FOUND", "File not available")
    return FileResponse(path, filename=scan["filename"])


@router.post("/scans/{scan_id}/retry")
async def retry_scan(scan_id: str):
    scan = must_get(scan_id)
    if scan["status"] not in ("FAILED", "CANCELLED"):
        raise ApiError(409, "INVALID_STATE", f"Cannot retry a {scan['status']} scan")
    store.set_result(scan_id, None)
    await pipeline.enqueue(scan)
    return scan


@router.post("/scans/{scan_id}/cancel")
async def cancel_scan(scan_id: str):
    scan = must_get(scan_id)
    if scan["status"] not in ("QUEUED", "RUNNING"):
        raise ApiError(409, "INVALID_STATE", f"Cannot cancel a {scan['status']} scan")
    pipeline.cancel(scan_id)
    scan.update(status="CANCELLED", stage=None)
    store.save_scan(scan)
    await publish("scan.status_changed", scan, {"status": "CANCELLED", "stage": None})
    return scan


@router.delete("/scans/{scan_id}", status_code=204)
async def delete_scan(scan_id: str):
    must_get(scan_id)
    pipeline.cancel(scan_id)
    path = store.get_path(scan_id)
    if path:
        Path(path).unlink(missing_ok=True)
    store.delete_scan(scan_id)
    return Response(status_code=204)


app.include_router(router)


@app.websocket("/ws")
async def ws_endpoint(ws: WebSocket):
    await stomp_endpoint(ws)