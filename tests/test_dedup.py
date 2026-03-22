import sqlite3

from app.crawler.dedup import DedupStore


def make_conn():
    conn = sqlite3.connect(":memory:")
    conn.row_factory = sqlite3.Row
    conn.execute(
        """
        CREATE TABLE seen_urls (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            job_id INTEGER NOT NULL,
            normalized_url TEXT NOT NULL,
            depth INTEGER NOT NULL,
            state TEXT NOT NULL DEFAULT 'queued',
            discovered_at TEXT NOT NULL,
            UNIQUE(job_id, normalized_url)
        )
        """
    )
    conn.commit()
    return conn


def test_try_enqueue_inserts_once_per_job():
    conn = make_conn()
    store = DedupStore()

    url1 = store.try_enqueue(conn, job_id=1, url="https://Example.com/path#frag", depth=0)
    url2 = store.try_enqueue(conn, job_id=1, url="https://example.com/path", depth=0)

    assert url1 == "https://example.com/path"
    assert url2 is None


def test_try_enqueue_allows_same_url_in_different_jobs():
    conn = make_conn()
    store = DedupStore()

    url1 = store.try_enqueue(conn, job_id=1, url="https://example.com/path", depth=0)
    url2 = store.try_enqueue(conn, job_id=2, url="https://example.com/path", depth=0)

    assert url1 == "https://example.com/path"
    assert url2 == "https://example.com/path"


def test_state_transitions_work():
    conn = make_conn()
    store = DedupStore()

    normalized = store.try_enqueue(conn, job_id=1, url="https://example.com/path", depth=1)
    assert normalized == "https://example.com/path"

    assert store.get_state(conn, 1, normalized) == "queued"

    store.mark_processing(conn, 1, normalized)
    assert store.get_state(conn, 1, normalized) == "processing"

    store.mark_done(conn, 1, normalized)
    assert store.get_state(conn, 1, normalized) == "done"


def test_has_seen_returns_expected_value():
    conn = make_conn()
    store = DedupStore()

    assert store.has_seen(conn, 1, "https://example.com/path") is False

    store.try_enqueue(conn, 1, "https://example.com/path", depth=0)

    assert store.has_seen(conn, 1, "https://example.com/path") is True