import os
import uuid
from pathlib import Path

from fastapi import UploadFile

from domain.models import ACTIVE_STATUSES, RETRYABLE_STATUSES
from repository import scan_repository as repo
from service import pipeline_service
from service.notification_service import publish
from util.errors import ApiError
from util.files import MAX_BYTES, STORAGE, detect_format


def must_get(scan_id: str) -> dict:
    scan = repo.get_scan(scan_id)
    if scan is None:
        raise ApiError(404, "NOT_FOUND", f"Scan {scan_id} not found")
    return scan


async def upload(files: list[UploadFile]) -> dict:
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
        accepted.append(repo.create_scan(name, fmt, size, str(path), batch_id))
    for scan in accepted:
        await pipeline_service.enqueue(scan)
    return {"batch_id": batch_id, "accepted": accepted, "rejected": rejected}


def list_page(status, batch_id, page, page_size) -> dict:
    page, page_size = max(page, 1), min(max(page_size, 1), 200)
    items = repo.list_scans(status, batch_id)
    start = (page - 1) * page_size
    return {"items": items[start:start + page_size], "total": len(items),
            "page": page, "page_size": page_size}


def get_batch(batch_id: str) -> dict:
    scans = repo.list_scans(batch_id=batch_id)
    if not scans:
        raise ApiError(404, "NOT_FOUND", f"Batch {batch_id} not found")
    counts = {}
    for s in scans:
        counts[s["status"]] = counts.get(s["status"], 0) + 1
    return {"id": batch_id, "total": len(scans), "counts": counts, "scans": scans}


def get_result(scan_id: str) -> dict:
    scan = must_get(scan_id)
    if scan["status"] != "SUCCEEDED":
        raise ApiError(409, "NOT_READY", "Result is not ready", {"status": scan["status"]})
    return repo.get_result(scan_id)


def get_file(scan_id: str):
    scan = must_get(scan_id)
    path = repo.get_path(scan_id)
    if not path or not os.path.exists(path):
        raise ApiError(404, "NOT_FOUND", "File not available")
    return path, scan["filename"]

def get_mask(scan_id: str):
    must_get(scan_id)
    path = pipeline_service.MASKS / f"{scan_id}.nii.gz"
    if not path.exists():
        raise ApiError(404, "NOT_FOUND", "Mask not available")
    return str(path)

async def retry(scan_id: str) -> dict:
    scan = must_get(scan_id)
    if scan["status"] not in RETRYABLE_STATUSES:
        raise ApiError(409, "INVALID_STATE", f"Cannot retry a {scan['status']} scan")
    repo.set_result(scan_id, None)
    await pipeline_service.enqueue(scan)
    return scan


async def cancel(scan_id: str) -> dict:
    scan = must_get(scan_id)
    if scan["status"] not in ACTIVE_STATUSES:
        raise ApiError(409, "INVALID_STATE", f"Cannot cancel a {scan['status']} scan")
    pipeline_service.cancel(scan_id)
    scan.update(status="CANCELLED", stage=None)
    repo.save_scan(scan)
    await publish("scan.status_changed", scan, {"status": "CANCELLED", "stage": None})
    return scan


def delete(scan_id: str):
    must_get(scan_id)
    pipeline_service.cancel(scan_id)
    path = repo.get_path(scan_id)
    if path:
        Path(path).unlink(missing_ok=True)
        (pipeline_service.MASKS / f"{scan_id}.nii.gz").unlink(missing_ok=True)
    repo.delete_scan(scan_id)


def seed():
    """Two demo scans on the first start, so the UI is not empty."""
    if repo.list_scans():
        return
    for name, status in (("DOLCHID_AME_seed.nii.gz", "SUCCEEDED"),
                         ("DOLCHID_KCOT_seed.nii.gz", "FAILED")):
        scan = repo.create_scan(name, "nifti", 96_400_000, None, str(uuid.uuid4()))
        if status == "SUCCEEDED":
            scan.update(status="SUCCEEDED", progress=100)
            repo.set_result(scan["id"], pipeline_service.fake_result(scan))
        else:
            scan.update(status="FAILED",
                        error={"code": "INTERNAL", "message": "Fake segmentation failure"})
        repo.save_scan(scan)