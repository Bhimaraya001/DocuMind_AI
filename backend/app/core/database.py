"""MongoDB connection lifecycle and client manager."""

import logging
from typing import Any, Dict, Optional
from pymongo import MongoClient
from pymongo.database import Database
from pymongo.errors import ConnectionFailure, PyMongoError

from app.core.config import get_settings

logger = logging.getLogger("documind.database")


class DatabaseManager:
    """Manages the lifecycle of the PyMongo client and database connection."""

    def __init__(self) -> None:
        self.client: Optional[MongoClient] = None
        self.db: Optional[Database] = None

    def connect(self) -> None:
        """Establish connection to MongoDB using configured URI and timeouts."""
        settings = get_settings()
        logger.info(f"Connecting to MongoDB at: {settings.masked_mongodb_uri}")

        try:
            self.client = MongoClient(
                settings.MONGODB_URI,
                connectTimeoutMS=settings.MONGODB_CONNECT_TIMEOUT_MS,
                serverSelectionTimeoutMS=settings.MONGODB_SERVER_SELECTION_TIMEOUT_MS,
            )
            # Perform a fast ping to verify server responsiveness
            self.client.admin.command("ping")
            self.db = self.client[settings.DATABASE_NAME]
            logger.info(
                f"Successfully connected to MongoDB database: '{settings.DATABASE_NAME}'"
            )
        except (ConnectionFailure, PyMongoError) as cf:
            logger.warning(
                f"Could not connect to MongoDB server at {settings.masked_mongodb_uri}. "
                f"Ensure MongoDB service is running. Error: {str(cf)}"
            )
            if self.client:
                self.client.close()
            self.client = None
            self.db = None
        except Exception as e:
            logger.error(f"Unexpected error while connecting to MongoDB: {str(e)}")
            if self.client:
                self.client.close()
            self.client = None
            self.db = None

    def close(self) -> None:
        """Close MongoDB client connection pool."""
        if self.client:
            logger.info("Closing MongoDB connection pool.")
            self.client.close()
            self.client = None
            self.db = None

    def check_health(self) -> Dict[str, Any]:
        """Perform a live ping check to verify database health."""
        settings = get_settings()
        if not self.client:
            return {
                "status": "disconnected",
                "database_name": settings.DATABASE_NAME,
                "message": "MongoDB client is not initialized",
                "uri": settings.masked_mongodb_uri,
            }

        try:
            # Force server selection within the timeout
            self.client.admin.command("ping")
            server_info = self.client.server_info()
            return {
                "status": "connected",
                "database_name": settings.DATABASE_NAME,
                "server_version": server_info.get("version", "unknown"),
                "uri": settings.masked_mongodb_uri,
            }
        except (ConnectionFailure, PyMongoError) as e:
            return {
                "status": "unreachable",
                "database_name": settings.DATABASE_NAME,
                "error": str(e),
                "uri": settings.masked_mongodb_uri,
            }


db_manager = DatabaseManager()


def get_database() -> Optional[Database]:
    """Dependency / accessor to get the current MongoDB database instance."""
    return db_manager.db
