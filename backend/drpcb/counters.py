"""Atomic sequence numbers in MongoDB (order numbers now, invoice numbers later)."""

from django.db import connection
from pymongo import ReturnDocument


def next_value(key: str) -> int:
    """Atomically increment and return the counter `key`, starting at 1. Safe under concurrency."""
    doc = connection.get_collection("counters").find_one_and_update(
        {"_id": key}, {"$inc": {"seq": 1}}, upsert=True, return_document=ReturnDocument.AFTER
    )
    return int(doc["seq"])
