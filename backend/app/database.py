"""MongoDB client management, index initialization, and health check."""

import logging
from typing import Optional

from pymongo import ASCENDING, DESCENDING, MongoClient
from pymongo.database import Database

from app.config import get_settings

logger = logging.getLogger(__name__)

_client: Optional[MongoClient] = None

CORE_COLLECTIONS = ("feedback_items", "decisions", "memory_events", "releases")


def init_db_client() -> Optional[MongoClient]:
    """Initialize the MongoDB client if MONGODB_URI is configured."""
    global _client
    settings = get_settings()
    if not settings.mongodb_uri:
        logger.warning("MONGODB_URI is not set; MongoDB client was not initialized.")
        return None

    if _client is None:
        _client = MongoClient(settings.mongodb_uri, serverSelectionTimeoutMS=15000)
        logger.info("MongoDB client initialized for database '%s'.", settings.mongodb_db_name)
    return _client


def close_db_client() -> None:
    """Close the MongoDB client on shutdown."""
    global _client
    if _client is not None:
        _client.close()
        _client = None
        logger.info("MongoDB client closed.")


def get_db() -> Database:
    """Return the active MongoDB database instance."""
    if _client is None:
        raise RuntimeError("MongoDB client is not initialized. Check MONGODB_URI.")
    settings = get_settings()
    return _client[settings.mongodb_db_name]


def init_indexes() -> bool:
    """Create indexes on core MongoDB collections."""
    if _client is None:
        return False
    db = get_db()
    db["feedback_items"].create_index([("id", ASCENDING)], unique=True)
    db["feedback_items"].create_index([("created_at", DESCENDING)])
    db["feedback_items"].create_index([("overall_sentiment", ASCENDING)])
    db["feedback_items"].create_index([("aspects.aspect_name", ASCENDING)])

    db["decisions"].create_index([("id", ASCENDING)], unique=True)
    db["decisions"].create_index([("created_at", DESCENDING)])
    db["decisions"].create_index([("target_aspect", ASCENDING)])

    db["memory_events"].create_index([("id", ASCENDING)], unique=True)
    db["memory_events"].create_index([("created_at", DESCENDING)])

    db["releases"].create_index([("id", ASCENDING)], unique=True)
    db["releases"].create_index([("release_date", DESCENDING)])
    logger.info("MongoDB indexes verified/initialized.")
    return True


def check_db_health() -> dict[str, str]:
    """Ping MongoDB and return status metadata."""
    settings = get_settings()
    if not settings.mongodb_uri:
        return {"status": "not_configured", "detail": "MONGODB_URI is not set"}
    if _client is None:
        return {"status": "disconnected", "detail": "MongoDB client not initialized"}
    try:
        _client.admin.command("ping")
        return {"status": "connected", "detail": f"MongoDB reachable ({settings.mongodb_db_name})"}
    except Exception as exc:
        logger.exception("MongoDB health check failed")
        return {"status": "error", "detail": str(exc)}
