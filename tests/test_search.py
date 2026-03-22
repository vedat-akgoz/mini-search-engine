import sqlite3

from app.search.indexer import PageIndexer
from app.search.query import SearchQueryEngine


def make_conn():
    conn = sqlite3.connect(":memory:")
    conn.row_factory = sqlite3.Row

    conn.executescript(
        """
        CREATE TABLE pages (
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
            UNIQUE(job_id, normalized_url)
        );

        CREATE TABLE page_terms (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            job_id INTEGER NOT NULL,
            page_id INTEGER NOT NULL,
            term TEXT NOT NULL,
            frequency INTEGER NOT NULL DEFAULT 0,
            in_title INTEGER NOT NULL DEFAULT 0
        );

        CREATE INDEX idx_page_terms_term ON page_terms(term);
        CREATE INDEX idx_page_terms_job_term ON page_terms(job_id, term);
        """
    )
    conn.commit()
    return conn


def test_search_returns_ranked_results():
    conn = make_conn()
    indexer = PageIndexer()
    engine = SearchQueryEngine(result_limit=10)

    indexer.index_page(
        conn,
        job_id=1,
        url="https://example.com/a",
        origin_url="https://example.com",
        depth=0,
        title="Python Crawler Guide",
        content_text="This crawler example shows python crawler design and search indexing.",
        status_code=200,
    )

    indexer.index_page(
        conn,
        job_id=1,
        url="https://example.com/b",
        origin_url="https://example.com",
        depth=1,
        title="Search Systems",
        content_text="This page mentions python once.",
        status_code=200,
    )

    results = engine.search(conn, "python crawler")

    assert len(results) >= 1
    assert results[0].relevant_url == "https://example.com/a"
    assert results[0].origin_url == "https://example.com"
    assert results[0].depth == 0
    assert results[0].score > 0


def test_search_returns_empty_for_blank_or_missing_terms():
    conn = make_conn()
    engine = SearchQueryEngine(result_limit=10)

    assert engine.search(conn, "") == []
    assert engine.search(conn, "nonexistentterm") == []


def test_search_prefers_title_match():
    conn = make_conn()
    indexer = PageIndexer()
    engine = SearchQueryEngine(result_limit=10)

    indexer.index_page(
        conn,
        job_id=1,
        url="https://example.com/title-win",
        origin_url="https://example.com",
        depth=1,
        title="Distributed Crawler",
        content_text="A short page.",
        status_code=200,
    )

    indexer.index_page(
        conn,
        job_id=1,
        url="https://example.com/body-only",
        origin_url="https://example.com",
        depth=0,
        title="Misc Notes",
        content_text="crawler crawler crawler crawler crawler",
        status_code=200,
    )

    results = engine.search(conn, "crawler")

    assert len(results) == 2
    assert results[0].relevant_url == "https://example.com/title-win"