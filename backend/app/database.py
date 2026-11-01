###############################################################################
#  数据库 — SQLAlchemy async engine + session (SQLite)
###############################################################################

import os
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession, create_async_engine, async_sessionmaker
from sqlalchemy.orm import DeclarativeBase

from app.config import load_settings

settings = load_settings()

# 确保 data 目录存在
_db_path = settings.database_url.replace("sqlite+aiosqlite:///", "")
_db_dir = os.path.dirname(_db_path)
if _db_dir and not os.path.exists(_db_dir):
    os.makedirs(_db_dir, exist_ok=True)

engine = create_async_engine(settings.database_url, echo=False)
async_session = async_sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)


class Base(DeclarativeBase):
    """ORM 基类"""
    pass


def _sql_default(col) -> str | None:
    """把列默认值转为 SQLite DEFAULT 字面量（仅常量默认值）"""
    d = col.default
    if d is None or callable(d):
        return None
    val = d.arg if hasattr(d, "arg") else d
    if isinstance(val, bool):
        return "1" if val else "0"
    if isinstance(val, (int, float)):
        return str(val)
    if isinstance(val, str):
        return "'" + val.replace("'", "''") + "'"
    return None


def _migrate_table(conn, model) -> None:
    """为已存在的表补充新增列（SQLite 不会自动加列）"""
    existing = {row[1] for row in conn.execute(text(f"PRAGMA table_info({model.__tablename__})"))}
    for col in model.__table__.columns:
        if col.name in existing:
            continue
        ddl = f"ALTER TABLE {model.__tablename__} ADD COLUMN {col.name} {col.type.compile(dialect=engine.dialect)}"
        default = _sql_default(col)
        if default is not None:
            ddl += f" DEFAULT {default}"
        conn.execute(text(ddl))


def _migrate_schemas(conn) -> None:
    """对已有表做增量迁移（新增列）"""
    from app.models import AppSettings, Script

    for model in (AppSettings, Script):
        _migrate_table(conn, model)


async def init_db():
    """创建所有表"""
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
        await conn.run_sync(_migrate_schemas)


async def get_db() -> AsyncSession:
    """FastAPI 依赖注入：获取数据库 session"""
    async with async_session() as session:
        try:
            yield session
        finally:
            await session.close()
