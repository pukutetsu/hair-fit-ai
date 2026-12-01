CREATE TABLE IF NOT EXISTS feedback_counts (
  category TEXT NOT NULL,
  style TEXT NOT NULL,
  shown INTEGER NOT NULL CHECK (shown >= 0),
  helpful INTEGER NOT NULL CHECK (helpful BETWEEN 0 AND shown),
  PRIMARY KEY (category, style)
) WITHOUT ROWID;
