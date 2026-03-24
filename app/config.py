from pathlib import Path


BASE_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = BASE_DIR / "data"
DB_PATH = DATA_DIR / "crawler.db"


class Config:
    SECRET_KEY = "dev-secret-key-change-later"

    BASE_DIR = BASE_DIR
    DATA_DIR = DATA_DIR
    DB_PATH = DB_PATH

    # Crawler settings
    MAX_WORKERS = 2
    MAX_QUEUE_SIZE = 5000
    RATE_LIMIT_PER_SEC = 5
    REQUEST_TIMEOUT = 10
    MAX_CONTENT_BYTES = 1_000_000  # 1 MB
    USER_AGENT = "MiniSearchEngineBot/0.1"

    # Search settings
    SEARCH_RESULT_LIMIT = 50

    # Future feature flags / compatibility
    ENABLE_RESUME = False