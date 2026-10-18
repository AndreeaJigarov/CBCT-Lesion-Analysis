import os

from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from domain.models import Base

# Later, for Postgres: set DATABASE_URL=postgresql+psycopg2://user:pass@localhost:5432/cbct
DATABASE_URL = os.getenv("DATABASE_URL", "sqlite:///./cbct.db")
engine = create_engine(
    DATABASE_URL,
    connect_args={"check_same_thread": False} if DATABASE_URL.startswith("sqlite") else {},
)
Session = sessionmaker(engine, expire_on_commit=False)


def init_db():
    Base.metadata.create_all(engine)