"""Store only aggregate counts from voluntarily submitted rating sets."""
from contextlib import closing
import sqlite3

MINIMUM_VOTES = 20


class Feedback:
    def __init__(self, database, categories, styles):
        self.database = database
        self.categories = frozenset(categories) | {"general"}
        self.styles = frozenset(styles)
        with closing(self.connect()) as db, db:
            db.execute("""
                CREATE TABLE IF NOT EXISTS feedback_counts (
                    category TEXT NOT NULL,
                    style TEXT NOT NULL,
                    shown INTEGER NOT NULL CHECK (shown >= 0),
                    helpful INTEGER NOT NULL CHECK (helpful BETWEEN 0 AND shown),
                    PRIMARY KEY (category, style)
                ) WITHOUT ROWID
            """)

    def connect(self):
        return sqlite3.connect(self.database, timeout=8)

    def record(self, body):
        if not isinstance(body, dict) or set(body) != {"category", "shown", "helpful"}:
            raise ValueError("Expected aggregate rating fields only")
        category, shown, helpful = body["category"], body["shown"], body["helpful"]
        if not isinstance(category, str) or category not in self.categories:
            raise ValueError("Unknown category")
        if (
            not isinstance(shown, list) or len(shown) != 3
            or not all(isinstance(style, str) and style in self.styles for style in shown)
            or len(set(shown)) != 3
            or (helpful is not None and helpful not in shown)
        ):
            raise ValueError("Unknown or duplicate recommendations")
        with closing(self.connect()) as db, db:
            db.executemany("""
                INSERT INTO feedback_counts VALUES (?, ?, 1, ?)
                ON CONFLICT(category, style) DO UPDATE
                SET shown = shown + 1, helpful = helpful + excluded.helpful
            """, [(category, style, int(style == helpful)) for style in shown])

    def summary(self):
        with closing(self.connect()) as db:
            rows = db.execute("""
                SELECT category, style, shown, helpful FROM feedback_counts WHERE shown >= ?
            """, (MINIMUM_VOTES,)).fetchall()
        scores = {}
        for category, style, shown, helpful in rows:
            # Shrink small samples toward the neutral rate. The client uses this only for ties.
            scores.setdefault(category, {})[style] = (helpful + 2) / (shown + 4)
        return scores
