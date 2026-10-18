from sqlalchemy import JSON, BigInteger, Integer, String
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column


STATUSES = ("UPLOADED", "QUEUED", "RUNNING", "SUCCEEDED", "FAILED", "CANCELLED")
STAGES = ["PREPROCESS", "DETECT", "SEGMENT", "CLASSIFY", "EXPLAIN"]
LABELS = ["DC", "RC", "KCOT", "AME"]
ACTIVE_STATUSES = ("QUEUED", "RUNNING")      # can be cancelled
RETRYABLE_STATUSES = ("FAILED", "CANCELLED")


class Base(DeclarativeBase):
    pass


class ScanRow(Base):
    """A scan = one uploaded volume and its processing state."""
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

    def to_dict(self) -> dict:
        return {k: getattr(self, k) for k in self.PUBLIC}