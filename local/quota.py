"""Persist only the count of generation requests for one Japan-time day."""
from datetime import datetime, timedelta, timezone
import sqlite3
from contextlib import closing

JST = timezone(timedelta(hours=9))


class DailyQuota:
    def __init__(self, file, limit):
        self.file = file
        self.limit = limit

    def reserve(self, day=None):
        day = day or datetime.now(JST).date().isoformat()
        with closing(sqlite3.connect(self.file, timeout=5)) as db, db:
            db.execute("CREATE TABLE IF NOT EXISTS quota(day TEXT PRIMARY KEY, count INTEGER NOT NULL)")
            db.execute("DELETE FROM quota WHERE day <> ?", (day,))
            result = db.execute(
                "INSERT INTO quota VALUES (?, 1) ON CONFLICT(day) DO UPDATE SET count = count + 1 WHERE count < ?",
                (day, self.limit),
            )
            return result.rowcount == 1
