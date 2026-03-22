from pathlib import Path

from flask import Flask

from app.config import Config
from app.crawler.manager import CrawlerManager
from app.db import init_db
from app.search.query import SearchQueryEngine
from app.services.crawl_service import CrawlService
from app.services.search_service import SearchService
from app.web.routes import web_bp


def create_app() -> Flask:
    app_dir = Path(__file__).resolve().parent

    app = Flask(
        __name__,
        template_folder=str(app_dir / "web" / "templates"),
        static_folder=str(app_dir / "web" / "static"),
    )
    app.config.from_object(Config)

    init_db(app)

    crawler_manager = CrawlerManager(
        db_path=app.config["DB_PATH"],
        max_workers=app.config["MAX_WORKERS"],
        max_queue_size=app.config["MAX_QUEUE_SIZE"],
        rate_limit_per_sec=app.config["RATE_LIMIT_PER_SEC"],
        request_timeout=app.config["REQUEST_TIMEOUT"],
        max_content_bytes=app.config["MAX_CONTENT_BYTES"],
        user_agent=app.config["USER_AGENT"],
    )

    crawl_service = CrawlService(crawler_manager)
    search_engine = SearchQueryEngine(result_limit=app.config["SEARCH_RESULT_LIMIT"])
    search_service = SearchService(search_engine, crawler_manager.create_connection)

    app.extensions["crawler_manager"] = crawler_manager
    app.extensions["crawl_service"] = crawl_service
    app.extensions["search_service"] = search_service

    app.register_blueprint(web_bp)

    return app