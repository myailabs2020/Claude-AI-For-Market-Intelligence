from sqlalchemy.ext.asyncio import create_async_engine, async_sessionmaker
from app.core.config import settings

# Enterprise config: Connection Pooling
engine = create_async_engine(
    settings.SQLALCHEMY_DATABASE_URI,
    echo=(settings.APP_ENV == "local"),
    pool_size=20,          
    max_overflow=10,      
    pool_pre_ping=True,   
    future=True
)

AsyncSessionLocal = async_sessionmaker(
    bind=engine,
    autocommit=False,
    autoflush=False,
    expire_on_commit=False
)

async def get_db():
    async with AsyncSessionLocal() as session:
        try:
            yield session
        finally:
            await session.close()