"""Database engine and session configuration."""

from sqlalchemy.ext.asyncio import create_async_engine, async_sessionmaker, AsyncSession
from app.models.base import Base

# Will be overridden from .env at startup
DATABASE_URL = "postgresql+asyncpg://user:pass@localhost:5432/ai_astock"

engine = None
SessionLocal = None


def init_db(database_url: str | None = None):
    global engine, SessionLocal
    url = database_url or DATABASE_URL
    engine = create_async_engine(url, echo=False, pool_size=5, max_overflow=10)
    SessionLocal = async_sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)


def get_engine():
    if engine is None:
        init_db()
    return engine


def get_session() -> AsyncSession:
    if SessionLocal is None:
        init_db()
    return SessionLocal()


async def create_all():
    """Create all tables (for development only; use Alembic in production)."""
    _engine = get_engine()
    async with _engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
