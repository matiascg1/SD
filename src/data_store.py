import os
import sqlite3
from typing import Any, Dict

DB_PATH = os.getenv("SQLITE_PATH", "data/results.sqlite3")

SCHEMA = """
CREATE TABLE IF NOT EXISTS query_results (
    question_id TEXT NOT NULL,
    attempt_no INTEGER NOT NULL DEFAULT 0,
    question_title TEXT,
    question_content TEXT,
    original_best_answer TEXT,
    llm_generated_answer TEXT,
    quality_score REAL,
    decision TEXT,                   -- accept | reject_max_attempts | other
    prev_error TEXT,                 -- rate_limit | overload | general | low_quality | None
    t_ingest TEXT,
    t_llm_end TEXT,
    t_quality_end TEXT,
    lat_llm_ms REAL,
    lat_quality_ms REAL,
    lat_e2e_ms REAL,
    PRIMARY KEY (question_id, attempt_no)
);
"""

UPSERT = """
INSERT INTO query_results (
    question_id, attempt_no, question_title, question_content,
    original_best_answer, llm_generated_answer, quality_score, decision,
    prev_error, t_ingest, t_llm_end, t_quality_end,
    lat_llm_ms, lat_quality_ms, lat_e2e_ms
) VALUES (
    :question_id, :attempt_no, :question_title, :question_content,
    :original_best_answer, :llm_generated_answer, :quality_score, :decision,
    :prev_error, :t_ingest, :t_llm_end, :t_quality_end,
    :lat_llm_ms, :lat_quality_ms, :lat_e2e_ms
)
ON CONFLICT(question_id, attempt_no) DO UPDATE SET
    question_title=excluded.question_title,
    question_content=excluded.question_content,
    original_best_answer=excluded.original_best_answer,
    llm_generated_answer=excluded.llm_generated_answer,
    quality_score=excluded.quality_score,
    decision=excluded.decision,
    prev_error=excluded.prev_error,
    t_ingest=excluded.t_ingest,
    t_llm_end=excluded.t_llm_end,
    t_quality_end=excluded.t_quality_end,
    lat_llm_ms=excluded.lat_llm_ms,
    lat_quality_ms=excluded.lat_quality_ms,
    lat_e2e_ms=excluded.lat_e2e_ms
;
"""

class DataStore:
    def __init__(self, path: str = DB_PATH):
        os.makedirs(os.path.dirname(path), exist_ok=True)
        self.conn = sqlite3.connect(path, check_same_thread=False)
        self.conn.execute("PRAGMA journal_mode=WAL;")
        self.conn.execute("PRAGMA synchronous=NORMAL;")
        self.conn.execute(SCHEMA)
        self.conn.commit()

    def upsert_result(self, row: Dict[str, Any]):
        with self.conn:
            self.conn.execute(UPSERT, row)

    def close(self):
        self.conn.close()
