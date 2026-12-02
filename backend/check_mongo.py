"""Verify MongoDB connectivity for DocuMind AI."""

import os
import sys

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
if BASE_DIR not in sys.path:
    sys.path.insert(0, BASE_DIR)

from pymongo import MongoClient
from pymongo.errors import ConnectionFailure, PyMongoError
from app.core.config import get_settings


def verify_mongodb_connection() -> None:
    settings = get_settings()
    print("===================================================", flush=True)
    print("MONGODB CONNECTIVITY VERIFICATION", flush=True)
    print("===================================================", flush=True)
    print(f"Configured URI       : {settings.masked_mongodb_uri}", flush=True)
    print(f"Target Database      : {settings.DATABASE_NAME}", flush=True)
    print(f"Timeout (ms)         : {settings.MONGODB_SERVER_SELECTION_TIMEOUT_MS}", flush=True)

    try:
        client = MongoClient(
            settings.MONGODB_URI,
            serverSelectionTimeoutMS=settings.MONGODB_SERVER_SELECTION_TIMEOUT_MS,
            connectTimeoutMS=settings.MONGODB_CONNECT_TIMEOUT_MS,
        )
        # Execute admin ping
        ping_result = client.admin.command("ping")
        server_info = client.server_info()
        db = client[settings.DATABASE_NAME]

        # List existing collections in the database
        collections = db.list_collection_names()

        print("\n--- ACTUAL PYMONGO RESULT ---", flush=True)
        print(f"Ping Response        : {ping_result}", flush=True)
        print(f"Server Version       : {server_info.get('version')}", flush=True)
        print(f"Server OS            : {server_info.get('os')}", flush=True)
        print(f"Connection Status    : SUCCESS (Connected)", flush=True)
        print(f"Collections Found    : {collections}", flush=True)
        print("===================================================", flush=True)
        client.close()
    except (ConnectionFailure, PyMongoError) as e:
        print("\n--- CONNECTION FAILED ---", flush=True)
        print(f"Error Type           : {type(e).__name__}", flush=True)
        print(f"Error Detail         : {str(e)}", flush=True)
        print("===================================================", flush=True)
        sys.exit(1)


if __name__ == "__main__":
    verify_mongodb_connection()
