import os
import uuid
from datetime import datetime, timezone

from sqlalchemy import JSON, BigInteger, Integer, String, create_engine
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, sessionmaker

# Later, for Postgres: set DATABASE_URL=postgresql+psycopg2://user:pass@localhost:5432/cbct
DATABASE_URL = os.getenv("DATABASE_URL", "sqlite:///./cbct.db")
engine = create_engine(
    DATABASE_URL,
    connect_args={"check_same_thread": False} if DATABASE_URL.startswith("sqlite") else {},
)
Session = sessionmaker(engine, expire_on_commit=False)


class Base(DeclarativeBase):
    pass


class ScanRow(Base):
    __tablename__ = "scans"
    id: Mapped[str] = mapped_column(String, primary_key=True)
    batch_id: Mapped[str] = mapped_column(String, index=True)
    filename: Mapped[str] = mapped_column(String)
    format: Mapped[str] = mapped_column(String)
    size_bytes: Mapped[int] = mapped_column(BigInteger)
    path: Mapped[str | None] = mapped_column(String, nullable=True)
    status: Mapped[str] = mapped_column(String, index=True)
    stage: Mapped[str | None] = mapped_column(String, nullable=True)
    progress: Mapped[int] = mapped_column(Integer, default=0)
    error: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    result: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    created_at: Mapped[str] = mapped_column(String)
    updated_at: Mapped[str] = mapped_column(String)


PUBLIC = ("id", "batch_id", "filename", "format", "size_bytes", "status",
          "stage", "progress", "error", "created_at", "updated_at")


def now_iso():
    return datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")


def _dict(row):
    return {k: getattr(row, k) for k in PUBLIC}


def init_db():
    Base.metadata.create_all(engine)


def fail_stuck():
    """After a restart, scans left QUEUED/RUNNING have no worker anymore."""
    err = {"code": "INTERNAL", "message": "Server restarted during processing"}
    with Session() as db:
        for row in db.query(ScanRow).filter(ScanRow.status.in_(("QUEUED", "RUNNING"))):
            row.status, row.stage, row.error, row.updated_at = "FAILED", None, err, now_iso()
        db.commit()


def create_scan(filename, fmt, size_bytes, path, batch_id):
    ts = now_iso()
    row = ScanRow(id=str(uuid.uuid4()), batch_id=batch_id, filename=filename, format=fmt,
                  size_bytes=size_bytes, path=path, status="UPLOADED", stage=None,
                  progress=0, error=None, result=None, created_at=ts, updated_at=ts)
    with Session() as db:
        db.add(row)
        db.commit()
    return _dict(row)


def save_scan(scan):
    """Persist the dict's fields (routes/pipeline mutate the dict, then call this)."""
    scan["updated_at"] = now_iso()
    with Session() as db:
        row = db.get(ScanRow, scan["id"])
        if row is None:          # deleted while the pipeline was still running
            return scan
        for k in PUBLIC:
            if k not in ("id", "created_at"):
                setattr(row, k, scan[k])
        db.commit()
    return scan


def get_scan(scan_id):
    with Session() as db:
        row = db.get(ScanRow, scan_id)
        return _dict(row) if row else None


def delete_scan(scan_id):
    with Session() as db:
        row = db.get(ScanRow, scan_id)
        if row:
            db.delete(row)
            db.commit()


def list_scans(status=None, batch_id=None):
    with Session() as db:
        q = db.query(ScanRow)
        if status:
            q = q.filter(ScanRow.status == status)
        if batch_id:
            q = q.filter(ScanRow.batch_id == batch_id)
        return [_dict(r) for r in q.order_by(ScanRow.created_at.desc())]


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