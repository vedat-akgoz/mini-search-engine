import sqlite3
from pathlib import Path
from typing import Optional

from flask import Flask, g


def _ensure_data_dir(db_path: Path) -> None:
    db_path.parent.mkdir(parents=True, exist_ok=True)


def get_db() -> sqlite3.Connection:
    if "db_conn" not in g:
        db_path = g.app_config["DB_PATH"]
        _ensure_data_dir(db_path)

        conn = sqlite3.connect(db_path)
        conn.row_factory = sqlite3.Row

        # Better concurrency behavior for SQLite
        conn.execute("PRAGMA journal_mode=WAL;")
        conn.execute("PRAGMA foreign_keys=ON;")
        conn.execute("PRAGMA synchronous=NORMAL;")

        g.db_conn = conn

    return g.db_conn


def close_db(_error: Optional[BaseException] = None) -> None:
    conn = g.pop("db_conn", None)
    if conn is not None:
        conn.close()


def init_schema() -> None:
    conn = get_db()
    cursor = conn.cursor()

    cursor.executescript(
        """
        CREATE TABLE IF NOT EXISTS crawl_jobs (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            origin_url TEXT NOT NULL,
            max_depth INTEGER NOT NULL,
            status TEXT NOT NULL DEFAULT 'pending',
            created_at TEXT NOT NULL,
            updated_at TEXT NOT NULL,
            processed_count INTEGER NOT NULL DEFAULT 0,
            discovered_count INTEGER NOT NULL DEFAULT 0,
            failed_count INTEGER NOT NULL DEFAULT 0,
            queue_depth INTEGER NOT NULL DEFAULT 0,
            throttled INTEGER NOT NULL DEFAULT 0
        );

        CREATE TABLE IF NOT EXISTS pages (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            job_id INTEGER NOT NULL,
            url TEXT NOT NULL,
            normalized_url TEXT NOT NULL,
            origin_url TEXT NOT NULL,
            depth INTEGER NOT NULL,
            title TEXT DEFAULT '',
            content_text TEXT DEFAULT '',
            status_code INTEGER,
            fetched_at TEXT NOT NULL,
            FOREIGN KEY (job_id) REFERENCES crawl_jobs(id) ON DELETE CASCADE,
            UNIQUE(job_id, normalized_url)
        );

        CREATE TABLE IF NOT EXISTS page_terms (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            job_id INTEGER NOT NULL,
            page_id INTEGER NOT NULL,
            term TEXT NOT NULL,
            frequency INTEGER NOT NULL DEFAULT 0,
            in_title INTEGER NOT NULL DEFAULT 0,
            FOREIGN KEY (job_id) REFERENCES crawl_jobs(id) ON DELETE CASCADE,
            FOREIGN KEY (page_id) REFERENCES pages(id) ON DELETE CASCADE
        );

        CREATE INDEX IF NOT EXISTS idx_page_terms_term
        ON page_terms(term);

        CREATE INDEX IF NOT EXISTS idx_page_terms_job_term
        ON page_terms(job_id, term);

        CREATE TABLE IF NOT EXISTS seen_urls (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            job_id INTEGER NOT NULL,
            normalized_url TEXT NOT NULL,
            depth INTEGER NOT NULL,
            state TEXT NOT NULL DEFAULT 'queued',
            discovered_at TEXT NOT NULL,
            FOREIGN KEY (job_id) REFERENCES crawl_jobs(id) ON DELETE CASCADE,
            UNIQUE(job_id, normalized_url)
        );
        """
    )

    conn.commit()


def init_db(app: Flask) -> None:
    app.teardown_appcontext(close_db)

    @app.before_request
    def attach_config_to_g() -> None:
        g.app_config = app.config

    with app.app_context():
        g.app_config = app.config
        init_schema()