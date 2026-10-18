import uuid

from domain.models import ACTIVE_STATUSES, ScanRow
from repository.database import Session
from util.clock import now_iso


def create_scan(filename, fmt, size_bytes, path, batch_id) -> dict:
    ts = now_iso()
    row = ScanRow(id=str(uuid.uuid4()), batch_id=batch_id, filename=filename, format=fmt,
                  size_bytes=size_bytes, path=path, status="UPLOADED", stage=None,
                  progress=0, error=None, result=None, created_at=ts, updated_at=ts)
    with Session() as db:
        db.add(row)
        db.commit()
    return row.to_dict()


def save_scan(scan: dict) -> dict:
    """Persist the dict's fields (callers mutate the dict, then call this)."""
    scan["updated_at"] = now_iso()
    with Session() as db:
        row = db.get(ScanRow, scan["id"])
        if row is None:          # deleted while the pipeline was still running
            return scan
        for k in ScanRow.PUBLIC:
            if k not in ("id", "created_at"):
                setattr(row, k, scan[k])
        db.commit()
    return scan


def get_scan(scan_id):
    with Session() as db:
        row = db.get(ScanRow, scan_id)
        return row.to_dict() if row else None


def delete_scan(scan_id):
    with Session() as db:
        row = db.get(ScanRow, scan_id)
        if row:
            db.delete(row)
            db.commit()


def list_scans(status=None, batch_id=None) -> list[dict]:
    with Session() as db:
        q = db.query(ScanRow)
        if status:
            q = q.filter(ScanRow.status == status)
        if batch_id:
            q = q.filter(ScanRow.batch_id == batch_id)
        return [r.to_dict() for r in q.order_by(ScanRow.created_at.desc())]


def get_path(scan_id):
    with Session() as db:
        row = db.get(ScanRow, scan_id)
        return row.path if row else None


def get_result(scan_id):
    with Session() as db:
        row = db.get(ScanRow, scan_id)
        return row.result if row else None


def set_result(scan_id, result):
    with Session() as db:
        row = db.get(ScanRow, scan_id)
        if row:
            row.result = result
            db.commit()


def fail_stuck():
    """After a restart, scans left QUEUED/RUNNING have no worker anymore."""
    err = {"code": "INTERNAL", "message": "Server restarted during processing"}
    with Session() as db:
        for row in db.query(ScanRow).filter(ScanRow.status.in_(ACTIVE_STATUSES)):
            row.status, row.stage, row.error, row.updated_at = "FAILED", None, err, now_iso()
        db.commit()