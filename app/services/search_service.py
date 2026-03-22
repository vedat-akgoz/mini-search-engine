from __future__ import annotations

from app.search.query import SearchQueryEngine


class SearchService:
    """
    Service layer for search operations.
    """

    def __init__(self, query_engine: SearchQueryEngine, connection_factory) -> None:
        self.query_engine = query_engine
        self.connection_factory = connection_factory

    def search(self, query: str) -> list[dict]:
        conn = self.connection_factory()
        try:
            results = self.query_engine.search(conn, query)
            return [
                {
                    "relevant_url": result.relevant_url,
                    "origin_url": result.origin_url,
                    "depth": result.depth,
                    "score": result.score,
                    "title": result.title,
                }
                for result in results
            ]
        finally:
            conn.close()