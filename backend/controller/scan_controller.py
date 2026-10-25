"""HTTP layer only: parse the request, call the service, return the response."""
from fastapi import APIRouter, File, UploadFile
from fastapi.responses import FileResponse, Response

from service import scan_service

router = APIRouter(prefix="/api/v1")


@router.get("/health")
async def health():
    return {"status": "ok"}


@router.post("/scans", status_code=202)
async def upload_scans(files: list[UploadFile] = File(...)):
    return await scan_service.upload(files)


@router.get("/scans")
async def list_scans(status: str | None = None, batch_id: str | None = None,
                     page: int = 1, page_size: int = 20):
    return scan_service.list_page(status, batch_id, page, page_size)


@router.get("/scans/{scan_id}")
async def get_scan(scan_id: str):
    return scan_service.must_get(scan_id)

@router.get("/scans/{scan_id}/mask")
async def get_mask(scan_id: str):
    return FileResponse(scan_service.get_mask(scan_id), media_type="application/gzip")

@router.get("/batches/{batch_id}")
async def get_batch(batch_id: str):
    return scan_service.get_batch(batch_id)


@router.get("/scans/{scan_id}/result")
async def get_result(scan_id: str):
    return scan_service.get_result(scan_id)


@router.get("/scans/{scan_id}/file")
async def get_file(scan_id: str):
    path, filename = scan_service.get_file(scan_id)
    return FileResponse(path, filename=filename)


@router.post("/scans/{scan_id}/retry")
async def retry_scan(scan_id: str):
    return await scan_service.retry(scan_id)


@router.post("/scans/{scan_id}/cancel")
async def cancel_scan(scan_id: str):
    return await scan_service.cancel(scan_id)


@router.delete("/scans/{scan_id}", status_code=204)
async def delete_scan(scan_id: str):
    scan_service.delete(scan_id)
    return Response(status_code=204)