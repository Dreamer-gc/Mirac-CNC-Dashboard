import asyncpg
import logging
from typing import Optional
from .config import settings

logger = logging.getLogger(__name__)

class DatabaseManager:
    def __init__(self):
        self.pool: Optional[asyncpg.Pool] = None

    async def connect(self):
        try:
            logger.info("Connecting to PostgreSQL database...")
            self.pool = await asyncpg.create_pool(
                user=settings.DB_USER,
                password=settings.DB_PASSWORD,
                database=settings.DB_NAME,
                host=settings.DB_HOST,
                port=settings.DB_PORT,
                min_size=1,
                max_size=10,
            )
            logger.info("Successfully connected to PostgreSQL database")
        except Exception as e:
            logger.error(f"Failed to connect to PostgreSQL database: {e}")
            raise e

    async def disconnect(self):
        if self.pool:
            logger.info("Closing PostgreSQL database connection pool...")
            await self.pool.close()
            logger.info("PostgreSQL database connection closed.")

db_manager = DatabaseManager()
